from __future__ import annotations

from dataclasses import dataclass

from .constants import STAGES, GrowthStage


@dataclass(frozen=True)
class GrowthStatus:
    stage: GrowthStage
    next_stage: GrowthStage | None
    remaining_loc: int


def stage_for_loc(loc: int) -> GrowthStage:
    loc = max(0, int(loc))
    for stage in STAGES:
        if stage.min_loc <= loc <= stage.max_loc:
            return stage
    return STAGES[-1]


def growth_status(highest_loc: int) -> GrowthStatus:
    stage = stage_for_loc(highest_loc)
    next_stage = STAGES[stage.index + 1] if stage.index + 1 < len(STAGES) else None
    remaining = max(0, next_stage.min_loc - int(highest_loc)) if next_stage else 0
    return GrowthStatus(stage=stage, next_stage=next_stage, remaining_loc=remaining)


def display_stage(highest_loc: int, selected_stage: int | None) -> GrowthStage:
    unlocked_stage = stage_for_loc(highest_loc)
    if selected_stage is None:
        return unlocked_stage
    try:
        selected_index = int(selected_stage)
    except (TypeError, ValueError):
        return unlocked_stage
    return STAGES[min(unlocked_stage.index, max(0, selected_index))]


def crossed_stage(previous_highest: int, new_highest: int) -> bool:
    return stage_for_loc(new_highest).index > stage_for_loc(previous_highest).index
