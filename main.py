"""
ChatCopilot - 聊天回复助手 Agent
入口文件：启动 ROI 框选 → 持续监视 → OCR → LLM → 悬浮建议

用法:
    python main.py              # 正常启动
    python main.py --reset-roi  # 重新框选区域
    python main.py --debug      # 调试模式，显示更多日志
"""

import sys
import time
import signal
import traceback
from typing import Optional, List, Dict

from PyQt6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon
from PyQt6.QtCore import QTimer, Qt, QObject, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QShortcut, QKeySequence

from config import config
from core.screen_watcher import ScreenWatcher
from core.ocr_engine import OCREngine
from core.chat_parser import ChatParser
from core.prompt_engine import prompt_engine
from core.llm_client import LLMClient
from core.session_manager import SessionManager
from core.cleanup_engine import CleanupEngine
from core.memory_store import memory_store
from ui.calibration_widget import CalibrationWidget
from ui.overlay_window import OverlayWindow
from ui.tray_app import TrayApp


class ChatCopilot(QObject):
    """主控制器"""
    # 跨线程信号：后台线程 → 主线程 UI 更新
    suggestions_ready = pyqtSignal(list, str)

    def __init__(self):
        QObject.__init__(self)
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        # 核心模块
        self.watcher = ScreenWatcher()
        self.ocr = OCREngine()
        self.parser = ChatParser()
        self.llm = LLMClient()
        self.session = SessionManager()
        self.cleanup = CleanupEngine()

        # UI 模块
        self.overlay = OverlayWindow()
        self.tray = TrayApp()

        # 状态
        self.current_style = config.DEFAULT_STYLE
        self.is_paused = False
        self.roi_set = False

        # 启动时兜底清理
        self.cleanup.startup_cleanup()

    def run(self):
        """启动完整流程"""
        # 1. 先启动托盘（后台服务）
        self.tray.tray.show()

        # 2. 连接信号
        self._connect_signals()

        # 3. 显示 ROI 校准
        QTimer.singleShot(500, self._show_calibration)

        # 4. 注册快捷键
        self._register_shortcuts()

        # 5. 进入事件循环
        self.tray.app.exec()

    def _connect_signals(self):
        """连接各模块之间的信号和回调"""
        # 跨线程信号：后台线程生成建议 → 主线程更新 UI
        self.suggestions_ready.connect(self._update_overlay)

        # 托盘事件
        self.tray.on_style_changed = self._on_style_changed
        self.tray.on_pause_toggle = self._toggle_pause
        self.tray.on_cleanup = self.cleanup.deep_clean

        # 屏幕监视：检测到新内容 → OCR
        self.watcher.on_new_content = self._on_new_frame

        # 会话结束回调 → 自动清理
        self.session.on_session_end = self._on_session_ended

    def _register_shortcuts(self):
        """注册全局快捷键"""
        # 快捷键通过 Qt 的事件过滤器或直接在 main window 处理
        # 这里跳过，实际使用时通过托盘菜单操作
        print("[ChatCopilot] 使用托盘菜单操作，无需全局快捷键")

    def _show_calibration(self):
        """显示 ROI 框选界面"""
        print("[Calibration] 正在显示遮罩，请在全屏遮罩上用鼠标框选聊天消息区域...")
        print("[Calibration] 如果看不到遮罩，请先最小化/关闭终端窗口！")
        self.calib = CalibrationWidget()
        self.calib.roi_selected.connect(self._on_roi_selected)
        self.calib.showMaximized()

    def _on_roi_selected(self, left: int, top: int, width: int, height: int):
        """用户框选完成"""
        if left < 0:
            self.tray.tray.showMessage("ChatCopilot", "ROI 框选已取消", QSystemTrayIcon.MessageIcon.Information)
            return

        self.watcher.set_roi(left, top, width, height)
        self.roi_set = True

        # 获取窗口标题，推测聊天对象
        # 这里简化处理，用 "unknown" 作为默认
        peer_name = self._detect_peer_name()
        self.session.resume_or_start(peer_name)

        # 启动监视
        try:
            self.watcher.start()
            self.tray.tray.showMessage("ChatCopilot",
                                       f"已开始监视区域 ({width}x{height})\n对象: {peer_name}",
                                       QSystemTrayIcon.MessageIcon.Information)
            # 显示测试悬浮窗确认可见
            QTimer.singleShot(1000, lambda: self.overlay.show_suggestions(
                [{"length": "🎉 就绪", "text": "ChatCopilot 已启动！\n对方发消息时会自动生成回复建议。"}],
                "高情商"))
        except Exception as e:
            QMessageBox.critical(None, "错误", f"启动监视失败: {e}")

    def _detect_peer_name(self) -> str:
        """通过窗口标题推测聊天对象（简化版）"""
        try:
            import pygetwindow as gw
            windows = gw.getAllTitles()
            for title in windows:
                if title and ("微信" in title or "QQ" in title or "WeChat" in title):
                    # 提取聊天对象名（粗糙版）
                    return title.replace("微信", "").replace("QQ", "").strip()[:20] or "好友"
        except Exception:
            pass
        return "unknown"

    def _on_new_frame(self, frame):
        """新帧到达 → OCR → 解析 → 生成建议"""
        try:
            if not self.roi_set or self.is_paused:
                return

            # OCR 识别
            results = self.ocr.recognize(frame)
            if not results:
                return

            # 打印 OCR 结果（调试）
            texts = [r["text"] for r in results if r.get("text", "").strip()]
            if texts:
                print(f"[OCR] 识别到 {len(texts)} 条: {texts[:5]}...")

            roi_w = self.watcher.roi.get("width", 800)
            roi_h = self.watcher.roi.get("height", 600)

            # 解析对话
            messages = self.parser.parse(results, roi_w)
            new_msgs = self.parser.extract_new_messages(messages)

            if not new_msgs:
                return

            # 只关注对方的新消息，过滤掉自己的消息
            peer_msgs = [m for m in new_msgs if m.speaker == "对方"]
            if not peer_msgs:
                return

            # 记录新消息
            for msg in peer_msgs:
                self.session.record_message(msg.speaker, msg.text)
                print(f"[ChatCopilot] 新消息: {msg.speaker}: {msg.text[:40]}...")

            # 对方发了新消息 → 立即生成建议
            history = memory_store.get_messages(self.session.conversation_id or 0, limit=20)
            suggestions = self.llm.generate(history, self.current_style)
            style_name = prompt_engine.styles.get(self.current_style, {}).get("name", self.current_style)
            print(f"[ChatCopilot] 已生成 {len(suggestions)} 条 {style_name} 建议")
            for s in suggestions:
                print(f"  [{s.get('length', '')}] {s.get('text', '')}")

            # 发射信号→主线程自动更新悬浮窗（Qt 自动处理跨线程）
            self.suggestions_ready.emit(suggestions, style_name)

        except Exception as e:
            print(f"[ChatCopilot] 处理帧异常: {e}")
            traceback.print_exc()

    @pyqtSlot(list, str)
    def _update_overlay(self, suggestions, style_name):
        """主线程更新悬浮窗"""
        print(f"[Overlay] 收到 {len(suggestions)} 条建议，正在刷新...")
        self.overlay.show_suggestions(suggestions, style_name)
        self.overlay.show()
        self.overlay.raise_()
        self.overlay.activateWindow()
        print(f"[Overlay] 悬浮窗已刷新完成")

    def _on_style_changed(self, style_key: str):
        self.current_style = style_key

    def _toggle_pause(self):
        if self.is_paused:
            self.watcher.resume()
            self.is_paused = False
            self.tray.set_paused(False)
            self.tray.tray.showMessage("ChatCopilot", "已恢复监视")
        else:
            self.watcher.pause()
            self.is_paused = True
            self.tray.set_paused(True)
            self.tray.tray.showMessage("ChatCopilot", "已暂停监视")

    def _quick_copy(self, index: int):
        """快速复制第N条建议"""
        # 通过遍历 overlay 的子 widget 找到对应卡片
        for i in range(self.overlay.cards_layout.count()):
            item = self.overlay.cards_layout.itemAt(i)
            if item and item.widget() and i == index - 1:
                from ui.overlay_window import SuggestionCard
                if isinstance(item.widget(), SuggestionCard):
                    item.widget().copy_clicked.emit(item.widget().text)
                    break

    def _cycle_style(self):
        """循环切换风格"""
        styles = list(prompt_engine.styles.keys())
        try:
            idx = styles.index(self.current_style)
            next_idx = (idx + 1) % len(styles)
            new_style = styles[next_idx]
        except ValueError:
            new_style = styles[0]
        self._on_style_changed(new_style)
        name = prompt_engine.styles.get(new_style, {}).get("name", new_style)
        self.tray.tray.showMessage("ChatCopilot", f"已切换: {name}")

    def _on_session_ended(self):
        """会话结束自动清理"""
        if config.AUTO_CLEANUP:
            self.cleanup.cleanup_session()
        self.tray.tray.showMessage("ChatCopilot", "当前会话已结束，临时数据已清理")


if __name__ == "__main__":
    # 捕获 Ctrl+C 信号，允许终端停止
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    copilot = ChatCopilot()
    copilot.run()
