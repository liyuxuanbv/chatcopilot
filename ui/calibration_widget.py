"""
ROI 框选校准界面
启动时全屏半透明遮罩，用户拖拽框选聊天区域
"""

from PyQt6.QtWidgets import QWidget, QApplication
from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QFont


class CalibrationWidget(QWidget):
    """全屏半透明遮罩，用于框选 ROI"""

    roi_selected = pyqtSignal(int, int, int, int)  # left, top, width, height

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)

        # 获取所有屏幕的完整范围
        screen = QApplication.primaryScreen()
        if screen:
            self.available_geometry = screen.availableGeometry()
        else:
            self.available_geometry = QRect(0, 0, 1920, 1080)

        self.setGeometry(self.available_geometry)
        self.start_point = QPoint()
        self.end_point = QPoint()
        self.is_drawing = False
        self._done = False

    def paintEvent(self, event):
        painter = QPainter(self)
        # 半透明黑色遮罩
        painter.fillRect(self.rect(), QColor(0, 0, 0, 120))

        if self.is_drawing or self._done:
            rect = QRect(self.start_point, self.end_point).normalized()
            # 框内透明（挖洞）
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(rect, Qt.GlobalColor.transparent)
            # 框边框
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            pen = QPen(QColor(0, 200, 100), 3)
            painter.setPen(pen)
            painter.drawRect(rect)
            # 提示文字
            painter.setFont(QFont("Microsoft YaHei", 10))
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(rect.adjusted(0, -10, 0, -10), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter,
                             f"聊天区域: {rect.width()}x{rect.height()} — 按 Enter 确认")

        # 顶部提示
        painter.setPen(QColor(255, 255, 255))
        painter.setFont(QFont("Microsoft YaHei", 14))
        painter.drawText(self.rect().adjusted(0, 40, 0, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter,
                         "请用鼠标框选 QQ/微信的消息区域，然后按 Enter 确认")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.start_point = event.pos()
            self.end_point = event.pos()
            self.is_drawing = True
            self._done = False

    def mouseMoveEvent(self, event):
        if self.is_drawing:
            self.end_point = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.end_point = event.pos()
            self.is_drawing = False
            self._done = True
            self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
            rect = QRect(self.start_point, self.end_point).normalized()
            if rect.width() > 50 and rect.height() > 50:
                self.roi_selected.emit(rect.x(), rect.y(), rect.width(), rect.height())
                self.close()
        elif event.key() == Qt.Key.Key_Escape:
            self.roi_selected.emit(-1, -1, -1, -1)  # 取消信号
            self.close()
