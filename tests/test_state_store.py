import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from codehatch.state_store import AppState, StateStore


class StateStoreTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.json")
            expected = AppState(
                project_name="demo",
                current_loc=123,
                highest_loc=500,
                selected_stage=0,
            )
            store.save(expected)
            actual = store.load()
            self.assertEqual(actual.project_name, "demo")
            self.assertEqual(actual.current_loc, 123)
            self.assertEqual(actual.highest_loc, 500)
            self.assertEqual(actual.selected_stage, 0)

    def test_corrupt_primary_recovers_previous_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            store = StateStore(path)
            store.save(AppState(project_name="first", current_loc=10))
            store.save(AppState(project_name="second", current_loc=20))
            path.write_text("{not valid json", encoding="utf-8")
            recovered = store.load()
            self.assertEqual(recovered.project_name, "first")
            self.assertEqual(recovered.current_loc, 10)
            self.assertTrue(path.is_file())

    def test_invalid_preferences_are_sanitized(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text(
                '{"auto_scan_minutes": 7, "current_loc": -8, "highest_loc": -3}',
                encoding="utf-8",
            )
            state = StateStore(path).load()
            self.assertEqual(state.auto_scan_minutes, 30)
            self.assertEqual(state.current_loc, 0)
            self.assertEqual(state.highest_loc, 0)

    def test_selected_stage_is_clamped_to_unlocked_growth(self):
        state = AppState.from_dict({"highest_loc": 2_100, "selected_stage": 99})
        self.assertEqual(state.highest_stage, 2)
        self.assertEqual(state.selected_stage, 2)

        state = AppState.from_dict({"highest_loc": 42_000, "selected_stage": -8})
        self.assertEqual(state.selected_stage, 0)

    def test_legacy_codehatch_state_is_migrated_to_codedrake(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = root / "CodeHatch" / "state.json"
            legacy.parent.mkdir(parents=True)
            legacy.write_text(
                '{"project_name":"legacy","current_loc":5321,"highest_loc":5321,'
                '"window_x":120,"window_y":240}',
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"APPDATA": tmp}):
                state = StateStore().load()

            self.assertEqual(state.project_name, "legacy")
            self.assertEqual(state.current_loc, 5_321)
            self.assertEqual((state.window_x, state.window_y), (120, 240))
            self.assertTrue((root / "CodeDrake" / "state.json").is_file())


if __name__ == "__main__":
    unittest.main()
