import unittest

from codehatch.animation_config import (
    ACTION_DURATIONS_MS,
    ALL_ACTION_ASSETS,
    AMBIENT_DELAY_RANGES_MS,
    AMBIENT_DURATION_MS,
    ANIMATED_STAGE_KEYS,
    EAT_DURATION_MS,
    IDLE_DURATION_MS,
    RARE_GESTURE_DELAY_RANGES_MS,
    STAGE_ACTION_MOVIES,
    TAP_DURATION_MS,
)
from codehatch.constants import STAGES


class AnimationConfigTests(unittest.TestCase):
    def test_every_stage_has_its_own_action_set(self):
        stage_keys = {stage.key for stage in STAGES}
        self.assertEqual(ANIMATED_STAGE_KEYS, stage_keys)
        self.assertEqual(set(STAGE_ACTION_MOVIES), stage_keys)
        for stage in STAGES:
            actions = STAGE_ACTION_MOVIES[stage.key]
            self.assertEqual(set(actions), {"ambient", "idle", "tap", "eat"})
            for action, asset in actions.items():
                self.assertEqual(asset, f"motion/{stage.key}/{action}.webp")

    def test_durations_match_approved_timing(self):
        for stage in STAGES:
            timings = ACTION_DURATIONS_MS[stage.key]
            self.assertEqual(timings["ambient"], AMBIENT_DURATION_MS)
            self.assertEqual(timings["idle"], IDLE_DURATION_MS)
            self.assertEqual(timings["tap"], TAP_DURATION_MS)
            self.assertEqual(timings["eat"], EAT_DURATION_MS[stage.key])
            self.assertEqual(timings["idle"], 2_000)
            self.assertEqual(timings["ambient"], 2_000)
            self.assertEqual(timings["tap"], 2_000)
            self.assertIn(timings["eat"], {3_200, 3_240})

    def test_action_manifest_has_24_unique_webp_assets(self):
        self.assertEqual(len(ALL_ACTION_ASSETS), 24)
        self.assertEqual(len(set(ALL_ACTION_ASSETS)), 24)
        self.assertTrue(all(asset.endswith(".webp") for asset in ALL_ACTION_ASSETS))

    def test_paw_raise_is_rare_and_only_used_by_later_dragon_stages(self):
        self.assertEqual(set(RARE_GESTURE_DELAY_RANGES_MS), {"young", "adult", "giant"})
        for stage, (minimum, maximum) in RARE_GESTURE_DELAY_RANGES_MS.items():
            ambient_minimum, ambient_maximum = AMBIENT_DELAY_RANGES_MS[stage]
            self.assertGreater(minimum, ambient_maximum)
            self.assertGreater(maximum, minimum)


if __name__ == "__main__":
    unittest.main()
