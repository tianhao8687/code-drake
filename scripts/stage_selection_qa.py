from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from codehatch.state_store import AppState  # noqa: E402
from codehatch.ui.info_dialog import InfoDialog  # noqa: E402
from codehatch.ui.pet_window import PetWindow  # noqa: E402

OUTPUT_DIR = PROJECT_ROOT / "runtime_stage_selection_qa"


def _capture_pair(pet: PetWindow, info: InfoDialog, path: Path) -> None:
    pet_pixmap = pet.grab()
    info_pixmap = info.grab()
    gap = 24
    padding = 20
    width = pet_pixmap.width() + gap + info_pixmap.width() + padding * 2
    height = max(pet_pixmap.height(), info_pixmap.height()) + padding * 2
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("#111318"))
    painter = QPainter(image)
    painter.drawPixmap(padding, padding, pet_pixmap)
    painter.drawPixmap(padding + pet_pixmap.width() + gap, padding, info_pixmap)
    painter.end()
    if not image.save(str(path), "PNG"):
        raise RuntimeError(f"Failed to save {path}")


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    state = AppState(
        project_name="stage-selection-demo",
        current_loc=42_000,
        highest_loc=42_000,
        highest_stage=5,
        selected_stage=5,
        has_completed_initial_scan=True,
    )
    pet = PetWindow()
    pet.setWindowFlags(Qt.WindowType.Window)
    info = InfoDialog()

    def select_stage(stage_index: int) -> None:
        state.selected_stage = stage_index
        pet.update_state(state)
        info.update_state(state)

    info.stage_selected.connect(select_stage)
    pet.update_state(state)
    info.update_state(state)
    pet.show()
    info.show()
    app.processEvents()
    QTest.qWait(350)
    _capture_pair(pet, info, OUTPUT_DIR / "before_giant.png")

    QTest.mouseClick(
        info.stage_frames[1],
        Qt.MouseButton.LeftButton,
        pos=QPoint(
            info.stage_frames[1].width() // 2,
            info.stage_frames[1].height() // 2,
        ),
    )
    app.processEvents()
    QTest.qWait(350)
    _capture_pair(pet, info, OUTPUT_DIR / "after_cracked_egg.png")

    report = {
        "highest_stage": 5,
        "selected_stage": state.selected_stage,
        "pet_stage_key": pet._stage_key,
        "summary_contains_growth_stage_giant": "成长阶段：巨型宠物" in info.summary.text(),
        "summary_contains_current_form_cracked_egg": "当前形态：裂纹蛋" in info.summary.text(),
        "locked_stage_rejection_covered_by": "tests/test_stage_selection_ui.py",
    }
    (OUTPUT_DIR / "stage_selection_qa.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    pet.close()
    info.close()
    return 0 if all(
        (
            report["selected_stage"] == 1,
            report["pet_stage_key"] == "cracked_egg",
            report["summary_contains_growth_stage_giant"],
            report["summary_contains_current_form_cracked_egg"],
        )
    ) else 2


if __name__ == "__main__":
    raise SystemExit(main())
