# LLM Notebook · 把 Jupyter 当作服务的 AI 个人博客

> 语言：[中文](README.md)（默认） · [English](README.en.md)

一个**自托管**的个人博客系统，差异化能力在于：

1. **AI 写作助手**：从一个 Idea（灵感）出发，流式生成结构化的 Markdown 博客文章（标题 / 摘要 / 标签 / 正文 / 代码），并可润色、扩写、精简、续写、翻译后一键发布。
2. **在线 Jupyter 执行**：文章可内嵌 Notebook 区块，读者/作者能在浏览器里**实时运行** Python 代码并查看富输出（文本 / HTML / 图片 / SVG / 错误栈），由后端进程内直管的 IPython 内核池驱动。
3. **完整的博客体验**：首页、文章详情（TOC / 阅读进度 / 上下篇）、归档、标签、搜索、亮暗主题、响应式，以及一套后台管理（仪表盘 / 文章 / 灵感工坊 / Notebook 工作台 / 设置 / 导入导出）。

> 单用户（博主）+ 匿名读者模型，非多租户 SaaS。未配置任何 LLM Key 时自动走 **Mock 模式**，开箱即可演示与测试。

---

## 系统预览

整个系统分为**前台阅读体验**与**后台 AI 创作与管理**两大区域，核心是把「AI 写作」与「可执行的 Jupyter Notebook」直接嵌进博客——文章不只是静态图文，而是能在浏览器里**实时运行**的代码叙事。

> 下列每个界面都预留了截图位（统一放在 `docs/images/`）。把**对应文件名**的图片放入该目录即会自动显示，无需改动本文；建议尺寸约 1440×900、PNG。文件名清单见 [`docs/images/README.md`](docs/images/README.md)。

### 前台 · 阅读体验

**首页**：首屏以「会跑的 notebook 单元格」为签名视觉，下方为最新文章流、按阅读量排序的**热门推荐**、标签与亮暗主题切换。

![首页](images/img_1.png)

**文章详情**：右侧目录（TOC）与顶部阅读进度条；正文中通过 `:::notebook{id=N}` 内嵌的 Notebook 单元格可直接运行 Python 并查看富输出（文本 / HTML / 图片 / 错误栈）；底部提供上一篇 / 下一篇导航。

![文章详情](images/img_2.png)

**归档 / 标签 / 搜索**：归档按年份分组；标签页按标签筛选文章；搜索页在无关键词时展示「热门文章 Top 10」，输入关键词则高亮命中。

![归档](images/img_3.png)

![标签筛选](images/img_4.png)

![搜索](docs/images/05-search.png)
![搜索](images/img_5.png)

### 后台 · AI 创作与管理（`/admin`）

**仪表盘**：站点概览——文章 / 浏览 / 标签统计与快捷入口。

![后台仪表盘](images/img_6.png)

**灵感工坊（AI 写作助手）**：输入一个想法，流式生成结构化文章（标题 / 摘要 / 标签 / 正文 / 代码）；生成中的模型思考过程折叠为「🧠 思考中」，完成后可润色 / 扩写 / 精简 / 续写 / 翻译，并一键发布。

![灵感工坊](images/img_7.png)

**Notebook 工作台**：在浏览器内编辑并实时运行代码单元格，管理内核（启动 / 中断 / 重启），保存富输出后嵌入文章。

![Notebook 工作台](images/img_8.png)

**文章管理**：列表 / 新建 / 编辑 / 发布 / 归档 / 删除，支持 Markdown 编辑与 Notebook 占位引用。

![文章管理](images/img_9.png)

**设置**：模型（Provider / Base URL / Key / 模型名 / 温度等）配置，`api_key` 回显时脱敏；站点信息与「访客是否可执行代码」开关。

![img_10.png](images/img_10.png)

**AI 工作台**：独立的模型调试与开发者工具（流式对话、JSON / Base64 / 哈希 / UUID 等）。

![AI 工作台](images/img_11.png)

---

## 技术栈

| 层 | 选型 |
| --- | --- |
| 后端 | Python 3.12 · FastAPI · SQLAlchemy 2.0 · Pydantic v2 · JWT(PyJWT) · bcrypt |
| LLM | OpenAI 兼容协议，`httpx` 直连流式；内置 Mock 兜底 |
| 内核 | `jupyter_client`(AsyncKernelManager) + `nbformat` + `ipykernel`，进程内内核池 |
| 流式 | SSE（`StreamingResponse`），心跳 15s |
| 前端 | React 18 · TypeScript · Vite · TailwindCSS · react-router · zustand · react-markdown · CodeMirror |
| 数据库 | SQLite（默认，`DATABASE_URL` 可切 PostgreSQL） |
| 测试 | pytest（含真实内核 slow 用例）+ 进程内 HTTP 冒烟 + Playwright E2E |

---

## 快速开始

### 环境要求
- Python 3.12+
- Node.js 18+（含 npm）

### 方式一：开发模式（前后端分离热重载）

```powershell
# 1) 安装后端依赖
cd server
python -m pip install -r requirements.txt

# 2) 一键启动后端(8000) + 前端 Vite(5173)
cd ..
pwsh -File scripts/dev.ps1
```

- 前端：<http://localhost:5173>（Vite 代理 `/api` → 8000）
- 后端：<http://localhost:8000>（Swagger 文档 `/docs`）
- 默认管理员：**admin / admin12345**

### 方式二：生产模式（单端口 8000 托管前后端）

```powershell
pwsh -File scripts/start.ps1
```

脚本会先把前端构建产物输出到 `server/static`，再由后端单端口托管。访问 <http://localhost:8000>。

### 方式三：Docker

```bash
# 构建并运行（默认 Mock 模式）
docker compose up --build
# 访问 http://localhost:8000 ；数据持久化在当前目录 ./data
```

接入真实模型时，在项目根建 `.env` 或注入环境变量：

```bash
LLM_PROVIDER=openai
LLM_API_KEY=sk-xxxx
LLM_MODEL=gpt-4o-mini
SECRET_KEY=<长随机串>
ADMIN_PASSWORD=<你的管理员密码>
```

---

## 配置

所有后端配置均可通过环境变量或 `server/.env` 覆盖，参见 [`server/.env.example`](server/.env.example)。关键项：

- `LLM_PROVIDER=mock|openai`：Mock 模式无需 Key，系统用本地模板生成，保证可演示/可测试。
- `ALLOW_GUEST_EXEC`：`true` 时前台访客可点击运行内嵌代码；默认 `false`（只读展示已保存输出）。
- `KERNEL_*`：内核名、最大并发、执行/空闲超时、安全模式。
- `SECRET_KEY` / `ADMIN_PASSWORD`：**生产环境务必修改**。
- `DATABASE_URL`：默认 SQLite，可切换 PostgreSQL。

> 密钥仅存服务端；配置接口返回时对 `api_key` 脱敏（`sk-****abcd`）。Notebook 输出的 HTML 渲染在 `sandbox="allow-scripts"`（无 `allow-same-origin`）的 iframe 中。

---

## 测试

```powershell
# 后端 pytest（含真实内核 slow 用例）+ HTTP 冒烟
pwsh -File scripts/test.ps1
# 跳过慢的内核用例
pwsh -File scripts/test.ps1 -SkipSlow
```

- **pytest**：`server/` 下 `python -m pytest`，覆盖鉴权 / 文章 / 笔记本 / Idea / 导出 / 内核。
- **HTTP 冒烟**：`scripts/smoke_test.py`，用 FastAPI `TestClient` 对完整 ASGI 应用（含建表、种子、内核池）做端到端验证，覆盖 35 项断言（健康、鉴权、文章 CRUD、AI 生成→保存、内核执行、设置脱敏、静态前端 SPA 回退等）。
- **Playwright E2E**：`cd web && npx playwright test`（需可运行 Chromium 的桌面环境）。

> 说明：在受限沙箱（无可用 Chromium 渲染进程）中，浏览器 E2E 会因 `Target crashed` 无法执行；此时以 **HTTP 冒烟测试**作为端到端验证的可靠替代，它已在该环境全绿通过。

---

## 项目结构

```
llm-notebook/
├── docs/                     # 需求规格 / 技术方案 / 测试报告
├── server/                   # FastAPI 后端
│   ├── app/
│   │   ├── api/routers/      # auth / posts / notebooks / ideas / settings / health / import_export
│   │   ├── core/             # config / security / errors / logging
│   │   ├── db/               # models / session / seed
│   │   ├── schemas/          # Pydantic 模型
│   │   ├── services/         # llm_service / kernel_manager / notebook_service / export_service
│   │   └── main.py           # 入口（lifespan：建表 / 种子 / 内核池）
│   ├── static/               # 前端构建产物（生产模式由后端托管）
│   ├── data/                 # SQLite 数据文件
│   └── requirements.txt
├── web/                      # React 前端
│   ├── src/
│   │   ├── api/              # client(含 SSE) / posts / notebooks / ideas / settings / types
│   │   ├── components/       # ui / layout / markdown / blog / notebook
│   │   ├── pages/            # public（前台）/ admin（后台）
│   │   ├── store/            # authStore / themeStore / toastStore
│   │   └── hooks/ lib/
│   └── e2e/                  # Playwright 用例
├── scripts/                  # dev / build / start / test / smoke_test
├── Dockerfile
└── docker-compose.yml
```

---

## 核心设计要点

- **统一响应体** `{code, message, data}`；后台写接口统一 `/api/admin/*` 前缀 + `require_admin` 依赖；公开读接口不加前缀。
- **Notebook 以完整 nbformat JSON 单列存储**（`notebooks.content`），不做 cell 关系表；文章通过正文占位块 `:::notebook{id=N}` 引用。
- **进程内内核池**：按 notebook 维度懒启动内核、空闲回收、支持重启/中断，不引入 Jupyter Server / Kernel Gateway。
- **流式协议 SSE**：生成与执行输出均以 SSE 推送，含心跳防代理缓冲。

更多细节见 [`docs/01-requirements.md`](docs/01-requirements.md) 与 [`docs/02-technical-design.md`](docs/02-technical-design.md)。
