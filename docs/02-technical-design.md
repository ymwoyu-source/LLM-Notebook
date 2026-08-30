# LLM Notebook 个人博客系统 — 技术方案设计

| 项目 | 内容 |
| --- | --- |
| 文档版本 | v1.0 |
| 编写日期 | 2026-08-29 |
| 关联需求 | `docs/01-requirements.md` |
| 文档状态 | 待评审 |

---

## 1. 架构总览

### 1.1 分层架构

```
┌──────────────────────────────────────────────────────────────┐
│                         Browser (SPA)                        │
│  React 18 + TypeScript + Vite + TailwindCSS + Zustand        │
│  ┌────────┬────────┬────────┬────────┬─────────┬──────────┐  │
│  │  Home  │  Post  │ Archive│ Search │  Admin  │ Notebook │  │
│  └────────┴────────┴────────┴────────┴─────────┴──────────┘  │
└───────────────┬──────────────────────────┬───────────────────┘
                │ REST / JSON              │ SSE (流式)
┌───────────────▼──────────────────────────▼───────────────────┐
│                     FastAPI Application                      │
│  ┌───────────────────────────────────────────────────────┐   │
│  │ API Layer      routers: auth/posts/tags/ideas/        │   │
│  │                notebooks/settings/kernels             │   │
│  ├───────────────────────────────────────────────────────┤   │
│  │ Service Layer  LLMService │ KernelManager │           │   │
│  │                NotebookService │ ExportService         │   │
│  ├───────────────────────────────────────────────────────┤   │
│  │ Data Layer     SQLAlchemy 2.0 ORM (SQLite / PG)       │   │
│  └───────────────────────────────────────────────────────┘   │
└───────┬──────────────────────┬─────────────────────┬─────────┘
        │                      │                     │
┌───────▼────────┐  ┌──────────▼─────────┐  ┌────────▼────────┐
│  SQLite / PG   │  │  LLM Provider      │  │  Jupyter Kernel │
│  (业务数据)     │  │  (OpenAI 兼容)     │  │  Pool (子进程)   │
└────────────────┘  └────────────────────┘  └─────────────────┘
```

### 1.2 关键设计决策

| 决策 | 选择 | 理由 |
| --- | --- | --- |
| 内核管理方式 | **进程内 `jupyter_client` 直管**，而非 Jupyter Server / Kernel Gateway | 单用户自托管场景下，少一个外部服务 = 少一层部署与鉴权复杂度；`KernelManager` 提供完整的生命周期、中断、重启能力 |
| LLM 接入方式 | **OpenAI 兼容协议 + httpx 直连**，而非 SDK 全家桶 | 兼容 OpenAI / DeepSeek / 通义 / 月之暗面 / 本地 vLLM-Ollama 等所有 OpenAI 兼容端点；减少依赖；便于 Mock |
| 流式协议 | **SSE**（生成 & 执行输出） | 单向推送场景，SSE 比 WebSocket 更轻量、天然支持断线重连与代理穿透；FastAPI 用 `StreamingResponse` 实现成本极低 |
| 数据库 | **SQLite 默认**（SQLAlchemy 抽象） | 零配置；个人博客量级完全够用；通过 `DATABASE_URL` 可切 PG |
| 前端状态 | **Zustand + TanStack Query 风格的手写 Hook** | 依赖少、心智负担低，适合单人项目；避免 Redux 样板代码 |
| 富文本编辑 | **原生 textarea + CodeMirror 语法高亮（轻量）** | 避免引入重型编辑器（ProseMirror/Tiptap）；Markdown 源码编辑更符合技术博客作者习惯 |
| Notebook 存储 | **整份 nbformat JSON 存单列** | Notebook 天然是文档型数据；Cell 级 CRUD 走 JSON patch，避免关系表复杂化 |

---

## 2. 技术选型

### 2.1 后端

| 组件 | 选型 | 版本 | 用途 |
| --- | --- | --- | --- |
| Web 框架 | FastAPI | ≥0.115 | REST + SSE + OpenAPI 文档 |
| ASGI 服务器 | uvicorn[standard] | ≥0.30 | 运行服务 |
| ORM | SQLAlchemy | ≥2.0 | 数据访问 |
| 数据校验 | Pydantic v2 + pydantic-settings | ≥2.7 | Schema 与配置 |
| 认证 | python-jose[cryptography] + passlib[bcrypt] | — | JWT + 密码哈希 |
| HTTP 客户端 | httpx | ≥0.27 | 调用 LLM（支持流式） |
| Jupyter | jupyter_client + nbformat + ipykernel | ≥8.6 / ≥5.10 | 内核管理与 Notebook 结构 |
| 测试 | pytest + pytest-asyncio + httpx(ASGITransport) | ≥8.0 | 单元测试与接口测试 |
| 日志 | 标准库 logging + 结构化 Formatter | — | 日志 |

### 2.2 前端

| 组件 | 选型 | 版本 | 用途 |
| --- | --- | --- | --- |
| 构建 | Vite | ≥5.4 | 开发服务器与打包 |
| 框架 | React + TypeScript | 18.3 / 5.6 | UI |
| 路由 | react-router-dom | ≥6.26 | 前端路由 |
| 状态 | zustand | ≥4.5 | 全局状态（auth/theme） |
| 样式 | TailwindCSS + PostCSS | ≥3.4 | 原子化样式与主题 |
| Markdown | react-markdown + remark-gfm + rehype-highlight + rehype-slug | ≥9.0 | 正文渲染 |
| 代码编辑器 | @uiw/react-codemirror + @codemirror/lang-python | ≥4.23 | Cell 代码编辑 |
| 请求 | 自封装 fetch 客户端（含 SSE 解析） | — | API 调用 |
| 图标 | lucide-react | ≥0.4 | 图标 |
| 测试 | Playwright | ≥1.47 | E2E 自动化 |

---

## 3. 目录结构

```
llm-notebook/
├─ docs/
│  ├─ 01-requirements.md
│  ├─ 02-technical-design.md
│  └─ 03-test-report.md
├─ server/
│  ├─ app/
│  │  ├─ main.py                 # FastAPI 应用装配、静态资源、异常处理
│  │  ├─ core/
│  │  │  ├─ config.py            # pydantic-settings 配置
│  │  │  ├─ security.py          # JWT / 密码哈希
│  │  │  ├─ logging.py           # 日志配置
│  │  │  └─ errors.py            # 统一错误码与异常
│  │  ├─ db/
│  │  │  ├─ base.py              # DeclarativeBase
│  │  │  ├─ session.py           # engine / SessionLocal / get_db
│  │  │  ├─ models.py            # ORM 模型
│  │  │  └─ seed.py              # 初始化管理员与示例数据
│  │  ├─ schemas/
│  │  │  ├─ auth.py  post.py  notebook.py  idea.py  setting.py  common.py
│  │  ├─ api/
│  │  │  ├─ deps.py              # 依赖注入（get_db / require_admin）
│  │  │  └─ routers/
│  │  │     ├─ auth.py  posts.py  tags.py  categories.py
│  │  │     ├─ ideas.py  notebooks.py  kernels.py
│  │  │     ├─ settings.py  search.py  health.py  import_export.py
│  │  ├─ services/
│  │  │  ├─ llm_service.py       # LLM 调用（真实 + Mock）
│  │  │  ├─ prompts.py           # Prompt 模板
│  │  │  ├─ kernel_manager.py    # 内核池
│  │  │  ├─ notebook_service.py  # nbformat 操作封装
│  │  │  └─ export_service.py    # 导入导出
│  │  └─ utils/
│  │     ├─ slug.py  markdown.py  time.py
│  ├─ tests/
│  │  ├─ conftest.py
│  │  ├─ test_auth.py  test_posts.py  test_notebooks.py
│  │  ├─ test_kernel.py  test_idea.py  test_export.py
│  ├─ requirements.txt
│  └─ run.py
├─ web/
│  ├─ src/
│  │  ├─ main.tsx  App.tsx  router.tsx
│  │  ├─ api/
│  │  │  ├─ client.ts            # fetch 封装（JWT/错误/SSE）
│  │  │  ├─ posts.ts ideas.ts notebooks.ts auth.ts settings.ts
│  │  ├─ store/
│  │  │  ├─ authStore.ts  themeStore.ts  toastStore.ts
│  │  ├─ components/
│  │  │  ├─ layout/  (SiteHeader SiteFooter ThemeToggle AdminLayout)
│  │  │  ├─ blog/    (PostCard TagCloud Sidebar Toc Pagination EmptyState)
│  │  │  ├─ markdown/(MarkdownView CodeBlock)
│  │  │  ├─ notebook/(CellItem CodeCell MarkdownCell OutputArea KernelBadge)
│  │  │  └─ ui/      (Button Input Modal Toast Spinner Select Switch Badge)
│  │  ├─ pages/
│  │  │  ├─ HomePage PostPage ArchivePage TagPage SearchPage AboutPage
│  │  │  └─ admin/
│  │  │     LoginPage DashboardPage PostsAdminPage EditorPage
│  │  │     IdeaStudioPage NotebookPage SettingsPage
│  │  ├─ hooks/  (useSSE useDebounce useToc useAsync)
│  │  ├─ lib/    (format.ts highlight.ts constants.ts)
│  │  └─ styles/ (index.css)
│  ├─ e2e/       (Playwright 测试)
│  ├─ index.html  vite.config.ts  tailwind.config.js  package.json
├─ scripts/
│  ├─ dev.ps1 / dev.sh            # 一键开发启动
│  └─ build.ps1                   # 前端构建 + 拷贝到 server/static
├─ docker-compose.yml  Dockerfile  .env.example  README.md
```

---

## 4. 数据模型设计

### 4.1 ER 关系

```
User 1──────N Post N──────M Tag
              │
              N──────1 Category
              │
              N──────1 Notebook
              │
User 1──────N IdeaRun N──────0..1 Post
```

### 4.2 表结构（SQLAlchemy 摘要）

```python
class User(Base):
    id, username(unique), password_hash, display_name, avatar_url,
    bio, created_at

class Category(Base):
    id, name(unique), slug(unique), description

class Tag(Base):
    id, name(unique), slug(unique), color

post_tags = Table(           # 多对多关联表
    "post_tags", ...,
    Column("post_id", FK("posts.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id",  FK("tags.id",  ondelete="CASCADE"), primary_key=True),
)

class Post(Base):
    id, title, slug(unique), summary, content_md, cover_url,
    status(enum: draft|published|archived), is_pinned(bool),
    category_id(FK nullable), notebook_id(FK nullable),
    author_id(FK users), view_count, word_count, reading_minutes,
    published_at, created_at, updated_at
    tags = relationship("Tag", secondary=post_tags)

class Notebook(Base):
    id, title, kernel_name(default "python3"),
    content(JSON)            # 完整 nbformat 文档
    created_at, updated_at

class IdeaRun(Base):
    id, idea, params(JSON), status(pending|streaming|done|failed),
    title, summary, tags(JSON), result_md,
    model, latency_ms, error, post_id(FK nullable),
    user_id(FK), created_at

class Setting(Base):
    key(PK), value(JSON), updated_at
```

**索引**：`posts(slug)` 唯一；`posts(status, published_at)` 复合；`posts(title)`、`posts(content_md)` 用于 LIKE 搜索（PG 下可升级为 tsvector）；`tags(slug)` 唯一。

### 4.3 Notebook JSON 结构（nbformat 4.5）

```json
{
  "cells": [
    {"cell_type": "markdown", "metadata": {}, "source": "# 标题"},
    {"cell_type": "code", "execution_count": 3, "metadata": {},
     "source": "print('hi')",
     "outputs": [{"output_type": "stream", "name": "stdout", "text": "hi\n"}]}
  ],
  "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
               "language_info": {"name": "python"}},
  "nbformat": 4, "nbformat_minor": 5
}
```

---

## 5. API 设计

### 5.1 统一响应

成功：
```json
{ "code": 0, "message": "ok", "data": { ... } }
```
分页：
```json
{ "code": 0, "data": { "items": [...], "total": 42, "page": 1, "page_size": 10 } }
```
失败：
```json
{ "code": 40001, "message": "文章不存在", "data": null }
```

错误码分段：

| 区间 | 含义 |
| --- | --- |
| 0 | 成功 |
| 1xxxx | 认证/授权（401 未登录、403 无权限、402 凭证错误） |
| 2xxxx | 资源类（404 不存在、409 冲突/重复 slug） |
| 3xxxx | 参数校验 |
| 4xxxx | LLM 相关（401 未配置 Key、402 调用失败、403 超时、404 解析失败） |
| 5xxxx | 内核相关（501 内核启动失败、502 执行超时、503 内核不可用、504 并发超限） |

### 5.2 认证

```
POST /api/auth/login   {username, password} -> {access_token, token_type, user}
GET  /api/auth/me      -> user
POST /api/auth/logout  -> ok（前端清 token）
```

JWT payload：`{sub: user_id, exp, type: "access"}`，HS256，密钥取自 `SECRET_KEY`。

### 5.3 文章

```
GET    /api/posts?page&page_size&status&tag&category&q&sort&order
GET    /api/posts/{slug}                    # 前台按 slug，自动 +view_count
GET    /api/admin/posts                     # 后台列表（含 draft/archived）
POST   /api/admin/posts
GET    /api/admin/posts/{id}
PATCH  /api/admin/posts/{id}
DELETE /api/admin/posts/{id}
POST   /api/admin/posts/{id}/publish  {publish: bool}
POST   /api/admin/posts/batch         {ids, action: publish|archive|delete}
```

后台写路径统一使用 `/api/admin/*` 前缀，便于中间件统一鉴权与未来做限流。

### 5.4 LLM 生成（SSE）

```
POST /api/ideas/generate
Body: {idea, style, length, language, with_code, code_topic, temperature, model}
Response: text/event-stream

event: meta    data: {"run_id": 12, "model": "gpt-4o-mini"}
event: delta   data: {"text": "## 前言\n..."}
event: stage   data: {"stage": "outline|body|code|polish"}
event: done    data: {"title": "...", "summary": "...", "tags": [...], "content_md": "..."}
event: error   data: {"message": "..."}
```

实现要点：
- `StreamingResponse(media_type="text/event-stream")`，生成器内部 `async for` LLM 流式响应。
- 心跳：每 15s 发送 `: ping\n\n` 保活，防代理断连。
- 中断：前端 `AbortController.abort()` → 后端检测 `request.is_disconnected()` 后停止生成并落库已生成内容。
- 落库：流结束后写 `IdeaRun`（status=done/failed）。
- Mock 模式：按模板分块 `yield`，带 30~80ms 随机延迟，模拟真实流式体验。

### 5.5 Notebook 与内核

```
GET    /api/notebooks                      # 列表（Admin）
POST   /api/notebooks                      # 新建
GET    /api/notebooks/{id}                 # 详情（含 cells）
PATCH  /api/notebooks/{id}                 # 改标题 / 整体替换 content
DELETE /api/notebooks/{id}

POST   /api/notebooks/{id}/cells           # 追加 cell
PATCH  /api/notebooks/{id}/cells/{index}   # 修改 source
DELETE /api/notebooks/{id}/cells/{index}
POST   /api/notebooks/{id}/cells/{index}/move  {direction: up|down}

POST   /api/notebooks/{id}/execute         # {index, source?} -> 单次结果
POST   /api/notebooks/{id}/execute/stream  # SSE：实时 stdout + 最终结果
POST   /api/notebooks/{id}/execute-all     # 顺序执行全部 code cell
GET    /api/notebooks/{id}/kernel/status
POST   /api/notebooks/{id}/kernel/restart
POST   /api/notebooks/{id}/kernel/interrupt
DELETE /api/notebooks/{id}/kernel
GET    /api/notebooks/{id}/variables
```

### 5.6 其他

```
GET  /api/tags  /api/categories  /api/archive  /api/search?q=
GET  /api/health        # {status, version, kernels:{active, max, details:[]}}
GET  /api/settings      # 脱敏后的配置
PUT  /api/settings
POST /api/settings/test-llm
POST /api/import/markdown  POST /api/import/notebook
GET  /api/export/post/{id}.md   GET /api/export/post/{id}.ipynb
GET  /api/export/site.zip
GET  /api/stats/overview        # 仪表盘数据
```

---

## 6. 关键流程设计

### 6.1 LLM 流式生成

```
前端                       FastAPI                    LLM / Mock
 │  POST /ideas/generate      │                          │
 ├───────────────────────────►│                          │
 │                            │ 1. 建 IdeaRun(pending)   │
 │                            │ 2. 组装 Prompt           │
 │                            ├─────────────────────────►│ stream=True
 │◄─── event: meta ───────────┤                          │
 │◄─── event: delta (N 次) ───┤◄──── chunk ──────────────┤
 │◄─── : ping (保活) ─────────┤                          │
 │◄─── event: done ───────────┤◄──── [DONE] ─────────────┤
 │                            │ 3. 解析标题/摘要/标签     │
 │                            │ 4. 更新 IdeaRun(done)    │
 │  渲染 Markdown             │                          │
```

**Prompt 结构**（`services/prompts.py`）：

```
System:
  你是一位资深技术博主。请严格按以下 JSON 结构输出，不要输出解释性文字：
  {"title": "...", "summary": "...", "tags": ["..."], "content_md": "..."}
  约束：<篇幅><文风><语言><是否含代码><Markdown 规范>

User:
  灵感：{idea}
  补充要求：{extra}
```

解析容错：优先 `json.loads`；失败则按 `---` 分隔的 Front-Matter 解析；再失败则整段作为 `content_md`，用首行 `# ` 提取标题。

### 6.2 Jupyter 内核管理

```
KernelManager（单例，asyncio 锁保护）
├─ sessions: Dict[notebook_id, KernelSession]
│             KernelSession = {
│                km: AsyncKernelManager / KernelManager,
│                kc: KernelClient,
│                last_used: float,
│                busy: bool,
│                busy_since: float
│             }
├─ get_or_create(notebook_id)  -> 不存在则 start_kernel，超限则 LRU 回收
├─ execute(session, code, timeout, on_message) -> List[Output]
├─ interrupt(session) / restart(session) / shutdown(session)
└─ reaper(): 后台任务每 60s 扫描 idle 超时(默认1800s)的会话并关闭
```

**执行流程**：

```python
msg_id = kc.execute(code, store_history=True)
async for msg in kc.iopub_channel:      # 使用 AsyncKernelManager 的 async 迭代
    if msg["parent_header"].get("msg_id") != msg_id: continue
    msg_type = msg["msg_type"]
    if msg_type == "stream":            -> 追加 stream 输出（合并同名连续流）
    elif msg_type in ("execute_result","display_data") -> 追加 data 输出
    elif msg_type == "update_display_data" -> 按 display_id 更新
    elif msg_type == "error":           -> 追加 error（ename/evalue/traceback）
    elif msg_type == "status" and content["execution_state"] == "idle":
        break                            # 执行结束
reply = await kc.get_shell_msg(timeout=timeout)   # 取最终 reply（含 execution_count）
```

**超时与中断**：
- 用 `asyncio.wait_for` 包裹整个收集过程；超时先 `km.interrupt_kernel()`，等待 5s 后仍未结束则 `restart`。
- 输出截断：单条 text > `MAX_OUTPUT_CHARS`（默认 100_000）时截断并追加 `... [输出已截断]`。

**安全策略**（可配置，`KERNEL_SAFE_MODE=true` 时启用）：
在内核启动后注入一段初始化代码，对 `os.system`、`os.remove`、`shutil.rmtree`、`subprocess.Popen`、`open(.., 'w')` 等做包装拦截（抛出 `SecurityError`）。默认关闭（作者本人使用），分享场景建议开启。

### 6.3 文章与 Notebook 融合

- 文章正文用 `:::notebook{id=3}` 占位块引用 Notebook。
- 渲染时前端解析占位块 → 请求 `/api/notebooks/3`（公开读，仅返回 cells + 已保存 outputs）→ 渲染 `NotebookView`。
- 若站点开启「访客可执行」，显示运行按钮，调用 `POST /api/notebooks/{id}/execute/stream`（需先校验 `allow_guest_exec` 设置）。
- 「Notebook 导出为文章」：把所有 markdown cell 的 source 拼接为 Markdown 正文，code cell 转为带语言的围栏代码块，输出转为引用块。

### 6.4 前台渲染

```
PostPage
 ├─ 解析 content_md → 分段：普通 Markdown 段 / notebook 占位段
 ├─ MarkdownView（react-markdown）
 │    ├─ remark-gfm（表格、删除线、任务列表）
 │    ├─ rehype-slug（标题锚点）
 │    ├─ rehype-highlight（代码高亮）+ 自定义 CodeBlock（复制按钮/语言标签）
 │    └─ rehype-sanitize（白名单，禁止 raw HTML 与危险属性）
 └─ NotebookView（notebook 段）
      ├─ MarkdownCell / CodeCell(@uiw/react-codemirror)
      └─ OutputArea（stream / text / image / html / error）
```

---

## 7. 前端设计

### 7.1 路由

| 路径 | 页面 | 权限 |
| --- | --- | --- |
| `/` | HomePage | 公开 |
| `/posts/:slug` | PostPage | 公开 |
| `/archive` | ArchivePage | 公开 |
| `/tags`、`/tags/:slug` | TagPage | 公开 |
| `/search?q=` | SearchPage | 公开 |
| `/about` | AboutPage | 公开 |
| `/admin/login` | LoginPage | 公开 |
| `/admin` | DashboardPage | Admin |
| `/admin/posts` | PostsAdminPage | Admin |
| `/admin/posts/new`、`/admin/posts/:id` | EditorPage | Admin |
| `/admin/ideas` | IdeaStudioPage | Admin |
| `/admin/notebooks`、`/admin/notebooks/:id` | NotebookPage | Admin |
| `/admin/settings` | SettingsPage | Admin |

### 7.2 视觉规范（对标 Hexo-Butterfly / dev.to）

| 项 | 取值 |
| --- | --- |
| 主色 | 靛蓝 `#4f46e5`（暗色 `#818cf8`） |
| 强调色 | 琥珀 `#f59e0b`（标签、高亮） |
| 中性色 | 基于 slate 色阶，暗色模式用 `#0f172a` 背景 |
| 正文字体 | `Inter` + `Noto Sans SC`；代码 `JetBrains Mono` |
| 正文排版 | 行高 1.8，字号 16px，行宽 720px，段间距 1.25em |
| 圆角 | 卡片 `rounded-xl`(12px)，按钮 `rounded-lg`(8px) |
| 阴影 | 轻投影 `shadow-sm` + hover `shadow-md` 过渡 |
| 动效 | 过渡 150ms ease-out；骨架屏；流式文本光标闪烁 |

**首页布局**（桌面）：左侧主栏（文章卡片流）+ 右侧 320px 侧边栏（博主卡片 / 最新文章 / 标签云 / 归档）；< 1024px 时侧边栏下移。

**文章页**：居中单栏（720px），右侧悬浮 TOC（< 1280px 隐藏），顶部阅读进度条，右下角回到顶部按钮。

### 7.3 状态管理

- `authStore`：token、user、login/logout/restore（持久化 localStorage）。
- `themeStore`：light / dark / system，写入 `document.documentElement.classList` 与 localStorage。
- `toastStore`：全局轻提示队列。
- 服务端数据：页面内 `useAsync` Hook（loading / error / data），不做全局缓存（个人博客量级无需复杂缓存策略）。

---

## 8. 安全设计

| 威胁 | 措施 |
| --- | --- |
| 弱口令 / 暴力破解 | bcrypt 哈希；登录失败计数 + 5 次后冷却 60s（内存计数） |
| Token 泄露 | HTTP-only 之外的折中：token 存 localStorage，设置 12h 过期；提供登出即失效（前端清除） |
| 越权 | 所有 `/api/admin/*` 走 `require_admin` 依赖 |
| Markdown XSS | `rehype-sanitize` 白名单；关闭 raw HTML |
| Notebook 输出 HTML 注入 | 输出 HTML 渲染在 `sandbox="allow-scripts"` 的 iframe 中，同源隔离（sandbox 无 allow-same-origin） |
| 内核任意代码执行 | 单用户定位 + 可选安全模式 + 超时/输出限制 + 最大并发 |
| 密钥泄露 | `api_key` 仅存服务端 DB/环境变量；`/api/settings` 返回时脱敏为 `sk-****abcd` |
| CORS | 默认允许 `localhost` 开发源；生产通过 `CORS_ORIGINS` 配置 |
| SQL 注入 | 全部走 ORM 参数化查询 |

---

## 9. 测试策略

### 9.1 后端（pytest）

| 层 | 覆盖 |
| --- | --- |
| 单元 | slugify、Markdown 解析/导出、LLM 输出解析（含 3 种容错分支）、Notebook JSON 操作、安全策略注入 |
| 接口 | auth（登录成功/失败/未授权）、posts CRUD 与状态流转、tags、search、settings 脱敏 |
| 服务 | KernelManager：启动 → 执行 `1+1` → 变量共享 → 中断 → 重启 → 回收（用真实 ipykernel，标记 `slow`） |
| LLM | Mock 模式流式输出结构正确；真实模式用 `respx`/monkeypatch 打桩 |

测试数据库使用临时 SQLite 文件（`tmp_path` fixture），每个用例独立。

### 9.2 前端 E2E（Playwright）

| 用例 | 断言 |
| --- | --- |
| E2E-1 首页 | 标题可见、文章卡片 ≥1、点击卡片进入详情、主题切换生效 |
| E2E-2 文章详情 | TOC 渲染、代码高亮、阅读进度条随滚动变化、Notebook 区块可见 |
| E2E-3 后台登录 | 错误密码提示、正确密码跳转 Dashboard |
| E2E-4 灵感生成 | 输入 Idea → 点击生成 → 流式文本增长 → 出现标题/摘要/标签 → 保存为文章成功 |
| E2E-5 Notebook 执行 | 新建 Notebook → 输入 `print(1+1)` → 运行 → 输出区出现 `2`；变量共享验证 |
| E2E-6 响应式 | 375/768/1280 三档截图无横向滚动条 |

Playwright 通过 `webServer` 配置自动拉起前后端。

### 9.3 测试报告

结果汇总到 `docs/03-test-report.md`，记录用例数、通过率、失败项与修复情况。

---

## 10. 部署与运行

### 10.1 环境变量（`.env`）

```bash
# 应用
APP_ENV=dev
SECRET_KEY=change-me
DATABASE_URL=sqlite:///./data/llm_notebook.db
STATIC_DIR=./static
# 管理员初始化
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin12345
# LLM
LLM_PROVIDER=openai          # openai | mock
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=
LLM_MODEL=gpt-4o-mini
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=4096
LLM_TIMEOUT=120
# Jupyter 内核
KERNEL_MAX_CONCURRENT=3
KERNEL_IDLE_TIMEOUT=1800
KERNEL_EXEC_TIMEOUT=120
KERNEL_SAFE_MODE=false
KERNEL_MAX_OUTPUT_CHARS=100000
# 站点
SITE_TITLE=LLM Notebook
SITE_DESCRIPTION=用 AI 与可执行代码写作
AUTHOR_NAME=博主
ALLOW_GUEST_EXEC=false      # 访客是否可执行代码
# CORS
CORS_ORIGINS=http://localhost:5173,http://localhost:8000
```

### 10.2 启动方式

```bash
# 开发
scripts/dev.ps1        # Windows：并行启动 uvicorn(8000) + vite(5173)
scripts/dev.sh         # Unix

# 生产（单端口）
scripts/build.ps1      # 构建前端到 server/static
uvicorn app.main:app --host 0.0.0.0 --port 8000    # SPA fallback，访问 :8000

# Docker
docker compose up -d --build
```

Vite dev 环境配置代理：`/api` → `http://localhost:8000`（SSE 需 `changeOrigin` 且禁用缓冲）。

---

## 11. 风险与对策（技术侧）

| 风险 | 对策 |
| --- | --- |
| `jupyter_client` 在 Windows 上的事件循环问题 | 统一在 FastAPI 生命周期内使用 `AsyncKernelManager`；内核操作放线程池包装，避免阻塞事件循环；启动参数 `sys.platform` 适配（`asyncio.set_event_loop_policy`） |
| SSE 被代理缓冲 | 响应头 `X-Accel-Buffering: no`、`Cache-Control: no-cache`；15s 心跳 |
| 内核僵尸进程 | `lifespan` shutdown 钩子统一 shutdown 全部会话；`atexit` 兜底 |
| LLM 返回非 JSON | 三级容错解析 + 失败后降级为"纯文本模式"提示用户 |
| 前端首屏白屏 | Vite 分包；路由懒加载；骨架屏 |
| 长文渲染卡顿 | 按段落分块渲染；`content-visibility: auto` |

---

## 12. 迭代计划

| 迭代 | 内容 | 产出 |
| --- | --- | --- |
| I1 | 后端骨架、ORM、auth、posts/tags API | 可 curl 通过 |
| I2 | LLM 服务 + Mock + SSE + ideas API | 灵感工坊可用 |
| I3 | KernelManager + notebooks/kernels API | 代码可执行 |
| I4 | 前台 UI（Home/Post/Archive/Tag/Search/About） | 阅读体验完整 |
| I5 | 后台 UI（Dashboard/Posts/Editor/Idea/Notebook/Settings） | 管理能力完整 |
| I6 | 测试（pytest + Playwright）、Review、修复、文档 | 可交付 |
