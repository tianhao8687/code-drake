from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from codehatch.animation_config import ALL_ACTION_ASSETS  # noqa: E402
from codehatch.asset_validation import validate_action_assets, validate_pet_assets  # noqa: E402
from codehatch.constants import STAGES  # noqa: E402


if __name__ == "__main__":
    directory = PROJECT_ROOT / "assets" / "default_pet"
    stage_infos = validate_pet_assets(directory)
    for stage, info in zip(STAGES, stage_infos):
        print(f"PASS {stage.asset}: {info.width}x{info.height} RGBA transparent={info.has_transparent_pixel}")

    action_infos = validate_action_assets(directory)
    for asset, info in zip(ALL_ACTION_ASSETS, action_infos):
        print(
            f"PASS {asset}: {info.width}x{info.height} "
            f"animated {info.format.upper()} frames={info.frame_count} alpha={info.has_alpha}"
        )
