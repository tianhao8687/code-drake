import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from codehatch.state_store import AppState
from codehatch.ui.info_dialog import InfoDialog
from codehatch.ui.pet_window import PetWindow


class StageSelectionUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_unlocked_card_emits_selection_and_pet_uses_past_form(self):
        state = AppState(
            project_name="demo",
            current_loc=42_000,
            highest_loc=42_000,
            highest_stage=5,
            selected_stage=5,
            has_completed_initial_scan=True,
        )
        dialog = InfoDialog()
        selected = []
        dialog.stage_selected.connect(selected.append)
        dialog.update_state(state)
        dialog.show()
        self.app.processEvents()

        QTest.mouseClick(dialog.stage_frames[1], Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertEqual(selected, [1])

        state.selected_stage = selected[0]
        pet = PetWindow()
        pet.update_state(state)
        self.assertEqual(pet._stage_key, "cracked_egg")
        self.assertIn("裂纹蛋", pet.badge.text())
        dialog.close()
        pet.close()

    def test_locked_card_does_not_emit_selection(self):
        state = AppState(
            project_name="demo",
            current_loc=500,
            highest_loc=500,
            highest_stage=1,
            selected_stage=1,
            has_completed_initial_scan=True,
        )
        dialog = InfoDialog()
        selected = []
        dialog.stage_selected.connect(selected.append)
        dialog.update_state(state)
        dialog.show()
        self.app.processEvents()

        QTest.mouseClick(dialog.stage_frames[4], Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertEqual(selected, [])
        dialog.close()


if __name__ == "__main__":
    unittest.main()
