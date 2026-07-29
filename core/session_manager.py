"""会话管理：检测聊天开始、进行中、结束"""

import time
from datetime import datetime, timedelta
from typing import Optional, Callable, List

from config import config
from core.memory_store import memory_store


class SessionManager:
    def __init__(self):
        self.conversation_id: Optional[int] = None
        self.peer_name: str = "unknown"
        self.last_message_time: float = time.time()
        self.is_active: bool = False
        self.on_session_end: Optional[Callable] = None
        self._pending_messages: List[dict] = []

    def start_session(self, peer_name: str) -> int:
        """开始新会话"""
        self.peer_name = peer_name
        self.conversation_id = memory_store.create_conversation(peer_name)
        self.last_message_time = time.time()
        self.is_active = True
        self._pending_messages = []
        return self.conversation_id

    def resume_or_start(self, peer_name: str) -> int:
        """尝试恢复与某人的会话，没有则新建"""
        existing = memory_store.get_active_conversation(peer_name)
        if existing:
            self.conversation_id = existing
            self.peer_name = peer_name
            self.is_active = True
            self.last_message_time = time.time()
            return existing
        return self.start_session(peer_name)

    def record_message(self, role: str, content: str) -> None:
        """记录一条消息到当前会话"""
        if not self.is_active or self.conversation_id is None:
            return
        memory_store.add_message(self.conversation_id, role, content)
        self.last_message_time = time.time()

    def check_timeout(self) -> bool:
        """检查是否超时，返回是否已结束"""
        if not self.is_active:
            return False
        timeout_sec = config.CLEANUP_TIMEOUT_MINUTES * 60
        if time.time() - self.last_message_time > timeout_sec:
            self.end_session()
            return True
        return False

    def end_session(self) -> None:
        """手动结束当前会话"""
        if self.conversation_id is not None:
            memory_store.close_conversation(self.conversation_id)
        self.is_active = False
        self.conversation_id = None
        if self.on_session_end:
            self.on_session_end()

    def switch_peer(self, new_peer_name: str) -> int:
        """切换到另一个聊天对象（结束当前，开启新会话）"""
        if self.is_active and self.peer_name != new_peer_name:
            self.end_session()
        return self.resume_or_start(new_peer_name)
