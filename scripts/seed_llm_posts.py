"""向运行库幂等写入 10 篇大模型（LLM）相关文章，便于功能验证。

覆盖主题：RAG、Agent、Function Calling、Prompt 工程、LoRA 微调、Embedding 与向量库、
MCP 协议、Hermes 模型、Agent Harness 与评测、思维链推理。
标签刻意混用大小写与中英文（如 "Transformer"/"RAG"/"大模型"），用于验证标签筛选修复；
浏览量各不相同，用于验证「热门推荐」与搜索默认 Top10 的排序。

运行：python scripts/seed_llm_posts.py  （任意目录均可；已存在同 slug 的文章会跳过）
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent.parent / "server"
sys.path.insert(0, str(SERVER_DIR))

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import Category, Post, PostStatus, Tag, User  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.utils.markdown import count_words, reading_minutes  # noqa: E402
from app.utils.slug import slugify  # noqa: E402

LLM_POSTS = [
    {
        "title": "RAG 入门：检索增强生成的完整链路",
        "summary": "从文档切分、向量化、召回、重排到生成的端到端梳理，附常见踩坑与评估指标。",
        "tags": ["RAG", "向量数据库", "LLM"],
        "view_count": 512,
        "content_md": """## 什么是 RAG

检索增强生成（Retrieval-Augmented Generation）把"外部知识"以检索的方式注入到提示词中，让模型基于给定资料回答，从而缓解幻觉与知识过时。

## 完整链路

1. **离线**：文档 → 切分（chunking）→ Embedding → 写入向量库
2. **在线**：问题 → Embedding → 向量召回 TopK → （可选）重排 rerank → 拼装 Prompt → LLM 生成

## 常见踩坑

- 切分粒度：过大稀释相关性，过小丢失上下文。按语义/标题边界切分更稳。
- 只看向量召回：加一路 BM25 关键词召回做混合检索，专有名词命中更好。
- 没有评估：用"命中率 / MRR / 引用正确率"闭环，而不是凭感觉调参。

```python
# 极简召回示意
def retrieve(query, index, k=5):
    qv = embed(query)
    return index.search(qv, k)  # 返回最相似的 k 个片段
```

## 小结

RAG 的天花板在检索质量，不在生成模型。把召回和切分做扎实，收益往往超过换更大的模型。
""",
    },
    {
        "title": "Agent 是怎么思考的：ReAct 与工具调用",
        "summary": "解析 Agent 的规划-行动-观察循环，以及它如何把大模型变成能干活执行器。",
        "tags": ["Agent", "智能体", "Function Calling"],
        "view_count": 430,
        "content_md": """## 从"问答"到"做事"

普通 LLM 一次输入一次输出；Agent 则把模型放进一个循环里：**思考（Reason）→ 行动（Act）→ 观察（Observe）**，即 ReAct 范式。

## 循环的三要素

- **规划**：把目标拆成子步骤，决定下一步做什么。
- **工具调用**：以结构化 JSON 调用搜索、代码执行、数据库等外部能力。
- **记忆**：短期上下文 + 长期检索，跨轮次保持状态。

## 失败从哪来

1. 工具描述含糊，模型选错工具或传错参数
2. 缺少终止条件，陷入自我怀疑的死循环
3. 上下文膨胀，早期关键信息被截断

## 小结

Agent 的能力上限由**工具的可靠性**和**反馈信号的清晰度**决定，模型只是调度器。
""",
    },
    {
        "title": "Function Calling：让模型输出可执行的结构化结果",
        "summary": "讲清工具 schema 设计、参数校验与多工具编排，把自然语言变成可靠的 API 调用。",
        "tags": ["Function Calling", "Agent", "工程实践"],
        "view_count": 268,
        "content_md": """## 本质是受约束的生成

Function Calling 让模型按你给的 JSON Schema 产出参数，而不是自由文本。可靠性来自**清晰的 schema + 严格的校验**。

## 设计要点

- 函数名与描述要"动词化"，写清何时该用、何时不该用。
- 参数尽量用枚举和约束，减少自由发挥空间。
- 一次可返回多个调用，但要处理并行与依赖顺序。

```json
{
  "name": "search_posts",
  "description": "按关键词检索博客文章",
  "parameters": {
    "type": "object",
    "properties": {
      "q": {"type": "string", "description": "搜索关键词"},
      "page_size": {"type": "integer", "maximum": 100}
    },
    "required": ["q"]
  }
}
```

## 小结

把模型的"创造力"关进 schema 的笼子里，是工程化落地的第一步。
""",
    },
    {
        "title": "提示工程不是玄学：可复现的 Prompt 设计",
        "summary": "角色、示例、输出契约与思维链的组合拳，让模型行为稳定、可测试。",
        "tags": ["Prompt", "提示工程", "LLM"],
        "view_count": 356,
        "content_md": """## 把 Prompt 当接口来设计

一个好的 Prompt 有三段式：**任务定义 → 约束与格式 → 示例**。它应当像函数签名一样可预期、可回归测试。

## 常用杠杆

- **角色设定**：一句话锚定领域与口吻。
- **少样本示例**：给 2~3 个输入输出对，胜过十句形容词。
- **输出契约**：要求 JSON / Markdown 标题结构，便于下游解析。
- **思维链**：复杂推理先"分步思考"再给结论。

## 反模式

- 一条 Prompt 塞十个任务 → 拆成链式多次调用
- 用否定句堆约束 → 改成正向说明"要做什么"

## 小结

提示工程的可复现性来自结构化与示例，而不是运气和温度调参。
""",
    },
    {
        "title": "LoRA 微调实战：小成本让模型学会你的风格",
        "summary": "低秩适配的原理、数据准备与训练要点，几百条样本即可显著改变输出风格。",
        "tags": ["微调", "LoRA", "LLM"],
        "view_count": 189,
        "content_md": """## 为什么是 LoRA

全量微调显存代价高。LoRA 冻结主干权重，只在注意力等层旁路注入两个小矩阵（低秩分解），可训练参数常常不到 1%。

## 数据是核心

- 质量远大于数量：几百条高质量、格式统一的样本即可见效。
- 统一输出契约：训练时的格式要和推理时要求模型遵守的格式一致。
- 覆盖边界：把"不该做什么"的负例也放进去。

## 训练要点

- rank（r）先小后大，8/16 起步；alpha 常取 2×r。
- 学习率比全量微调高一个量级，注意过拟合到风格而非知识。

## 小结

微调不是"喂更多知识"，而是"矫正格式与风格"。知识交给 RAG，风格交给 LoRA。
""",
    },
    {
        "title": "Embedding 与向量数据库：语义检索的地基",
        "summary": "从向量相似度到索引选型（HNSW/IVF），构建可扩展的语义检索层。",
        "tags": ["Embedding", "向量数据库", "RAG"],
        "view_count": 240,
        "content_md": """## Embedding 把语义变成坐标

文本经模型编码成高维向量，语义相近的文本在空间中距离更近。相似度常用余弦或点积。

## 向量库要解决的问题

暴力检索在百万级就吃不住，于是需要近似最近邻（ANN）索引：

- **HNSW**：图索引，召回高、查询快，内存占用大，适合中小规模在线检索。
- **IVF-PQ**：聚类 + 压缩，省内存，适合超大规模、可容忍略低召回。

## 工程细节

- 归一化向量后可用内积等价于余弦。
- 元数据过滤（按标签/时间）要能下推到索引，否则召回被截断。
- 定期重建与增量写入的权衡。

## 小结

向量库不是黑盒，索引参数直接决定"召回率—延迟—内存"三角，要按场景调。
""",
    },
    {
        "title": "MCP：模型上下文协议正在统一工具接入",
        "summary": "理解 MCP 的 client/server 模型，它如何像 USB-C 一样标准化 LLM 与外部世界的连接。",
        "tags": ["MCP", "Agent", "工程实践"],
        "view_count": 305,
        "content_md": """## 碎片化的痛点

每个应用各自定义工具接入格式，模型方与工具方是 M×N 的适配爆炸。MCP（Model Context Protocol）想做的是把这张网收敛成 M+N。

## 角色划分

- **Host**：承载模型的应用（IDE、聊天客户端）。
- **Client**：Host 内与某个 Server 通信的连接器。
- **Server**：对外暴露**工具（tools）/ 资源（resources）/ 提示（prompts）**三类能力。

## 为什么值得关注

一次编写、处处复用：一个 MCP Server 可同时被多个支持 MCP 的客户端调用。工具生态从"私有胶水"走向"标准件"。

## 小结

协议的价值不在技术多先进，而在生态收敛。MCP 正在成为 Agent 工具层的通用插座。
""",
    },
    {
        "title": "Hermes 与开源模型的能力边界",
        "summary": "以 Nous Research 的 Hermes 系列为例，聊聊开源指令模型在可控性与对齐上的取舍。",
        "tags": ["Hermes", "LLM", "开源模型"],
        "view_count": 158,
        "content_md": """## 开源指令模型的意义

以 Hermes 为代表的开源指令微调模型，让"本地可部署、行为可对齐、权重可微调"成为普通团队也能握住的能力。

## 它擅长什么

- 遵循指令与结构化输出（配合好的 system prompt）
- 在自有数据上做二次微调（LoRA/QLoRA）
- 规避闭源 API 的成本与合规约束

## 需要正视的边界

- 长上下文与复杂推理仍落后于顶级闭源模型
- 安全对齐依赖训练数据，需自行加护栏
- 工具调用稳定性需要 schema 与重试兜底

## 小结

开源模型不是"低配版 GPT"，而是把选择权交回你手里：可控、可微调、可私有化。
""",
    },
    {
        "title": "Agent Harness 与评测：如何知道它真的能用",
        "summary": "从测试夹具到轨迹评估，构建可回归的 Agent 评测体系，避免「感觉变好了」。",
        "tags": ["Harness", "Agent", "评测"],
        "view_count": 222,
        "content_md": """## 什么是 Harness

Harness（测试夹具/运行框架）把模型、工具、环境、提示版本固定下来，让一次 Agent 运行**可复现、可对比**。没有它，任何"改进了"的结论都不可信。

## 评测的三个层次

1. **单步**：给定状态，模型是否选对工具/参数。
2. **轨迹**：整条任务链是否高效、无死循环。
3. **终态**：任务是否真正完成（结果校验，而非模型自称完成）。

## 常见指标

- 任务成功率、平均步数、工具调用错误率
- 成本与延迟（token 消耗、墙钟时间）
- 回归集：每次改 Prompt/模型都跑同一批用例

## 小结

把 Agent 当软件来测：固定夹具、留轨迹、看终态。可评测，才可迭代。
""",
    },
    {
        "title": "思维链与推理模型：让模型「想清楚」再回答",
        "summary": "CoT、self-consistency 与推理专用模型的差异，以及何时值得为「思考」付出额外 token。",
        "tags": ["推理", "Transformer", "LLM"],
        "view_count": 275,
        "content_md": """## 思维链为什么有效

让模型把中间步骤显式写出来，相当于把一次"直觉"拆成多步"计算"，显著降低算术、逻辑、多跳推理的错误率。

## 几种增强方式

- **Zero-shot CoT**：加一句"让我们一步步思考"。
- **Self-consistency**：采样多条推理路径，多数投票取结论。
- **推理专用模型**：把"思考"内化为训练目标，长链推理更强，但更耗 token。

## 何时不该用

- 简单事实问答：加 CoT 只会变慢变贵。
- 对延迟敏感的场景：先评估收益是否覆盖成本。

## 小结

"思考"是有价格的 token。在难题上花，在易题上省——按任务复杂度动态选择推理预算。
""",
    },
]


def _ensure_admin(db):
    admin = db.query(User).filter(User.username == settings.ADMIN_USERNAME).first()
    if admin is None:
        admin = User(
            username=settings.ADMIN_USERNAME,
            password_hash=hash_password(settings.ADMIN_PASSWORD),
            display_name=settings.ADMIN_DISPLAY_NAME,
            bio=settings.AUTHOR_BIO,
        )
        db.add(admin)
        db.flush()
    return admin


def _ensure_category(db):
    category = db.query(Category).filter(Category.slug == "tech").first()
    if category is None:
        category = Category(name="技术笔记", slug="tech", description="工程与原理的日常记录")
        db.add(category)
        db.flush()
    return category


def _get_or_create_tag(db, name: str) -> Tag:
    tag = db.query(Tag).filter(Tag.name == name).first()
    if tag is None:
        tag = Tag(name=name, slug=slugify(name))
        db.add(tag)
        db.flush()
    return tag


def main() -> int:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = _ensure_admin(db)
        category = _ensure_category(db)
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        created, skipped = 0, 0
        for index, item in enumerate(LLM_POSTS):
            slug = slugify(item["title"])
            if db.query(Post).filter(Post.slug == slug).first() is not None:
                skipped += 1
                continue
            tags = [_get_or_create_tag(db, name) for name in item["tags"]]
            content = item["content_md"]
            post = Post(
                title=item["title"],
                slug=slug,
                summary=item["summary"],
                content_md=content,
                status=PostStatus.PUBLISHED,
                category_id=category.id,
                author_id=admin.id,
                published_at=now - timedelta(days=index),
                word_count=count_words(content),
                reading_minutes=reading_minutes(count_words(content)),
                view_count=item["view_count"],
            )
            post.tags = tags
            db.add(post)
            created += 1

        db.commit()
        print(f"[seed_llm_posts] 新增 {created} 篇，跳过（已存在）{skipped} 篇，共 {len(LLM_POSTS)} 篇候选。")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
