"""初始化数据：管理员账号 + 示例文章 + 示例 Notebook。"""
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.db.models import Category, Notebook, Post, PostStatus, User
from app.services import notebook_service as nb
from app.utils.markdown import count_words, make_summary, reading_minutes
from app.utils.slug import slugify

logger = get_logger(__name__)

SAMPLE_POSTS = [
    {
        "title": "用 Jupyter 内核搞懂 Python 的 GIL",
        "summary": "从一次真实的执行时序出发，解释全局解释器锁对并发的影响，并给出可验证的基准代码。",
        "tags": ["Python", "并发", "原理"],
        "content_md": """## 从一个问题开始

很多人知道 Python 有 GIL，但说不清它到底在什么时刻释放。本文用一个可执行的例子把它讲清楚。

## GIL 是什么

全局解释器锁（Global Interpreter Lock）保证同一时刻只有一个线程执行 Python 字节码。它让 CPython 的内存管理变得简单，但也让多线程 CPU 密集任务无法真正并行。

```python
import threading
import time

counter = 0

def worker():
    global counter
    for _ in range(1_000_000):
        counter += 1

start = time.perf_counter()
threads = [threading.Thread(target=worker) for _ in range(4)]
[t.start() for t in threads]
[t.join() for t in threads]
print(f"结果: {counter}, 耗时: {time.perf_counter() - start:.2f}s")
```

## 什么时候该用多进程

CPU 密集任务优先 `multiprocessing` 或 `concurrent.futures.ProcessPoolExecutor`；
I/O 密集任务用 `asyncio` 或线程池即可。

## 小结

- GIL 不等于"Python 不能并发"，它限制的是**字节码的并行执行**
- I/O 期间 GIL 会释放，所以异步 I/O 依然有效
- 真正的 CPU 并行请用多进程或把热点下沉到 C 扩展
""",
    },
    {
        "title": "把 Idea 变成一篇文章：LLM 写作的工程化实践",
        "summary": "记录把大模型接入博客系统的全过程：Prompt 结构化、流式输出、结果解析容错与降级。",
        "tags": ["LLM", "工程实践", "Prompt"],
        "content_md": """## 为什么需要工程化

直接把一句话丢给大模型，得到的往往是不可控的长文。要让它真正可用，需要三件事：结构化输出、流式反馈、失败兜底。

## 结构化输出

强制模型输出 JSON，并对解析做三级容错：严格 JSON → 截取花括号 → 纯 Markdown 兜底。

## 流式反馈的价值

首字延迟从 20 秒降到 1 秒以内，主观体验差异巨大。实现上用 SSE，配合心跳防代理断连。

## 降级策略

没有 API Key 时自动切到本地模板（Mock 模式），保证系统在任何环境下都能演示与自测。

## 小结

AI 写作产品的分水岭不在模型，而在工程细节。
""",
    },
    {
        "title": "让博客里的代码跑起来",
        "summary": "介绍如何把 Jupyter 内核池嵌入 Web 应用：生命周期、流式输出、中断与超时。",
        "tags": ["Jupyter", "架构", "Python"],
        "content_md": """## 架构选择

不引入 Jupyter Server，直接用 `jupyter_client` 在应用进程内管理内核池，部署复杂度最低。

## 内核复用

同一 Notebook 复用同一内核，变量得以共享；空闲超时后自动回收，避免进程泄漏。

## 流式输出

iopub 通道的每条消息即时回传，配合 SSE 推送到前端，长任务也能实时看到进展。

## 中断与超时

`interrupt_kernel()` 发送中断信号；超时后自动中断并返回提示，绝不无限等待。

## 小结

把执行能力做成服务，文章就从"记录"变成了"实验场"。
""",
    },
]


def seed_data(db: Session) -> None:
    from app.db.models import Tag

    # 管理员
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
        logger.info("已创建管理员账号：%s", settings.ADMIN_USERNAME)

    category = db.query(Category).filter(Category.slug == "tech").first()
    if category is None:
        category = Category(name="技术笔记", slug="tech", description="工程与原理的日常记录")
        db.add(category)
        db.flush()

    if db.query(Post).count() > 0:
        db.commit()
        return

    # 示例 Notebook
    notebook = Notebook(
        title="示例：可执行的文章片段",
        kernel_name=settings.KERNEL_NAME,
        content=nb.normalize_content(
            {
                "cells": [
                    {
                        "cell_type": "markdown",
                        "metadata": {},
                        "source": "### 试试修改代码并运行\n\n这个单元格共享同一个 Python 内核，变量在执行之间会保留。",
                    },
                    {
                        "cell_type": "code",
                        "metadata": {},
                        "execution_count": None,
                        "outputs": [],
                        "source": "import numpy as np\n\ndata = np.arange(10)\nprint('数组：', data)\nprint('求和：', data.sum())",
                    },
                    {
                        "cell_type": "code",
                        "metadata": {},
                        "execution_count": None,
                        "outputs": [],
                        "source": "print('上一格的变量依然可用：', data.mean())",
                    },
                ]
            }
        ),
    )
    db.add(notebook)
    db.flush()

    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for index, item in enumerate(SAMPLE_POSTS):
        tags = []
        for name in item["tags"]:
            tag = db.query(Tag).filter(Tag.name == name).first()
            if tag is None:
                tag = Tag(name=name, slug=slugify(name))
                db.add(tag)
                db.flush()
            tags.append(tag)

        content = item["content_md"]
        if index == 0:
            content += f"\n\n:::notebook{{id={notebook.id}}}\n:::\n"

        post = Post(
            title=item["title"],
            slug=slugify(item["title"]),
            summary=item["summary"],
            content_md=content,
            status=PostStatus.PUBLISHED,
            category_id=category.id,
            notebook_id=notebook.id if index == 0 else None,
            author_id=admin.id,
            published_at=now - timedelta(days=index * 3 + 1),
            word_count=count_words(content),
            reading_minutes=reading_minutes(count_words(content)),
            view_count=(3 - index) * 42,
        )
        post.tags = tags
        db.add(post)

    db.commit()
    logger.info("已写入 %s 篇示例文章与 1 个示例 Notebook", len(SAMPLE_POSTS))
