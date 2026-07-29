"""
系统托盘 + 设置面板
右键菜单：切换风格、暂停/恢复、数据导出、一键清理
"""

import os
import sys
from PyQt6.QtWidgets import (
    QSystemTrayIcon, QMenu, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QCheckBox, QSpinBox,
    QDialog, QMessageBox, QApplication, QGroupBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon, QAction, QFont

from config import config
from core.prompt_engine import prompt_engine
from core.dataset_exporter import DatasetExporter
from core.cleanup_engine import CleanupEngine


def _make_icon():
    """生成简易图标（16x16 绿色圆点）"""
    from PyQt6.QtGui import QPixmap, QPainter, QColor, QBrush
    pix = QPixmap(16, 16)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setBrush(QBrush(QColor(94, 175, 119)))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(2, 2, 12, 12)
    painter.end()
    return QIcon(pix)


class SettingsDialog(QDialog):
    """设置面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ChatCopilot 设置")
        self.setFixedSize(420, 400)
        self.setStyleSheet("""
            QDialog { background-color: #1e1e1e; color: #e0e0e0; }
            QGroupBox { border: 1px solid #444; border-radius: 6px; padding: 12px; margin-top: 8px; color: #aaa; }
            QLabel { color: #ccc; }
            QComboBox, QSpinBox { background-color: #333; color: #e0e0e0; border: 1px solid #555; border-radius: 4px; padding: 4px; }
            QPushButton { background-color: #5eaf77; color: white; border-radius: 6px; padding: 8px 16px; }
            QPushButton:hover { background-color: #4e9f67; }
        """)

        layout = QVBoxLayout(self)

        # 风格设置
        grp_style = QGroupBox("回复风格")
        s_layout = QVBoxLayout(grp_style)
        self.style_combo = QComboBox()
        styles = prompt_engine.list_styles()
        for key, info in styles.items():
            self.style_combo.addItem(f"{info['name']} - {info['description']}", key)
        idx = self.style_combo.findData(config.DEFAULT_STYLE)
        if idx >= 0:
            self.style_combo.setCurrentIndex(idx)
        s_layout.addWidget(QLabel("选择默认风格:"))
        s_layout.addWidget(self.style_combo)
        layout.addWidget(grp_style)

        # 清理设置
        grp_clean = QGroupBox("自动清理")
        c_layout = QVBoxLayout(grp_clean)
        self.auto_clean = QCheckBox("启用自动清理")
        self.auto_clean.setChecked(config.AUTO_CLEANUP)

        c_layout2 = QHBoxLayout()
        c_layout2.addWidget(QLabel("超时阈值（分钟）:"))
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(1, 60)
        self.timeout_spin.setValue(config.CLEANUP_TIMEOUT_MINUTES)
        c_layout2.addWidget(self.timeout_spin)

        c_layout.addWidget(self.auto_clean)
        c_layout.addLayout(c_layout2)
        layout.addWidget(grp_clean)

        # 监视设置
        grp_watch = QGroupBox("监视")
        w_layout = QHBoxLayout(grp_watch)
        w_layout.addWidget(QLabel("捕获帧率 (FPS):"))
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 10)
        self.fps_spin.setValue(int(config.WATCH_FPS))
        w_layout.addWidget(self.fps_spin)
        layout.addWidget(grp_watch)

        # 操作按钮
        btn_layout = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self.save_settings)
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("background-color: #555;")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

        layout.addStretch()

    def save_settings(self):
        """保存设置到全局配置"""
        config.DEFAULT_STYLE = self.style_combo.currentData()
        config.AUTO_CLEANUP = self.auto_clean.isChecked()
        config.CLEANUP_TIMEOUT_MINUTES = self.timeout_spin.value()
        config.WATCH_FPS = float(self.fps_spin.value())
        self.accept()


class TrayApp:
    """系统托盘应用"""

    def __init__(self):
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        self.tray = QSystemTrayIcon()
        self.tray.setIcon(_make_icon())
        self.tray.setToolTip("ChatCopilot - 聊天回复助手")

        # 菜单
        self.menu = QMenu()
        self._build_menu()

        self.tray.setContextMenu(self.menu)
        self.tray.show()

        # 定时检查（超时/清理等）
        self.health_timer = QTimer()
        self.health_timer.timeout.connect(self._health_check)
        self.health_timer.start(30000)  # 30秒

        # 回调
        self.on_style_changed = None
        self.on_pause_toggle = None
        self.on_cleanup = None
        self.on_export = None

    def _build_menu(self):
        self.menu.clear()

        # 风格切换子菜单
        style_menu = QMenu("切换风格", self.menu)
        styles = prompt_engine.list_styles()
        for key, info in styles.items():
            action = style_menu.addAction(f"{info['name']} ({info['description']})")
            action.setData(key)
            action.triggered.connect(lambda checked, k=key: self._switch_style(k))
        self.menu.addMenu(style_menu)

        self.menu.addSeparator()

        # 暂停/恢复
        self.pause_action = QAction("⏸ 暂停监视", self.menu)
        self.pause_action.triggered.connect(self._toggle_pause)
        self.menu.addAction(self.pause_action)

        self.menu.addSeparator()

        # 导出数据集
        export_action = QAction("📤 导出数据集...", self.menu)
        export_action.triggered.connect(self._export_dataset)
        self.menu.addAction(export_action)

        # 一键清理
        clean_action = QAction("🧹 一键清理缓存", self.menu)
        clean_action.triggered.connect(self._deep_clean)
        self.menu.addAction(clean_action)

        self.menu.addSeparator()

        # 设置
        settings_action = QAction("⚙ 设置", self.menu)
        settings_action.triggered.connect(self._open_settings)
        self.menu.addAction(settings_action)

        self.menu.addSeparator()

        # 退出
        quit_action = QAction("❌ 退出", self.menu)
        quit_action.triggered.connect(self._quit)
        self.menu.addAction(quit_action)

    def _switch_style(self, key: str):
        config.DEFAULT_STYLE = key
        style_info = prompt_engine.styles.get(key, {})
        name = style_info.get("name", key)
        self.tray.showMessage("ChatCopilot", f"已切换到: {name}", QSystemTrayIcon.MessageIcon.Information, 1500)
        if self.on_style_changed:
            self.on_style_changed(key)

    def _toggle_pause(self):
        if self.on_pause_toggle:
            self.on_pause_toggle()

    def set_paused(self, paused: bool):
        if paused:
            self.pause_action.setText("▶ 恢复监视")
        else:
            self.pause_action.setText("⏸ 暂停监视")

    def _export_dataset(self):
        dlg = QMessageBox()
        dlg.setWindowTitle("导出数据集")
        dlg.setText("选择导出格式")
        sharegpt_btn = dlg.addButton("ShareGPT (JSONL)", QMessageBox.ButtonRole.ActionRole)
        csv_btn = dlg.addButton("CSV", QMessageBox.ButtonRole.ActionRole)
        cancel_btn = dlg.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        dlg.exec()

        exporter = DatasetExporter()
        if dlg.clickedButton() == sharegpt_btn:
            path = exporter.export_sharegpt()
            self.tray.showMessage("ChatCopilot", f"已导出: {path.name}", QSystemTrayIcon.MessageIcon.Information, 2000)
        elif dlg.clickedButton() == csv_btn:
            path = exporter.export_csv()
            self.tray.showMessage("ChatCopilot", f"已导出: {path.name}", QSystemTrayIcon.MessageIcon.Information, 2000)

    def _deep_clean(self):
        engine = CleanupEngine()
        engine.deep_clean()
        self.tray.showMessage("ChatCopilot", "缓存已清理，数据库完整保留", QSystemTrayIcon.MessageIcon.Information, 2000)

    def _open_settings(self):
        dlg = SettingsDialog()
        dlg.exec()

    def _health_check(self):
        """定期健康检查"""
        pass  # 由 main.py 中的 session_manager.check_timeout() 负责

    def _quit(self):
        # 通知主程序
        self.app.quit()
        sys.exit(0)

    def run(self):
        self.app.exec()
