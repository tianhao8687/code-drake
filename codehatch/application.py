from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Qt, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
)

from . import __version__
from .asset_validation import validate_action_assets, validate_pet_assets
from .constants import APP_NAME, SCAN_RULES_TEXT, STAGES
from .growth import stage_for_loc
from .lifecycle import apply_scan_result, create_project_state
from .logging_setup import configure_logging
from .paths import log_dir
from .resources import pet_asset, pet_directory, resource_path
from .scanner import ScanResult, scan_project
from .single_instance import SingleInstance
from .state_store import AppState, StateStore
from .ui.info_dialog import InfoDialog
from .ui.pet_window import PetWindow
from .ui.settings_dialog import SettingsDialog

logger = logging.getLogger(__name__)


class ScanThread(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, project_path: str) -> None:
        super().__init__()
        self.project_path = project_path

    def run(self) -> None:
        try:
            self.succeeded.emit(
                scan_project(self.project_path, should_stop=self.isInterruptionRequested)
            )
        except InterruptedError:
            logger.info("Scan cancelled: %s", self.project_path)
        except Exception as exc:  # keep GUI alive on scan failures
            logger.exception("Scan failed: %s", self.project_path)
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class CodeDrakeApplication:
    def __init__(self, qt_app: QApplication) -> None:
        self.qt_app = qt_app
        self.qt_app.setQuitOnLastWindowClosed(False)
        self.store = StateStore()
        self.state = self.store.load()
        self.scan_thread: ScanThread | None = None
        self._current_scan_manual = False
        self._pending_eat_animation = False

        self.pet = PetWindow()
        self.info = InfoDialog()
        self.settings = SettingsDialog()
        self.tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray = QSystemTrayIcon(QIcon(str(pet_asset("hatchling.png"))), self.qt_app)
        self.timer = QTimer(self.qt_app)
        self.show_hide_action: QAction | None = None

        self._wire_events()
        self._build_tray_menu()
        self._connect_screen_signals()
        self.pet.set_hide_available(self.tray_available)
        self._apply_state_to_ui()
        self._restore_position()

        if self.state.pet_visible or not self.tray_available:
            self.pet.show()
        if self.tray_available:
            self.tray.show()
        self._update_show_hide_action()
        self._restart_timer()

        QTimer.singleShot(150, self._startup)
        logger.info("%s %s started", APP_NAME, __version__)

    def _wire_events(self) -> None:
        self.pet.refresh_requested.connect(lambda: self.refresh(manual=True))
        self.pet.feed_requested.connect(self.feed_pet)
        self.pet.info_requested.connect(self.show_info)
        self.pet.change_project_requested.connect(self.choose_project)
        self.pet.settings_requested.connect(self.show_settings)
        self.pet.hide_requested.connect(self.hide_pet)
        self.pet.quit_requested.connect(self.quit)
        self.pet.position_changed.connect(self.save_position)

        self.info.refresh_requested.connect(lambda: self.refresh(manual=True))
        self.info.feed_requested.connect(self.feed_pet)
        self.info.change_project_requested.connect(self.choose_project)
        self.info.settings_requested.connect(self.show_settings)
        self.info.stage_selected.connect(self.select_pet_stage)

        self.settings.settings_saved.connect(self.save_settings)
        self.settings.reset_position_requested.connect(self.reset_position)
        self.settings.show_rules_requested.connect(self.show_scan_rules)
        self.timer.timeout.connect(lambda: self.refresh(manual=False))

    def _build_tray_menu(self) -> None:
        menu = QMenu()
        self.show_hide_action = QAction("显示宠物", menu)
        self.show_hide_action.triggered.connect(self.toggle_pet)
        info = QAction("查看项目体积", menu)
        info.triggered.connect(self.show_info)
        refresh = QAction("刷新代码量", menu)
        refresh.triggered.connect(lambda: self.refresh(manual=True))
        feed = QAction("喂一口代码", menu)
        feed.triggered.connect(self.feed_pet)
        change = QAction("更换项目", menu)
        change.triggered.connect(self.choose_project)
        settings = QAction("设置", menu)
        settings.triggered.connect(self.show_settings)
        logs = QAction("打开日志文件夹", menu)
        logs.triggered.connect(self.open_log_folder)
        quit_action = QAction("退出", menu)
        quit_action.triggered.connect(self.quit)
        menu.addAction(self.show_hide_action)
        menu.addAction(info)
        menu.addAction(refresh)
        menu.addAction(feed)
        menu.addSeparator()
        menu.addAction(change)
        menu.addAction(settings)
        menu.addAction(logs)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)

    def _connect_screen_signals(self) -> None:
        self.qt_app.screenAdded.connect(self._screen_added)
        self.qt_app.screenRemoved.connect(lambda _screen: QTimer.singleShot(0, self._screen_layout_changed))
        for screen in self.qt_app.screens():
            self._screen_added(screen)

    def _screen_added(self, screen) -> None:
        try:
            screen.availableGeometryChanged.connect(self._screen_layout_changed)
        except (AttributeError, RuntimeError):
            pass
        QTimer.singleShot(0, self._screen_layout_changed)

    def _screen_layout_changed(self, *_args) -> None:
        self.pet.clamp_to_screens()
        self.save_position(self.pet.x(), self.pet.y())

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_pet()

    def _startup(self) -> None:
        if not self.state.project_path or not Path(self.state.project_path).is_dir():
            self.choose_project()
        else:
            self.refresh(manual=False)

    def _apply_state_to_ui(self) -> None:
        self.pet.apply_preferences(
            always_on_top=self.state.always_on_top,
            show_badge=self.state.show_badge,
        )
        self.pet.update_state(self.state)
        self.info.update_state(self.state)
        self.settings.set_state(self.state)

    def select_pet_stage(self, stage_index: int) -> None:
        unlocked_stage = stage_for_loc(self.state.highest_loc)
        if not 0 <= int(stage_index) <= unlocked_stage.index:
            return
        if self.state.selected_stage == int(stage_index):
            return
        self.state.selected_stage = int(stage_index)
        self.store.save(self.state)
        self.pet.update_state(self.state)
        self.info.update_state(self.state)
        self.pet.clamp_to_screens()
        self.save_position(self.pet.x(), self.pet.y())

    def _restore_position(self) -> None:
        if self.state.window_x is not None and self.state.window_y is not None:
            self.pet.move(self.state.window_x, self.state.window_y)
        else:
            self._move_to_default_position()
        self.pet.clamp_to_screens()

    def _move_to_default_position(self) -> None:
        screen = self.qt_app.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.pet.move(
                area.x() + max(0, area.width() - self.pet.width() - 24),
                area.y() + max(0, area.height() - self.pet.height() - 24),
            )

    def _restart_timer(self) -> None:
        self.timer.stop()
        minutes = int(self.state.auto_scan_minutes)
        if minutes > 0:
            self.timer.start(minutes * 60 * 1000)

    def choose_project(self, *_args) -> None:
        initial = self.state.project_path or str(Path.home())
        path = QFileDialog.getExistingDirectory(
            self.pet, "选择代码项目文件夹", initial,
            QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontResolveSymlinks,
        )
        if not path:
            return
        try:
            selected = create_project_state(self.state, path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self.pet, "无法选择项目", str(exc))
            return
        if Path(selected.project_path) != Path(self.state.project_path):
            self._cancel_active_scan()
            self.state = selected
            self.store.save(self.state)
            self._apply_state_to_ui()
            logger.info("Project changed to %s", selected.project_path)
        self.refresh(manual=True)

    def refresh(self, *, manual: bool = True) -> None:
        if self.scan_thread is not None and self.scan_thread.isRunning():
            if manual and self.tray_available:
                self.tray.showMessage(
                    APP_NAME,
                    "项目正在扫描，请稍候。",
                    QSystemTrayIcon.MessageIcon.Information,
                    2500,
                )
            return
        if not self.state.project_path:
            if manual:
                self.choose_project()
            return
        self._current_scan_manual = manual
        self._pending_eat_animation = False
        self.pet.set_scanning(True)
        thread = ScanThread(self.state.project_path)
        self.scan_thread = thread
        thread.succeeded.connect(self._scan_succeeded)
        thread.failed.connect(self._scan_failed)
        thread.finished.connect(lambda t=thread: self._scan_finished(t))
        thread.start()

    def _scan_succeeded(self, result: ScanResult) -> None:
        if Path(result.project_path) != Path(self.state.project_path):
            logger.warning("Ignored stale scan result for %s", result.project_path)
            return

        outcome = apply_scan_result(self.state, result)
        self.store.save(self.state)
        self._apply_state_to_ui()
        self.pet.clamp_to_screens()
        self.save_position(self.pet.x(), self.pet.y())

        stage = stage_for_loc(self.state.highest_loc)
        if outcome.initial_unlock:
            self.pet.play_unlock_animation()
            self._notify(
                "检测到已有项目",
                f"项目当前约 {self.state.current_loc:,} 行，已直接解锁「{stage.name}」阶段。",
            )
        elif outcome.grew:
            self.pet.play_growth_animation()
            self._notify(
                f"{APP_NAME} 长大了",
                f"项目达到 {stage.min_loc:,} 行，进入「{stage.name}」阶段。",
            )
        elif outcome.added_loc > 0:
            # Play only after the scan state is cleared in _scan_finished.
            self._pending_eat_animation = True
        logger.info(
            "Scan complete: project=%s loc=%s files=%s duration_ms=%s",
            result.project_path,
            result.effective_loc,
            result.source_files,
            result.duration_ms,
        )

    def _scan_failed(self, message: str) -> None:
        self._pending_eat_animation = False
        self._notify(f"{APP_NAME} 扫描失败", message, warning=True)
        if self._current_scan_manual:
            QMessageBox.warning(self.pet, "扫描失败", message)

    def _scan_finished(self, thread: ScanThread) -> None:
        thread.deleteLater()
        if self.scan_thread is not thread:
            return
        should_play_eat = self._pending_eat_animation
        self._pending_eat_animation = False
        self.pet.set_scanning(False)
        self.scan_thread = None
        self._current_scan_manual = False
        if should_play_eat:
            self.pet.play_eat_animation()

    def _notify(self, title: str, message: str, *, warning: bool = False) -> None:
        if self.tray_available:
            self.tray.showMessage(
                title,
                message,
                QSystemTrayIcon.MessageIcon.Warning
                if warning
                else QSystemTrayIcon.MessageIcon.Information,
                6000,
            )

    def show_info(self, *_args) -> None:
        self.info.update_state(self.state)
        self.info.show()
        self.info.raise_()
        self.info.activateWindow()

    def feed_pet(self, *_args) -> None:
        """Play a manual feeding animation without changing project progress."""
        if not self.pet.isVisible():
            self.show_pet()
        if not self.pet.play_eat_animation():
            self._notify(
                APP_NAME,
                "宠物现在正忙，请等当前动作或扫描结束后再喂。",
            )

    def show_settings(self, *_args) -> None:
        self.settings.set_state(self.state)
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()

    def show_scan_rules(self) -> None:
        QMessageBox.information(self.settings, f"{APP_NAME} · 统计规则", SCAN_RULES_TEXT)

    def save_settings(self, minutes: int, always_on_top: bool, show_badge: bool) -> None:
        self.state.auto_scan_minutes = minutes
        self.state.always_on_top = always_on_top
        self.state.show_badge = show_badge
        self.store.save(self.state)
        self.pet.apply_preferences(always_on_top=always_on_top, show_badge=show_badge)
        self._restart_timer()

    def toggle_pet(self, *_args) -> None:
        if self.pet.isVisible():
            self.hide_pet()
        else:
            self.show_pet()

    def show_pet(self) -> None:
        self.state.pet_visible = True
        self.pet.show()
        self.pet.clamp_to_screens()
        self.pet.raise_()
        self.pet.activateWindow()
        self.store.save(self.state)
        self._update_show_hide_action()

    def hide_pet(self) -> None:
        if not self.tray_available:
            QMessageBox.information(self.pet, APP_NAME, "当前系统托盘不可用，无法隐藏宠物。")
            return
        self.state.pet_visible = False
        self.pet.hide()
        self.store.save(self.state)
        self._update_show_hide_action()

    def _update_show_hide_action(self) -> None:
        if self.show_hide_action is not None:
            self.show_hide_action.setText("隐藏宠物" if self.pet.isVisible() else "显示宠物")

    def reset_position(self) -> None:
        self._move_to_default_position()
        self.pet.clamp_to_screens()
        self.save_position(self.pet.x(), self.pet.y())

    def save_position(self, x: int, y: int) -> None:
        self.state.window_x = x
        self.state.window_y = y
        self.store.save(self.state)

    def open_log_folder(self, *_args) -> None:
        directory = log_dir()
        directory.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    def handle_external_command(self, message: str) -> None:
        if message.upper() == "SHOW":
            self.show_pet()
            self.show_info()

    def _cancel_active_scan(self) -> None:
        thread = self.scan_thread
        if thread is not None and thread.isRunning():
            thread.requestInterruption()
            if not thread.wait(5000):
                logger.warning("Scan thread did not stop within timeout")

    def quit(self, *_args) -> None:
        self._cancel_active_scan()
        self.save_position(self.pet.x(), self.pet.y())
        self.tray.hide()
        self.qt_app.quit()


def _smoke_test(app: QApplication) -> int:
    validate_pet_assets(pet_directory())
    validate_action_assets(pet_directory())
    pet = PetWindow()
    info = InfoDialog()
    state = AppState(
        project_name="Smoke Test",
        current_loc=5_250,
        highest_loc=5_250,
        has_completed_initial_scan=True,
    )
    pet.update_state(state)
    info.update_state(state)
    pet.show()
    info.show()
    check_result = {"exit_code": 0}

    def exercise_animations() -> None:
        for stage in STAGES:
            loc = int(stage.min_loc)
            stage_state = AppState(
                project_name="Smoke Test",
                current_loc=loc,
                highest_loc=loc,
                has_completed_initial_scan=True,
            )
            pet.update_state(stage_state)
            app.processEvents()
            if not all(
                pet.animation_available(action)
                for action in ("ambient", "idle", "tap", "eat")
            ):
                check_result["exit_code"] = 3
                break
            if not pet._play_idle_activity("ambient"):
                check_result["exit_code"] = 4
                break
            if pet.image.movie() is None or not pet.image.movie().isValid():
                check_result["exit_code"] = 7
                break
            pet._finish_idle_activity()
            if not pet.play_tap_animation():
                check_result["exit_code"] = 5
                break
            pet._finish_action_animation()
            if not pet.play_eat_animation():
                check_result["exit_code"] = 6
                break
            pet._finish_action_animation()
        app.quit()

    QTimer.singleShot(700, exercise_animations)
    result = app.exec()
    return check_result["exit_code"] or result


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--smoke-test", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))
    configure_logging()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("CodeDrake")
    app.setWindowIcon(QIcon(str(resource_path("assets/codehatch.ico"))))

    try:
        validate_pet_assets(pet_directory())
        validate_action_assets(pet_directory())
    except Exception as exc:
        logger.exception("Asset validation failed")
        QMessageBox.critical(None, f"{APP_NAME} 无法启动", f"美术资源校验失败：\n{exc}")
        return 2

    if args.smoke_test:
        return _smoke_test(app)

    instance = SingleInstance(APP_NAME)
    try:
        if not instance.acquire():
            return 0
    except RuntimeError as exc:
        logger.exception("Single-instance initialization failed")
        QMessageBox.critical(None, f"{APP_NAME} 无法启动", str(exc))
        return 2

    controller = CodeDrakeApplication(app)
    instance.message_received.connect(controller.handle_external_command)
    app._code_drake_controller = controller  # type: ignore[attr-defined]
    app._code_drake_single_instance = instance  # type: ignore[attr-defined]
    return app.exec()
