from __future__ import annotations

import os
from pathlib import Path

from .constants import APP_DIR_NAME

LEGACY_APP_DIR_NAMES = ("CodeHatch",)


def app_data_dir() -> Path:
    base = Path(os.getenv("APPDATA") or (Path.home() / ".config"))
    return base / APP_DIR_NAME


def state_path() -> Path:
    return app_data_dir() / "state.json"


def log_dir() -> Path:
    return app_data_dir() / "logs"


def log_path() -> Path:
    return log_dir() / "codedrake.log"


def legacy_state_paths() -> tuple[Path, ...]:
    base = Path(os.getenv("APPDATA") or (Path.home() / ".config"))
    return tuple(base / directory / "state.json" for directory in LEGACY_APP_DIR_NAMES)
