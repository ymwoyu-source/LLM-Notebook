# LLM Notebook 个人博客系统 — 需求规格说明书

| 项目 | 内容 |
| --- | --- |
| 项目名称 | LLM Notebook（Jupyter as a Service 个人博客系统） |
| 文档版本 | v1.0 |
| 编写日期 | 2026-08-29 |
| 文档状态 | 待评审 |

---

## 1. 项目背景与目标

### 1.1 背景

技术博客写作存在三个长期痛点：

1. **起笔成本高**：有想法（Idea）到成文之间存在巨大的表达鸿沟，大量灵感止步于一句话。
2. **代码与文章割裂**：传统博客里代码块是"死"的，读者无法运行、修改、验证；作者为了产出代码块中的结果，必须在本地 Jupyter 与博客编辑器之间来回搬运。
3. **平台同质化**：主流博客平台只有"文字 + 图片"的表达维度，缺少可交互、可复现的计算内容。

### 1.2 产品定位

**LLM Notebook = 个人博客 + AI 写作助手 + 在线 Jupyter 执行环境。**

它是一个自托管的个人博客系统，核心差异化在于：

- 输入一个 **Idea**，由 LLM 直接产出结构化博客草稿（含提纲、正文、可执行代码块）。
- 文章内嵌 **Notebook 单元格**，读者/作者可在线执行代码、查看输出（文本、图片、HTML、错误回溯）。
- 具备对标主流博客（Hexo/Hugo 主题、Medium、掘金、dev.to）的完整前台阅读体验。

### 1.3 目标与非目标

**目标（In Scope）**

- 单用户（博主）自托管场景，支持管理员登录。
- 博客文章全生命周期管理：草稿 → 生成 → 编辑 → 发布 → 归档。
- LLM 基于 Idea 生成文章，支持流式输出、多轮改写、参数可调。
- 基于真实 Jupyter 内核的在线代码执行（Python 3）。
- 文章与 Notebook 双向融合：文章可挂载 Notebook，Notebook 可一键导出为文章。
- 完整的前台阅读 UI 与后台管理 UI。

**非目标（Out of Scope，v1 不做）**

- 多用户注册、社交关注、评论审核流（v1 仅支持匿名评论的开关与本地存储，不实现后端评论服务）。
- 分布式/多租户 SaaS 部署。
- 移动端原生 App。
- 除 Python 之外的其他内核（R、Julia 等）。
- 与第三方平台（微信公众号、掘金）的同步发布。

---

## 2. 术语表

| 术语 | 含义 |
| --- | --- |
| Idea | 用户输入的写作灵感，一句话或一段描述，是 LLM 生成的输入 |
| Post（文章） | 一篇博客文章，包含 Markdown 正文与元数据 |
| Notebook（笔记本） | 符合 nbformat 4.x 规范的 Jupyter Notebook，由若干 Cell 组成 |
| Cell（单元格） | Notebook 的最小单元，类型为 `code` 或 `markdown` |
| Kernel（内核） | 一个长期存活的 Python 进程，负责执行 code cell 并回传结果 |
| Kernel Session（内核会话） | 一个 Notebook 与一个 Kernel 的绑定关系，含空闲回收策略 |
| Execution（执行） | 向内核提交一段代码并收集其输出消息的过程 |
| Draft / Published / Archived | 文章的三种状态：草稿、已发布、已归档 |

---

## 3. 用户角色与使用场景

### 3.1 角色

| 角色 | 描述 | 权限 |
| --- | --- | --- |
| 读者（Visitor） | 匿名访客 | 浏览已发布文章、执行文章中已开放执行权限的代码单元格、搜索、按标签/归档浏览 |
| 博主 / 管理员（Admin） | 系统唯一持有凭证的用户 | 全部前台权限 + 后台文章管理、Idea 生成、Notebook 编辑与执行、系统设置、导入导出 |

### 3.2 核心场景

**S1 — 灵感成文（核心场景）**

1. 博主在后台「灵感工坊」输入 Idea，例如："用布朗运动解释扩散模型的前向过程"。
2. 选择风格（技术深度/通俗科普/教程实战）、篇幅（短文/标准/长文）、语言、是否包含代码。
3. 系统流式返回生成结果，实时渲染 Markdown。
4. 博主可对结果执行：分段重写、扩写、精简、续写、更换标题、生成摘要与标签。
5. 满意后「保存为文章」，进入编辑器继续人工润色，或直接发布。

**S2 — 在线执行与验证**

1. 博主在文章编辑器的 Notebook 区块新建 code cell，输入 `import numpy as np; np.random.seed(0); ...`。
2. 点击运行（或 `Ctrl+Enter`），后端提交到该 Notebook 的内核。
3. 前端实时接收流式消息：`status`（排队/执行中）、`stream`（stdout）、`execute_result`、`display_data`（图片）、`error`（回溯）。
4. 执行结果（含输出）随 Notebook 一并持久化，读者打开文章时可看到"上次运行的输出"，并可选择自己再跑一遍。

**S3 — 读者阅读**

1. 首页展示文章卡片流：封面、标题、摘要、标签、阅读时长、发布时间。
2. 点击进入文章详情：目录（TOC）、代码高亮、Notebook 可执行区块、上一篇/下一篇。
3. 支持亮/暗主题、字号、目录吸顶、阅读进度条。
4. 通过标签云、归档时间线、全文搜索发现内容。

**S4 — 内容管理与迁移**

1. 后台支持文章列表筛选（状态/标签/关键词）、批量发布/归档/删除。
2. 支持单篇导出 Markdown / 导出 `.ipynb`；支持导入 `.md` / `.ipynb`。
3. 支持站点级导出为静态站点包（Markdown 集合 + 元信息 JSON）。

---

## 4. 功能需求

### FR-1 用户与权限

| ID | 需求 | 优先级 |
| --- | --- | --- |
| FR-1.1 | 管理员使用用户名 + 密码登录，密码存储为加盐哈希（bcrypt/passlib） | P0 |
| FR-1.2 | 登录后颁发 JWT（Access Token），有效期可配置（默认 12 小时），前端持久化到 localStorage | P0 |
| FR-1.3 | 写操作（文章增删改、Notebook 修改、内核执行、设置变更）需鉴权；读操作（已发布文章）公开 | P0 |
| FR-1.4 | 提供"只读演示模式"开关：开启后，访客可在文章页执行代码（便于分享可复现内容）；默认关闭 | P1 |
| FR-1.5 | 未登录访问后台路由时跳转到登录页 | P0 |

### FR-2 文章管理

| ID | 需求 | 优先级 |
| --- | --- | --- |
| FR-2.1 | 文章字段：标题、Slug（自动生成，可编辑，唯一）、Markdown 正文、摘要、封面图 URL、状态、标签列表、分类、置顶、发布时间、更新时间、阅读量、字数、阅读时长 | P0 |
| FR-2.2 | 文章状态机：`draft → published → archived`，允许 `published → draft` 撤回 | P0 |
| FR-2.3 | 编辑器：左侧 Markdown 编辑、右侧实时预览（滚动同步），支持常用语法快捷插入 | P0 |
| FR-2.4 | 自动保存草稿（防抖 3s，本地 + 服务端双写） | P1 |
| FR-2.5 | 文章可关联 0 或 1 个 Notebook（`notebook_id`），正文通过占位标记 `:::notebook{id}` 引用 | P0 |
| FR-2.6 | 标签（Tag）多对多，支持新建、重命名、合并、删除；提供标签云 | P0 |
| FR-2.7 | 分类（Category）一对多，支持新建与管理 | P1 |
| FR-2.8 | 列表支持按状态、标签、关键词过滤，按时间/阅读量排序，分页（默认 10 条/页） | P0 |
| FR-2.9 | 全文搜索：对标题、摘要、正文做模糊匹配，结果高亮关键词 | P1 |
| FR-2.10 | 导入：Markdown 文件（含 Front Matter）、`.ipynb` 文件（自动转换为文章 + Notebook） | P1 |
| FR-2.11 | 导出：单篇 Markdown（带 Front Matter）、`.ipynb`；全站静态导出为 zip | P1 |

### FR-3 LLM 写作（Idea → 文章）

| ID | 需求 | 优先级 |
| --- | --- | --- |
| FR-3.1 | Idea 输入：灵感描述（必填，≤2000 字）+ 可选补充要求 | P0 |
| FR-3.2 | 生成参数：文风（技术深度 / 通俗科普 / 教程实战 / 随笔）、篇幅（短文 ~800 字 / 标准 ~1500 字 / 长文 ~3000 字）、语言（中文/英文）、是否包含可执行代码、代码主题 | P0 |
| FR-3.3 | 模型参数：provider（OpenAI 兼容接口）、model、temperature、max_tokens、base_url、api_key（服务端配置） | P0 |
| FR-3.4 | 流式输出：SSE（Server-Sent Events）逐 token 推送，前端增量渲染 | P0 |
| FR-3.5 | 生成产物结构化：标题、摘要、标签建议、Markdown 正文、可选的代码单元格列表 | P0 |
| FR-3.6 | 生成后处理动作（对当前草稿生效）：整体重写、扩写、精简、续写、重写标题、生成摘要、生成标签、正文翻译 | P1 |
| FR-3.7 | 灵感草稿箱：Idea 与生成结果持久化保存，支持历史回看、复用、删除 | P1 |
| FR-3.8 | 生成过程可中断（Abort），中断时保留已生成内容 | P1 |
| FR-3.9 | 未配置 LLM 凭据时，提供 **Mock 模式**（本地模板生成），保证系统可演示、可测试 | P0 |
| FR-3.10 | 记录生成元信息（模型、耗时、token 估算、prompt 版本）用于排查与展示 | P2 |

### FR-4 Jupyter 在线执行

| ID | 需求 | 优先级 |
| --- | --- | --- |
| FR-4.1 | Notebook 符合 nbformat 4.5 规范，支持 `code` / `markdown` 两类 Cell | P0 |
| FR-4.2 | Notebook CRUD：新建、重命名、删除、复制；Cell 的增删改与上下移动 | P0 |
| FR-4.3 | 内核生命周期：按需启动（首次执行时）、复用（同一 Notebook 复用同一内核）、空闲超时回收（默认 30 分钟）、手动重启/中断 | P0 |
| FR-4.4 | 执行单个 Cell：返回执行计数（execution_count）、状态、耗时、输出列表 | P0 |
| FR-4.5 | 执行全部 Cell（Run All）：按序执行，返回每个 Cell 的结果 | P1 |
| FR-4.6 | 输出类型支持：`stream`（stdout/stderr）、`execute_result`、`display_data`（图片 PNG/SVG、HTML、LaTeX）、`error`（异常回溯）、`update_display_data` | P0 |
| FR-4.7 | 流式推送：执行过程中通过 WebSocket 或 SSE 实时回传 stdout，长任务不阻塞页面 | P0 |
| FR-4.8 | 执行超时保护：单 Cell 默认 120s，超时自动中断并返回提示 | P0 |
| FR-4.9 | 内核状态查询：`starting / idle / busy / restarting / dead`，并在 UI 上展示与自动重连 | P1 |
| FR-4.10 | 变量浏览器（简化版）：执行 `who`/`dir()` 快照，展示当前内核中的变量名与类型 | P2 |
| FR-4.11 | 富媒体渲染：Matplotlib 图（PNG base64）、Pandas DataFrame（HTML 表格）、HTML 片段（受限渲染） | P1 |
| FR-4.12 | 安全：内核运行在独立进程；提供禁用危险操作的安全策略开关（可选限制 `os.system`、`subprocess`、`shutil.rmtree` 等） | P1 |
| FR-4.13 | 资源限制：最大并发内核数（默认 3）、单个内核最大内存提示、输出大小截断（单条输出默认 100KB） | P1 |
| FR-4.14 | 支持内核中断（Interrupt）与重启（Restart，重启后变量清空需提示） | P1 |
| FR-4.15 | 富文本单元格（markdown cell）支持渲染预览与编辑切换 | P1 |

### FR-5 前台阅读体验（参考主流博客）

| ID | 需求 | 优先级 |
| --- | --- | --- |
| FR-5.1 | 首页：Hero 区（站点标题、简介、统计数据）、文章卡片流、侧边栏（最新/热门/标签云/归档）、分页 | P0 |
| FR-5.2 | 文章详情页：标题、元信息、封面、TOC 目录（滚动高亮）、正文、标签、上一篇/下一篇、阅读进度条 | P0 |
| FR-5.3 | Markdown 渲染：GFM（表格、任务列表、删除线）、代码高亮、代码块复制按钮、链接外链处理、图片懒加载 | P0 |
| FR-5.4 | 内嵌 Notebook 区块：展示单元格与已保存输出，提供「运行」按钮（受 FR-1.4 控制） | P0 |
| FR-5.5 | 归档页：按年份/月份时间线聚合 | P1 |
| FR-5.6 | 标签页：标签云 + 点击筛选文章列表 | P1 |
| FR-5.7 | 搜索页：关键词搜索 + 结果高亮 + 空状态 | P1 |
| FR-5.8 | 主题切换：亮色/暗色/跟随系统，持久化选择 | P0 |
| FR-5.9 | 响应式：桌面（≥1280）、平板（768~1279）、移动（<768）三档适配 | P0 |
| FR-5.10 | 关于页：博主介绍、技能标签、联系方式、站点统计 | P1 |
| FR-5.11 | SEO 友好：页面标题/描述、Open Graph 元信息（前端注入）、可读的 Slug URL | P1 |
| FR-5.12 | 无障碍：语义化标签、焦点可见、对比度达标、键盘可操作 | P1 |

### FR-6 后台管理

| ID | 需求 | 优先级 |
| --- | --- | --- |
| FR-6.1 | 仪表盘：文章总数/已发布/草稿、总字数、总阅读量、近 30 天发布趋势、最近编辑 | P1 |
| FR-6.2 | 文章管理：表格列表 + 批量操作 + 快速搜索 + 状态切换 | P0 |
| FR-6.3 | 灵感工坊：Idea 输入、参数面板、流式生成、结果编辑器、历史记录 | P0 |
| FR-6.4 | 编辑器页：Markdown 编辑 + 预览 + 元数据侧栏 + Notebook 挂载 | P0 |
| FR-6.5 | Notebook 工作台：Cell 列表、运行控制、输出面板、内核状态、变量面板 | P0 |
| FR-6.6 | 设置页：站点信息、LLM 配置（连接测试）、Jupyter 配置（超时/并发/安全策略）、外观 | P1 |
| FR-6.7 | 导入导出中心：文件导入、单篇/全站导出 | P1 |

### FR-7 系统与非功能

| ID | 需求 | 优先级 |
| --- | --- | --- |
| FR-7.1 | 统一 API 响应结构与错误码，前端统一错误提示 | P0 |
| FR-7.2 | 结构化日志：请求日志、内核生命周期日志、LLM 调用日志（脱敏） | P1 |
| FR-7.3 | 健康检查接口 `/api/health`，包含内核池状态 | P0 |
| FR-7.4 | 数据默认存储于 SQLite，支持通过环境变量切换到 PostgreSQL | P1 |
| FR-7.5 | 一键启动脚本（Windows PowerShell / Unix Shell）与 README 快速开始 | P0 |
| FR-7.6 | 静态资源由前端构建产物提供，后端支持 SPA fallback 路由 | P0 |

---

## 5. 非功能需求

| 类别 | 要求 |
| --- | --- |
| 性能 | 文章列表接口 P95 < 200ms；文章详情 < 300ms；内核冷启动 < 8s；SSE 首字节 < 2s |
| 容量 | 支持 1000+ 篇文章、单篇 5 万字不卡顿（正文分页/虚拟化渲染） |
| 可靠性 | 内核崩溃自动重启；LLM 调用失败降级为提示并可重试；数据库写入失败不影响读 |
| 安全性 | 密码哈希存储；JWT 鉴权；内核进程隔离；输出大小限制；可选危险 API 拦截；密钥不落前端 |
| 可维护性 | 前后端分层清晰；类型标注齐全（Python type hints + TypeScript）；核心服务单元测试覆盖 ≥ 60% |
| 可移植性 | Docker Compose 一键部署；依赖版本锁定 |
| 兼容性 | 桌面端 Chrome/Edge/Firefox/Safari 最近两个大版本 |

---

## 6. 数据模型（概念层）

```
User ──1:N── Post ──N:M── Tag
              │
              └──N:1── Category
              │
              └──N:1── Notebook ──1:N── Cell(内联 JSON)
              
IdeaRun ──N:1── User        （Idea 生成历史）
IdeaRun ──0:1── Post        （由生成结果落库的文章）
Setting                     （KV 配置：站点/LLM/Jupyter）
```

### 6.1 实体字段（概要）

| 实体 | 主要字段 |
| --- | --- |
| User | id, username, password_hash, display_name, avatar_url, created_at |
| Post | id, title, slug, summary, content_md, cover_url, status, is_pinned, category_id, notebook_id, view_count, word_count, reading_minutes, published_at, created_at, updated_at |
| Tag | id, name, slug, color |
| Category | id, name, slug, description |
| Notebook | id, title, kernel_name, content(JSON: nbformat 结构), created_at, updated_at |
| IdeaRun | id, idea, params(JSON), result_md, title, summary, tags(JSON), status, model, latency_ms, post_id, created_at |
| Setting | key, value(JSON), updated_at |

---

## 7. 接口需求（概要）

所有接口前缀 `/api`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/login` | 登录获取 JWT |
| GET | `/api/auth/me` | 当前用户信息 |
| GET | `/api/posts` | 文章列表（分页/过滤，前台仅 published） |
| GET | `/api/posts/{slug}` | 文章详情 |
| POST | `/api/posts` | 创建文章（Admin） |
| PATCH | `/api/posts/{id}` | 更新文章（Admin） |
| DELETE | `/api/posts/{id}` | 删除文章（Admin） |
| POST | `/api/posts/{id}/publish` | 发布/撤回（Admin） |
| GET | `/api/tags`、`/api/categories` | 标签/分类列表 |
| GET | `/api/search?q=` | 全文搜索 |
| GET | `/api/archive` | 归档聚合 |
| POST | `/api/ideas/generate` | **SSE** 流式生成文章 |
| GET | `/api/ideas` | 生成历史 |
| POST | `/api/ideas/{id}/refine` | **SSE** 二次改写 |
| GET/POST/PATCH/DELETE | `/api/notebooks[/id]` | Notebook CRUD |
| POST | `/api/notebooks/{id}/execute` | 执行单个 Cell |
| POST | `/api/notebooks/{id}/execute-all` | 执行全部 |
| GET | `/api/notebooks/{id}/kernel/status` | 内核状态 |
| POST | `/api/notebooks/{id}/kernel/restart` \| `/interrupt` | 重启 / 中断 |
| DELETE | `/api/notebooks/{id}/kernel` | 关闭内核 |
| GET | `/api/notebooks/{id}/variables` | 变量快照 |
| GET/PUT | `/api/settings` | 配置读写（脱敏） |
| POST | `/api/settings/test-llm` | LLM 连通性测试 |
| GET | `/api/health` | 健康检查 |

---

## 8. 验收标准

| 编号 | 验收项 | 判定标准 |
| --- | --- | --- |
| AC-1 | 登录 | 使用默认管理员账号可登录；错误密码返回 401；携带 JWT 可访问写接口 |
| AC-2 | 文章 CRUD | 后台可创建/编辑/发布/归档/删除文章，前台同步可见/不可见 |
| AC-3 | 搜索与过滤 | 关键词可命中标题与正文；标签、归档页返回结果正确 |
| AC-4 | LLM 生成（Mock） | 未配置 Key 时输入 Idea 可流式产出带标题、摘要、正文、标签的完整 Markdown |
| AC-5 | LLM 生成（真实） | 配置 OpenAI 兼容 Key 后可真实流式生成，可中断 |
| AC-6 | 内核执行 | 向 Python 内核提交 `print("hi")` 返回 stdout `hi`；`1+1` 返回 `2` |
| AC-7 | 富媒体输出 | Matplotlib 图返回 PNG base64 并渲染；Pandas DataFrame 返回 HTML 表格；异常返回 traceback |
| AC-8 | 内核复用与回收 | 同一 Notebook 两次执行变量可共享；空闲超时后内核自动回收 |
| AC-9 | 中断与超时 | 执行 `while True: pass` 可手动中断；超时任务被自动中断并返回提示 |
| AC-10 | 文章内嵌 Notebook | 已发布文章详情页展示 Notebook 单元格与输出，点击运行可得到新结果 |
| AC-11 | 主题与响应式 | 亮/暗切换生效并持久化；1280/768/375 三种宽度下布局无错位 |
| AC-12 | 导入导出 | 导入 `.md`/`.ipynb` 成功；导出 Markdown 与 `.ipynb` 内容完整 |
| AC-13 | 自动化测试 | 后端 pytest 全绿；Playwright 覆盖首页/详情/后台登录/生成/执行 5 条主链路 |
| AC-14 | 文档 | README 含快速开始、目录结构、环境变量说明 |

---

## 9. 里程碑

| 阶段 | 交付物 | 说明 |
| --- | --- | --- |
| M1 | 需求 + 技术方案 + 记忆沉淀 | 本文档、`02-technical-design.md` |
| M2 | 后端骨架 + 数据层 + 文章/标签 API | 可通过 curl 完成文章 CRUD |
| M3 | LLM 生成服务（含 Mock）+ SSE | 灵感工坊可用 |
| M4 | Jupyter 内核服务 + Notebook API | 代码可在线执行 |
| M5 | 前台 UI（首页/详情/归档/标签/搜索/主题） | 阅读体验完整 |
| M6 | 后台 UI（仪表盘/文章/编辑器/灵感工坊/Notebook 工作台/设置） | 管理能力完整 |
| M7 | 自测 + Playwright 自动化 + Review 修复 | 质量达标 |
| M8 | README + 启动脚本 + Docker | 可交付 |

---

## 10. 风险与对策

| 风险 | 影响 | 对策 |
| --- | --- | --- |
| 未配置 LLM Key 导致核心演示失败 | 高 | 内置 Mock 生成模式（FR-3.9），默认开启 |
| Jupyter 内核进程泄漏 | 高 | 空闲回收 + 最大并发 + 服务退出时统一清理 + 健康检查暴露池状态 |
| 内核执行任意代码的安全风险 | 高 | 单用户自托管定位 + 可选安全策略（禁用危险模块）+ 输出截断 + 超时中断 |
| LLM 输出格式不稳定 | 中 | 强制 JSON/Markdown 结构输出 + 解析容错 + 失败重试 + 结果后处理 |
| 前端 Markdown 渲染 XSS | 中 | 渲染白名单（rehype-sanitize 或关闭 raw HTML） |
| 长文渲染卡顿 | 中 | 分块渲染 + 图片懒加载 + 目录虚拟化 |
| Windows 环境下 Jupyter 安装复杂 | 中 | 依赖最小化（jupyter_client + ipykernel），提供一键脚本与版本锁定 |

---

## 11. 附录：参考的标杆产品

- **静态博客**：Hexo（NexT/Butterfly 主题）、Hugo（PaperMod）、Jekyll（Chirpy）—— 参考信息架构（首页/归档/标签/分类）与卡片布局。
- **社区平台**：掘金、dev.to、Medium、少数派 —— 参考阅读页排版、目录、代码高亮、阅读体验细节。
- **Notebook 产品**：JupyterLab、Google Colab、Observable —— 参考单元格交互、执行状态指示、输出渲染方式。
- **AI 写作产品**：Notion AI、Jasper —— 参考灵感输入 → 参数调节 → 流式生成 → 二次改写的交互范式。
