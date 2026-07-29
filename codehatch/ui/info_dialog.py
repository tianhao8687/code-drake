from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..constants import SCAN_RULES_TEXT, STAGES
from ..growth import display_stage, growth_status
from ..resources import pet_asset
from ..state_store import AppState


class StageCard(QFrame):
    clicked = Signal(int)

    def __init__(self, stage_index: int) -> None:
        super().__init__()
        self.stage_index = stage_index
        self.selectable = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if (
            self.selectable
            and event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            self.clicked.emit(self.stage_index)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if self.selectable and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.stage_index)
            event.accept()
            return
        super().keyPressEvent(event)


class InfoDialog(QDialog):
    refresh_requested = Signal()
    feed_requested = Signal()
    change_project_requested = Signal()
    settings_requested = Signal()
    stage_selected = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("码龙 CodeDrake · 项目体积")
        self.setMinimumWidth(610)
        self.setModal(False)
        self._state = AppState()

        self.title = QLabel()
        self.title.setObjectName("title")
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.stage_hint = QLabel("点击已解锁形态，可以让桌宠切换为过去的样子。")
        self.stage_hint.setStyleSheet("color: #b8bfcc; font-size: 11px;")
        self.languages = QLabel()
        self.languages.setWordWrap(True)
        self.meta = QLabel()
        self.meta.setWordWrap(True)

        self.stage_frames: list[StageCard] = []
        self.stage_labels: list[QLabel] = []
        stages_layout = QHBoxLayout()
        stages_layout.setSpacing(7)
        for stage in STAGES:
            frame = StageCard(stage.index)
            frame.setObjectName("stageCard")
            frame.clicked.connect(self._select_stage)
            box = QVBoxLayout(frame)
            box.setContentsMargins(5, 5, 5, 5)
            image = QLabel()
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pixmap = QPixmap(str(pet_asset(stage.asset)))
            image.setPixmap(
                pixmap.scaled(62, 62, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
            label = QLabel(stage.name)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("font-size: 11px;")
            box.addWidget(image)
            box.addWidget(label)
            stages_layout.addWidget(frame, 1)
            self.stage_frames.append(frame)
            self.stage_labels.append(label)

        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh_requested)
        self.feed_button = QPushButton("喂代码")
        self.feed_button.setToolTip("只播放喂食动作，不改变代码量和成长进度")
        self.feed_button.clicked.connect(self.feed_requested)
        change = QPushButton("更换项目")
        change.clicked.connect(self.change_project_requested)
        rules = QPushButton("统计规则")
        rules.clicked.connect(self.show_rules)
        settings = QPushButton("设置")
        settings.clicked.connect(self.settings_requested)
        close = QPushButton("关闭")
        close.clicked.connect(self.close)

        buttons = QHBoxLayout()
        buttons.addWidget(refresh)
        buttons.addWidget(self.feed_button)
        buttons.addWidget(change)
        buttons.addWidget(rules)
        buttons.addWidget(settings)
        buttons.addStretch(1)
        buttons.addWidget(close)

        card = QFrame()
        card.setObjectName("mainCard")
        card_layout = QVBoxLayout(card)
        card_layout.addWidget(self.title)
        card_layout.addWidget(self.summary)
        card_layout.addSpacing(4)
        card_layout.addWidget(self.stage_hint)
        card_layout.addLayout(stages_layout)
        card_layout.addSpacing(4)
        card_layout.addWidget(self.languages)
        card_layout.addWidget(self.meta)
        card_layout.addLayout(buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(card)
        self.setStyleSheet("""
            QDialog { background: #17191f; color: #f5f5f5; }
            QFrame#mainCard { background: #22252d; border-radius: 14px; }
            QFrame#stageCard { background: #2a2e38; border: 1px solid #3a3f4c; border-radius: 9px; }
            QLabel { color: #f5f5f5; padding: 3px; }
            QLabel#title { color: #ffffff; font-size: 19px; font-weight: 700; }
            QPushButton {
                color: #f5f5f5; background: #343946; border: none;
                border-radius: 8px; padding: 8px 11px;
            }
            QPushButton:hover { background: #454b5b; }
        """)

    def show_rules(self) -> None:
        QMessageBox.information(self, "码龙 CodeDrake · 统计规则", SCAN_RULES_TEXT)

    def show_scan_errors(self) -> None:
        if not self._state.scan_errors:
            return
        QMessageBox.warning(
            self,
            "扫描警告",
            "\n".join(self._state.scan_errors[:20]),
        )

    def _select_stage(self, stage_index: int) -> None:
        unlocked_stage = growth_status(self._state.highest_loc).stage.index
        if 0 <= stage_index <= unlocked_stage:
            self.stage_selected.emit(stage_index)

    def update_state(self, state: AppState) -> None:
        self._state = state
        status = growth_status(state.highest_loc)
        selected_stage = display_stage(state.highest_loc, state.selected_stage)
        self.title.setText(state.project_name or "尚未选择项目")

        next_text = "已经达到最终阶段"
        if status.next_stage:
            next_text = f"距离 {status.next_stage.name} 还差 {status.remaining_loc:,} 行"

        slimming = ""
        if state.previous_loc > state.current_loc:
            slimming = f"\n本次项目瘦身：{state.previous_loc - state.current_loc:,} 行"

        self.summary.setText(
            f"当前估算有效代码：{state.current_loc:,} 行\n"
            f"历史最高：{state.highest_loc:,} 行\n"
            f"成长阶段：{status.stage.name}\n"
            f"当前形态：{selected_stage.name}\n"
            f"{next_text}{slimming}"
        )

        for stage, frame, label in zip(STAGES, self.stage_frames, self.stage_labels):
            unlocked = stage.index <= status.stage.index
            current = stage.index == selected_stage.index
            frame.selectable = unlocked
            frame.setCursor(
                Qt.CursorShape.PointingHandCursor if unlocked else Qt.CursorShape.ArrowCursor
            )
            frame.setToolTip(
                f"当前显示：{stage.name}"
                if current
                else (f"点击切换为「{stage.name}」" if unlocked else "尚未解锁")
            )
            frame.setAccessibleName(f"{stage.name}形态")
            frame.setAccessibleDescription(frame.toolTip())
            label.setText(("当前 · " if current else "") + stage.name + ("" if unlocked else " 🔒"))
            label.setStyleSheet(
                "font-size: 11px; color: #f5f5f5;"
                if unlocked
                else "font-size: 11px; color: #777d89;"
            )
            if current:
                frame.setStyleSheet("background: #423023; border: 2px solid #ff9b42; border-radius: 9px;")
            elif unlocked:
                frame.setStyleSheet("background: #2a2e38; border: 1px solid #4f5667; border-radius: 9px;")
            else:
                frame.setStyleSheet("background: #20232a; border: 1px solid #30343e; border-radius: 9px; color: #777d89;")

        top_languages = list(state.language_loc.items())[:6]
        language_text = "、".join(f"{name} {loc:,}" for name, loc in top_languages) or "尚无可统计源码"
        self.languages.setText(f"语言：{language_text}")

        error_text = f"；扫描警告 {len(state.scan_errors)} 条（点击此处查看）" if state.scan_errors else ""
        self.meta.setText(
            f"源码文件：{state.source_files:,} 个；跳过文件：{state.skipped_files:,} 个；"
            f"跳过目录：{state.skipped_directories:,} 个；链接/junction：{state.skipped_links:,} 个{error_text}\n"
            f"上次扫描：{state.last_scan_at or '尚未扫描'}；耗时 {state.last_scan_duration_ms} ms"
        )
        self.meta.setCursor(Qt.CursorShape.PointingHandCursor if state.scan_errors else Qt.CursorShape.ArrowCursor)
        self.meta.mousePressEvent = lambda event: self.show_scan_errors() if state.scan_errors else None
