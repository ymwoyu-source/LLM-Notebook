"""ORM 数据模型。"""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class PostStatus(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class IdeaStatus(str, enum.Enum):
    PENDING = "pending"
    STREAMING = "streaming"
    DONE = "done"
    FAILED = "failed"


# 文章 <-> 标签 多对多
post_tags = Table(
    "post_tags",
    Base.metadata,
    Column("post_id", ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(64), default="")
    avatar_url = Column(String(512), default="")
    bio = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)

    posts = relationship("Post", back_populates="author")


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), unique=True, nullable=False)
    slug = Column(String(64), unique=True, nullable=False, index=True)
    description = Column(Text, default="")

    posts = relationship("Post", back_populates="category")


class Tag(Base):
    __tablename__ = "tags"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), unique=True, nullable=False)
    slug = Column(String(64), unique=True, nullable=False, index=True)
    color = Column(String(16), default="")

    posts = relationship("Post", secondary=post_tags, back_populates="tags")


class Notebook(Base):
    __tablename__ = "notebooks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), default="未命名笔记本")
    kernel_name = Column(String(64), default="python3")
    content = Column(JSON, default=dict)  # 完整 nbformat 文档
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class Post(Base):
    __tablename__ = "posts"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_posts_slug"),
    )

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    slug = Column(String(200), nullable=False, unique=True, index=True)
    summary = Column(Text, default="")
    content_md = Column(Text, default="")
    cover_url = Column(String(512), default="")
    status = Column(Enum(PostStatus), default=PostStatus.DRAFT, index=True)
    is_pinned = Column(Boolean, default=False)

    category_id = Column(Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    notebook_id = Column(Integer, ForeignKey("notebooks.id", ondelete="SET NULL"), nullable=True)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    view_count = Column(Integer, default=0)
    word_count = Column(Integer, default=0)
    reading_minutes = Column(Integer, default=1)

    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    author = relationship("User", back_populates="posts")
    category = relationship("Category", back_populates="posts")
    notebook = relationship("Notebook")
    tags = relationship("Tag", secondary=post_tags, back_populates="posts")


class IdeaRun(Base):
    __tablename__ = "idea_runs"

    id = Column(Integer, primary_key=True, index=True)
    idea = Column(Text, nullable=False)
    params = Column(JSON, default=dict)
    status = Column(Enum(IdeaStatus), default=IdeaStatus.PENDING)
    title = Column(String(200), default="")
    summary = Column(Text, default="")
    tags = Column(JSON, default=list)
    result_md = Column(Text, default="")
    model = Column(String(100), default="")
    latency_ms = Column(Integer, default=0)
    error = Column(Text, default="")
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="SET NULL"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow)


class Setting(Base):
    __tablename__ = "settings"

    key = Column(String(100), primary_key=True)
    value = Column(JSON, default=dict)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
