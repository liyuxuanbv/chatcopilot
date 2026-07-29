r"""
本地数据存储（SQLite）
所有数据保存在 D:\第一个agent\chatcopilot\data\chatcopilot.db
"""

import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

from config import config


class MemoryStore:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or config.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()

    def _connect(self):
        return sqlite3.connect(self.db_path, check_same_thread=False)

    def _init_tables(self):
        """初始化数据库表"""
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    peer_name TEXT NOT NULL,
                    platform TEXT DEFAULT 'unknown',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'active'
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
                );

                CREATE TABLE IF NOT EXISTS style_choices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    message_id INTEGER,
                    style_key TEXT NOT NULL,
                    suggested_text TEXT,
                    user_accepted BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
                );

                CREATE TABLE IF NOT EXISTS raw_ocr_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER,
                    ocr_text TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conversation_id);
                CREATE INDEX IF NOT EXISTS idx_msg_time ON messages(created_at);
            """)
            conn.commit()

    # ------------------ 会话操作 ------------------

    def create_conversation(self, peer_name: str, platform: str = "unknown") -> int:
        """创建新会话，返回 conversation_id"""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO conversations (peer_name, platform) VALUES (?, ?)",
                (peer_name, platform),
            )
            conn.commit()
            return cursor.lastrowid

    def get_active_conversation(self, peer_name: str) -> Optional[int]:
        """获取与某人的活跃会话ID"""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM conversations WHERE peer_name = ? AND status = 'active' ORDER BY updated_at DESC LIMIT 1",
                (peer_name,),
            ).fetchone()
            return row[0] if row else None

    def close_conversation(self, conversation_id: int) -> None:
        """标记会话结束"""
        with self._connect() as conn:
            conn.execute(
                "UPDATE conversations SET status = 'closed', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (conversation_id,),
            )
            conn.commit()

    def update_conversation_time(self, conversation_id: int) -> None:
        """更新会话最后活跃时间"""
        with self._connect() as conn:
            conn.execute(
                "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (conversation_id,),
            )
            conn.commit()

    # ------------------ 消息操作 ------------------

    def add_message(self, conversation_id: int, role: str, content: str) -> int:
        """添加一条消息，返回 message_id"""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)",
                (conversation_id, role, content),
            )
            conn.commit()
            self.update_conversation_time(conversation_id)
            return cursor.lastrowid

    def get_messages(self, conversation_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        """获取会话历史消息"""
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT role, content, created_at FROM messages WHERE conversation_id = ? ORDER BY created_at DESC LIMIT ?",
                (conversation_id, limit),
            ).fetchall()
            return [dict(row) for row in reversed(rows)]

    # ------------------ 风格选择记录 ------------------

    def log_style_choice(self, conversation_id: int, style_key: str, suggested_text: str, user_accepted: bool = False) -> None:
        """记录用户选择的风格和建议"""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO style_choices (conversation_id, style_key, suggested_text, user_accepted) VALUES (?, ?, ?, ?)",
                (conversation_id, style_key, suggested_text, int(user_accepted)),
            )
            conn.commit()

    # ------------------ OCR 原始缓存（可清理） ------------------

    def save_raw_ocr(self, conversation_id: int, ocr_text: str) -> None:
        """保存 OCR 原始结果（临时，可清理）"""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO raw_ocr_cache (conversation_id, ocr_text) VALUES (?, ?)",
                (conversation_id, ocr_text),
            )
            conn.commit()

    def clean_old_raw_ocr(self, days: int = 0) -> int:
        """清理 N 天前的 OCR 原始缓存，返回删除行数"""
        if days < 0:
            return 0
        cutoff = datetime.now() - timedelta(days=days)
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM raw_ocr_cache WHERE created_at < ?",
                (cutoff.isoformat(),),
            )
            conn.commit()
            return cursor.rowcount

    # ------------------ 数据导出（用于微调） ------------------

    def export_conversations(self, style_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """导出所有会话为 ShareGPT 格式"""
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row

            if style_filter:
                rows = conn.execute(
                    """
                    SELECT c.id, c.peer_name, m.role, m.content, s.style_key
                    FROM conversations c
                    JOIN messages m ON c.id = m.conversation_id
                    LEFT JOIN style_choices s ON c.id = s.conversation_id
                    WHERE s.style_key = ?
                    ORDER BY c.id, m.created_at
                    """,
                    (style_filter,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT c.id, c.peer_name, m.role, m.content
                    FROM conversations c
                    JOIN messages m ON c.id = m.conversation_id
                    ORDER BY c.id, m.created_at
                    """,
                ).fetchall()

            # 按会话分组
            convs = {}
            for row in rows:
                cid = row["id"]
                if cid not in convs:
                    convs[cid] = {"messages": []}
                convs[cid]["messages"].append({
                    "role": "user" if row["role"] != "assistant" else "assistant",
                    "content": row["content"],
                })

            return [{"conversation_id": k, **v} for k, v in convs.items()]


# 全局单例
memory_store = MemoryStore()
