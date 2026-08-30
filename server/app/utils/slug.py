"""Slug 生成：兼容中文（保留中日韩字符）。"""
import re
import unicodedata
from datetime import datetime

_CJK = r"\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af"
_ALLOWED = re.compile(rf"[^a-zA-Z0-9{_CJK}-]")
_MULTI_DASH = re.compile(r"-+")


def slugify(text: str, max_length: int = 80) -> str:
    text = unicodedata.normalize("NFKC", text or "").strip().lower()
    text = text.replace(" ", "-").replace("_", "-")
    text = _ALLOWED.sub("", text)
    text = _MULTI_DASH.sub("-", text).strip("-")
    if not text:
        text = "post"
    return text[:max_length].strip("-") or "post"


def unique_slug(base: str, exists_fn) -> str:
    """若 base 已存在则追加 -2、-3 ..."""
    from app.utils.slug import slugify as _slugify

    candidate = _slugify(base)
    if not exists_fn(candidate):
        return candidate
    for i in range(2, 1000):
        candidate = f"{_slugify(base)}-{i}"
        if not exists_fn(candidate):
            return candidate
    return f"{_slugify(base)}-{datetime.now().timestamp():.0f}"
