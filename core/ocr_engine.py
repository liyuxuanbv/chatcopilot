"""OCR 引擎：基于 RapidOCR（纯 CPU，轻量，中文好）"""

import numpy as np
from typing import List, Dict, Any

from rapidocr_onnxruntime import RapidOCR


class OCREngine:
    def __init__(self):
        # 使用 RapidOCR，首次运行会自动下载模型到本地缓存
        self.engine = RapidOCR()

    def recognize(self, image: np.ndarray) -> List[Dict[str, Any]]:
        """
        识别图片中的文字
        :param image: numpy array (BGR or RGB)
        :return: [{"text": "...", "box": [[x1,y1],[x2,y2],[x3,y3],[x4,y4]], "score": 0.98}, ...]
        """
        result, _ = self.engine(image)
        if not result:
            return []

        outputs = []
        for item in result:
            # RapidOCR 返回格式: [box, text, score]
            box, text, score = item
            outputs.append({
                "text": text.strip(),
                "box": box,
                "score": float(score),
            })
        return outputs

    def recognize_region(self, image: np.ndarray, x: int, y: int, w: int, h: int) -> List[Dict[str, Any]]:
        """仅识别指定区域"""
        if image is None or image.size == 0:
            return []
        roi = image[y:y+h, x:x+w]
        results = self.recognize(roi)
        # 将坐标偏移回全局
        for r in results:
            r["box"] = [[p[0] + x, p[1] + y] for p in r["box"]]
        return results
