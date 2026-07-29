from __future__ import annotations


ANIMATED_STAGE_KEYS = frozenset({
    "egg",
    "cracked_egg",
    "hatchling",
    "young",
    "adult",
    "giant",
})

ANIMATION_FPS = 25
IDLE_DURATION_MS = 2_000
AMBIENT_DURATION_MS = 2_000
TAP_DURATION_MS = 2_000
EAT_DURATION_MS = {
    stage: 3_240 if stage == "young" else 3_200
    for stage in ANIMATED_STAGE_KEYS
}


def _movie(stage: str, action: str) -> str:
    return f"motion/{stage}/{action}.webp"


STAGE_ACTION_MOVIES: dict[str, dict[str, str]] = {
    stage: {
        "ambient": _movie(stage, "ambient"),
        "idle": _movie(stage, "idle"),
        "tap": _movie(stage, "tap"),
        "eat": _movie(stage, "eat"),
    }
    for stage in sorted(ANIMATED_STAGE_KEYS)
}

ACTION_DURATIONS_MS: dict[str, dict[str, int]] = {
    stage: {
        "ambient": AMBIENT_DURATION_MS,
        "idle": IDLE_DURATION_MS,
        "tap": TAP_DURATION_MS,
        "eat": EAT_DURATION_MS[stage],
    }
    for stage in sorted(ANIMATED_STAGE_KEYS)
}

AMBIENT_DELAY_RANGES_MS: dict[str, tuple[int, int]] = {
    "egg": (5_500, 9_000),
    "cracked_egg": (4_500, 8_000),
    "hatchling": (4_000, 7_500),
    "young": (5_000, 9_000),
    "adult": (6_500, 11_000),
    "giant": (8_000, 14_000),
}

# Only the three later dragon stages have the old paw-raise animation.
# It is deliberately scheduled much less often than blink/head/tail motions.
RARE_GESTURE_DELAY_RANGES_MS: dict[str, tuple[int, int]] = {
    "young": (18_000, 28_000),
    "adult": (25_000, 38_000),
    "giant": (35_000, 52_000),
}

ALL_ACTION_ASSETS = tuple(
    asset
    for stage_assets in STAGE_ACTION_MOVIES.values()
    for asset in stage_assets.values()
)
