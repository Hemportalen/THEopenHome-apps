"""Where THEaiBrain keeps its files on each kind of computer."""

from __future__ import annotations

import os
from pathlib import Path
import sys

NAME = "THEaiBrain"


def data_dir() -> Path:
    """The brain's folder: the history, voice profiles, wake word recordings and the token.

    macOS:   ~/Library/Application Support/THEaiBrain
    Windows: %LOCALAPPDATA%\\THEaiBrain
    Linux:   $XDG_DATA_HOME/theaibrain (~/.local/share/theaibrain)
    """
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / NAME
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / NAME
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / NAME.lower()


def log_file() -> Path:
    """macOS keeps logs in ~/Library/Logs; elsewhere they go in the brain's folder."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / "theaibrain.log"
    return data_dir() / "theaibrain.log"
