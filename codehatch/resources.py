from __future__ import annotations

import sys
from pathlib import Path


def resource_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


def resource_path(relative: str) -> Path:
    return resource_root() / relative


def pet_directory() -> Path:
    return resource_path("assets/default_pet")


def pet_asset(filename: str) -> Path:
    return pet_directory() / filename
