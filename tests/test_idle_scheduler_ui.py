import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from codehatch.constants import STAGES
from codehatch.state_store import AppState
from codehatch.ui.pet_window import PetWindow


class IdleSchedulerUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_ambient_is_scheduled_and_tap_interrupts_it(self):
        pet = PetWindow()
        pet.show()
        pet.update_state(
            AppState(
                current_loc=5_000,
                highest_loc=5_000,
                selected_stage=3,
                has_completed_initial_scan=True,
            )
        )
        self.app.processEvents()
        self.assertTrue(pet._ambient_timer.isActive())
        self.assertTrue(pet._rare_gesture_timer.isActive())

        pet._ambient_timer.stop()
        self.assertTrue(pet._play_idle_activity("ambient"))
        self.assertEqual(pet._active_action, "ambient")
        self.assertTrue(pet._idle_stop_timer.isActive())
        self.assertTrue(pet._rare_gesture_timer.isActive())

        self.assertTrue(pet.play_tap_animation())
        self.assertEqual(pet._active_action, "tap")
        self.assertFalse(pet._idle_stop_timer.isActive())

        pet._finish_action_animation()
        self.assertEqual(pet._active_action, "")
        self.assertTrue(pet._ambient_timer.isActive())
        self.assertTrue(pet._rare_gesture_timer.isActive())
        pet.close()

    def test_early_stages_never_schedule_paw_raise(self):
        pet = PetWindow()
        pet.show()
        pet.update_state(
            AppState(
                current_loc=500,
                highest_loc=500,
                selected_stage=1,
                has_completed_initial_scan=True,
            )
        )
        self.app.processEvents()
        self.assertTrue(pet._ambient_timer.isActive())
        self.assertFalse(pet._rare_gesture_timer.isActive())
        pet.close()

    def test_rest_frame_uses_the_exact_ambient_movie_canvas(self):
        pet = PetWindow()
        pet.show()
        for stage in STAGES:
            pet.update_state(
                AppState(
                    current_loc=int(stage.min_loc),
                    highest_loc=int(stage.min_loc),
                    selected_stage=stage.index,
                    has_completed_initial_scan=True,
                )
            )
            self.app.processEvents()
            ambient = pet._movies["ambient"]
            self.assertTrue(ambient.jumpToFrame(0))
            first_frame = ambient.currentPixmap()
            self.assertFalse(first_frame.isNull())
            self.assertEqual(pet._neutral_frame.size(), first_frame.size())
            self.assertEqual(pet._neutral_frame.cacheKey(), first_frame.cacheKey())
        pet.close()

    def test_manual_feed_plays_eat_without_changing_progress(self):
        pet = PetWindow()
        state = AppState(
            current_loc=5_321,
            highest_loc=5_321,
            selected_stage=3,
            has_completed_initial_scan=True,
        )
        pet.show()
        pet.update_state(state)
        self.app.processEvents()

        self.assertTrue(pet.play_eat_animation())
        self.assertEqual(pet._active_action, "eat")
        self.assertEqual(state.current_loc, 5_321)
        self.assertEqual(state.highest_loc, 5_321)

        pet.close()


if __name__ == "__main__":
    unittest.main()
