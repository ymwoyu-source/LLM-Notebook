"""通用 LLM 对话端点：供「AI 工作台」的聊天助手与常用功能使用，统一以 SSE 流式返回。"""
import asyncio
import json
import time
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.core.errors import ErrorCode
from app.db.models import User
from app.services.llm_service import LLMService

router = APIRouter(prefix="/api/llm", tags=["llm"])


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    system: Optional[str] = None
    temperature: Optional[float] = None
    model: Optional[str] = None
    max_tokens: Optional[int] = None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """多轮对话（流式）。事件：meta / delta / done / error。"""
    service = LLMService(db)
    messages: List[dict] = []
    if payload.system:
        messages.append({"role": "system", "content": payload.system})
    messages.extend({"role": m.role, "content": m.content} for m in payload.messages)

    async def event_gen():
        started = time.perf_counter()
        model = str(service.get_config().get("model") or "")
        yield _sse("meta", {"model": model})
        buffer: List[str] = []
        error_message = ""
        try:
            async for chunk in service.stream_chat(
                messages,
                temperature=payload.temperature,
                model=payload.model,
                max_tokens=payload.max_tokens,
            ):
                if await request.is_disconnected():
                    break
                buffer.append(chunk)
                yield _sse("delta", {"text": chunk})
        except asyncio.CancelledError:
            pass
        except Exception as exc:  # noqa: BLE001
            error_message = str(exc)
        text = "".join(buffer)
        if error_message:
            yield _sse("error", {"message": error_message, "code": ErrorCode.LLM_CALL_FAILED})
        else:
            yield _sse(
                "done",
                {"text": text, "model": model, "latency_ms": int((time.perf_counter() - started) * 1000)},
            )

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
