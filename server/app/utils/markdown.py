"""Markdown 相关的纯函数：统计、摘要、Notebook 占位块解析。"""
import re
from typing import List, Tuple

# 占位块形如 :::notebook{id=3} ... :::
NOTEBOOK_PLACEHOLDER = re.compile(r":::notebook\{id=(\d+)\}\s*:::", re.MULTILINE)
# 宽松匹配（兼容只写了开头没有结尾的情况）
NOTEBOOK_PLACEHOLDER_LOOSE = re.compile(r":::notebook\{id=(\d+)\}[^\n]*")

_CODE_FENCE = re.compile(r"```.*?```", re.DOTALL)
_HEADING = re.compile(r"^#{1,6}\s+", re.MULTILINE)
_MD_MARKS = re.compile(r"[*_`>#\-!\[\]()]")


def count_words(markdown: str) -> int:
    """粗略统计中文字数 + 英文单词数。"""
    if not markdown:
        return 0
    text = _CODE_FENCE.sub(" ", markdown)
    chinese = len(re.findall(r"[\u4e00-\u9fff]", text))
    english = len(re.findall(r"[A-Za-z]+", text))
    return chinese + english


def reading_minutes(word_count: int, words_per_minute: int = 300) -> int:
    return max(1, round(word_count / words_per_minute) or 1)


def make_summary(markdown: str, limit: int = 140) -> str:
    """从正文生成纯文本摘要。"""
    if not markdown:
        return ""
    text = _CODE_FENCE.sub(" ", markdown)
    text = NOTEBOOK_PLACEHOLDER.sub(" ", text)
    text = _HEADING.sub("", text)
    text = _MD_MARKS.sub("", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def extract_notebook_ids(content_md: str) -> List[int]:
    return [int(m) for m in NOTEBOOK_PLACEHOLDER_LOOSE.findall(content_md or "")]


def split_content(content_md: str) -> List[Tuple[str, str]]:
    """将正文切分为 ('markdown' | 'notebook', 内容或 notebook_id) 的有序片段。"""
    segments: List[Tuple[str, str]] = []
    if not content_md:
        return segments
    pos = 0
    for match in NOTEBOOK_PLACEHOLDER_LOOSE.finditer(content_md):
        if match.start() > pos:
            segments.append(("markdown", content_md[pos : match.start()]))
        segments.append(("notebook", match.group(1)))
        pos = match.end()
    if pos < len(content_md):
        segments.append(("markdown", content_md[pos:]))
    return segments


def extract_first_heading(markdown: str) -> str:
    for line in (markdown or "").splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def strip_front_matter(markdown: str) -> Tuple[dict, str]:
    """解析 YAML Front Matter（简易实现，避免引入 pyyaml 依赖）。"""
    meta: dict = {}
    text = markdown or ""
    if not text.startswith("---"):
        return meta, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return meta, text
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return meta, text
    for line in lines[1:end]:
        if ":" in line:
            key, _, value = line.partition(":")
            value = value.strip().strip('"').strip("'")
            if value.startswith("[") and value.endswith("]"):
                meta[key.strip()] = [v.strip().strip('"').strip("'") for v in value[1:-1].split(",") if v.strip()]
            else:
                meta[key.strip()] = value
    return meta, "\n".join(lines[end + 1 :]).lstrip("\n")
