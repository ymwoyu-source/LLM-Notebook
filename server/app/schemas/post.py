from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.db.models import PostStatus
from app.schemas.common import ORMModel


class TagRef(ORMModel):
    id: int
    name: str
    slug: str
    color: str = ""


class CategoryRef(ORMModel):
    id: int
    name: str
    slug: str
    description: str = ""


class TagCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    color: str = ""


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    description: str = ""


class PostBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    summary: str = ""
    content_md: str = ""
    cover_url: str = ""
    is_pinned: bool = False
    category_id: Optional[int] = None
    notebook_id: Optional[int] = None
    tag_names: List[str] = []


class PostCreate(PostBase):
    slug: Optional[str] = None
    status: PostStatus = PostStatus.DRAFT


class PostUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    slug: Optional[str] = None
    summary: Optional[str] = None
    content_md: Optional[str] = None
    cover_url: Optional[str] = None
    status: Optional[PostStatus] = None
    is_pinned: Optional[bool] = None
    category_id: Optional[int] = None
    notebook_id: Optional[int] = None
    tag_names: Optional[List[str]] = None


class PostListItem(ORMModel):
    id: int
    title: str
    slug: str
    summary: str = ""
    cover_url: str = ""
    status: PostStatus
    is_pinned: bool = False
    view_count: int = 0
    word_count: int = 0
    reading_minutes: int = 1
    published_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    category_id: Optional[int] = None
    notebook_id: Optional[int] = None
    tags: List[TagRef] = []


class PostDetail(PostListItem):
    content_md: str = ""
    category: Optional[CategoryRef] = None
    author_name: str = ""
    prev_post: Optional[dict] = None
    next_post: Optional[dict] = None


class BatchAction(BaseModel):
    ids: List[int]
    action: str  # publish | unpublish | archive | delete


class ArchiveItem(BaseModel):
    year: int
    month: int
    count: int


class OverviewStats(BaseModel):
    total_posts: int = 0
    published: int = 0
    drafts: int = 0
    archived: int = 0
    total_words: int = 0
    total_views: int = 0
    total_tags: int = 0
    total_notebooks: int = 0
    recent_posts: List[PostListItem] = []
    monthly: List[dict] = []
