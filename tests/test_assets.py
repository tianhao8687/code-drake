import unittest
from pathlib import Path

from codehatch.animation_config import ALL_ACTION_ASSETS
from codehatch.asset_validation import validate_action_assets, validate_pet_assets
from codehatch.constants import STAGES


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.asset_dir = Path(__file__).resolve().parents[1] / "assets" / "default_pet"

    def test_all_stage_assets_are_real_rgba_with_transparency(self):
        infos = validate_pet_assets(self.asset_dir)
        self.assertEqual(len(infos), len(STAGES))
        for info in infos:
            self.assertEqual(info.color_type, 6)
            self.assertTrue(info.has_transparent_pixel)
            self.assertGreaterEqual(info.width, 256)
            self.assertGreaterEqual(info.height, 256)

    def test_all_action_assets_are_real_rgba_with_transparency(self):
        infos = validate_action_assets(self.asset_dir)
        self.assertEqual(len(infos), len(ALL_ACTION_ASSETS))
        for info in infos:
            self.assertEqual(info.format, "webp")
            self.assertTrue(info.has_alpha)
            self.assertGreater(info.frame_count, 1)
            self.assertGreaterEqual(info.width, 256)
            self.assertGreaterEqual(info.height, 256)

    def test_every_growth_stage_has_a_file(self):
        for stage in STAGES:
            self.assertTrue((self.asset_dir / stage.asset).is_file(), stage.asset)


if __name__ == "__main__":
    unittest.main()
