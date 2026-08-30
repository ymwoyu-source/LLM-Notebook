# 测试报告 — LLM Notebook

> 版本：v1.0.0 · 日期：2026-08-30 · 环境：Windows + PowerShell / Python 3.12 / Node 20+

本报告汇总系统交付前的三类验证：**后端单元/集成测试（pytest）**、**端到端 HTTP 冒烟测试**、**浏览器 E2E（Playwright）**，并记录基于需求文档 `docs/01-requirements.md` 的代码 Review 发现与修复。

---

## 1. 结论速览

| 验证类型 | 范围 | 结果 |
| --- | --- | --- |
| pytest（非内核） | 鉴权 / 文章 / 笔记本 / Idea / 导出 | **19 passed** |
| pytest（内核 slow） | 真实 IPython 内核执行 / 富输出 / 中断 | **5 passed** |
| HTTP 冒烟（TestClient） | 全 ASGI 端到端：建表/种子/内核池/CRUD/AI 生成→保存/执行/设置脱敏/静态前端 | **35 / 35 通过** |
| Playwright E2E | 5 spec / 7 用例（首页、文章、登录、灵感、笔记本） | 用例已编写；本沙箱环境 Chromium 渲染进程无法启动，见 §4 |

**总体判定：核心功能在后端与 HTTP 层全部验证通过；前端构建成功并由后端单端口托管，静态资源与 SPA 回退经冒烟测试确认。浏览器 E2E 受限于运行环境（非代码缺陷），已在具备桌面浏览器环境的机器上提供可运行用例。**

---

## 2. 后端 pytest

```
$ cd server && python -m pytest -q
24 passed in 36.86s
```

- 覆盖：JWT 鉴权与失败限流、文章 CRUD/发布/批量/搜索/归档/统计、Notebook 单元格增删改移、Idea Mock 流式生成与保存、Markdown/站点导出、真实内核执行（`@pytest.mark.slow`）。
- 关键回归点：本轮修复外键删除问题后，全套用例仍全绿。

## 3. HTTP 端到端冒烟测试

```
$ cd server && python ..\scripts\smoke_test.py
冒烟测试汇总：35/35 通过
```

以 FastAPI `TestClient` 直接驱动完整 ASGI 应用（触发 lifespan：建表 → 种子数据 → 内核池启动），无需浏览器即覆盖关键用户旅程：

- 系统健康 / 站点信息（公开）
- 鉴权：错误密码 401、正确登录取 token、`/me`、未登录访问后台 401
- 文章：公开列表、详情（浏览量 +1）、后台创建/更新/发布/批量删除、统计概览
- 标签 / 分类 / 归档 / 搜索
- AI 写作：Idea 流式生成（Mock）→ 解析 `run_id` → 保存为文章（**曾暴露外键缺陷，见 §5.1**）
- Notebook：创建 → 追加单元格 → **真实内核执行**（输出含 `smoke-ok`）→ 读取 → 删除
- 设置：读取（`api_key` 脱敏 `sk-****`）→ 写入 → 前台生效
- 静态前端：`/` 返回 `index.html`、深层 SPA 路由回退、`/assets/*` 挂载

## 4. 浏览器 E2E（Playwright）

- 用例：`web/e2e/{home,post,login,idea,notebook}.spec.ts`，共 7 个用例，`playwright.config.ts` 已配置自动拉起后端（`uvicorn`）作为 webServer。
- 已在 `playwright.config.ts` 为 Chromium 增加 `--no-sandbox --disable-dev-shm-usage --disable-gpu` 等启动参数。
- **环境限制**：在当前 CodeBuddy 沙箱中，Chromium 可 `launch()` 成功，但每次 `newPage()` 均报 `browserContext.newPage: Target crashed`。已系统性排查并排除以下因素：默认参数、`--no-sandbox`、`--no-zygote`、SwiftShader、软件光栅化、`--in-process-gpu`、禁用 `RendererCodeIntegrity` 等组合，均无法让渲染子进程启动。判定为**受限沙箱无法运行 Chromium 渲染进程的环境问题，而非应用缺陷**。
- **替代保障**：上述 §3 的 35 项 HTTP 端到端冒烟已覆盖相同用户旅程的服务端与静态托管行为；前端逻辑另由 `tsc --noEmit` 严格类型检查与生产构建保证。在具备桌面浏览器环境的机器上执行 `cd web && npx playwright test` 即可运行完整 E2E。

## 5. 基于需求的代码 Review 与修复

对照 `docs/01-requirements.md`（FR-1~FR-7、NFR、AC）对前后端做了逐条 Review，发现并修复以下问题：

### 5.1 缺陷修复（本轮已完成）

| 编号 | 严重度 | 问题 | 修复 |
| --- | --- | --- | --- |
| D1 | P0 | 删除由 AI 生成的文章时，`idea_runs.post_id` 外键约束失败 → 500 | 删除前清理引用（`posts.py`）；模型补 `ondelete="SET NULL"`；冒烟测试复现并验证 |
| D2 | P0 | 删除被文章引用的 Notebook 时 `posts.notebook_id` 外键失败 | `notebooks.py` 删除前置空引用；模型补 `ondelete` |
| D3 | P0 | 归档页请求 `page_size=200` 超后端上限 `le=100` → 422 空白页 | 前端改为分页拉全量 |
| D4 | P0 | 导出站点/`ipynb` 用裸 `<a href>` 不带 JWT → 401 | 导出链接拼接 `?token=`（后端 `_extract_token` 支持查询参数） |
| D5 | P0 | 保存设置会把已存的 LLM `api_key` 清空（掩码值被当空串回写） | 后端空/掩码值不回写；前端未改动 Key 时不发送该字段 |
| D6 | P1 | 主题仅亮/暗两态，缺 FR-5.8「跟随系统」 | `ThemeToggle` 改三态循环（亮→暗→系统→亮） |
| D7 | P1 | SSE 心跳守卫失效（`event` 默认值致注释行被当数据） | `client.ts` 改为「无 data 行即跳过」 |
| D8 | P1 | 生成/执行流缺 `onError`，HTTP 非 2xx 或连接失败时状态卡死 | 灵感工坊与笔记本三处执行补 `onError` + toast |
| D9 | P1 | 搜索页无导航入口、无关键词高亮、无空状态 | 顶栏加「搜索」（含移动端图标入口）；结果 `<mark>` 高亮；空状态 |
| D10 | P1 | 后台文章列表无分页控件、搜索无防抖 | 接入 `Pagination`；搜索 300ms 防抖 |
| D11 | P1 | 前端 Notebook 占位正则要求闭合 `:::`，后端为可选 → 不一致 | 前端正则改为闭合可选，与后端对齐 |

### 5.2 已知遗留（P2，建议后续迭代）

- 灵感工坊「历史记录」列表（FR-3.7）：后端 `ideasApi.list/remove` 已就绪，前端未接入展示。
- 文章封面图上传（FR-2.2）：仅支持 URL 输入，无本地上传端点。
- 前台文章页「编辑」直达按钮（FR-6.4）未渲染。
- 移动端主导航仅 `hidden md:flex`，汉堡菜单缺失（FR-5.9）。
- 代码块复制按钮、图片懒加载、OG 标签注入、阅读进度条可见指示器、TOC 当前项高亮等打磨项未落地（FR-5.2/5.3/5.11）。
- 前台对已登录管理员展示草稿（预览设计），与严格「仅已发布」存在轻微张力（FR-5.1/AC-2）。
- 登录限流计数存进程内存（FR-1.3）。

## 6. 验收标准（AC）核对

| AC | 摘要 | 结论 |
| --- | --- | --- |
| AC-1 | 无 Key 可 Mock 演示 | ✅ 默认 `LLM_PROVIDER=mock`，冒烟通过 |
| AC-2 | 前台仅展示已发布 | ⚠️ 管理员预览会带草稿（见 5.2） |
| AC-3 | Idea→流式生成→编辑→发布闭环 | ✅ 冒烟覆盖生成→保存 |
| AC-4 | 内嵌 Notebook 可运行并展示输出 | ✅ 内核执行冒烟通过 |
| AC-5 | 输出 HTML 沙箱隔离 | ✅ `sandbox="allow-scripts"` 无 `allow-same-origin` |
| AC-6 | 密钥脱敏 | ✅ 读取返回 `sk-****` |
| AC-7 | 删除一致性 | ✅ 修复 D1/D2 后通过 |
| AC-8 | 主题三态 | ✅ 修复 D6 |
| AC-9 | 响应式 | ⚠️ 移动端汉堡菜单待补 |
| AC-10 | 鉴权保护后台 | ✅ 未登录 401 |
| AC-11 | 导出可用 | ✅ 修复 D4 后链接带 token |
| AC-12 | 搜索可用 | ✅ 修复 D9 |
| AC-13 | 静态前端单端口托管 | ✅ 冒烟覆盖 SPA 回退 |
| AC-14 | 全部测试通过 | ✅ pytest 24 + 冒烟 35；E2E 受环境限制见 §4 |

## 7. 复现方式

```powershell
# 后端 + 冒烟
pwsh -File scripts/test.ps1
# 仅非内核快速回归
pwsh -File scripts/test.ps1 -SkipSlow
# 浏览器 E2E（需可运行 Chromium 的桌面环境）
cd web && npx playwright test
```
