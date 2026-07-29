from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from codehatch.constants import STAGES  # noqa: E402
from codehatch.state_store import AppState  # noqa: E402
from codehatch.ui.pet_window import PetWindow  # noqa: E402

OUTPUT_DIR = PROJECT_ROOT / "runtime_animation_qa"
SCREENSHOT_DIR = OUTPUT_DIR / "screenshots"


def _state_for_stage(stage) -> AppState:
    loc = int(stage.min_loc)
    return AppState(
        project_name="Runtime Animation QA",
        current_loc=loc,
        highest_loc=loc,
        has_completed_initial_scan=True,
    )


def _capture(widget: PetWindow, path: Path) -> None:
    pixmap = widget.grab()
    if pixmap.isNull() or not pixmap.save(str(path), "PNG"):
        raise RuntimeError(f"Failed to capture {path}")


def _build_contact_sheet(paths: list[Path], destination: Path) -> None:
    tiles = []
    for path in paths:
        image = Image.open(path).convert("RGBA")
        background = Image.new("RGBA", image.size, (31, 34, 42, 255))
        background.alpha_composite(image)
        tiles.append((path.stem, background.convert("RGB")))

    columns = 5
    cell_width = max(image.width for _, image in tiles) + 32
    cell_height = max(image.height for _, image in tiles) + 58
    sheet = Image.new("RGB", (cell_width * columns, cell_height * 6), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    for index, (label, image) in enumerate(tiles):
        column = index % columns
        row = index // columns
        x = column * cell_width + (cell_width - image.width) // 2
        y = row * cell_height + 28
        sheet.paste(image, (x, y))
        draw.text((column * cell_width + 12, row * cell_height + 8), label, fill="white")
    sheet.save(destination)


def main() -> int:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    pet = PetWindow()
    pet.setWindowFlags(Qt.WindowType.Window)
    pet.show()
    app.processEvents()

    records = []
    screenshot_paths = []
    for stage in STAGES:
        pet.update_state(_state_for_stage(stage))
        app.processEvents()
        rest_path = SCREENSHOT_DIR / f"{stage.key}_rest.png"
        _capture(pet, rest_path)
        screenshot_paths.append(rest_path)
        for action in ("ambient", "idle", "tap", "eat"):
            if action in {"ambient", "idle"}:
                if not pet._play_idle_activity(action):
                    raise RuntimeError(f"{stage.key}/{action} did not start")
            elif not getattr(pet, f"play_{action}_animation")():
                raise RuntimeError(f"{stage.key}/{action} did not start")
            movie = pet.image.movie()
            if movie is None or not movie.isValid():
                raise RuntimeError(f"{stage.key}/{action} has no valid QMovie")
            start_frame = movie.currentFrameNumber()
            QTest.qWait(420 if action == "idle" else 720)
            sampled_frame = movie.currentFrameNumber()
            path = SCREENSHOT_DIR / f"{stage.key}_{action}.png"
            _capture(pet, path)
            screenshot_paths.append(path)
            records.append(
                {
                    "stage": stage.key,
                    "action": action,
                    "frame_count": movie.frameCount(),
                    "start_frame": start_frame,
                    "sampled_frame": sampled_frame,
                    "advanced": sampled_frame != start_frame,
                    "active_action": pet._active_action,
                    "screenshot": str(path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                }
            )
            if not records[-1]["advanced"]:
                raise RuntimeError(f"{stage.key}/{action} did not advance frames")
            if action in {"ambient", "idle"}:
                pet._finish_idle_activity()
                app.processEvents()
            else:
                pet._finish_action_animation()
                app.processEvents()

    pet.update_state(_state_for_stage(STAGES[3]))
    app.processEvents()
    clicked = {"info": False}
    pet.info_requested.connect(lambda: clicked.__setitem__("info", True))
    click_point = QPoint(pet.width() // 2, pet.height() // 2)
    QTest.mouseClick(pet, Qt.MouseButton.LeftButton, pos=click_point)
    QTest.qWait(QApplication.doubleClickInterval() + 80)
    click_triggered_tap = pet._active_action == "tap"
    if not clicked["info"] or not click_triggered_tap:
        raise RuntimeError("Single click did not trigger info + tap")

    pet._finish_action_animation()
    app.processEvents()
    original_position = pet.pos()
    QTest.mousePress(pet, Qt.MouseButton.LeftButton, pos=click_point)
    QTest.mouseMove(pet, click_point + QPoint(48, 32), delay=80)
    QTest.mouseRelease(pet, Qt.MouseButton.LeftButton, pos=click_point + QPoint(48, 32))
    QTest.qWait(100)
    drag_moved = pet.pos() != original_position

    corner_alpha = pet.grab().toImage().pixelColor(0, 0).alpha()
    report = {
        "renderer": "PySide6 QMovie animated WebP",
        "stage_count": len(STAGES),
        "action_count": len(records),
        "all_animations_advanced": all(item["advanced"] for item in records),
        "single_click_emitted_info": clicked["info"],
        "single_click_triggered_tap": click_triggered_tap,
        "drag_moved_window": drag_moved,
        "transparent_corner_alpha": corner_alpha,
        "records": records,
    }
    (OUTPUT_DIR / "runtime_qa.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _build_contact_sheet(screenshot_paths, OUTPUT_DIR / "contact_sheet.png")
    pet.close()
    return 0 if drag_moved and corner_alpha == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
