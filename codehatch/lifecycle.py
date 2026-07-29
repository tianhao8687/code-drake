from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

from .growth import stage_for_loc
from .scanner import ScanResult
from .state_store import AppState


@dataclass(frozen=True)
class ScanOutcome:
    initial_unlock: bool
    grew: bool
    previous_stage: int
    new_stage: int
    added_loc: int
    slimming_loc: int


def create_project_state(previous: AppState, project_path: str) -> AppState:
    resolved = str(Path(project_path).expanduser().resolve())
    return AppState(
        project_path=resolved,
        project_name=Path(resolved).name,
        window_x=previous.window_x,
        window_y=previous.window_y,
        auto_scan_minutes=previous.auto_scan_minutes,
        pet_visible=previous.pet_visible,
        show_badge=previous.show_badge,
        always_on_top=previous.always_on_top,
    )


def apply_scan_result(
    state: AppState,
    result: ScanResult,
    *,
    scanned_at: str | None = None,
) -> ScanOutcome:
    previous_current = state.current_loc
    previous_highest = state.highest_loc
    previous_stage = stage_for_loc(previous_highest).index
    was_initial = not state.has_completed_initial_scan

    new_highest = max(previous_highest, result.effective_loc)
    new_stage = stage_for_loc(new_highest).index
    initial_unlock = was_initial and new_stage > 0
    grew = (
        not was_initial
        and new_stage > previous_stage
        and new_stage > state.last_growth_event_stage
    )

    state.previous_loc = previous_current
    state.current_loc = result.effective_loc
    state.highest_loc = new_highest
    state.highest_stage = max(state.highest_stage, new_stage)
    state.source_files = result.source_files
    state.language_loc = dict(result.language_loc)
    state.skipped_files = result.skipped_files
    state.skipped_directories = result.skipped_directories
    state.skipped_links = result.skipped_links
    state.scan_errors = list(result.errors)
    state.last_scan_at = scanned_at or dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    state.last_scan_duration_ms = result.duration_ms
    state.has_completed_initial_scan = True

    if initial_unlock or grew:
        state.last_growth_event_stage = max(state.last_growth_event_stage, new_stage)
        state.selected_stage = new_stage

    return ScanOutcome(
        initial_unlock=initial_unlock,
        grew=grew,
        previous_stage=previous_stage,
        new_stage=new_stage,
        added_loc=max(0, result.effective_loc - previous_current),
        slimming_loc=max(0, previous_current - result.effective_loc),
    )
