"""python -m theaibrain.addon: start THEaiBrain as an app in Home Assistant.

The app's settings are in /data/options.json (see config.yaml in the
THEsmartHome apps repository):

    ai_task_entity   the AI task entity to ask (empty: the one preferred in Home Assistant)
    ollama_url       use Ollama on another computer instead of the cloud agent (empty: no)
    ollama_model     the model there
    voice_id         recognise who is speaking (the voice model runs in the app)

The token is made the first time and kept in /data/token. Home Assistant is
told where the brain is, so THEsmartHome sets it up by itself. The address and
the token are also written to the app's log, to enter them by hand if needed.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
from pathlib import Path
from typing import Any

from aiohttp import web

from . import __version__
from .engine import Brain
from .homeassistant import CORE_API, ai_task, announce, log_address
from .server import make_app, ollama
from .store import Store
from .voice import Voices

_LOGGER = logging.getLogger(__name__)
PORT = 8765


def options(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def token(path: Path) -> str:
    """The brain's token, made once."""
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_urlsafe(32)
    path.write_text(value, encoding="utf-8")
    path.chmod(0o600)
    return value


def voice_off(pcm: bytes) -> list[float]:
    raise ImportError("voice recognition is turned off in the app's settings")


def build(data: Path, settings: dict[str, Any], supervisor_token: str) -> tuple[web.Application, str]:
    brain_token = token(data / "token")
    store = Store(str(data / "brain.db"))
    if settings.get("ollama_url"):
        ask = ollama(settings["ollama_url"], settings.get("ollama_model") or "qwen3:14b")
        _LOGGER.info("Suggestions come from Ollama at %s", settings["ollama_url"])
    else:
        ask = ai_task(CORE_API, supervisor_token, settings.get("ai_task_entity") or None)
        _LOGGER.info("Suggestions come from Home Assistant's AI task (%s)", settings.get("ai_task_entity") or "the preferred one")
    voices = None if settings.get("voice_id", True) else Voices(store, voice_off)
    app = make_app(Brain(store, ask), brain_token, voices=voices)

    async def tell_home_assistant(app: web.Application) -> None:
        if supervisor_token:
            app["announce"] = asyncio.create_task(announce(brain_token, PORT, supervisor_token))
        else:
            log_address(f"http://<this computer>:{PORT}", brain_token)

    app.on_startup.append(tell_home_assistant)
    return app, brain_token


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    data = Path(os.environ.get("THEAIBRAIN_DATA", "/data"))
    data.mkdir(parents=True, exist_ok=True)
    _LOGGER.info("THEaiBrain %s starting as a Home Assistant app", __version__)
    app, _ = build(data, options(data / "options.json"), os.environ.get("SUPERVISOR_TOKEN", ""))
    web.run_app(app, host="0.0.0.0", port=PORT)


if __name__ == "__main__":
    main()
