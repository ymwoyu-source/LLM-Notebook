"""LLM 服务：OpenAI 兼容协议 + Mock 兜底模式，统一以异步流式产出文本。"""
import asyncio
import random
import time
from typing import AsyncIterator, Dict, List, Optional

import httpx

from app.core.config import settings
from app.core.errors import AppError, ErrorCode
from app.core.logging import get_logger
from app.services import prompts

logger = get_logger(__name__)


class LLMService:
    def __init__(self, db=None, overrides: Optional[Dict[str, object]] = None) -> None:
        self.db = db
        self.overrides = overrides or {}

    # ---------- 配置 ----------
    def get_config(self) -> Dict[str, object]:
        cfg = {
            "provider": settings.LLM_PROVIDER,
            "base_url": settings.LLM_BASE_URL,
            "api_key": settings.LLM_API_KEY,
            "model": settings.LLM_MODEL,
            "temperature": settings.LLM_TEMPERATURE,
            "max_tokens": settings.LLM_MAX_TOKENS,
            "timeout": settings.LLM_TIMEOUT,
        }
        # DB 中的配置优先级更高
        if self.db is not None:
            from app.db.models import Setting

            row = self.db.get(Setting, "llm")
            if row and isinstance(row.value, dict):
                for key, value in row.value.items():
                    if value not in (None, ""):
                        cfg[key] = value
        cfg.update({k: v for k, v in self.overrides.items() if v not in (None, "")})
        return cfg

    @property
    def is_configured(self) -> bool:
        cfg = self.get_config()
        return bool(cfg.get("provider") == "openai" and cfg.get("api_key"))

    # ---------- 流式调用 ----------
    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[str]:
        cfg = self.get_config()
        provider = str(cfg.get("provider") or "mock")
        if provider == "mock":
            async for chunk in self._stream_mock(messages):
                yield chunk
            return

        if not cfg.get("api_key"):
            raise AppError(ErrorCode.LLM_NOT_CONFIGURED, "未配置 LLM API Key，请在设置页填写或切换到 Mock 模式", 400)

        payload = {
            "model": model or cfg.get("model"),
            "messages": messages,
            "temperature": temperature if temperature is not None else cfg.get("temperature", 0.7),
            "max_tokens": max_tokens or cfg.get("max_tokens", 4096),
            "stream": True,
        }
        url = str(cfg.get("base_url") or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {cfg.get('api_key')}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=float(cfg.get("timeout") or 120)) as client:
                async with client.stream("POST", url, json=payload, headers=headers) as resp:
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        raise AppError(
                            ErrorCode.LLM_CALL_FAILED,
                            f"LLM 接口返回 {resp.status_code}: {body[:300].decode('utf-8', 'ignore')}",
                            502,
                        )
                    async for line in resp.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            import json

                            obj = json.loads(data)
                            delta = obj["choices"][0].get("delta", {})
                            text = delta.get("content")
                            if text:
                                yield text
                        except Exception:  # noqa: BLE001 - 单行解析失败不应中断整体流
                            continue
        except httpx.TimeoutException as exc:
            raise AppError(ErrorCode.LLM_TIMEOUT, f"LLM 调用超时：{exc}", 504) from exc
        except AppError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise AppError(ErrorCode.LLM_CALL_FAILED, f"LLM 调用失败：{exc}", 502) from exc

    # ---------- Mock 模式 ----------
    async def _stream_mock(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]:
        """未配置真实模型时的本地模板生成，保证系统可演示、可测试。"""
        user_prompt = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                user_prompt = msg.get("content", "")
                break
        text = build_mock_response(user_prompt)
        # 按 2~6 个"字"为一组推送，模拟真实 token 流
        i = 0
        while i < len(text):
            step = random.randint(3, 9)
            yield text[i : i + step]
            i += step
            await asyncio.sleep(random.uniform(0.012, 0.045))

    # ---------- 非流式（用于连接测试） ----------
    async def chat_once(self, messages: List[Dict[str, str]], max_tokens: int = 128) -> Dict[str, object]:
        started = time.perf_counter()
        chunks: List[str] = []
        async for chunk in self.stream_chat(messages, max_tokens=max_tokens):
            chunks.append(chunk)
        return {
            "content": "".join(chunks),
            "model": str(self.get_config().get("model") or ""),
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }


# ---------------------------------------------------------------------------
# Mock 内容生成
# ---------------------------------------------------------------------------

_LENGTH_WORDS = {"short": 600, "standard": 1200, "long": 2200}


def _parse_prompt_meta(user_prompt: str) -> Dict[str, str]:
    def grab(label: str, default: str = "") -> str:
        for line in user_prompt.splitlines():
            if line.startswith(label):
                return line[len(label) :].strip()
        return default

    idea = grab("【写作灵感】", "未命名主题")
    for line in user_prompt.splitlines():
        if line and not line.startswith("【") and idea == "未命名主题":
            idea = line.strip()
            break
    style = grab("【文风】", "技术深度")
    lang = grab("【语言】", "简体中文")
    code_req = grab("【代码要求】", "")
    length = "standard"
    if "短文" in user_prompt:
        length = "short"
    elif "长文" in user_prompt:
        length = "long"
    return {
        "idea": idea,
        "style": style,
        "language": lang,
        "code": code_req,
        "length": length,
    }


def build_mock_response(user_prompt: str) -> str:
    """根据 prompt 生成一篇结构完整、可读的 Mock 文章（JSON 字符串）。"""
    import json

    meta = _parse_prompt_meta(user_prompt)
    idea = meta["idea"]
    with_code = "包含可执行" in meta["code"] or "代码示例" in meta["code"]
    code_topic = meta["code"].split("代码主题：")[-1].strip() if "代码主题：" in meta["code"] else ""
    target = _LENGTH_WORDS.get(meta["length"], 1200)

    sections = _mock_sections(idea, with_code, code_topic, target)
    content = "\n\n".join(sections)
    title = _mock_title(idea)
    summary = (
        f"本文围绕「{idea}」展开，从问题背景与核心概念入手，"
        f"逐步拆解实现路径，并结合可运行的示例代码验证关键结论，"
        f"最后给出实践中的取舍建议与延伸方向。"
    )
    tags = _mock_tags(idea)
    return json.dumps(
        {"title": title, "summary": summary, "tags": tags, "content_md": content},
        ensure_ascii=False,
    )


def _mock_title(idea: str) -> str:
    idea = idea.strip().rstrip("。.")
    templates = [
        f"深入理解 {idea}",
        f"{idea}：从原理到实践",
        f"关于 {idea}，你需要知道的几件事",
        f"{idea} 实战笔记",
    ]
    return templates[len(idea) % len(templates)]


def _mock_tags(idea: str) -> List[str]:
    base = ["技术随笔", "实践总结"]
    words = [w for w in __import__("re").split(r"[\s，,、。.]+", idea) if len(w) >= 2][:3]
    return list(dict.fromkeys(words + base))[:6]


def _mock_sections(idea: str, with_code: bool, code_topic: str, target: int) -> List[str]:
    topic = code_topic or idea
    parts = [
        "## 背景与动机\n\n"
        f"在讨论 **{idea}** 之前，我们先回答一个问题：它到底解决了什么？\n\n"
        "很多教程直接从结论讲起，读者能照着做，却不知道为什么这样做。"
        "本文尝试换个顺序——先建立直觉，再落到实现，最后用一段可运行的代码把结论验证一遍。",
        "## 核心概念\n\n"
        f"{idea} 的关键在于三点：\n\n"
        "1. **输入与输出的关系**：明确边界，才知道什么该做、什么不该做；\n"
        "2. **中间状态的表示**：状态设计决定了后续能否扩展；\n"
        "3. **失败时如何回退**：任何真实系统都需要考虑退化路径。\n\n"
        "> 记住一句话：能把复杂问题拆成三个可验证的小问题，就已经解决了一半。",
    ]
    if with_code:
        parts.append(
            "## 动手实现\n\n"
            f"下面用一个最小示例演示 {topic} 的完整流程。代码不依赖任何第三方服务，可直接在 Notebook 中运行：\n\n"
            "```python\n"
            "from dataclasses import dataclass, field\n"
            "from typing import List\n\n\n"
            "@dataclass\n"
            "class Pipeline:\n"
            "    name: str\n"
            "    steps: List[str] = field(default_factory=list)\n\n"
            "    def add(self, step: str) -> \"Pipeline\":\n"
            "        self.steps.append(step)\n"
            "        return self\n\n"
            "    def run(self, payload: dict) -> dict:\n"
            "        for step in self.steps:\n"
            "            payload[step] = f\"{step}->ok\"\n"
            "        return payload\n\n\n"
            "pipeline = Pipeline(\"demo\").add(\"parse\").add(\"transform\").add(\"validate\")\n"
            "result = pipeline.run({\"raw\": \"hello\"})\n"
            "print(result)\n"
            "```\n\n"
            "运行结果中，每个步骤都会在 `payload` 上留下痕迹，这正是可观测性的最小形态。",
        )
        parts.append(
            "## 验证与结果\n\n"
            "把关键指标打印出来，用数据而不是感觉来判断：\n\n"
            "```python\n"
            "import time\n\n"
            "start = time.perf_counter()\n"
            "for _ in range(1000):\n"
            "    pipeline.run({\"raw\": \"hello\"})\n"
            "elapsed = (time.perf_counter() - start) * 1000\n"
            "print(f\"1000 次执行耗时：{elapsed:.2f} ms\")\n"
            "```\n\n"
            "在普通笔记本上，这段代码通常能在几十毫秒内完成；"
            "如果你的机器明显更慢，优先检查步骤内部是否有隐式 I/O。",
        )
    parts.append(
        "## 常见坑与取舍\n\n"
        "- **过度设计**：一开始就想覆盖所有场景，往往导致没有一个场景被做好；\n"
        "- **忽略边界**：空输入、超长输入、并发写入，是三个最常见的漏网点；\n"
        "- **缺乏度量**：没有指标就谈不上优化，先让它可观测，再谈让它更快。",
    )
    parts.append(
        "## 小结\n\n"
        f"{idea} 并不神秘，它只是把若干已有的简单思想组合到了合适的层次上。"
        "如果你读完只带走一句话，那应该是：先让它跑起来，再让它跑得对，最后才让它跑得快。\n\n"
        "下一步可以尝试把它接入真实数据流，或者为它补上完整的失败重试与观测。",
    )

    # 按目标字数补足或截断
    total = sum(len(p) for p in parts)
    if total < target:
        parts.append(
            "## 延伸阅读\n\n"
            "- 官方文档永远是一手资料，二手解读只用来建立直觉；\n"
            "- 找一篇源码级的分析读一遍，比看十篇速成帖更有效；\n"
            "- 把自己的实现讲给一个不熟悉的人听，讲不清楚的地方就是还没懂的地方。"
        )
    return parts
