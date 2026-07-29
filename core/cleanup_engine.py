"""自动清理引擎：会话结束后清理临时垃圾"""

import shutil
from pathlib import Path
from typing import List

from config import config
from core.memory_store import memory_store


class CleanupEngine:
    def __init__(self):
        self.temp_dir = config.TEMP_DIR

    def cleanup_session(self) -> None:
        """
        清理本次会话产生的临时垃圾
        保留：结构化对话、数据集、数据库
        删除：临时图片、OCR缓存、帧缓冲、原始API日志
        """
        # 1. 清理临时目录
        self._clean_temp_dir()

        # 2. 清理 OCR 原始缓存（根据配置）
        if config.KEEP_RAW_OCR_DAYS >= 0:
            deleted = memory_store.clean_old_raw_ocr(config.KEEP_RAW_OCR_DAYS)
            if deleted > 0:
                print(f"[Cleanup] 清理了 {deleted} 条 OCR 原始缓存")

        # 3. 清理过期的日志文件（保留30天）
        self._clean_old_logs(days=30)

        print("[Cleanup] 会话临时垃圾已清理，结构化数据保留")

    def _clean_temp_dir(self) -> None:
        """清空 data/temp/ 目录"""
        if not self.temp_dir.exists():
            return
        for item in self.temp_dir.iterdir():
            try:
                if item.is_file():
                    item.unlink()
                elif item.is_dir():
                    shutil.rmtree(item)
            except Exception as e:
                print(f"[Cleanup] 删除失败 {item}: {e}")

    def _clean_old_logs(self, days: int = 30) -> None:
        """清理过期日志"""
        from datetime import datetime, timedelta
        cutoff = datetime.now() - timedelta(days=days)
        log_dir = config.LOG_DIR
        if not log_dir.exists():
            return
        for item in log_dir.iterdir():
            try:
                if item.is_file() and datetime.fromtimestamp(item.stat().st_mtime) < cutoff:
                    item.unlink()
            except Exception:
                pass

    def startup_cleanup(self) -> None:
        """启动时兜底清理：处理上次异常退出的残留"""
        print("[Cleanup] 启动兜底清理...")
        self._clean_temp_dir()
        # 清理所有未关闭的会话（标记为异常结束）
        # 这里简化处理，实际可以查询数据库中 status='active' 但长时间未更新的会话

    def deep_clean(self) -> None:
        """一键深度清理：保留数据库，清空所有缓存和日志"""
        self._clean_temp_dir()
        memory_store.clean_old_raw_ocr(days=0)
        print("[Cleanup] 深度清理完成，数据库数据完整保留")
