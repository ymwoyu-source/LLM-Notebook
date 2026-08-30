from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.db.models import IdeaStatus
from app.schemas.common import ORMModel


class IdeaGenerateRequest(BaseModel):
    idea: str = Field(..., min_length=1, max_length=4000)
    style: str = "tech"  # tech | popular | tutorial | essay
    length: str = "standard"  # short | standard | long
    language: str = "zh"  # zh | en
    with_code: bool = True
    code_topic: str = ""
    extra: str = ""
    temperature: Optional[float] = Field(default=None, ge=0, le=2)
    model: Optional[str] = None


class IdeaRefineRequest(BaseModel):
    content_md: str = Field(..., min_length=1)
    action: str = Field(
        default="polish",
        pattern="^(polish|expand|shorten|continue|retitle|summary|tags|translate)$",
    )
    instruction: str = ""
    language: str = "zh"


class IdeaRunOut(ORMModel):
    id: int
    idea: str
    params: Dict[str, Any] = {}
    status: IdeaStatus
    title: str = ""
    summary: str = ""
    tags: List[str] = []
    result_md: str = ""
    model: str = ""
    latency_ms: int = 0
    error: str = ""
    post_id: Optional[int] = None
    created_at: Optional[datetime] = None


class IdeaSaveRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    summary: str = ""
    content_md: str = ""
    tags: List[str] = []
    status: str = "draft"  # draft | published
