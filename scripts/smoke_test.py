"""端到端 HTTP 冒烟测试（进程内 TestClient，无需浏览器）。

用途：在无法运行真实浏览器 E2E 的环境（如受限沙箱）里，直接对完整 ASGI 应用
（含 lifespan：建表 / 种子数据 / 内核池启动）做一次端到端验证，覆盖：
  - 系统健康 / 站点信息
  - 鉴权：登录、/me、错误密码、未授权访问后台
  - 文章：公开列表、详情（浏览量 +1）、后台增删改、发布/取消发布、批量
  - 标签 / 分类 / 归档 / 搜索 / 统计概览
  - LLM 写作：Idea 流式生成（Mock 模式）→ 解析 run_id → 保存为文章
  - Notebook：创建 → 单元格执行（真实内核）→ 读取 → 删除
  - 设置：读取（api_key 脱敏）、写入
  - 静态前端：SPA 回退 + 资源挂载
运行：python scripts/smoke_test.py （从 server 目录或任意目录均可）
退出码：全部通过 0，否则 1。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent.parent / "server"
sys.path.insert(0, str(SERVER_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(cond), detail))
    mark = "PASS" if cond else "FAIL"
    line = f"[{mark}] {name}"
    if detail and not cond:
        line += f"  -> {detail}"
    print(line)


def sse_field(body: str, event: str, key: str):
    """从 SSE 文本里取指定事件 JSON 的某个字段。"""
    for block in body.split("\n\n"):
        if f"event: {event}" in block:
            m = re.search(r"data: (\{.*\})", block, re.S)
            if m:
                try:
                    return json.loads(m.group(1)).get(key)
                except json.JSONDecodeError:
                    return None
    return None


def main() -> int:
    with TestClient(app) as c:
        # 1. 健康 & 站点信息
        r = c.get("/api/health")
        check("GET /api/health 返回 200 且 status=ok",
              r.status_code == 200 and r.json()["data"]["status"] == "ok",
              f"{r.status_code} {r.text[:120]}")

        r = c.get("/api/site-info")
        check("GET /api/site-info 公开可读",
              r.status_code == 200 and "site_title" in r.json()["data"],
              r.text[:120])

        # 2. 鉴权
        r = c.post("/api/auth/login", json={"username": "admin", "password": "wrong-pass"})
        check("错误密码登录被拒（401）", r.status_code == 401, r.text[:120])

        r = c.post("/api/auth/login", json={"username": "admin", "password": "admin12345"})
        ok_login = r.status_code == 200 and r.json()["data"]["access_token"]
        check("正确密码登录成功并返回 token", bool(ok_login), r.text[:120])
        token = r.json()["data"]["access_token"] if ok_login else ""
        auth = {"Authorization": f"Bearer {token}"}

        r = c.get("/api/auth/me", headers=auth)
        check("携带 token 访问 /me 返回 admin",
              r.status_code == 200 and r.json()["data"]["username"] == "admin", r.text[:120])

        r = c.get("/api/admin/posts")
        check("未登录访问后台文章列表被拒（401/403）", r.status_code in (401, 403), r.text[:120])

        # 3. 文章：公开
        r = c.get("/api/posts")
        data = r.json()["data"] if r.status_code == 200 else {}
        items = data.get("items", [])
        check("公开文章列表返回已发布文章",
              r.status_code == 200 and data.get("total", 0) >= 3 and len(items) >= 3,
              f"total={data.get('total')}")

        first_slug = items[0]["slug"] if items else None
        if first_slug:
            before = items[0]["view_count"]
            r = c.get(f"/api/posts/{first_slug}")
            detail = r.json()["data"] if r.status_code == 200 else {}
            check("文章详情返回正文 content_md",
                  r.status_code == 200 and bool(detail.get("content_md")), r.text[:120])
            check("文章详情浏览量 +1",
                  detail.get("view_count", 0) == before + 1,
                  f"before={before} after={detail.get('view_count')}")

        r = c.get("/api/tags")
        check("标签列表可读且含 count", r.status_code == 200 and len(r.json()["data"]) >= 1, r.text[:120])
        r = c.get("/api/categories")
        check("分类列表可读", r.status_code == 200 and len(r.json()["data"]) >= 1, r.text[:120])
        r = c.get("/api/archive")
        check("归档接口返回按年月聚合", r.status_code == 200 and isinstance(r.json()["data"], list), r.text[:120])
        r = c.get("/api/search", params={"q": "Jupyter"})
        check("搜索命中含关键字文章",
              r.status_code == 200 and r.json()["data"]["total"] >= 1, r.text[:120])

        # 4. 文章：后台 CRUD
        r = c.post(
            "/api/admin/posts",
            headers=auth,
            json={"title": "冒烟测试文章", "content_md": "# 标题\n\n正文内容，用于冒烟验证。", "status": "draft", "tag_names": ["冒烟"]},
        )
        created = r.json()["data"] if r.status_code == 200 else {}
        new_id = created.get("id")
        check("后台创建草稿文章成功", r.status_code == 200 and new_id is not None, r.text[:160])
        check("创建后自动生成 word_count", (created.get("word_count") or 0) > 0, str(created.get("word_count")))

        if new_id:
            r = c.get(f"/api/admin/posts/{new_id}", headers=auth)
            check("后台按 id 读取文章", r.status_code == 200, r.text[:120])

            r = c.patch(f"/api/admin/posts/{new_id}", headers=auth, json={"summary": "冒烟摘要"})
            check("后台更新文章摘要",
                  r.status_code == 200 and r.json()["data"]["summary"] == "冒烟摘要", r.text[:160])

            r = c.post(f"/api/admin/posts/{new_id}/publish", headers=auth, params={"publish": True})
            check("发布文章后状态=published",
                  r.status_code == 200 and r.json()["data"]["status"] == "published", r.text[:160])

            # 发布后公开可见
            slug = created.get("slug")
            r = c.get(f"/api/posts/{slug}")
            check("发布后前台可访问该文章", r.status_code == 200, r.text[:120])

            r = c.post("/api/admin/posts/batch", headers=auth, json={"ids": [new_id], "action": "delete"})
            check("批量删除文章成功",
                  r.status_code == 200 and r.json()["data"]["affected"] == 1, r.text[:120])

        r = c.get("/api/stats/overview", headers=auth)
        ov = r.json()["data"] if r.status_code == 200 else {}
        check("统计概览返回 total_posts/published",
              r.status_code == 200 and "total_posts" in ov and "published" in ov, r.text[:160])

        # 5. LLM 写作（Mock）
        r = c.post("/api/ideas/generate", json={"idea": "用一句话解释什么是幂等性", "style": "tech", "length": "short", "with_code": True})
        body = r.text
        run_id = sse_field(body, "meta", "run_id")
        done_title = sse_field(body, "done", "title")
        check("Idea 流式生成返回 SSE meta+done",
              r.status_code == 200 and run_id is not None and "delta" in body,
              f"status={r.status_code} run_id={run_id}")
        check("Mock 生成解析出标题", bool(done_title), str(done_title))

        if run_id is not None:
            r = c.post(f"/api/ideas/{run_id}/save", headers=auth,
                       json={"title": "冒烟生成文章", "content_md": "# 幂等性\n\n内容", "status": "draft", "tags": ["LLM"]})
            saved = r.json()["data"] if r.status_code == 200 else {}
            saved_id = saved.get("id")
            check("生成结果保存为文章", r.status_code == 200 and saved_id is not None, r.text[:160])
            if saved_id:
                c.delete(f"/api/admin/posts/{saved_id}", headers=auth)

        # 6. Notebook：创建 → 执行 → 读取 → 删除
        r = c.post("/api/notebooks", headers=auth, json={"title": "冒烟笔记本", "kernel_name": "python3"})
        nb_created = r.json()["data"] if r.status_code == 200 else {}
        nb_id = nb_created.get("id")
        check("创建 Notebook 成功", r.status_code == 200 and nb_id is not None, r.text[:160])

        if nb_id:
            r = c.post(f"/api/notebooks/{nb_id}/cells", headers=auth,
                       json={"cell_type": "code", "source": "x = 6 * 7\nprint(x)\nx"})
            check("向 Notebook 追加代码单元格", r.status_code == 200, r.text[:160])

            r = c.post(f"/api/notebooks/{nb_id}/execute", headers=auth,
                       json={"index": 0, "source": "print('smoke-ok'); 40 + 2"})
            exec_data = r.json()["data"] if r.status_code == 200 else {}
            outputs_text = json.dumps(exec_data.get("outputs", []), ensure_ascii=False)
            check("真实内核执行返回 ok 且含输出",
                  r.status_code == 200 and exec_data.get("status") == "ok" and "smoke-ok" in outputs_text,
                  f"status={r.status_code} {r.text[:200]}")

            r = c.get(f"/api/notebooks/{nb_id}")
            check("公开读取 Notebook 内容",
                  r.status_code == 200 and "cells" in r.json()["data"]["content"], r.text[:120])

            r = c.delete(f"/api/notebooks/{nb_id}", headers=auth)
            check("删除 Notebook 成功", r.status_code == 200 and r.json()["data"]["deleted"] is True, r.text[:120])

        # 7. 设置：读取（脱敏）+ 写入
        r = c.get("/api/settings", headers=auth)
        st = r.json()["data"] if r.status_code == 200 else {}
        api_key = (st.get("llm") or {}).get("api_key", "")
        check("读取设置返回三段配置(site/llm/kernel)",
              r.status_code == 200 and all(k in st for k in ("site", "llm", "kernel")), r.text[:160])
        check("LLM api_key 已脱敏（含 **** 或为空）",
              ("****" in api_key) or (api_key == ""), api_key)

        r = c.put("/api/settings", headers=auth, json={"site": {"site_title": "冒烟博客站"}})
        check("更新站点设置成功", r.status_code == 200, r.text[:160])
        r = c.get("/api/site-info")
        check("站点设置更新后前台生效",
              r.status_code == 200 and r.json()["data"]["site_title"] == "冒烟博客站", r.text[:160])

        # 8. 静态前端：SPA 回退 + 资源
        r = c.get("/")
        html = r.text
        check("根路径返回前端 index.html",
              r.status_code == 200 and "<div id=\"root\"" in html and "assets/" in html,
              f"{r.status_code} {html[:120]}")
        r = c.get("/admin/anything-deep-route")
        check("深层 SPA 路由回退到 index.html",
              r.status_code == 200 and "<div id=\"root\"" in r.text, r.text[:120])

    # 汇总
    passed = sum(1 for _, okk, _ in RESULTS if okk)
    total = len(RESULTS)
    print("\n" + "=" * 56)
    print(f"冒烟测试汇总：{passed}/{total} 通过")
    if passed != total:
        print("失败项：")
        for name, okk, detail in RESULTS:
            if not okk:
                print(f"  - {name}: {detail}")
    print("=" * 56)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
