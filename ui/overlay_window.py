"""
悬浮建议窗
显示在屏幕右侧或聊天窗口旁边，无边框
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QApplication, QSizePolicy
)
from PyQt6.QtCore import Qt, QPoint, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPalette, QShortcut, QKeySequence
from typing import List, Dict


class SuggestionCard(QWidget):
    """单条建议卡片"""

    copy_clicked = pyqtSignal(str)

    def __init__(self, length_label: str, text: str, parent=None):
        super().__init__(parent)
        self.text = text
        self.setStyleSheet("""
            SuggestionCard {
                background-color: #2d2d2d;
                border-radius: 8px;
                padding: 10px;
                margin: 4px 0;
            }
            SuggestionCard:hover {
                background-color: #3d3d3d;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        # 标签
        label = QLabel(length_label)
        label.setFont(QFont("Microsoft YaHei", 9, QFont.Weight.Bold))
        label.setStyleSheet("color: #5eaf77;")
        layout.addWidget(label)

        # 内容
        content = QLabel(text)
        content.setFont(QFont("Microsoft YaHei", 11))
        content.setStyleSheet("color: #e0e0e0;")
        content.setWordWrap(True)
        layout.addWidget(content)

        # 复制按钮
        btn = QPushButton("📋 复制")
        btn.setFont(QFont("Microsoft YaHei", 8))
        btn.setStyleSheet("""
            QPushButton {
                background-color: #3d3d3d;
                color: #aaa;
                border-radius: 4px;
                padding: 3px 8px;
            }
            QPushButton:hover {
                background-color: #5eaf77;
                color: white;
            }
        """)
        btn.clicked.connect(lambda: self.copy_clicked.emit(self.text))
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignRight)


class OverlayWindow(QWidget):
    """悬浮建议窗（主窗口）"""

    def __init__(self):
        super().__init__()
        # 使用普通 Window 标志（不用 Tool，Windows 11 上 Tool 可能不显示）
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setWindowTitle("ChatCopilot 回复建议")
        # 不用透明背景——用实色
        self.setStyleSheet("""
            QWidget {
                background-color: #2a2a2a;
                border: 2px solid #5eaf77;
            }
            QLabel {
                border: none;
            }
            QPushButton {
                border: 1px solid #555;
            }
        """)

        self.title_label = QLabel("💬 ChatCopilot 回复建议")
        self.title_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        self.title_label.setStyleSheet("color: #ffffff;")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(12, 10, 12, 10)
        self.layout.setSpacing(6)

        # 标题
        self.layout.addWidget(self.title_label)

        # 风格标签
        self.style_label = QLabel("当前风格: 高情商")
        self.style_label.setFont(QFont("Microsoft YaHei", 9))
        self.style_label.setStyleSheet("color: #999;")
        self.layout.addWidget(self.style_label)

        # 分隔线
        sep = QLabel()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #444;")
        self.layout.addWidget(sep)

        # 建议卡片容器
        self.cards_layout = QVBoxLayout()
        self.cards_layout.setSpacing(4)
        self.layout.addLayout(self.cards_layout)

        # 快捷键提示
        hint = QLabel("Ctrl+Shift+1/2/3 快速复制  |  Ctrl+Shift+S 切换风格")
        hint.setFont(QFont("Microsoft YaHei", 8))
        hint.setStyleSheet("color: #666;")
        self.layout.addWidget(hint, alignment=Qt.AlignmentFlag.AlignCenter)

        # 窗口大小
        self.setFixedWidth(360)
        self.setMinimumHeight(200)
        self.adjustSize()

        # 可拖拽
        self._drag_pos = QPoint()

        # 默认屏幕右下角
        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.availableGeometry()
            self.move(geom.right() - self.width() - 20, geom.bottom() - self.height() - 60)

    def show_suggestions(self, suggestions: List[Dict[str, str]], style_name: str = "高情商"):
        """更新并显示建议"""
        self.style_label.setText(f"当前风格: {style_name}")

        # 清除旧卡片（用 hide + setParent(None) 而不是 deleteLater）
        for i in reversed(range(self.cards_layout.count())):
            item = self.cards_layout.itemAt(i)
            if item and item.widget():
                w = item.widget()
                self.cards_layout.removeWidget(w)
                w.hide()
                w.setParent(None)

        # 添加新卡片
        for i, s in enumerate(suggestions):
            card = SuggestionCard(s.get("length", f"选项{i+1}"), s.get("text", ""))
            card.copy_clicked.connect(self._on_copy)
            self.cards_layout.addWidget(card)

        self.adjustSize()

        # 定位到屏幕右侧中央
        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.availableGeometry()
            x = geom.right() - self.width() - 30
            y = geom.center().y() - self.height() // 2
            self.move(x, y)

        # 确保显示
        if not self.isVisible():
            self.show()
        self.raise_()
        self.activateWindow()

    def _on_copy(self, text: str):
        """复制到剪贴板"""
        clipboard = QApplication.clipboard()
        clipboard.setText(text)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
