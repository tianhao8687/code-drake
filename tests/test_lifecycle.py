import tempfile
import unittest
from pathlib import Path

from codehatch.lifecycle import apply_scan_result, create_project_state
from codehatch.scanner import ScanResult
from codehatch.state_store import AppState


def result(path: Path, loc: int) -> ScanResult:
    return ScanResult(str(path.resolve()), loc, 3, {"Python": loc})


class LifecycleTests(unittest.TestCase):
    def test_project_selection_rejects_link_before_saving_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            target.mkdir()
            link = Path(tmp) / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                create_project_state(AppState(), str(link))

    def test_existing_large_project_unlocks_directly_without_growth_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = AppState(project_path=str(root), project_name="demo")
            outcome = apply_scan_result(state, result(root, 42_000), scanned_at="now")
            self.assertTrue(outcome.initial_unlock)
            self.assertFalse(outcome.grew)
            self.assertEqual(state.highest_stage, 5)
            self.assertEqual(state.last_growth_event_stage, 5)
            self.assertTrue(state.has_completed_initial_scan)

    def test_growth_event_triggers_only_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = AppState(
                project_path=str(root),
                current_loc=1_900,
                highest_loc=1_900,
                highest_stage=1,
                last_growth_event_stage=1,
                has_completed_initial_scan=True,
            )
            first = apply_scan_result(state, result(root, 2_100), scanned_at="now")
            second = apply_scan_result(state, result(root, 2_200), scanned_at="later")
            self.assertTrue(first.grew)
            self.assertFalse(second.grew)
            self.assertEqual(state.last_growth_event_stage, 2)
            self.assertEqual(state.selected_stage, 2)


    def test_scan_outcome_reports_added_code_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = AppState(
                project_path=str(root),
                current_loc=6_000,
                highest_loc=6_000,
                highest_stage=3,
                last_growth_event_stage=3,
                has_completed_initial_scan=True,
            )
            outcome = apply_scan_result(state, result(root, 6_186), scanned_at="now")
            self.assertEqual(outcome.added_loc, 186)
            self.assertEqual(outcome.slimming_loc, 0)

    def test_code_reduction_does_not_regress_pet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = AppState(
                project_path=str(root),
                current_loc=16_000,
                highest_loc=16_000,
                highest_stage=4,
                last_growth_event_stage=4,
                has_completed_initial_scan=True,
            )
            outcome = apply_scan_result(state, result(root, 9_000), scanned_at="now")
            self.assertFalse(outcome.grew)
            self.assertEqual(outcome.slimming_loc, 7_000)
            self.assertEqual(state.current_loc, 9_000)
            self.assertEqual(state.highest_loc, 16_000)
            self.assertEqual(state.highest_stage, 4)

    def test_past_form_selection_persists_until_a_new_stage_unlocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = AppState(
                project_path=str(root),
                current_loc=16_000,
                highest_loc=16_000,
                highest_stage=4,
                selected_stage=1,
                last_growth_event_stage=4,
                has_completed_initial_scan=True,
            )
            same_stage = apply_scan_result(state, result(root, 18_000), scanned_at="now")
            self.assertFalse(same_stage.grew)
            self.assertEqual(state.selected_stage, 1)

            new_stage = apply_scan_result(state, result(root, 42_000), scanned_at="later")
            self.assertTrue(new_stage.grew)
            self.assertEqual(state.selected_stage, 5)

    def test_changing_project_resets_growth_but_keeps_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            new_root = Path(tmp) / "new-project"
            new_root.mkdir()
            old = AppState(
                project_path="old",
                current_loc=40_000,
                highest_loc=40_000,
                auto_scan_minutes=60,
                window_x=10,
                window_y=20,
                show_badge=False,
                always_on_top=False,
                pet_visible=False,
            )
            new = create_project_state(old, str(new_root))
            self.assertEqual(new.project_name, "new-project")
            self.assertEqual(new.current_loc, 0)
            self.assertEqual(new.highest_loc, 0)
            self.assertIsNone(new.selected_stage)
            self.assertEqual(new.auto_scan_minutes, 60)
            self.assertEqual((new.window_x, new.window_y), (10, 20))
            self.assertFalse(new.show_badge)
            self.assertFalse(new.always_on_top)
            self.assertFalse(new.pet_visible)


if __name__ == "__main__":
    unittest.main()
