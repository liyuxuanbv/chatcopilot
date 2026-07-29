"""
ChatCopilot 配置管理
所有路径默认指向 D:\第一个agent\chatcopilot，避免写入 C 盘系统目录
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ------------------ 路径配置（强制 D 盘） ------------------
    PROJECT_ROOT: Path = Field(
        default=Path("D:/第一个agent/chatcopilot"),
        description="项目根目录，所有数据落盘于此",
    )

    @property
    def DATA_DIR(self) -> Path:
        return self.PROJECT_ROOT / "data"

    @property
    def TEMP_DIR(self) -> Path:
        path = self.DATA_DIR / "temp"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def DATASET_DIR(self) -> Path:
        path = self.DATA_DIR / "datasets"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def LOG_DIR(self) -> Path:
        path = self.DATA_DIR / "logs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def STYLES_DIR(self) -> Path:
        path = self.PROJECT_ROOT / "styles"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def DB_PATH(self) -> Path:
        return self.DATA_DIR / "chatcopilot.db"

    # ------------------ LLM 配置 ------------------
    LLM_PROVIDER: str = Field(default="deepseek", description="LLM供应商")
    LLM_MODEL: str = Field(default="deepseek-chat", description="模型名称")
    LLM_API_KEY: str = Field(default="", description="API Key")
    LLM_BASE_URL: str = Field(default="", description="自定义Base URL")

    # ------------------ 清理配置 ------------------
    AUTO_CLEANUP: bool = Field(default=True)
    CLEANUP_TRIGGER: str = Field(default="timeout")
    CLEANUP_TIMEOUT_MINUTES: int = Field(default=5)
    KEEP_RAW_OCR_DAYS: int = Field(default=0)

    # ------------------ 监视配置 ------------------
    WATCH_FPS: float = Field(default=3.0)
    PAUSE_ON_WINDOW_LOST: bool = Field(default=True)

    # ------------------ 风格配置 ------------------
    DEFAULT_STYLE: str = Field(default="high_eq", description="默认回复风格")

    def ensure_dirs(self) -> None:
        """确保所有目录存在"""
        _ = self.TEMP_DIR
        _ = self.DATASET_DIR
        _ = self.LOG_DIR
        _ = self.STYLES_DIR
        self.DATA_DIR.mkdir(parents=True, exist_ok=True)


# 全局单例
config = Config()
config.ensure_dirs()
