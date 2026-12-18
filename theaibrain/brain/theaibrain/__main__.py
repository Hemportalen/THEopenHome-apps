"""python -m theaibrain: start THEaiBrain.

Settings come from the command line, the environment or config.json in the
brain's folder, in that order. The Mac install script writes them to the
launchd file, the Windows one to config.json (with the same names in lowercase,
without THEAIBRAIN_: {"token": ..., "model": ..., "wakeword_train": ...}):

    THEAIBRAIN_TOKEN    the token Home Assistant uses (required)
    THEAIBRAIN_DB       the history file (default brain.db in the brain's folder, see paths.py)
    THEAIBRAIN_LOG      write the log to this file as well
    OLLAMA_URL          default http://localhost:11434
    THEAIBRAIN_MODEL    the Ollama model for suggestions (default qwen3:14b)
    THEAIBRAIN_PORT     default 8765
    THEAIBRAIN_WAKEWORD_TRAIN   the command that trains a new wake word (scripts/train_wake_word.py)
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Any

from .paths import data_dir
from .server import run


def load_config(path: Path) -> dict[str, Any]:
    """config.json in the brain's folder, if there is one."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def settings(argv: list[str] | None = None) -> argparse.Namespace:
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config", default=os.environ.get("THEAIBRAIN_CONFIG", str(data_dir() / "config.json")))
    known, _ = pre.parse_known_args(argv)
    config = load_config(Path(known.config))

    def default(name: str, fallback: str, env: str | None = None) -> str:
        return os.environ.get(env or f"THEAIBRAIN_{name.upper()}") or str(config.get(name) or fallback)

    parser = argparse.ArgumentParser(prog="theaibrain", description="THEaiBrain, THEsmartHome's local AI", parents=[pre])
    parser.add_argument("--token", default=default("token", ""))
    parser.add_argument("--db", default=default("db", str(data_dir() / "brain.db")))
    parser.add_argument("--log", default=default("log", ""))
    parser.add_argument("--ollama", default=default("ollama", "http://localhost:11434", "OLLAMA_URL"))
    parser.add_argument("--model", default=default("model", "qwen3:14b"))
    parser.add_argument("--host", default=default("host", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(default("port", "8765")))
    parser.add_argument("--wakeword-train", default=default("wakeword_train", ""))
    parser.add_argument("--open-pairing", action="store_true", help="let the next Home Assistant that finds the brain take the token, then exit")
    args = parser.parse_args(argv)
    if not args.token and not args.open_pairing:
        parser.error("a token is required (--token, THEAIBRAIN_TOKEN or config.json)")
    return args


def main() -> None:
    args = settings()
    if args.open_pairing:
        from .discovery import open_pairing  # noqa: PLC0415
        from .store import Store  # noqa: PLC0415

        Path(args.db).parent.mkdir(parents=True, exist_ok=True)
        open_pairing(Store(args.db))
        print("THEsmartHome can now find THEaiBrain on the network and set it up (within an hour of its start).")
        return
    if args.wakeword_train:
        # Read by the optimiser (optimize.py).
        os.environ["THEAIBRAIN_WAKEWORD_TRAIN"] = args.wakeword_train
    Path(args.db).parent.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if args.log:
        Path(args.log).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(args.log, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", handlers=handlers
    )
    run(args.db, args.token, args.ollama, args.model, args.host, args.port)


if __name__ == "__main__":
    main()
