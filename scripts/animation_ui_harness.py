from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from codehatch.constants import STAGES  # noqa: E402
from codehatch.state_store import AppState  # noqa: E402
from codehatch.ui.pet_window import PetWindow  # noqa: E402


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CodeDrake animation UI harness")
    parser.add_argument("--stage", choices=[stage.key for stage in STAGES], default="young")
    parser.add_argument("--action", choices=("idle", "tap", "eat"), default="idle")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    app = QApplication(sys.argv)
    pet = PetWindow()
    pet.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)

    current_stage = {"key": args.stage}

    def show_stage(stage_key: str) -> None:
        stage = next(item for item in STAGES if item.key == stage_key)
        loc = int(stage.min_loc)
        pet.update_state(
            AppState(
                project_name="Animation UI Harness",
                current_loc=loc,
                highest_loc=loc,
                has_completed_initial_scan=True,
            )
        )
        current_stage["key"] = stage_key
        pet.setWindowTitle(f"码龙 CodeDrake 动画验收 - {stage_key} / idle")

    def play(action: str) -> None:
        if action == "idle":
            pet._finish_action_animation()
        elif action == "tap":
            pet.play_tap_animation()
        else:
            pet.play_eat_animation()
        pet.setWindowTitle(f"码龙 CodeDrake 动画验收 - {current_stage['key']} / {action}")

    shortcuts: list[QShortcut] = []
    for number, stage in enumerate(STAGES, start=1):
        shortcut = QShortcut(QKeySequence(str(number)), pet)
        shortcut.activated.connect(lambda key=stage.key: show_stage(key))
        shortcuts.append(shortcut)
    for key, action in (("I", "idle"), ("T", "tap"), ("E", "eat")):
        shortcut = QShortcut(QKeySequence(key), pet)
        shortcut.activated.connect(lambda value=action: play(value))
        shortcuts.append(shortcut)

    show_stage(args.stage)
    pet.show()
    pet.raise_()
    if args.action != "idle":
        QTimer.singleShot(300, lambda: play(args.action))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
