"""LLM Prompt 模板与输出解析（含三级容错）。"""
import json
import re
from typing import Any, Dict, List

STYLE_MAP = {
    "tech": "技术深度：面向有经验的工程师，强调原理、实现细节与权衡",
    "popular": "通俗科普：面向大众，多用类比，少用公式与术语",
    "tutorial": "教程实战：面向动手实践者，给出可复现的步骤与代码",
    "essay": "随笔思考：偏个人观点与经验反思，语气轻松",
}
LENGTH_MAP = {
    "short": ("短文", 800),
    "standard": ("标准篇幅", 1500),
    "long": ("长文", 3000),
}
LANG_MAP = {"zh": "简体中文", "en": "English"}

SYSTEM_PROMPT = """你是一位资深技术博主与内容架构师，擅长把一个模糊的想法变成结构清晰、可读性强的技术文章。

你必须严格按以下 JSON 格式输出，不要输出任何解释性文字、不要使用 Markdown 代码围栏包裹 JSON：
{"title": "文章标题", "summary": "80-140 字的摘要", "tags": ["标签1", "标签2", "标签3"], "content_md": "Markdown 正文"}

正文规范：
- 使用 Markdown，二级标题组织主要章节，必要时使用三级标题
- 代码块使用围栏语法并标注语言
- 适当使用列表、表格、引用增强可读性
- 不要出现"好的，以下是…"这类客套话
- 不要输出 Front Matter
"""


def build_user_prompt(
    idea: str,
    style: str = "tech",
    length: str = "standard",
    language: str = "zh",
    with_code: bool = True,
    code_topic: str = "",
    extra: str = "",
) -> str:
    length_name, length_words = LENGTH_MAP.get(length, LENGTH_MAP["standard"])
    lang = LANG_MAP.get(language, "简体中文")
    parts = [
        f"【写作灵感】{idea}",
        f"【文风】{STYLE_MAP.get(style, STYLE_MAP['tech'])}",
        f"【篇幅】{length_name}，约 {length_words} 字",
        f"【语言】{lang}",
        f"【代码要求】{'包含可执行的代码示例，代码主题：' + (code_topic or '与主题相关即可') if with_code else '不要包含代码块'}",
    ]
    if extra:
        parts.append(f"【补充要求】{extra}")
    parts.append("请开始创作，直接输出 JSON。")
    return "\n".join(parts)


REFINE_TEMPLATE = {
    "polish": "请润色下面这篇文章，使其更通顺、专业，保留原意与结构，直接输出 Markdown 正文：\n\n{content}",
    "expand": "请在保持结构的前提下对下面这篇文章进行扩写，补充细节、示例与解释，直接输出 Markdown 正文：\n\n{content}",
    "shorten": "请精简下面这篇文章，保留核心观点与关键示例，去掉冗余表述，直接输出 Markdown 正文：\n\n{content}",
    "continue": "请为下面这篇文章续写一个合理的结尾章节（含小结与展望），只输出新增部分：\n\n{content}",
    "retitle": "请为下面这篇文章生成 5 个候选标题，每行一个，不要编号以外的多余内容：\n\n{content}",
    "summary": "请为下面这篇文章生成一段 80-140 字的摘要，只输出摘要文本：\n\n{content}",
    "tags": "请为下面这篇文章提取 3-6 个标签，用逗号分隔，只输出标签：\n\n{content}",
    "translate": "请将下面这篇文章翻译成{language}，保持 Markdown 结构，直接输出译文：\n\n{content}",
}


def build_refine_messages(action: str, content: str, instruction: str = "", language: str = "zh") -> List[Dict[str, str]]:
    template = REFINE_TEMPLATE.get(action, REFINE_TEMPLATE["polish"])
    user = template.format(content=content, language=LANG_MAP.get(language, "简体中文"))
    if instruction:
        user += f"\n\n【额外要求】{instruction}"
    return [
        {"role": "system", "content": "你是一位专业的技术文章编辑，输出内容不要包含任何客套话。"},
        {"role": "user", "content": user},
    ]


def _clean_json_text(text: str) -> str:
    """去掉可能的代码围栏与首尾空白。"""
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_generated(text: str) -> Dict[str, Any]:
    """三级容错解析 LLM 输出。

    1) 严格 JSON；2) 提取首个 JSON 对象；3) 纯 Markdown 兜底。
    """
    raw = _clean_json_text(text)

    # 1) 直接 JSON
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return _normalize(data)
    except Exception:  # noqa: BLE001
        pass

    # 2) 截取花括号之间的内容
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(raw[start : end + 1])
            if isinstance(data, dict):
                return _normalize(data)
        except Exception:  # noqa: BLE001
            pass

    # 3) 兜底：整段当 Markdown
    content_md = raw
    title = ""
    for line in content_md.splitlines():
        if line.strip().startswith("# "):
            title = line.strip()[2:].strip()
            break
    return {
        "title": title or "未命名文章",
        "summary": "",
        "tags": [],
        "content_md": content_md,
        "parsed": False,
    }


def _normalize(data: Dict[str, Any]) -> Dict[str, Any]:
    tags = data.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in re.split(r"[,，、]", tags) if t.strip()]
    return {
        "title": str(data.get("title") or "").strip() or "未命名文章",
        "summary": str(data.get("summary") or "").strip(),
        "tags": [str(t).strip() for t in tags if str(t).strip()],
        "content_md": str(data.get("content_md") or data.get("content") or "").strip(),
        "parsed": True,
    }
