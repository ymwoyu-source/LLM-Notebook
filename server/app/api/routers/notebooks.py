import asyncio
import json
from typing import Any, AsyncIterator, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import assert_guest_exec_allowed, get_db, optional_user, require_admin
from app.api.response import ok, page
from app.core.errors import AppError, ErrorCode, NotFoundError
from app.db.models import Notebook, Post, User
from app.schemas.notebook import (
    CellCreate,
    CellUpdate,
    ExecuteRequest,
    KernelStatus,
    MoveRequest,
    NotebookCreate,
    NotebookUpdate,
)
from app.services import notebook_service as nb
from app.services.kernel_manager import kernel_pool

router = APIRouter(tags=["notebooks"])


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def _with_heartbeat(agen: AsyncIterator[dict], interval: float = 15.0) -> AsyncIterator[dict]:
    """为事件流插入心跳，防止代理缓冲导致连接被断。"""
    while True:
        try:
            event = await asyncio.wait_for(agen.__anext__(), timeout=interval)
        except asyncio.TimeoutError:
            yield {"type": "heartbeat"}
            continue
        except StopAsyncIteration:
            break
        yield event


# --------------------------------------------------------------------- 查询
@router.get("/api/notebooks", response_model=dict)
def list_notebooks(
    page_no: int = Query(1, ge=1, alias="page"),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    query = db.query(Notebook).order_by(Notebook.updated_at.desc())
    total = query.count()
    items = query.offset((page_no - 1) * page_size).limit(page_size).all()
    return page(
        [
            {
                "id": n.id,
                "title": n.title,
                "kernel_name": n.kernel_name,
                "cell_count": nb.cell_count(n.content),
                "created_at": n.created_at,
                "updated_at": n.updated_at,
            }
            for n in items
        ],
        total,
        page_no,
        page_size,
    )


@router.get("/api/notebooks/{notebook_id}", response_model=dict)
def get_notebook(notebook_id: int, db: Session = Depends(get_db)):
    """公开读取：文章内嵌展示需要匿名可访问。"""
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    return ok(
        {
            "id": notebook.id,
            "title": notebook.title,
            "kernel_name": notebook.kernel_name,
            "content": nb.normalize_content(notebook.content),
            "created_at": notebook.created_at,
            "updated_at": notebook.updated_at,
        }
    )


@router.post("/api/notebooks", response_model=dict)
def create_notebook(payload: NotebookCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    content = nb.normalize_content(payload.content) if payload.content else nb.new_notebook_content()
    notebook = Notebook(title=payload.title, kernel_name=payload.kernel_name, content=content)
    db.add(notebook)
    db.commit()
    db.refresh(notebook)
    return ok({"id": notebook.id, "title": notebook.title, "content": notebook.content})


@router.patch("/api/notebooks/{notebook_id}", response_model=dict)
def update_notebook(
    notebook_id: int,
    payload: NotebookUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    if payload.title is not None:
        notebook.title = payload.title
    if payload.content is not None:
        notebook.content = nb.normalize_content(payload.content)
    db.commit()
    db.refresh(notebook)
    return ok({"id": notebook.id, "title": notebook.title, "content": notebook.content})


@router.delete("/api/notebooks/{notebook_id}", response_model=dict)
async def delete_notebook(notebook_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    await kernel_pool.shutdown(notebook_id)
    # 删除前清理指向该笔记本的文章引用，避免外键约束失败（兼容旧库）
    db.query(Post).filter(Post.notebook_id == notebook_id).update({Post.notebook_id: None}, synchronize_session=False)
    db.delete(notebook)
    db.commit()
    return ok({"deleted": True})


# --------------------------------------------------------------------- Cell 操作
@router.post("/api/notebooks/{notebook_id}/cells", response_model=dict)
def add_cell(
    notebook_id: int, payload: CellCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    notebook.content = nb.add_cell(notebook.content, payload.source, payload.cell_type, payload.index)
    db.commit()
    return ok({"content": nb.normalize_content(notebook.content)})


@router.patch("/api/notebooks/{notebook_id}/cells/{index}", response_model=dict)
def update_cell(
    notebook_id: int,
    index: int,
    payload: CellUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    try:
        notebook.content = nb.update_cell(notebook.content, index, payload.source, payload.cell_type)
    except IndexError as exc:
        raise AppError(ErrorCode.INVALID_PARAM, str(exc), 400) from exc
    db.commit()
    return ok({"content": nb.normalize_content(notebook.content)})


@router.delete("/api/notebooks/{notebook_id}/cells/{index}", response_model=dict)
def remove_cell(notebook_id: int, index: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    try:
        notebook.content = nb.delete_cell(notebook.content, index)
    except IndexError as exc:
        raise AppError(ErrorCode.INVALID_PARAM, str(exc), 400) from exc
    db.commit()
    return ok({"content": nb.normalize_content(notebook.content)})


@router.post("/api/notebooks/{notebook_id}/cells/{index}/move", response_model=dict)
def move_cell(
    notebook_id: int,
    index: int,
    payload: MoveRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    try:
        notebook.content = nb.move_cell(notebook.content, index, payload.direction)
    except IndexError as exc:
        raise AppError(ErrorCode.INVALID_PARAM, str(exc), 400) from exc
    db.commit()
    return ok({"content": nb.normalize_content(notebook.content)})


# --------------------------------------------------------------------- 执行
def _check_exec_permission(db: Session, user: Optional[User]) -> None:
    assert_guest_exec_allowed(db, user is not None)


def _save_result(db: Session, notebook_id: int, index: int, result: dict) -> None:
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        return
    try:
        notebook.content = nb.set_cell_result(
            notebook.content, index, result.get("outputs", []), result.get("execution_count")
        )
        db.commit()
    except Exception:  # noqa: BLE001 - 保存失败不影响执行结果返回
        db.rollback()


@router.post("/api/notebooks/{notebook_id}/execute", response_model=dict)
async def execute_cell(
    notebook_id: int,
    payload: ExecuteRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(optional_user),
):
    _check_exec_permission(db, current_user)
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    cells = nb.get_cells(notebook.content)
    if payload.index >= len(cells):
        raise AppError(ErrorCode.INVALID_PARAM, "cell 下标越界", 400)
    code = payload.source if payload.source is not None else cells[payload.index].get("source", "")

    result = await kernel_pool.execute(notebook_id, code, timeout=payload.timeout, kernel_name=notebook.kernel_name)
    result["index"] = payload.index
    if current_user is not None:
        _save_result(db, notebook_id, payload.index, result)
    return ok(result)


@router.post("/api/notebooks/{notebook_id}/execute/stream")
async def execute_cell_stream(
    notebook_id: int,
    payload: ExecuteRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(optional_user),
):
    """SSE 流式执行：实时推送 stdout / 图片 / 错误。"""
    _check_exec_permission(db, current_user)
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    cells = nb.get_cells(notebook.content)
    if payload.index >= len(cells):
        raise AppError(ErrorCode.INVALID_PARAM, "cell 下标越界", 400)
    code = payload.source if payload.source is not None else cells[payload.index].get("source", "")
    can_save = current_user is not None

    async def event_gen():
        yield _sse("start", {"index": payload.index, "code": code[:200]})
        async for event in _with_heartbeat(
            kernel_pool.execute_stream(notebook_id, code, timeout=payload.timeout, kernel_name=notebook.kernel_name)
        ):
            if await request.is_disconnected():
                await kernel_pool.interrupt(notebook_id)
                break
            kind = event.get("type")
            if kind == "heartbeat":
                yield ": ping\n\n"
            elif kind == "stream":
                yield _sse("output", event["output"])
            elif kind == "clear":
                yield _sse("clear", {})
            elif kind == "error":
                yield _sse("error", {"message": event.get("message", "执行失败"), "code": event.get("code")})
            elif kind == "result":
                result = event["result"]
                result["index"] = payload.index
                if can_save:
                    await asyncio.to_thread(_save_result, db, notebook_id, payload.index, result)
                yield _sse("done", result)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/api/notebooks/{notebook_id}/execute-all")
async def execute_all(
    notebook_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(optional_user),
):
    """顺序执行全部代码单元格。"""
    _check_exec_permission(db, current_user)
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    cells = nb.get_cells(notebook.content)
    can_save = current_user is not None

    async def event_gen():
        executed = 0
        for index, cell in enumerate(cells):
            if cell.get("cell_type") != "code":
                continue
            yield _sse("start", {"index": index})
            async for event in _with_heartbeat(
                kernel_pool.execute_stream(
                    notebook_id, cell.get("source", ""), kernel_name=notebook.kernel_name
                )
            ):
                if await request.is_disconnected():
                    await kernel_pool.interrupt(notebook_id)
                    return
                kind = event.get("type")
                if kind == "heartbeat":
                    yield ": ping\n\n"
                elif kind == "stream":
                    yield _sse("output", {"index": index, **event["output"]})
                elif kind == "error":
                    yield _sse("error", {"index": index, "message": event.get("message", "执行失败")})
                    break
                elif kind == "result":
                    result = event["result"]
                    result["index"] = index
                    if can_save:
                        await asyncio.to_thread(_save_result, db, notebook_id, index, result)
                    yield _sse("done", result)
                    if result.get("status") != "ok":
                        break
            executed += 1
        yield _sse("all_done", {"executed": executed})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


# --------------------------------------------------------------------- 内核管理
@router.get("/api/notebooks/{notebook_id}/kernel/status", response_model=dict)
def kernel_status(notebook_id: int):
    return ok(KernelStatus(**kernel_pool.status(notebook_id)).model_dump())


@router.post("/api/notebooks/{notebook_id}/kernel/restart", response_model=dict)
async def kernel_restart(
    notebook_id: int, db: Session = Depends(get_db), current_user: Optional[User] = Depends(optional_user)
):
    _check_exec_permission(db, current_user)
    session = await kernel_pool.restart(notebook_id)
    return ok({"notebook_id": notebook_id, "state": session.state})


@router.post("/api/notebooks/{notebook_id}/kernel/interrupt", response_model=dict)
async def kernel_interrupt(
    notebook_id: int, db: Session = Depends(get_db), current_user: Optional[User] = Depends(optional_user)
):
    _check_exec_permission(db, current_user)
    done = await kernel_pool.interrupt(notebook_id)
    return ok({"interrupted": done})


@router.delete("/api/notebooks/{notebook_id}/kernel", response_model=dict)
async def kernel_shutdown(
    notebook_id: int, db: Session = Depends(get_db), current_user: Optional[User] = Depends(optional_user)
):
    _check_exec_permission(db, current_user)
    done = await kernel_pool.shutdown(notebook_id)
    return ok({"shutdown": done})


@router.get("/api/notebooks/{notebook_id}/variables", response_model=dict)
async def kernel_variables(
    notebook_id: int, db: Session = Depends(get_db), current_user: Optional[User] = Depends(optional_user)
):
    _check_exec_permission(db, current_user)
    variables = await kernel_pool.variables(notebook_id)
    return ok(variables)


# --------------------------------------------------------------------- 转换
@router.post("/api/admin/notebooks/{notebook_id}/to-post", response_model=dict)
def notebook_to_post(
    notebook_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    """把 Notebook 转成一篇草稿文章。"""
    from app.utils.markdown import count_words, make_summary, reading_minutes
    from app.utils.slug import unique_slug

    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise NotFoundError("笔记本不存在")
    from app.db.models import Post, PostStatus

    content = nb.notebook_to_markdown(notebook.content, title="")
    from app.api.routers.posts import _slug_exists

    slug = unique_slug(notebook.title, lambda s: _slug_exists(db, s))
    post = Post(
        title=notebook.title,
        slug=slug,
        summary=make_summary(content),
        content_md=content,
        status=PostStatus.DRAFT,
        notebook_id=notebook.id,
        word_count=count_words(content),
        reading_minutes=reading_minutes(count_words(content)),
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return ok({"id": post.id, "slug": post.slug, "title": post.title})
