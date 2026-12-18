"""Optimising the wake word ("Optimera väckningsordet" on a panel).

Someone presses the button and the brain's computer builds a new version of the
wake word from everyone's recordings, by itself:

1. The training command runs (THEAIBRAIN_WAKEWORD_TRAIN, see
   scripts/train_wake_word.py): it turns each person's recordings into many
   voices and trains a new model with the wake word trainer.
2. It writes lines to its output that say how far it has come:
       progress <0..1> [<seconds left>]
       result {"recall": 0.97, "false_accepts_per_hour": 0.3}
   and leaves <word>.json and <word>.tflite in the output folder.
3. The new version is compared with the one in use. It is only taken into use
   if it hears the wake word at least as well and wakes up by mistake no more
   often. Otherwise the old one stays, and the status says so.
4. Home Assistant fetches the model (GET /wakeword/model) and installs it on
   the Satellite1s, at night or at once, as the person chose.

Every version is kept (models/v1, v2 ...), so one can go back.

Without a training command (no computer with a graphics card, or THEaiBrain
as an app in Home Assistant) the training is done in Google Colab instead:

1. Pressing the button makes a one-time ticket (state "colab"). Home
   Assistant shows a link to the notebook and a code to paste into it.
2. The notebook fetches the recordings with the ticket (package), says how
   far it has come (colab_progress, state "running"), and sends back
   <word>.tflite, <word>.json and how good it is (colab_result).
3. From there it is the same as above: compared with the one in use, and
   kept only if it is at least as good.
"""

from __future__ import annotations

import asyncio
import hmac
import io
import json
import logging
import os
import secrets
import shlex
import shutil
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

from .wakeword import safe

_LOGGER = logging.getLogger(__name__)
TOLERANCE = 0.005  # a new version may hear the wake word this much worse (noise in the test)
COLAB_HOURS = 24  # a Colab ticket is valid this long
# What the notebook needs besides the recordings: the phrase, and words that sound like it.
PHRASES = {"hej_huset": "hej huset"}
REJECT = {
    "hej_huset": ["hej", "huset", "hela huset", "nej huset", "hej hugo", "hej hej", "hejsan", "det huset", "hej husse"],
}


def better(new: dict[str, Any], old: dict[str, Any] | None) -> bool:
    """Is the new version at least as good as the one in use?"""
    if not old:
        return True
    keys = ("recall", "false_accepts_per_hour")
    if not all(k in new for k in keys):
        # The trainer did not say how good it is: only the newest can be trusted if
        # the one in use was never measured either.
        return not all(k in old for k in keys)
    try:
        recall = float(new["recall"]) >= float(old["recall"]) - TOLERANCE
        false = float(new["false_accepts_per_hour"]) <= float(old["false_accepts_per_hour"]) + TOLERANCE
    except (KeyError, TypeError, ValueError):
        return False
    return recall and false



def split_command(command: str) -> list[str]:
    """The training command as arguments. Windows paths keep their backslashes."""
    if sys.platform == "win32":
        return [part.strip('"') for part in shlex.split(command, posix=False)]
    return shlex.split(command)

class Optimizer:
    """Runs the training command for one wake word at a time and keeps its versions."""

    def __init__(self, folder: str | Path, command: str | None = None) -> None:
        self.folder = Path(folder)
        self.command = command if command is not None else os.environ.get("THEAIBRAIN_WAKEWORD_TRAIN", "")
        self.task: asyncio.Task | None = None
        self.state: dict[str, Any] = {"state": "idle"}

    # -------------------------------------------------------------- versions

    def _models(self, word: str) -> Path:
        return self.folder / safe(word) / "models"

    def current(self, word: str) -> dict[str, Any] | None:
        path = self._models(word) / "current.json"
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return None

    def model_file(self, word: str, kind: str) -> Path | None:
        """The file of the version in use: kind json or tflite."""
        current = self.current(word)
        if not current or kind not in ("json", "tflite"):
            return None
        path = self._models(word) / f"v{current['version']}" / f"{safe(word)}.{kind}"
        return path if path.exists() else None

    def _keep(self, word: str, out: Path, result: dict[str, Any]) -> dict[str, Any] | None:
        """Keep the new version if it is better. Returns the new current, or None."""
        old = self.current(word)
        if not better(result, old):
            return None
        models = self._models(word)
        version = (old or {}).get("version", 0) + 1
        target = models / f"v{version}"
        target.mkdir(parents=True, exist_ok=True)
        for kind in ("json", "tflite"):
            shutil.copy2(out / f"{safe(word)}.{kind}", target / f"{safe(word)}.{kind}")
        current = {"version": version, "at": time.time(), **result}
        (models / "current.json").write_text(json.dumps(current))
        return current

    # -------------------------------------------------------------- status

    def status(self, word: str) -> dict[str, Any]:
        if self.state.get("ticket") and time.time() - self.state.get("started", 0) > COLAB_HOURS * 3600:
            self.state = {"state": "failed", "word": word, "error": "colab_expired", "finished": time.time()}
        status = dict(self.state)
        if status.get("state") == "running":
            status["remaining"] = self._remaining()
        current = self.current(word)
        status["version"] = current["version"] if current else None
        return status

    def _remaining(self) -> int | None:
        """Seconds left: what the command says, else from how fast it has gone so far."""
        state = self.state
        if state.get("eta") is not None:
            return max(0, round(state["eta"] - (time.time() - state["eta_at"])))
        progress = state.get("progress") or 0
        if progress <= 0.01:
            return None
        elapsed = time.time() - state["started"]
        return max(0, int(elapsed / progress - elapsed))

    # -------------------------------------------------------------- running

    def busy(self) -> bool:
        if self.task is not None and not self.task.done():
            return True
        return bool(self.state.get("ticket")) and self.state.get("state") in ("colab", "running")

    def start(self, word: str, when: str = "night") -> dict[str, Any]:
        if self.busy():
            return self.status(word)
        if not self.command:
            return self._start_colab(word, when)
        self.state = {"state": "running", "word": word, "when": when, "started": time.time(), "progress": 0.0, "eta": None}
        self.task = asyncio.get_running_loop().create_task(self._run(word))
        return self.status(word)

    async def _run(self, word: str) -> None:
        out = self.folder / safe(word) / "build"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True, exist_ok=True)
        env = {
            **os.environ,
            "WAKEWORD": word,
            "WAKEWORD_SAMPLES": str(self.folder / safe(word)),
            "WAKEWORD_OUTPUT": str(out),
        }
        result: dict[str, Any] = {}
        try:
            process = await asyncio.create_subprocess_exec(
                *split_command(self.command), env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
            )
            assert process.stdout is not None
            async for raw in process.stdout:
                line = raw.decode(errors="replace").strip()
                if line.startswith("progress "):
                    parts = line.split()
                    try:
                        self.state["progress"] = min(1.0, max(0.0, float(parts[1])))
                        if len(parts) > 2:
                            self.state["eta"], self.state["eta_at"] = float(parts[2]), time.time()
                    except ValueError:
                        pass
                elif line.startswith("result "):
                    try:
                        result = json.loads(line.removeprefix("result "))
                    except ValueError:
                        pass
                else:
                    _LOGGER.info("Wake word training: %s", line)
            code = await process.wait()
            if code != 0:
                raise RuntimeError(f"the training stopped ({code})")
            if not all((out / f"{safe(word)}.{kind}").exists() for kind in ("json", "tflite")):
                raise RuntimeError("the training made no model")
            kept = self._keep(word, out, result)
            self.state = {
                "state": "done",
                "word": word,
                "when": self.state.get("when"),
                "finished": time.time(),
                "improved": kept is not None,
                **result,
            }
        except asyncio.CancelledError:
            self.state = {"state": "idle"}
            raise
        except Exception as err:
            _LOGGER.exception("Wake word training failed")
            self.state = {"state": "failed", "word": word, "error": str(err), "finished": time.time()}

    # -------------------------------------------------------------- Google Colab

    def _start_colab(self, word: str, when: str) -> dict[str, Any]:
        base = self.folder / safe(word)
        if not any((base / "personal_samples").glob("*.wav")):
            raise RuntimeError("no_recordings")
        self.state = {
            "state": "colab",
            "word": word,
            "when": when,
            "started": time.time(),
            "progress": 0.0,
            "eta": None,
            "ticket": secrets.token_urlsafe(24),
        }
        return self.status(word)

    def _check(self, word: str, ticket: str) -> None:
        current = str(self.state.get("ticket") or "")
        if not current or not ticket or self.state.get("word") != word or not hmac.compare_digest(current, ticket):
            raise PermissionError("ticket")

    def package(self, word: str, ticket: str) -> bytes:
        """The recordings and what the notebook needs to know, as a zip."""
        self._check(word, ticket)
        base = self.folder / safe(word)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zipped:
            for sub in ("personal_samples", "negative_samples"):
                for path in sorted((base / sub).glob("*.wav")):
                    zipped.write(path, f"{sub}/{path.name}")
            info = {"word": safe(word), "phrase": PHRASES.get(safe(word), word.replace("_", " ")), "reject": REJECT.get(safe(word), [])}
            zipped.writestr("info.json", json.dumps(info, ensure_ascii=False))
        return buffer.getvalue()

    def colab_progress(self, word: str, ticket: str, progress: float, remaining: float | None = None) -> None:
        self._check(word, ticket)
        self.state["state"] = "running"
        self.state["progress"] = min(1.0, max(0.0, float(progress)))
        if remaining is not None:
            self.state["eta"], self.state["eta_at"] = float(remaining), time.time()

    def colab_failed(self, word: str, ticket: str, error: str) -> None:
        self._check(word, ticket)
        self.state = {"state": "failed", "word": word, "error": str(error)[:300], "finished": time.time()}

    def colab_result(self, word: str, ticket: str, body: bytes) -> dict[str, Any]:
        """The notebook's zip: <word>.tflite, <word>.json and result.json."""
        self._check(word, ticket)
        name = safe(word)
        out = self.folder / name / "build"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(io.BytesIO(body)) as zipped:
                files = {info.filename: zipped.read(info) for info in zipped.infolist() if info.file_size < 4 * 1024 * 1024}
        except zipfile.BadZipFile as err:
            raise ValueError("not a zip") from err
        if f"{name}.tflite" not in files or f"{name}.json" not in files:
            raise ValueError("the zip has no model")
        try:
            json.loads(files[f"{name}.json"])
        except ValueError as err:
            raise ValueError("the model's json is broken") from err
        try:
            result = json.loads(files.get("result.json") or b"{}")
        except ValueError:
            result = {}
        result = {k: result[k] for k in ("recall", "false_accepts_per_hour") if k in result}
        for kind in ("tflite", "json"):
            (out / f"{name}.{kind}").write_bytes(files[f"{name}.{kind}"])
        kept = self._keep(word, out, result)
        self.state = {
            "state": "done",
            "word": word,
            "when": self.state.get("when"),
            "finished": time.time(),
            "improved": kept is not None,
            "colab": True,
            **result,
        }
        return self.status(word)

    async def stop(self) -> None:
        if self.task is not None and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
