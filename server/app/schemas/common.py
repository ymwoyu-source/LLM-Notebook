from typing import Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: Optional[Any] = None


class Page(BaseModel, Generic[T]):
    items: List[Any] = []
    total: int = 0
    page: int = 1
    page_size: int = 10


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
