from typing import Optional

from pydantic import BaseModel, Field


class LLMSettings(BaseModel):
    provider: str = "mock"  # mock | openai
    base_url: str = ""
    api_key: str = ""  # 写入时生效；读取时脱敏
    model: str = ""
    temperature: float = 0.7
    max_tokens: int = 4096
    timeout: int = 120


class KernelSettings(BaseModel):
    kernel_name: str = "python3"
    max_concurrent: int = 3
    idle_timeout: int = 1800
    exec_timeout: int = 120
    safe_mode: bool = False
    max_output_chars: int = 100_000


class SiteSettings(BaseModel):
    site_title: str = ""
    site_description: str = ""
    author_name: str = ""
    author_bio: str = ""
    author_avatar: str = ""
    allow_guest_exec: bool = False


class SettingsOut(BaseModel):
    site: SiteSettings
    llm: LLMSettings
    kernel: KernelSettings
    llm_configured: bool = False


class SettingsUpdate(BaseModel):
    site: Optional[SiteSettings] = None
    llm: Optional[LLMSettings] = None
    kernel: Optional[KernelSettings] = None


class TestLLMRequest(BaseModel):
    provider: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    prompt: str = Field(default="用一句话介绍你自己。", max_length=500)
