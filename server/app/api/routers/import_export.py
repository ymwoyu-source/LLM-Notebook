import json
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.api.response import ok
from app.core.errors import AppError, ErrorCode
from app.db.models import Notebook, Post, PostStatus, User
from app.services import export_service, notebook_service
from app.utils.markdown import count_words, make_summary, reading_minutes
from app.utils.slug import unique_slug

router = APIRouter(prefix="/api", tags=["import-export"])


@router.post("/import/markdown", response_model=dict)
async def import_markdown(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    if not (file.filename or "").lower().endswith((".md", ".markdown", ".txt")):
        raise AppError(ErrorCode.INVALID_PARAM, "只支持 Markdown 文件", 400)
    text = (await file.read()).decode("utf-8", errors="ignore")
    from app.api.routers.posts import _slug_exists, sync_tags

    data = export_service.parse_markdown_file(text)
    from datetime import datetime, timezone

    status = PostStatus(data["status"]) if data["status"] in ("draft", "published", "archived") else PostStatus.DRAFT
    post = Post(
        title=data["title"],
        slug=unique_slug(data["slug"] or data["title"], lambda s: _slug_exists(db, s)),
        summary=data["summary"] or make_summary(data["content_md"]),
        content_md=data["content_md"],
        cover_url=data["cover_url"],
        status=status,
        author_id=user.id,
        published_at=datetime.now(timezone.utc).replace(tzinfo=None) if status == PostStatus.PUBLISHED else None,
        word_count=count_words(data["content_md"]),
        reading_minutes=reading_minutes(count_words(data["content_md"])),
    )
    db.add(post)
    db.flush()
    sync_tags(db, post, data["tag_names"])
    db.commit()
    db.refresh(post)
    return ok({"id": post.id, "slug": post.slug, "title": post.title})


@router.post("/import/notebook", response_model=dict)
async def import_notebook(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    if not (file.filename or "").lower().endswith(".ipynb"):
        raise AppError(ErrorCode.INVALID_PARAM, "只支持 .ipynb 文件", 400)
    text = (await file.read()).decode("utf-8", errors="ignore")
    try:
        data = export_service.parse_ipynb_file(text)
    except Exception as exc:  # noqa: BLE001
        raise AppError(ErrorCode.INVALID_PARAM, f"解析失败：{exc}", 400) from exc
    notebook = Notebook(
        title=data["title"],
        content=data.get("notebook_content") or notebook_service.new_notebook_content(),
    )
    db.add(notebook)
    db.commit()
    db.refresh(notebook)
    return ok({"id": notebook.id, "title": notebook.title})


@router.get("/export/post/{post_id}.md")
def export_post_markdown(post_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    post = db.get(Post, post_id)
    if post is None:
        raise AppError(ErrorCode.NOT_FOUND, "文章不存在", 404)
    content = export_service.post_to_markdown(post)
    filename = f"{post.slug or post.id}.md"
    disp = 'attachment; filename="post-%s.md"; filename*=UTF-8\'\'%s' % (post.id, quote(filename))
    return Response(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": disp},
    )


@router.get("/export/notebook/{notebook_id}.ipynb")
def export_notebook(notebook_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise AppError(ErrorCode.NOT_FOUND, "笔记本不存在", 404)
    content = export_service.notebook_to_ipynb(notebook.content, notebook.title)
    filename = f"{notebook.id}.ipynb"
    disp = 'attachment; filename="%s"; filename*=UTF-8\'\'%s' % (filename, quote(filename))
    return Response(
        content=content,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": disp},
    )


@router.get("/export/site.zip")
def export_site(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    posts = db.query(Post).order_by(Post.published_at.desc()).all()
    data = export_service.build_site_zip(posts)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="site.zip"'},
    )
