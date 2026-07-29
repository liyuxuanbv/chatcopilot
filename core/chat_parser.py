"""
对话结构化解析器
基于 OCR 结果的坐标，区分发言人和消息气泡
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class ChatMessage:
    speaker: str = "unknown"   # "对方" or "自己"
    text: str = ""
    timestamp: Optional[str] = None
    y_center: float = 0.0      # 用于排序


class ChatParser:
    def __init__(self):
        self.last_parsed: List[ChatMessage] = []

    def parse(self, ocr_results: List[Dict[str, Any]], roi_width: int) -> List[ChatMessage]:
        """
        解析 OCR 结果为结构化对话
        :param ocr_results: OCREngine 的输出
        :param roi_width: ROI 区域宽度，用于判断左右对齐
        :return: 按时间排序的消息列表
        """
        messages = []
        threshold_x = roi_width * 0.4  # 40% 宽度作为左右分界线

        for item in ocr_results:
            text = item.get("text", "").strip()
            if not text or len(text) < 2:
                continue

            box = item.get("box", [])
            if not box:
                continue

            # 计算文字块的中心 X 和 Y
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            center_x = sum(xs) / len(xs)
            center_y = sum(ys) / len(ys)

            # 简单判断：靠左=对方，靠右=自己
            speaker = "对方" if center_x < threshold_x else "自己"

            # 过滤掉时间戳（通常很短且居中）
            if len(text) <= 8 and (":" in text or "/" in text or "-" in text):
                continue

            messages.append(ChatMessage(
                speaker=speaker,
                text=text,
                y_center=center_y,
            ))

        # 按 Y 坐标从上到下排序（时间顺序）
        messages.sort(key=lambda m: m.y_center)
        return messages

    def extract_new_messages(self, current: List[ChatMessage]) -> List[ChatMessage]:
        """
        与上一次解析结果对比，提取新增消息
        """
        if not self.last_parsed:
            self.last_parsed = current
            return current

        last_texts = {m.text for m in self.last_parsed}
        new_msgs = [m for m in current if m.text not in last_texts]

        self.last_parsed = current
        return new_msgs

    def to_history_format(self, messages: List[ChatMessage]) -> List[Dict[str, str]]:
        """转换为 LLM 可用的历史格式"""
        return [{"speaker": m.speaker, "text": m.text} for m in messages]

    def detect_input_focus(self, ocr_results: List[Dict[str, Any]], roi_height: int) -> bool:
        """
        简单启发式：检测 ROI 底部是否有输入框相关的提示文字
        （如"发送消息"、"输入文字"等）
        """
        hints = ["发送消息", "输入", "say something", "按住说话", "按住 说话"]
        for item in ocr_results:
            text = item.get("text", "")
            box = item.get("box", [])
            if not box:
                continue
            ys = [p[1] for p in box]
            avg_y = sum(ys) / len(ys)
            # 位于 ROI 底部 20% 区域
            if avg_y > roi_height * 0.8:
                for hint in hints:
                    if hint in text:
                        return True
        return False
