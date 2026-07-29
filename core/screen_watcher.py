"""
ROI 框定与持续屏幕监视（"眼睛"模式）
使用 mss + OpenCV 实现高性能帧间差异检测，仅对框定区域运作
"""

import time
import threading
from typing import Optional, Callable, Tuple

import numpy as np
import mss
import cv2

from config import config


class ScreenWatcher:
    def __init__(self):
        self.sct = mss.mss()
        self.roi: Optional[dict] = None
        self.last_frame: Optional[np.ndarray] = None
        self.is_watching: bool = False
        self.is_paused: bool = False
        self.watch_thread: Optional[threading.Thread] = None
        self.fps = config.WATCH_FPS
        self._interval = 1.0 / self.fps if self.fps > 0 else 0.33

        # 回调
        self.on_new_content: Optional[Callable] = None  # 检测到新内容时调用
        self.on_error: Optional[Callable] = None

        # 变化检测阈值
        self.change_threshold: float = 0.05  # 5% 像素变化即触发

    def set_roi(self, left: int, top: int, width: int, height: int) -> None:
        """设置监视区域（像素坐标）"""
        self.roi = {
            "left": left,
            "top": top,
            "width": width,
            "height": height,
        }
        # 重置上一帧，确保下帧被完整处理
        self.last_frame = None

    def has_roi(self) -> bool:
        return self.roi is not None and self.roi["width"] > 0 and self.roi["height"] > 0

    def start(self) -> None:
        """启动监视循环（后台线程）"""
        if not self.has_roi():
            raise ValueError("请先设置 ROI 区域")
        if self.is_watching:
            return
        self.is_watching = True
        self.is_paused = False
        self.watch_thread = threading.Thread(target=self._watch_loop, daemon=True)
        self.watch_thread.start()

    def stop(self) -> None:
        """停止监视"""
        self.is_watching = False
        self.is_paused = False
        if self.watch_thread:
            self.watch_thread.join(timeout=2.0)
            self.watch_thread = None

    def pause(self) -> None:
        self.is_paused = True

    def resume(self) -> None:
        self.is_paused = False

    def _watch_loop(self) -> None:
        """后台监视主循环"""
        while self.is_watching:
            if self.is_paused:
                time.sleep(0.5)
                continue

            try:
                self._tick()
            except Exception as e:
                if self.on_error:
                    self.on_error(str(e))

            time.sleep(self._interval)

    def _tick(self) -> None:
        """单次监视"""
        if self.roi is None:
            return

        # 捕获 ROI 区域（仅在内存中，不写磁盘）
        frame = np.array(self.sct.grab(self.roi))
        # mss 返回 BGRA，转 BGR
        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

        if self.last_frame is None:
            self.last_frame = frame
            return

        # 帧间差分检测变化
        if self._has_changed(self.last_frame, frame):
            print(f"[Watcher] 检测到画面变化")
            if self.on_new_content:
                self.on_new_content(frame)

        self.last_frame = frame

    def _has_changed(self, prev: np.ndarray, curr: np.ndarray) -> bool:
        """检测两帧之间是否有显著变化"""
        # 转灰度
        prev_gray = cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY)
        curr_gray = cv2.cvtColor(curr, cv2.COLOR_BGR2GRAY)

        # 计算差异
        diff = cv2.absdiff(prev_gray, curr_gray)
        _, thresh = cv2.threshold(diff, 30, 255, cv2.THRESH_BINARY)

        changed_pixels = np.count_nonzero(thresh)
        total_pixels = thresh.size
        change_ratio = changed_pixels / total_pixels

        return change_ratio > self.change_threshold

    def capture_current(self) -> Optional[np.ndarray]:
        """捕获当前 ROI 的一帧（同步调用，用于调试或手动触发）"""
        if self.roi is None:
            return None
        frame = np.array(self.sct.grab(self.roi))
        return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
