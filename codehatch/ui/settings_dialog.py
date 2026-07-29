from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ..constants import AUTO_SCAN_CHOICES
from ..state_store import AppState


class SettingsDialog(QDialog):
    settings_saved = Signal(int, bool, bool)
    reset_position_requested = Signal()
    show_rules_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("码龙 CodeDrake · 设置")
        self.setMinimumWidth(390)

        self.interval = QComboBox()
        for minutes in AUTO_SCAN_CHOICES:
            label = "关闭自动扫描" if minutes == 0 else f"每 {minutes} 分钟"
            self.interval.addItem(label, minutes)
        self.always_on_top = QCheckBox("宠物始终置顶")
        self.show_badge = QCheckBox("显示代码量徽章")

        form = QFormLayout()
        form.addRow("自动扫描", self.interval)
        form.addRow("窗口", self.always_on_top)
        form.addRow("显示", self.show_badge)

        rules = QPushButton("查看统计规则")
        rules.clicked.connect(self.show_rules_requested)
        reset = QPushButton("重置宠物位置")
        reset.clicked.connect(self.reset_position_requested)

        save = QPushButton("保存")
        save.clicked.connect(self._save)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)

        utility = QHBoxLayout()
        utility.addWidget(rules)
        utility.addWidget(reset)
        utility.addStretch(1)

        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(cancel)
        actions.addWidget(save)

        note = QLabel("关闭自动扫描后，仍可双击宠物或从托盘手动刷新。")
        note.setWordWrap(True)
        note.setStyleSheet("color: #aeb4c2;")

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addLayout(utility)
        layout.addStretch(1)
        layout.addLayout(actions)
        self.setStyleSheet("""
            QDialog { background: #17191f; color: #f5f5f5; }
            QComboBox, QPushButton { background: #343946; color: white; border: none; border-radius: 8px; padding: 8px 11px; }
            QPushButton:hover { background: #454b5b; }
            QCheckBox { padding: 5px; }
        """)

    def set_state(self, state: AppState) -> None:
        index = self.interval.findData(state.auto_scan_minutes)
        self.interval.setCurrentIndex(max(0, index))
        self.always_on_top.setChecked(state.always_on_top)
        self.show_badge.setChecked(state.show_badge)

    def _save(self) -> None:
        self.settings_saved.emit(
            int(self.interval.currentData()),
            self.always_on_top.isChecked(),
            self.show_badge.isChecked(),
        )
        self.accept()
