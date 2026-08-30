import asyncio
import json
import time
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db, optional_user, require_admin
from app.api.response import ok, page
from app.core.errors import ErrorCode, NotFoundError
from app.db.models import IdeaRun, IdeaStatus, Post, PostStatus, User
from app.schemas.idea import IdeaGenerateRequest, IdeaRefineRequest, IdeaRunOut, IdeaSaveRequest
from app.services import prompts
from app.services.llm_service import LLMService
from app.utils.markdown import count_words, make_summary, reading_minutes
from app.utils.slug import unique_slug

router = APIRouter(tags=["ideas"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _run_to_dict(run: IdeaRun) -> dict:
    return {
        "id": run.id,
        "idea": run.idea,
        "params": run.params or {},
        "status": run.status.value if hasattr(run.status, "value") else run.status,
        "title": run.title,
        "summary": run.summary,
        "tags": run.tags or [],
        "result_md": run.result_md,
        "model": run.model,
        "latency_ms": run.latency_ms,
        "error": run.error,
        "post_id": run.post_id,
        "created_at": run.created_at,
    }


# --------------------------------------------------------------------- 生成
@router.post("/api/ideas/generate")
async def generate_idea(
    payload: IdeaGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(optional_user),
):
    """基于 Idea 流式生成博客文章（SSE）。"""
    service = LLMService(db)
    params = payload.model_dump()
    run = IdeaRun(
        idea=payload.idea,
        params=params,
        status=IdeaStatus.STREAMING,
        model=str(service.get_config().get("model") or ""),
        user_id=current_user.id if current_user else None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    messages = [
        {"role": "system", "content": prompts.SYSTEM_PROMPT},
        {
            "role": "user",
            "content": prompts.build_user_prompt(
                idea=payload.idea,
                style=payload.style,
                length=payload.length,
                language=payload.language,
                with_code=payload.with_code,
                code_topic=payload.code_topic,
                extra=payload.extra,
            ),
        },
    ]

    async def event_gen():
        started = time.perf_counter()
        buffer: list[str] = []
        aborted = False
        error_message = ""
        yield _sse("meta", {"run_id": run.id, "model": run.model})
        try:
            async for chunk in service.stream_chat(
                messages,
                temperature=payload.temperature,
                model=payload.model,
            ):
                if await request.is_disconnected():
                    aborted = True
                    break
                buffer.append(chunk)
                yield _sse("delta", {"text": chunk})
        except asyncio.CancelledError:
            aborted = True
        except Exception as exc:  # noqa: BLE001
            error_message = str(exc)

        text = "".join(buffer)
        parsed = prompts.parse_generated(text) if text else {
            "title": "",
            "summary": "",
            "tags": [],
            "content_md": "",
        }
        run.result_md = parsed.get("content_md", "")
        run.title = parsed.get("title", "")
        run.summary = parsed.get("summary", "")
        run.tags = parsed.get("tags", [])
        run.latency_ms = int((time.perf_counter() - started) * 1000)
        if error_message:
            run.status = IdeaStatus.FAILED
            run.error = error_message
            yield _sse("error", {"message": error_message, "code": ErrorCode.LLM_CALL_FAILED})
        elif aborted:
            run.status = IdeaStatus.DONE
            yield _sse("done", {**parsed, "run_id": run.id, "aborted": True})
        else:
            run.status = IdeaStatus.DONE
            yield _sse("done", {**parsed, "run_id": run.id, "aborted": False})
        db.commit()

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


# --------------------------------------------------------------------- 二次改写
@router.post("/api/ideas/{run_id}/refine")
async def refine_idea(
    run_id: int,
    payload: IdeaRefineRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(optional_user),
):
    run = db.get(IdeaRun, run_id)
    if run is None:
        raise NotFoundError("生成记录不存在")
    service = LLMService(db)
    messages = prompts.build_refine_messages(payload.action, payload.content_md, payload.instruction, payload.language)

    async def event_gen():
        buffer: list[str] = []
        error_message = ""
        try:
            async for chunk in service.stream_chat(messages):
                if await request.is_disconnected():
                    break
                buffer.append(chunk)
                yield _sse("delta", {"text": chunk})
        except Exception as exc:  # noqa: BLE001
            error_message = str(exc)
        text = "".join(buffer)
        if error_message:
            yield _sse("error", {"message": error_message, "code": ErrorCode.LLM_CALL_FAILED})
        else:
            if payload.action == "retitle":
                run.title = text.strip().splitlines()[0] if text.strip() else run.title
            elif payload.action == "summary":
                run.summary = text.strip()
            elif payload.action == "tags":
                run.tags = [t.strip() for t in text.replace("，", ",").split(",") if t.strip()]
            elif payload.action == "continue":
                run.result_md = f"{run.result_md}\n\n{text.strip()}"
            else:
                run.result_md = text.strip()
            db.commit()
            yield _sse("done", {"text": text, "action": payload.action})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


# --------------------------------------------------------------------- 历史
@router.get("/api/ideas", response_model=dict)
def list_ideas(
    page_no: int = Query(1, ge=1, alias="page"),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    query = db.query(IdeaRun).order_by(IdeaRun.created_at.desc())
    total = query.count()
    items = query.offset((page_no - 1) * page_size).limit(page_size).all()
    return page([_run_to_dict(r) for r in items], total, page_no, page_size)


@router.get("/api/ideas/{run_id}", response_model=dict)
def get_idea(run_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    run = db.get(IdeaRun, run_id)
    if run is None:
        raise NotFoundError("生成记录不存在")
    return ok(_run_to_dict(run))


@router.delete("/api/ideas/{run_id}", response_model=dict)
def delete_idea(run_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    run = db.get(IdeaRun, run_id)
    if run is None:
        raise NotFoundError("生成记录不存在")
    db.delete(run)
    db.commit()
    return ok({"deleted": True})


@router.post("/api/ideas/{run_id}/save", response_model=dict)
def save_idea_as_post(
    run_id: int, payload: IdeaSaveRequest, db: Session = Depends(get_db), user: User = Depends(require_admin)
):
    """把生成结果落库为一篇文章。"""
    run = db.get(IdeaRun, run_id)
    if run is None:
        raise NotFoundError("生成记录不存在")
    from app.api.routers.posts import _slug_exists, sync_tags

    status = PostStatus.PUBLISHED if payload.status == "published" else PostStatus.DRAFT
    from datetime import datetime, timezone

    slug = unique_slug(payload.title, lambda s: _slug_exists(db, s))
    post = Post(
        title=payload.title,
        slug=slug,
        summary=payload.summary or make_summary(payload.content_md),
        content_md=payload.content_md,
        status=status,
        author_id=user.id,
        published_at=datetime.now(timezone.utc).replace(tzinfo=None) if status == PostStatus.PUBLISHED else None,
        word_count=count_words(payload.content_md),
        reading_minutes=reading_minutes(count_words(payload.content_md)),
    )
    db.add(post)
    db.flush()
    sync_tags(db, post, payload.tags)
    run.post_id = post.id
    run.title = payload.title
    run.summary = post.summary
    run.tags = payload.tags
    run.result_md = payload.content_md
    db.commit()
    db.refresh(post)
    return ok({"id": post.id, "slug": post.slug, "title": post.title, "status": post.status.value})
