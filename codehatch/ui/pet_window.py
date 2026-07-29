from __future__ import annotations

import random

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    QTimer,
    Qt,
    Signal,
)
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QMouseEvent, QMovie, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QVBoxLayout, QWidget

from ..animation_config import (
    ACTION_DURATIONS_MS,
    AMBIENT_DELAY_RANGES_MS,
    ANIMATED_STAGE_KEYS,
    RARE_GESTURE_DELAY_RANGES_MS,
    STAGE_ACTION_MOVIES,
)
from ..growth import display_stage
from ..resources import pet_asset
from ..state_store import AppState


class PetWindow(QWidget):
    refresh_requested = Signal()
    feed_requested = Signal()
    info_requested = Signal()
    change_project_requested = Signal()
    settings_requested = Signal()
    hide_requested = Signal()
    quit_requested = Signal()
    position_changed = Signal(int, int)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("码龙 CodeDrake 桌宠")
        self._always_on_top = True
        self._hide_available = True
        self._apply_window_flags()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)

        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.badge = QLabel("0 行 · 蛋")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.badge.setStyleSheet(
            "background: rgba(20, 22, 28, 205); color: white; border-radius: 10px; "
            "padding: 4px 9px; font-size: 12px;"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(2)
        layout.addWidget(self.image)
        layout.addWidget(self.badge)

        self._drag_offset: QPoint | None = None
        self._press_pos: QPoint | None = None
        self._state = AppState()
        self._stage_key = ""
        self._display_size = 0
        self._neutral_frame = QPixmap()
        self._movies: dict[str, QMovie] = {}
        self._active_action = ""
        self._is_scanning = False
        self._action_playing = False
        self._growth_animation: QPropertyAnimation | None = None

        self._single_click_timer = QTimer(self)
        self._single_click_timer.setSingleShot(True)
        self._single_click_timer.timeout.connect(self._handle_single_click)

        self._action_stop_timer = QTimer(self)
        self._action_stop_timer.setSingleShot(True)
        self._action_stop_timer.timeout.connect(self._finish_action_animation)

        self._idle_stop_timer = QTimer(self)
        self._idle_stop_timer.setSingleShot(True)
        self._idle_stop_timer.timeout.connect(self._finish_idle_activity)

        self._ambient_timer = QTimer(self)
        self._ambient_timer.setSingleShot(True)
        self._ambient_timer.timeout.connect(self._play_scheduled_ambient)

        self._rare_gesture_timer = QTimer(self)
        self._rare_gesture_timer.setSingleShot(True)
        self._rare_gesture_timer.timeout.connect(self._play_scheduled_rare_gesture)

        self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
        self.update_state(self._state)

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def apply_preferences(self, *, always_on_top: bool, show_badge: bool) -> None:
        position = self.pos()
        was_visible = self.isVisible()
        flags_changed = self._always_on_top != always_on_top
        self._always_on_top = always_on_top
        if flags_changed:
            self._apply_window_flags()
        self.badge.setVisible(show_badge)
        self.adjustSize()
        self.move(position)
        if flags_changed and was_visible:
            self.show()
            self.raise_()
        QTimer.singleShot(0, self.clamp_to_screens)

    def set_hide_available(self, available: bool) -> None:
        self._hide_available = available

    def update_state(self, state: AppState) -> None:
        self._stop_action_animation(return_to_idle=False)
        self._state = state
        stage = display_stage(state.highest_loc, state.selected_stage)
        self._stage_key = stage.key
        self._display_size = stage.display_size
        self._load_stage_movies(stage.asset)

        self.image.setFixedSize(self._display_size + 12, self._display_size + 12)
        self.badge.setText(f"{state.current_loc:,} 行 · {stage.name}")
        self.badge.setToolTip("双击刷新，单击查看详情，右键可以喂代码")
        self.adjustSize()
        if self.isVisible():
            self._start_idle_animation()
        else:
            self._show_neutral_frame()
        QTimer.singleShot(0, self.clamp_to_screens)

    def _dispose_movies(self) -> None:
        self._action_stop_timer.stop()
        self._halt_idle_activity()
        for movie in self._movies.values():
            movie.stop()
            movie.deleteLater()
        self._movies = {}
        self._active_action = ""

    def _load_stage_movies(self, stage_asset: str) -> None:
        self._dispose_movies()
        self._neutral_frame = self._load_prepared_pixmap(stage_asset)
        stage_movies = STAGE_ACTION_MOVIES.get(self._stage_key)
        if stage_movies is None:
            return
        for action, asset in stage_movies.items():
            movie = QMovie(str(pet_asset(asset)), parent=self)
            movie.setCacheMode(QMovie.CacheMode.CacheAll)
            movie.setScaledSize(QSize(self._display_size, self._display_size))
            movie.setSpeed(100)
            movie.jumpToFrame(0)
            self._movies[action] = movie
        ambient = self._movies.get("ambient")
        if ambient is not None and ambient.isValid() and ambient.jumpToFrame(0):
            first_frame = ambient.currentPixmap()
            if not first_frame.isNull():
                # Use the exact same scaled canvas for rest and motion. This
                # prevents a size/position pop when QLabel switches to QMovie.
                self._neutral_frame = first_frame

    def _load_prepared_pixmap(self, asset: str) -> QPixmap:
        pixmap = QPixmap(str(pet_asset(asset)))
        if pixmap.isNull():
            return pixmap
        return pixmap.scaled(
            self._display_size,
            self._display_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def _show_neutral_frame(self) -> None:
        self._stop_all_movies()
        self._active_action = ""
        if self._neutral_frame.isNull():
            self.image.clear()
            self.image.setText("缺少宠物动作素材")
            self.image.setStyleSheet("color: white; background: #8b2f2f; padding: 15px;")
            return
        self.image.setStyleSheet("")
        self.image.setText("")
        self.image.setPixmap(self._neutral_frame)

    def _stop_all_movies(self) -> None:
        for movie in self._movies.values():
            movie.stop()

    def _movie_is_valid(self, action: str) -> bool:
        movie = self._movies.get(action)
        return (
            movie is not None
            and movie.isValid()
            and movie.frameCount() > 1
        )

    def animation_available(self, action: str) -> bool:
        return self._movie_is_valid(action)

    def _can_play_idle_activity(self, action: str) -> bool:
        return (
            self.isVisible()
            and action in {"ambient", "idle"}
            and self._movie_is_valid(action)
            and not self._action_playing
            and not self._is_scanning
            and self._drag_offset is None
            and not self._growth_animation_running()
            and self._active_action not in {"ambient", "idle"}
        )

    def _display_movie(self, action: str) -> bool:
        movie = self._movies.get(action)
        if movie is None or not movie.isValid():
            self._show_neutral_frame()
            return False
        self._stop_all_movies()
        self.image.setStyleSheet("")
        self.image.setText("")
        self.image.setMovie(movie)
        movie.jumpToFrame(0)
        movie.start()
        self._active_action = action
        return True

    @staticmethod
    def _random_delay(delay_range: tuple[int, int]) -> int:
        return random.randint(*delay_range)

    def _schedule_ambient(self, *, retry: bool = False) -> None:
        self._ambient_timer.stop()
        if not self.isVisible() or self._is_scanning or self._stage_key not in ANIMATED_STAGE_KEYS:
            return
        delay = (
            random.randint(1_500, 2_500)
            if retry
            else self._random_delay(AMBIENT_DELAY_RANGES_MS[self._stage_key])
        )
        self._ambient_timer.start(delay)

    def _schedule_rare_gesture(self, *, retry: bool = False) -> None:
        self._rare_gesture_timer.stop()
        delay_range = RARE_GESTURE_DELAY_RANGES_MS.get(self._stage_key)
        if delay_range is None or not self.isVisible() or self._is_scanning:
            return
        delay = random.randint(2_500, 4_000) if retry else self._random_delay(delay_range)
        self._rare_gesture_timer.start(delay)

    def _start_idle_animation(self) -> bool:
        if (
            not self.isVisible()
            or self._is_scanning
            or self._drag_offset is not None
            or self._growth_animation_running()
            or self._action_playing
        ):
            return False
        if self._active_action not in {"ambient", "idle"}:
            self._show_neutral_frame()
        if not self._ambient_timer.isActive() and self._active_action not in {"ambient", "idle"}:
            self._schedule_ambient()
        if (
            not self._rare_gesture_timer.isActive()
            and self._active_action not in {"ambient", "idle"}
        ):
            self._schedule_rare_gesture()
        return True

    def _play_idle_activity(self, action: str) -> bool:
        if not self._can_play_idle_activity(action):
            return False
        if action == "ambient":
            self._ambient_timer.stop()
        else:
            self._ambient_timer.stop()
            self._rare_gesture_timer.stop()
        if not self._display_movie(action):
            return False
        self._idle_stop_timer.start(ACTION_DURATIONS_MS[self._stage_key][action])
        return True

    def _play_scheduled_ambient(self) -> None:
        if not self._play_idle_activity("ambient"):
            self._schedule_ambient(retry=True)

    def _play_scheduled_rare_gesture(self) -> None:
        if not self._play_idle_activity("idle"):
            self._schedule_rare_gesture(retry=True)

    def _finish_idle_activity(self) -> None:
        if self._active_action in {"ambient", "idle"}:
            movie = self._movies.get(self._active_action)
            if movie is not None:
                movie.stop()
        self._active_action = ""
        self._show_neutral_frame()
        self._start_idle_animation()

    def _halt_idle_activity(self) -> None:
        self._idle_stop_timer.stop()
        self._ambient_timer.stop()
        self._rare_gesture_timer.stop()
        if self._active_action in {"ambient", "idle"}:
            movie = self._movies.get(self._active_action)
            if movie is not None:
                movie.stop()
            self._active_action = ""

    def _growth_animation_running(self) -> bool:
        return (
            self._growth_animation is not None
            and self._growth_animation.state() == QAbstractAnimation.State.Running
        )

    def _can_play_action(self, action: str) -> bool:
        return (
            self.isVisible()
            and self._stage_key in ANIMATED_STAGE_KEYS
            and action in {"tap", "eat"}
            and self._movie_is_valid(action)
            and not self._is_scanning
            and self._drag_offset is None
            and not self._growth_animation_running()
            and not self._action_playing
        )

    def _start_action_animation(self, action: str) -> bool:
        if not self._can_play_action(action):
            return False
        self._halt_idle_activity()
        self._action_stop_timer.stop()
        self._action_playing = True
        if not self._display_movie(action):
            self._action_playing = False
            return False
        duration = ACTION_DURATIONS_MS[self._stage_key][action]
        self._action_stop_timer.start(duration)
        return True

    def play_eat_animation(self) -> bool:
        return self._start_action_animation("eat")

    def play_tap_animation(self) -> bool:
        return self._start_action_animation("tap")

    def _finish_action_animation(self) -> None:
        self._stop_action_animation(return_to_idle=True)

    def _stop_action_animation(self, *, return_to_idle: bool) -> None:
        self._action_stop_timer.stop()
        self._halt_idle_activity()
        if self._active_action in {"tap", "eat"}:
            movie = self._movies.get(self._active_action)
            if movie is not None:
                movie.stop()
        self._action_playing = False
        self._active_action = ""
        if return_to_idle:
            self._start_idle_animation()
        else:
            self._show_neutral_frame()

    def _handle_single_click(self) -> None:
        self.play_tap_animation()
        self.info_requested.emit()

    def set_scanning(self, scanning: bool) -> None:
        self._is_scanning = scanning
        if scanning:
            self._stop_action_animation(return_to_idle=False)
        else:
            self._start_idle_animation()
        self.badge.setText(
            "正在扫描……"
            if scanning
            else (
                f"{self._state.current_loc:,} 行 · "
                f"{display_stage(self._state.highest_loc, self._state.selected_stage).name}"
            )
        )

    def play_growth_animation(self) -> None:
        self._play_pop_animation(14, 820)

    def play_unlock_animation(self) -> None:
        self._play_pop_animation(9, 640)

    def _play_pop_animation(self, expansion: int, duration: int) -> None:
        self._stop_action_animation(return_to_idle=False)
        self.clamp_to_screens()
        start = self.geometry()
        expanded = QRect(
            start.x() - expansion,
            start.y() - expansion,
            start.width() + expansion * 2,
            start.height() + expansion * 2,
        )
        animation = QPropertyAnimation(self, b"geometry", self)
        animation.setDuration(duration)
        animation.setStartValue(start)
        animation.setKeyValueAt(0.42, expanded)
        animation.setEndValue(start)
        animation.setEasingCurve(QEasingCurve.Type.OutBack)
        animation.finished.connect(self._pop_animation_finished)
        self._growth_animation = animation
        animation.start()

    def _pop_animation_finished(self) -> None:
        self._growth_animation = None
        self.clamp_to_screens()
        self._start_idle_animation()

    def _best_screen(self):
        screens = QGuiApplication.screens()
        if not screens:
            return None
        window_rect = self.frameGeometry()
        best = max(
            screens,
            key=lambda screen: (
                window_rect.intersected(screen.availableGeometry()).width()
                * window_rect.intersected(screen.availableGeometry()).height()
            ),
        )
        overlap = window_rect.intersected(best.availableGeometry())
        if overlap.width() > 0 and overlap.height() > 0:
            return best
        center_screen = QGuiApplication.screenAt(window_rect.center())
        return center_screen or QGuiApplication.primaryScreen() or screens[0]

    def clamp_to_screens(self) -> None:
        screen = self._best_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        max_x = area.x() + max(0, area.width() - self.width())
        max_y = area.y() + max(0, area.height() - self.height())
        x = min(max(self.x(), area.x()), max_x)
        y = min(max(self.y(), area.y()), max_y)
        self.move(x, y)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._start_idle_animation()

    def hideEvent(self, event) -> None:  # noqa: N802
        self._single_click_timer.stop()
        self._stop_action_animation(return_to_idle=False)
        self._stop_all_movies()
        super().hideEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        view = QAction("查看项目体积", self)
        view.triggered.connect(self.info_requested)
        refresh = QAction("刷新代码量", self)
        refresh.triggered.connect(self.refresh_requested)
        feed = QAction("喂一口代码", self)
        feed.triggered.connect(self.feed_requested)
        change = QAction("更换项目", self)
        change.triggered.connect(self.change_project_requested)
        settings = QAction("设置", self)
        settings.triggered.connect(self.settings_requested)
        hide = QAction("隐藏宠物", self)
        hide.setEnabled(self._hide_available)
        hide.triggered.connect(self.hide_requested)
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.quit_requested)
        menu.addAction(view)
        menu.addAction(refresh)
        menu.addAction(feed)
        menu.addSeparator()
        menu.addAction(change)
        menu.addAction(settings)
        menu.addAction(hide)
        menu.addSeparator()
        menu.addAction(quit_action)
        menu.exec(event.globalPos())

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._single_click_timer.stop()
            self._stop_action_animation(return_to_idle=False)
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._press_pos = event.globalPosition().toPoint()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            distance = 999
            if self._press_pos is not None:
                distance = (event.globalPosition().toPoint() - self._press_pos).manhattanLength()
            self._drag_offset = None
            self._press_pos = None
            self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
            self.clamp_to_screens()
            self.position_changed.emit(self.x(), self.y())
            self._start_idle_animation()
            if distance < QApplication.startDragDistance():
                self._single_click_timer.start(QApplication.doubleClickInterval())
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._single_click_timer.stop()
            self.refresh_requested.emit()
            event.accept()
