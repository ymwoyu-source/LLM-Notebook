"""导入导出：Markdown（含 Front Matter）、.ipynb、全站静态包。"""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime
from typing import Any, Dict, List

from app.services.notebook_service import notebook_to_markdown
from app.utils.markdown import strip_front_matter


def _fmt_dt(dt: Any) -> str:
    if isinstance(dt, datetime):
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    return ""


def post_to_markdown(post: Any) -> str:
    tags = ", ".join([t.name for t in getattr(post, "tags", []) or []])
    lines = [
        "---",
        f"title: {post.title}",
        f"slug: {post.slug}",
        f"date: {_fmt_dt(post.published_at or post.created_at)}",
        f"status: {post.status.value if hasattr(post.status, 'value') else post.status}",
        f"tags: [{tags}]",
        f"summary: {post.summary or ''}",
    ]
    if post.cover_url:
        lines.append(f"cover: {post.cover_url}")
    lines.append("---")
    lines.append("")
    lines.append(post.content_md or "")
    return "\n".join(lines)


def notebook_to_ipynb(content: Dict[str, Any], title: str = "") -> str:
    data = json.loads(json.dumps(content or {}))
    data.setdefault("nbformat", 4)
    data.setdefault("nbformat_minor", 5)
    data.setdefault("metadata", {})
    if title:
        data["metadata"]["title"] = title
    return json.dumps(data, ensure_ascii=False, indent=2)


def parse_markdown_file(text: str) -> Dict[str, Any]:
    meta, body = strip_front_matter(text)
    title = str(meta.get("title") or "").strip()
    if not title:
        for line in body.splitlines():
            if line.strip().startswith("# "):
                title = line.strip()[2:].strip()
                break
    tags = meta.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    summary = str(meta.get("summary") or meta.get("description") or "").strip()
    return {
        "title": title or "导入的文章",
        "slug": str(meta.get("slug") or "").strip() or None,
        "summary": summary,
        "content_md": body,
        "cover_url": str(meta.get("cover") or "").strip(),
        "tag_names": tags,
        "status": str(meta.get("status") or "draft").strip(),
    }


def parse_ipynb_file(text: str) -> Dict[str, Any]:
    data = json.loads(text)
    from app.services.notebook_service import normalize_content

    content = normalize_content(data)
    title = str((data.get("metadata") or {}).get("title") or "导入的笔记本").strip()
    md = notebook_to_markdown(content)
    return {"title": title, "content_md": md, "notebook_content": content}


def build_site_zip(posts: List[Any]) -> bytes:
    """导出全站静态包：每篇文章一个 Markdown，外加索引 JSON。"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        index: List[Dict[str, Any]] = []
        for post in posts:
            filename = f"posts/{post.slug or post.id}.md"
            zf.writestr(filename, post_to_markdown(post))
            index.append(
                {
                    "title": post.title,
                    "slug": post.slug,
                    "status": post.status.value if hasattr(post.status, "value") else post.status,
                    "tags": [t.name for t in (post.tags or [])],
                    "published_at": _fmt_dt(post.published_at or post.created_at),
                    "file": filename,
                }
            )
        zf.writestr("index.json", json.dumps(index, ensure_ascii=False, indent=2))
        zf.writestr(
            "README.md",
            "# 站点导出\n\n本目录由 LLM Notebook 导出，包含全部文章的 Markdown 与索引 index.json。\n",
        )
    return buffer.getvalue()
