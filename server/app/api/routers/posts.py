from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_db, optional_user, require_admin
from app.api.response import ok, page
from app.core.errors import AppError, ErrorCode, NotFoundError
from app.db.models import Category, IdeaRun, IdeaStatus, Notebook, Post, PostStatus, Tag, User, post_tags
from app.schemas.post import (
    ArchiveItem,
    BatchAction,
    CategoryCreate,
    OverviewStats,
    PostCreate,
    PostDetail,
    PostListItem,
    PostUpdate,
    TagCreate,
)
from app.utils.markdown import count_words, make_summary, reading_minutes
from app.utils.slug import unique_slug

router = APIRouter(tags=["posts"])


# --------------------------------------------------------------------- 工具
def post_to_dict(post: Post, with_content: bool = False, db: Optional[Session] = None) -> dict:
    data = {
        "id": post.id,
        "title": post.title,
        "slug": post.slug,
        "summary": post.summary,
        "cover_url": post.cover_url,
        "status": post.status.value if hasattr(post.status, "value") else post.status,
        "is_pinned": post.is_pinned,
        "view_count": post.view_count,
        "word_count": post.word_count,
        "reading_minutes": post.reading_minutes,
        "published_at": post.published_at,
        "created_at": post.created_at,
        "updated_at": post.updated_at,
        "category_id": post.category_id,
        "notebook_id": post.notebook_id,
        "tags": [{"id": t.id, "name": t.name, "slug": t.slug, "color": t.color} for t in (post.tags or [])],
        "author_name": post.author.display_name if post.author else "",
        "category": (
            {"id": post.category.id, "name": post.category.name, "slug": post.category.slug,
             "description": post.category.description}
            if post.category
            else None
        ),
    }
    if with_content:
        data["content_md"] = post.content_md
    return data


def sync_tags(db: Session, post: Post, tag_names: Optional[List[str]]) -> None:
    if tag_names is None:
        return
    tags: List[Tag] = []
    for name in tag_names:
        name = (name or "").strip()
        if not name:
            continue
        tag = db.query(Tag).filter(Tag.name == name).first()
        if tag is None:
            from app.utils.slug import slugify

            base = slugify(name) or f"tag-{len(tags) + 1}"
            slug = base
            idx = 2
            while db.query(Tag).filter(Tag.slug == slug).first() is not None:
                slug = f"{base}-{idx}"
                idx += 1
            tag = Tag(name=name, slug=slug)
            db.add(tag)
            db.flush()
        tags.append(tag)
    post.tags = tags


def apply_post_fields(db: Session, post: Post, payload: dict) -> None:
    for field in ("title", "summary", "content_md", "cover_url", "is_pinned", "category_id", "notebook_id"):
        if field in payload and payload[field] is not None:
            setattr(post, field, payload[field])
    if "status" in payload and payload["status"] is not None:
        new_status = payload["status"]
        if isinstance(new_status, str):
            new_status = PostStatus(new_status)
        if new_status == PostStatus.PUBLISHED and post.published_at is None:
            post.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
        post.status = new_status
    if "slug" in payload and payload["slug"]:
        post.slug = payload["slug"]
    if "tag_names" in payload:
        sync_tags(db, post, payload["tag_names"])
    # 重新统计
    if "content_md" in payload or "title" in payload:
        post.word_count = count_words(post.content_md)
        post.reading_minutes = reading_minutes(post.word_count)
        if not post.summary:
            post.summary = make_summary(post.content_md)


def _slug_exists(db: Session, slug: str, exclude_id: Optional[int] = None) -> bool:
    query = db.query(Post).filter(Post.slug == slug)
    if exclude_id:
        query = query.filter(Post.id != exclude_id)
    return db.query(query.exists()).scalar()


def _detach_post_references(db: Session, post_id: int) -> None:
    """删除文章前，清理指向它的引用（idea_runs.post_id），避免外键约束失败。

    兼容已存在的旧库（其外键未声明 ondelete）。
    """
    db.query(IdeaRun).filter(IdeaRun.post_id == post_id).update({IdeaRun.post_id: None}, synchronize_session=False)


# --------------------------------------------------------------------- 公开接口
@router.get("/api/posts", response_model=dict)
def list_posts(
    page_no: int = Query(1, ge=1, alias="page"),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = Query(None, pattern="^(draft|published|archived)$"),
    tag: Optional[str] = None,
    category: Optional[str] = None,
    q: Optional[str] = None,
    sort: str = Query("published_at", pattern="^(published_at|created_at|view_count|title)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(optional_user),
):
    query = db.query(Post)
    target_status = PostStatus(status) if status else None
    if current_user is None:
        query = query.filter(Post.status == PostStatus.PUBLISHED)
    elif target_status:
        query = query.filter(Post.status == target_status)

    if tag:
        # 前端标签页传的是标签名，兼容按 name 或 slug 查询（name 可能含大写/空格，slug 恒为小写）
        query = query.filter(Post.tags.any(or_(Tag.slug == tag, Tag.name == tag)))
    if category:
        query = query.filter(Post.category.has(Category.slug == category))
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Post.title.like(like), Post.summary.like(like), Post.content_md.like(like)))

    column = {
        "published_at": Post.published_at,
        "created_at": Post.created_at,
        "view_count": Post.view_count,
        "title": Post.title,
    }[sort]
    query = query.order_by(column.desc() if order == "desc" else column.asc())
    query = query.order_by(Post.is_pinned.desc())

    total = query.count()
    items = query.offset((page_no - 1) * page_size).limit(page_size).all()
    return page([post_to_dict(p) for p in items], total, page_no, page_size)


@router.get("/api/posts/{slug}", response_model=dict)
def get_post(slug: str, db: Session = Depends(get_db), current_user: Optional[User] = Depends(optional_user)):
    post = db.query(Post).filter(Post.slug == slug).first()
    if post is None:
        raise NotFoundError("文章不存在")
    if post.status != PostStatus.PUBLISHED and current_user is None:
        raise NotFoundError("文章不存在或未发布")

    post.view_count = (post.view_count or 0) + 1
    db.commit()
    db.refresh(post)

    data = post_to_dict(post, with_content=True)
    # 上一篇 / 下一篇（按发布时间）
    base = db.query(Post).filter(Post.status == PostStatus.PUBLISHED)
    prev_post = (
        base.filter(Post.published_at < (post.published_at or post.created_at))
        .order_by(Post.published_at.desc())
        .first()
    )
    next_post = (
        base.filter(Post.published_at > (post.published_at or post.created_at))
        .order_by(Post.published_at.asc())
        .first()
    )
    data["prev_post"] = (
        {"title": prev_post.title, "slug": prev_post.slug} if prev_post else None
    )
    data["next_post"] = (
        {"title": next_post.title, "slug": next_post.slug} if next_post else None
    )
    return ok(data)


@router.get("/api/search", response_model=dict)
def search(
    q: str = Query("", max_length=100),
    page_no: int = Query(1, ge=1, alias="page"),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    if not q.strip():
        return page([], 0, page_no, page_size)
    like = f"%{q}%"
    query = (
        db.query(Post)
        .filter(Post.status == PostStatus.PUBLISHED)
        .filter(or_(Post.title.like(like), Post.summary.like(like), Post.content_md.like(like)))
        .order_by(Post.published_at.desc())
    )
    total = query.count()
    items = query.offset((page_no - 1) * page_size).limit(page_size).all()
    return page([post_to_dict(p) for p in items], total, page_no, page_size)


@router.get("/api/archive", response_model=dict)
def archive(db: Session = Depends(get_db)):
    rows = (
        db.query(
            func.strftime("%Y", Post.published_at).label("year"),
            func.strftime("%m", Post.published_at).label("month"),
            func.count(Post.id).label("count"),
        )
        .filter(Post.status == PostStatus.PUBLISHED, Post.published_at.isnot(None))
        .group_by("year", "month")
        .order_by(func.strftime("%Y", Post.published_at).desc(), func.strftime("%m", Post.published_at).desc())
        .all()
    )
    items = [ArchiveItem(year=int(r.year), month=int(r.month), count=int(r.count)).model_dump() for r in rows]
    return ok(items)


# --------------------------------------------------------------------- 标签与分类
@router.get("/api/tags", response_model=dict)
def list_tags(db: Session = Depends(get_db)):
    rows = db.query(Tag).order_by(Tag.name).all()
    result = []
    for tag in rows:
        count = (
            db.query(func.count(post_tags.c.post_id))
            .join(Post, Post.id == post_tags.c.post_id)
            .filter(post_tags.c.tag_id == tag.id, Post.status == PostStatus.PUBLISHED)
            .scalar()
            or 0
        )
        result.append({"id": tag.id, "name": tag.name, "slug": tag.slug, "color": tag.color, "count": count})
    return ok(result)


@router.get("/api/categories", response_model=dict)
def list_categories(db: Session = Depends(get_db)):
    rows = db.query(Category).order_by(Category.name).all()
    result = [
        {
            "id": c.id,
            "name": c.name,
            "slug": c.slug,
            "description": c.description,
            "count": db.query(func.count(Post.id))
            .filter(Post.category_id == c.id, Post.status == PostStatus.PUBLISHED)
            .scalar()
            or 0,
        }
        for c in rows
    ]
    return ok(result)


@router.post("/api/admin/tags", response_model=dict)
def create_tag(payload: TagCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    if db.query(Tag).filter(Tag.name == payload.name).first():
        raise AppError(ErrorCode.ALREADY_EXISTS, "标签已存在", 409)
    from app.utils.slug import slugify

    tag = Tag(name=payload.name, slug=unique_slug(payload.name, lambda s: bool(db.query(Tag).filter(Tag.slug == s).first())), color=payload.color)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return ok({"id": tag.id, "name": tag.name, "slug": tag.slug, "color": tag.color})


@router.delete("/api/admin/tags/{tag_id}", response_model=dict)
def delete_tag(tag_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise NotFoundError("标签不存在")
    db.delete(tag)
    db.commit()
    return ok({"deleted": True})


@router.post("/api/admin/categories", response_model=dict)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    from app.utils.slug import slugify

    if db.query(Category).filter(Category.name == payload.name).first():
        raise AppError(ErrorCode.ALREADY_EXISTS, "分类已存在", 409)
    category = Category(
        name=payload.name,
        slug=unique_slug(payload.name, lambda s: bool(db.query(Category).filter(Category.slug == s).first())),
        description=payload.description,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return ok({"id": category.id, "name": category.name, "slug": category.slug})


# --------------------------------------------------------------------- 后台文章
@router.get("/api/admin/posts", response_model=dict)
def admin_list_posts(
    page_no: int = Query(1, ge=1, alias="page"),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = Query(None, pattern="^(draft|published|archived)$"),
    q: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    query = db.query(Post)
    if status:
        query = query.filter(Post.status == PostStatus(status))
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Post.title.like(like), Post.summary.like(like)))
    total = query.count()
    items = (
        query.order_by(Post.updated_at.desc())
        .offset((page_no - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return page([post_to_dict(p) for p in items], total, page_no, page_size)


@router.post("/api/admin/posts", response_model=dict)
def create_post(payload: PostCreate, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    from app.utils.slug import slugify

    base_slug = payload.slug or payload.title
    slug = unique_slug(base_slug, lambda s: _slug_exists(db, s))
    post = Post(
        title=payload.title,
        slug=slug,
        summary=payload.summary,
        content_md=payload.content_md,
        cover_url=payload.cover_url,
        status=payload.status,
        is_pinned=payload.is_pinned,
        category_id=payload.category_id,
        notebook_id=payload.notebook_id,
        author_id=user.id,
        published_at=(
            datetime.now(timezone.utc).replace(tzinfo=None)
            if payload.status == PostStatus.PUBLISHED
            else None
        ),
    )
    post.word_count = count_words(post.content_md)
    post.reading_minutes = reading_minutes(post.word_count)
    if not post.summary:
        post.summary = make_summary(post.content_md)
    db.add(post)
    db.flush()
    sync_tags(db, post, payload.tag_names)
    db.commit()
    db.refresh(post)
    return ok(post_to_dict(post, with_content=True))


@router.get("/api/admin/posts/{post_id}", response_model=dict)
def get_post_admin(post_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    post = db.get(Post, post_id)
    if post is None:
        raise NotFoundError("文章不存在")
    return ok(post_to_dict(post, with_content=True))


@router.patch("/api/admin/posts/{post_id}", response_model=dict)
def update_post(
    post_id: int, payload: PostUpdate, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    post = db.get(Post, post_id)
    if post is None:
        raise NotFoundError("文章不存在")
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"]:
        new_slug = data["slug"]
        if _slug_exists(db, new_slug, exclude_id=post_id):
            raise AppError(ErrorCode.ALREADY_EXISTS, "该 slug 已被占用", 409)
    apply_post_fields(db, post, data)
    db.commit()
    db.refresh(post)
    return ok(post_to_dict(post, with_content=True))


@router.delete("/api/admin/posts/{post_id}", response_model=dict)
def delete_post(post_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    post = db.get(Post, post_id)
    if post is None:
        raise NotFoundError("文章不存在")
    _detach_post_references(db, post_id)
    db.delete(post)
    db.commit()
    return ok({"deleted": True})


@router.post("/api/admin/posts/{post_id}/publish", response_model=dict)
def publish_post(post_id: int, publish: bool = True, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    post = db.get(Post, post_id)
    if post is None:
        raise NotFoundError("文章不存在")
    if publish:
        post.status = PostStatus.PUBLISHED
        if post.published_at is None:
            post.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
    else:
        post.status = PostStatus.DRAFT
    db.commit()
    db.refresh(post)
    return ok(post_to_dict(post))


@router.post("/api/admin/posts/batch", response_model=dict)
def batch_action(payload: BatchAction, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    affected = 0
    for post_id in payload.ids:
        post = db.get(Post, post_id)
        if post is None:
            continue
        if payload.action == "publish":
            post.status = PostStatus.PUBLISHED
            if post.published_at is None:
                post.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
        elif payload.action == "unpublish":
            post.status = PostStatus.DRAFT
        elif payload.action == "archive":
            post.status = PostStatus.ARCHIVED
        elif payload.action == "delete":
            _detach_post_references(db, post_id)
            db.delete(post)
        affected += 1
    db.commit()
    return ok({"affected": affected})


# --------------------------------------------------------------------- 统计
@router.get("/api/stats/overview", response_model=dict)
def overview(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    stats = OverviewStats()
    stats.total_posts = db.query(func.count(Post.id)).scalar() or 0
    stats.published = db.query(func.count(Post.id)).filter(Post.status == PostStatus.PUBLISHED).scalar() or 0
    stats.drafts = db.query(func.count(Post.id)).filter(Post.status == PostStatus.DRAFT).scalar() or 0
    stats.archived = db.query(func.count(Post.id)).filter(Post.status == PostStatus.ARCHIVED).scalar() or 0
    stats.total_words = db.query(func.coalesce(func.sum(Post.word_count), 0)).scalar() or 0
    stats.total_views = db.query(func.coalesce(func.sum(Post.view_count), 0)).scalar() or 0
    stats.total_tags = db.query(func.count(Tag.id)).scalar() or 0
    stats.total_notebooks = db.query(func.count(Notebook.id)).scalar() or 0

    recent = db.query(Post).order_by(Post.updated_at.desc()).limit(5).all()
    stats.recent_posts = [PostListItem(**post_to_dict(p)) for p in recent]

    from app.db.models import IdeaRun

    monthly = (
        db.query(
            func.strftime("%Y-%m", Post.published_at).label("month"),
            func.count(Post.id).label("count"),
        )
        .filter(Post.status == PostStatus.PUBLISHED, Post.published_at.isnot(None))
        .group_by("month")
        .order_by("month")
        .all()
    )
    stats.monthly = [{"month": m.month, "count": int(m.count)} for m in monthly[-12:]]
    return ok(stats.model_dump())
