from __future__ import annotations

import json
import logging
import os
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .constants import AUTO_SCAN_CHOICES, AUTO_SCAN_MINUTES, STAGES, STATE_SCHEMA_VERSION
from .paths import legacy_state_paths, state_path

logger = logging.getLogger(__name__)


@dataclass
class AppState:
    schema_version: int = STATE_SCHEMA_VERSION
    project_path: str = ""
    project_name: str = ""
    current_loc: int = 0
    previous_loc: int = 0
    highest_loc: int = 0
    highest_stage: int = 0
    selected_stage: int | None = None
    last_growth_event_stage: int = 0
    has_completed_initial_scan: bool = False
    source_files: int = 0
    language_loc: dict[str, int] = field(default_factory=dict)
    skipped_files: int = 0
    skipped_directories: int = 0
    skipped_links: int = 0
    scan_errors: list[str] = field(default_factory=list)
    last_scan_at: str = ""
    last_scan_duration_ms: int = 0
    window_x: int | None = None
    window_y: int | None = None
    auto_scan_minutes: int = AUTO_SCAN_MINUTES
    pet_visible: bool = True
    show_badge: bool = True
    always_on_top: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppState":
        known = cls.__dataclass_fields__
        state = cls(**{key: value for key, value in data.items() if key in known})
        state.schema_version = STATE_SCHEMA_VERSION
        state.current_loc = max(0, int(state.current_loc or 0))
        state.previous_loc = max(0, int(state.previous_loc or 0))
        state.highest_loc = max(state.current_loc, int(state.highest_loc or 0))
        unlocked_stage = max(
            stage.index for stage in STAGES if stage.min_loc <= state.highest_loc
        )
        state.highest_stage = unlocked_stage
        if state.selected_stage is not None:
            try:
                selected_stage = int(state.selected_stage)
            except (TypeError, ValueError):
                selected_stage = unlocked_stage
            state.selected_stage = min(unlocked_stage, max(0, selected_stage))
        state.last_growth_event_stage = max(0, int(state.last_growth_event_stage or 0))
        state.source_files = max(0, int(state.source_files or 0))
        state.skipped_files = max(0, int(state.skipped_files or 0))
        state.skipped_directories = max(0, int(state.skipped_directories or 0))
        state.skipped_links = max(0, int(state.skipped_links or 0))
        state.last_scan_duration_ms = max(0, int(state.last_scan_duration_ms or 0))
        state.language_loc = {
            str(key): max(0, int(value)) for key, value in dict(state.language_loc or {}).items()
        }
        state.scan_errors = [str(value) for value in list(state.scan_errors or [])[:50]]
        if int(state.auto_scan_minutes or 0) not in AUTO_SCAN_CHOICES:
            state.auto_scan_minutes = AUTO_SCAN_MINUTES
        state.pet_visible = bool(state.pet_visible)
        state.show_badge = bool(state.show_badge)
        state.always_on_top = bool(state.always_on_top)
        return state


class StateStore:
    def __init__(self, path: Path | None = None) -> None:
        self._use_legacy_fallback = path is None
        self.path = path or state_path()
        self.backup_path = self.path.with_name("state.backup.json")

    @staticmethod
    def _read(path: Path) -> AppState:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TypeError("state root must be an object")
        return AppState.from_dict(data)

    def _quarantine_corrupt(self, path: Path) -> None:
        if not path.exists():
            return
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = path.with_name(f"{path.stem}.corrupt-{stamp}{path.suffix}")
        try:
            path.replace(target)
            logger.warning("Corrupt state moved to %s", target)
        except OSError:
            logger.exception("Could not quarantine corrupt state: %s", path)

    def load(self) -> AppState:
        if self._use_legacy_fallback and not self.path.exists():
            for legacy_path in legacy_state_paths():
                if not legacy_path.exists():
                    continue
                try:
                    state = self._read(legacy_path)
                    self._write_primary(state, create_backup=False)
                    logger.info("Migrated legacy state from %s to %s", legacy_path, self.path)
                    return state
                except (OSError, ValueError, TypeError, json.JSONDecodeError):
                    logger.warning("Could not migrate legacy state: %s", legacy_path)

        if self.path.exists():
            try:
                return self._read(self.path)
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                logger.warning("Primary state is invalid: %s", self.path)
                self._quarantine_corrupt(self.path)

        if self.backup_path.exists():
            try:
                state = self._read(self.backup_path)
                logger.warning("Recovered state from backup: %s", self.backup_path)
                self._write_primary(state, create_backup=False)
                return state
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                logger.warning("Backup state is invalid: %s", self.backup_path)
                self._quarantine_corrupt(self.backup_path)
        return AppState()

    def _write_primary(self, state: AppState, *, create_backup: bool) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(asdict(state), indent=2, ensure_ascii=False)
        temp = self.path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        if create_backup and self.path.exists():
            try:
                # Do not overwrite a good backup with corrupt primary content.
                self._read(self.path)
                shutil.copy2(self.path, self.backup_path)
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                logger.warning("Skipped backup because current primary state is invalid")
        os.replace(temp, self.path)

    def save(self, state: AppState) -> None:
        state.schema_version = STATE_SCHEMA_VERSION
        self._write_primary(state, create_backup=True)
