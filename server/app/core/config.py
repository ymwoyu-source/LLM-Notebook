"""应用配置：全部可通过环境变量或 server/.env 覆盖。"""
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

# server/ 目录
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------- 应用 ----------
    APP_ENV: str = "dev"
    APP_VERSION: str = "1.0.0"
    SECRET_KEY: str = "change-me-please-use-a-long-random-string"
    DATABASE_URL: str = f"sqlite:///{DATA_DIR / 'llm_notebook.db'}"
    STATIC_DIR: str = str(BASE_DIR / "static")
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:8000,http://127.0.0.1:5173,http://127.0.0.1:8000"

    # ---------- 管理员初始化 ----------
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin12345"
    ADMIN_DISPLAY_NAME: str = "博主"

    # ---------- LLM ----------
    LLM_PROVIDER: str = "mock"  # mock | openai
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 4096
    LLM_TIMEOUT: int = 120

    # ---------- Jupyter 内核 ----------
    KERNEL_NAME: str = "python3"
    KERNEL_MAX_CONCURRENT: int = 3
    KERNEL_IDLE_TIMEOUT: int = 1800  # 秒
    KERNEL_EXEC_TIMEOUT: int = 120  # 秒
    KERNEL_START_TIMEOUT: int = 60  # 秒
    KERNEL_SAFE_MODE: bool = False
    KERNEL_MAX_OUTPUT_CHARS: int = 100_000

    # ---------- 站点 ----------
    SITE_TITLE: str = "LLM Notebook"
    SITE_DESCRIPTION: str = "用 AI 与可执行代码写作的个人博客"
    AUTHOR_NAME: str = "博主"
    AUTHOR_BIO: str = "一个喜欢把想法写成可执行文章的人。"
    AUTHOR_AVATAR: str = ""
    ALLOW_GUEST_EXEC: bool = False

    # ---------- JWT ----------
    ACCESS_TOKEN_EXPIRE_HOURS: int = 12

    @property
    def cors_origin_list(self) -> List[str]:
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
