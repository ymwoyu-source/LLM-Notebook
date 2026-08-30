from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CellCreate(BaseModel):
    cell_type: str = Field(default="code", pattern="^(code|markdown)$")
    source: str = ""
    index: Optional[int] = None  # 插入位置，None 表示追加


class CellUpdate(BaseModel):
    source: Optional[str] = None
    cell_type: Optional[str] = Field(default=None, pattern="^(code|markdown)$")


class MoveRequest(BaseModel):
    direction: str = Field(..., pattern="^(up|down)$")


class ExecuteRequest(BaseModel):
    index: int = Field(..., ge=0)
    source: Optional[str] = None  # 不传则使用已保存的 source
    timeout: Optional[int] = None


class OutputItem(BaseModel):
    output_type: str  # stream | execute_result | display_data | error
    name: str = ""  # stdout / stderr
    text: str = ""
    data: Dict[str, Any] = {}
    metadata: Dict[str, Any] = {}
    ename: str = ""
    evalue: str = ""
    traceback: List[str] = []
    execution_count: Optional[int] = None


class ExecuteResult(BaseModel):
    index: int
    status: str  # ok | error | timeout | aborted
    execution_count: Optional[int] = None
    outputs: List[OutputItem] = []
    duration_ms: int = 0
    error: str = ""
    truncated: bool = False


class KernelStatus(BaseModel):
    notebook_id: int
    state: str  # none | starting | idle | busy | dead
    kernel_id: str = ""
    last_used: Optional[datetime] = None
    execution_state: str = "unknown"
    active_sessions: int = 0
    max_sessions: int = 0


class VariableItem(BaseModel):
    name: str
    type: str = ""
    repr: str = ""


class NotebookOut(ORMModel):
    id: int
    title: str
    kernel_name: str
    content: Dict[str, Any] = {}
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class NotebookCreate(BaseModel):
    title: str = "未命名笔记本"
    kernel_name: str = "python3"
    content: Optional[Dict[str, Any]] = None


class NotebookUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[Dict[str, Any]] = None


class NotebookListItem(ORMModel):
    id: int
    title: str
    kernel_name: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    cell_count: int = 0
