"""数据集导出器：将聊天记录导出为微调格式"""

import json
import csv
from pathlib import Path
from typing import List, Dict, Any, Optional

from config import config
from core.memory_store import memory_store
from core.privacy_guard import desensitize


class DatasetExporter:
    def __init__(self):
        self.output_dir = config.DATASET_DIR

    def export_sharegpt(self, style_filter: Optional[str] = None, filename: Optional[str] = None) -> Path:
        """
        导出为 ShareGPT 格式（最通用）
        [{"messages": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}]
        """
        conversations = memory_store.export_conversations(style_filter)
        if not filename:
            filename = f"dataset_sharegpt_{style_filter or 'all'}.jsonl"
        output_path = self.output_dir / filename

        with open(output_path, "w", encoding="utf-8") as f:
            for conv in conversations:
                # 脱敏处理
                for msg in conv.get("messages", []):
                    msg["content"] = desensitize(msg["content"])
                f.write(json.dumps(conv, ensure_ascii=False) + "\n")

        return output_path

    def export_alpaca(self, style_filter: Optional[str] = None, filename: Optional[str] = None) -> Path:
        """
        导出为 Alpaca 格式
        [{"instruction": "...", "input": "...", "output": "..."}]
        """
        conversations = memory_store.export_conversations(style_filter)
        if not filename:
            filename = f"dataset_alpaca_{style_filter or 'all'}.jsonl"
        output_path = self.output_dir / filename

        with open(output_path, "w", encoding="utf-8") as f:
            for conv in conversations:
                messages = conv.get("messages", [])
                # 将对话转为 instruction/input/output 格式
                for i in range(1, len(messages)):
                    if messages[i]["role"] == "assistant":
                        item = {
                            "instruction": f"根据以下对话生成{style_filter or '合适'}的回复",
                            "input": desensitize("\n".join([m["content"] for m in messages[:i]])),
                            "output": desensitize(messages[i]["content"]),
                        }
                        f.write(json.dumps(item, ensure_ascii=False) + "\n")

        return output_path

    def export_csv(self, style_filter: Optional[str] = None, filename: Optional[str] = None) -> Path:
        """导出为 CSV 格式，便于人工审查"""
        conversations = memory_store.export_conversations(style_filter)
        if not filename:
            filename = f"dataset_{style_filter or 'all'}.csv"
        output_path = self.output_dir / filename

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["conversation_id", "role", "content"])
            for conv in conversations:
                for msg in conv.get("messages", []):
                    writer.writerow([
                        conv.get("conversation_id", ""),
                        msg.get("role", ""),
                        desensitize(msg.get("content", "")),
                    ])

        return output_path

    def list_exports(self) -> List[Path]:
        """列出已导出的数据集文件"""
        return sorted(self.output_dir.iterdir())
