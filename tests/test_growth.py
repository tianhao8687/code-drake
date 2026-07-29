import unittest

from codehatch.growth import display_stage, growth_status, stage_for_loc


class GrowthTests(unittest.TestCase):
    def test_stage_boundaries(self):
        self.assertEqual(stage_for_loc(0).key, "egg")
        self.assertEqual(stage_for_loc(499).key, "egg")
        self.assertEqual(stage_for_loc(500).key, "cracked_egg")
        self.assertEqual(stage_for_loc(2_000).key, "hatchling")
        self.assertEqual(stage_for_loc(5_000).key, "young")
        self.assertEqual(stage_for_loc(15_000).key, "adult")
        self.assertEqual(stage_for_loc(40_000).key, "giant")

    def test_remaining_lines(self):
        status = growth_status(4_830)
        self.assertEqual(status.stage.key, "hatchling")
        self.assertEqual(status.remaining_loc, 170)

    def test_display_stage_can_use_any_unlocked_past_form(self):
        self.assertEqual(display_stage(42_000, 0).key, "egg")
        self.assertEqual(display_stage(42_000, 3).key, "young")
        self.assertEqual(display_stage(42_000, None).key, "giant")

    def test_display_stage_never_uses_a_locked_form(self):
        self.assertEqual(display_stage(2_100, 5).key, "hatchling")
        self.assertEqual(display_stage(2_100, -10).key, "egg")


if __name__ == "__main__":
    unittest.main()
