# P0 — 安全基线（阻断级）

> 依据：无安全基线则不可上线。参考飞书/云雀安全规范，认证、隔离、脱敏为三大红线。

## P0-1 JWT 签发密钥与管理员密码硬化

**现状**：`SECRET_KEY` 默认值 `"change-me-please..."`，`ADMIN_PASSWORD` 默认值 `"admin12345"`；登录页硬编码展示默认密码。
**风险**：密钥可被伪造任意 JWT；默认密码可直接接管系统。
**最小修复**：
- [ ] 启动时检测 `SECRET_KEY` 为默认值则拒绝启动（或强制打印警告+仅允许 localhost 访问）
- [ ] `ADMIN_PASSWORD` 为默认值时首次登录强制修改密码
- [ ] 登录页移除默认密码展示
- [ ] `.env.example` 中密钥/密码字段留空，注释标注"生产环境必改"

## P0-2 未捕获异常信息泄露

**现状**：全局异常处理器对未预期 Exception 直接返回 `str(exc)`，可能泄露堆栈/SQL/路径。
**最小修复**：
- [ ] `APP_ENV=prod` 时未捕获异常统一返回 `"服务器内部错误"`，仅日志记录详情
- [ ] 区分 `APP_ENV=dev`（返回详情）和 `prod`（脱敏）

## P0-3 SSE 流式输出无输入限制

**现状**：LLM chat 端点无 `max_tokens`/输入长度校验，可被滥用消耗配额。
**最小修复**：
- [ ] 后端对 `messages` 总长度设置上限（如 4096 token 估算）
- [ ] 前端对话输入限制 2000 字

## P0-4 导出接口 JWT 暴露于 URL

**现状**：`exportIpynb`/`exportSiteZip` 将 JWT 放 URL 查询参数，会出现在浏览器历史/代理日志。
**最小修复**：
- [ ] 改为 POST + 请求头 Authorization 方式；或使用短期一次性下载 Token
- [ ] 若保留 URL Token 方式，增加 Token 有效期 60s + 单次使用

---

# P1 — 生产可用性（上线必需）

> 依据：参考云雀多租户隔离与飞书企业部署规范，单租户也需满足基本的生产就绪条件。

## P1-1 SQLite → PostgreSQL 可切换路径

**现状**：SQLite 单文件、无 WAL 模式、无并发写入保护；归档页 `strftime` 硬编码 SQLite 方言。
**最小修复**：
- [ ] `session.py` 中 SQLite 启用 WAL 模式 + journal_mode
- [ ] 归档/统计 SQL 使用 SQLAlchemy `func` 抽象，消除 SQLite 方言依赖
- [ ] 验证 PostgreSQL 连接可用（添加 `psycopg2-binary` 到 requirements.txt）
- [ ] docker-compose 增加 PostgreSQL 可选服务定义

## P1-2 数据库迁移工具（Alembic）

**现状**：`Base.metadata.create_all` 每次启动执行，无版本化迁移。
**最小修复**：
- [ ] 引入 Alembic，初始化迁移目录
- [ ] 将现有 `create_all` 改为 `alembic upgrade head`
- [ ] seed 逻辑从 lifespan 迁移到 Alembic data migration

## P1-3 登录限流持久化

**现状**：`_FAILED_ATTEMPTS` 存进程内存，多进程失效且永不清理。
**最小修复**：
- [ ] 改用 SQLite/Redis 存储限流计数（带 TTL 自动过期）
- [ ] 或：单进程部署下改为 LRU 缓存 + 过期清理（可接受的单进程方案）

## P1-4 httpx 连接池复用

**现状**：`LLMService.stream_chat()` 每次新建 `AsyncClient`，无连接池复用。
**最小修复**：
- [ ] 模块级或应用生命周期级创建共享 `AsyncClient` 实例
- [ ] lifespan shutdown 时关闭连接池

## P1-5 容器安全加固

**现状**：Docker 以 root 运行、无健康检查、无资源限制。
**最小修复**：
- [ ] Dockerfile 添加非 root 用户 + `--chown`
- [ ] docker-compose 增加 `healthcheck` + `mem_limit`/`cpus`
- [ ] data 目录权限修正

## P1-6 依赖版本锁定

**现状**：`requirements.txt` 使用 `>=`，无版本上限。
**最小修复**：
- [ ] 改为 `==` 精确锁定（或 `~=` 兼容锁定）
- [ ] 生成 `requirements-lock.txt`（pip freeze）

---

# P2 — 可观测性与运维（生产增强）

> 依据：飞书/云雀均要求结构化日志 + 指标监控 + 告警。

## P2-1 结构化日志

**现状**：纯文本 stdout 日志，无 JSON 格式，无请求 ID。
**最小修复**：
- [ ] `APP_ENV=prod` 时输出 JSON 结构化日志
- [ ] 每个请求注入 `request_id`，贯穿日志链路

## P2-2 LLM 调用可观测

**现状**：无 LLM 调用耗时/Token 用量/成功率指标。
**最小修复**：
- [ ] 每次 LLM 调用记录：provider/model/latency_ms/token_usage/success
- [ ] 暴露 `/api/health` 中 LLM 统计摘要

## P2-3 内核池指标

**现状**：`/api/health` 仅返回内核数，无利用率/执行耗时/异常率。
**最小修复**：
- [ ] 记录内核执行次数/平均耗时/超时次数/崩溃次数
- [ ] `/api/health` 返回增强指标

---

# P3 — 前端质量（用户体验基线）

> 依据：飞书前端规范——类型安全、组件拆分、错误处理、性能优化。

## P3-1 类型安全治理

**现状**：API 层大量 `any`，组件内频繁 `any`，`PostDetail.prev_post/next_post` 为 `Optional[dict]`。
**最小修复**：
- [ ] API 层所有 `any` 替换为具体类型
- [ ] 后端 schema 中 `prev_post/next_post` 结构化定义
- [ ] `Page.items` 泛型类型保留

## P3-2 大文件拆分

**现状**：`admin.tsx` 710行、`ai-workbench.tsx` 877行。
**最小修复**：
- [ ] `admin.tsx` 按页面拆分为 `LoginPage.tsx`、`DashboardPage.tsx`、`PostsAdminPage.tsx`、`EditorPage.tsx`、`IdeaStudioPage.tsx`、`NotebookPage.tsx`、`SettingsPage.tsx`
- [ ] `ai-workbench.tsx` 拆分为 `ModelConfig.tsx`、`Assistant.tsx`、`DevTools.tsx`

## P3-3 路由懒加载

**现状**：所有页面同步导入，首屏加载慢。
**最小修复**：
- [ ] `App.tsx` 使用 `React.lazy` + `Suspense` 懒加载各页面
- [ ] Vite 自动 code splitting

## P3-4 错误处理增强

**现状**：`useAsync` 的 error 几乎未被使用；SSE 错误仅 toast 无重试。
**最小修复**：
- [ ] 各页面统一使用 `useAsync` 返回的 error 展示错误状态
- [ ] SSE 连接失败增加「重试」按钮

## P3-5 移动端后台适配

**现状**：后台侧栏 `md:flex`，移动端不可见且无汉堡菜单。
**最小修复**：
- [ ] AdminLayout 移动端添加汉堡菜单 + 抽屉侧栏
- [ ] 关键操作按钮保持可见

---

# P4 — 体验打磨（锦上添花）

> 依据：非核心路径，按需迭代。

## P4-1 Markdown XSS 防护增强

**现状**：`rehype-sanitize` 在 dependencies 但未启用。
**修复**：[ ] markdown.tsx 启用 `rehype-sanitize` 默认 schema

## P4-2 内核安全模式增强

**现状**：猴子补丁可被 `importlib.reload` 绕过。
**修复**：[ ] 文档标注安全模式为"最佳努力"而非"保证隔离"；生产分享场景建议 Docker 隔离

## P4-3 全文搜索优化

**现状**：LIKE 模糊搜索无索引，大数据量慢。
**修复**：[ ] PostgreSQL 下启用 `to_tsvector` 全文索引；SQLite 下添加 FTS5 虚拟表

## P4-4 前端代码规范

**现状**：无 ESLint/Prettier/Husky。
**修复**：[ ] 引入 ESLint + Prettier + lint-staged + husky

## P4-5 构建优化

**现状**：无 vendor chunk 分离、无 source map。
**修复**：[ ] Vite 配置 `manualChunks` 分离 vendor；`build.sourcemap: true`
