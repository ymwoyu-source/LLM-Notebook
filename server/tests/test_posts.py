def test_list_published_posts(client):
    resp = client.get("/api/posts")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["total"] >= 3
    for item in data["items"]:
        assert item["status"] == "published"


def test_search(client):
    resp = client.get("/api/search", params={"q": "GIL"})
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert any("GIL" in (it["title"] + it["content_md" if "content_md" in it else "summary"]) for it in items)


def test_tags_and_categories(client):
    assert client.get("/api/tags").status_code == 200
    assert client.get("/api/categories").status_code == 200


def test_archive(client):
    resp = client.get("/api/archive")
    assert resp.status_code == 200
    assert isinstance(resp.json()["data"], list)
    assert len(resp.json()["data"]) >= 1


def test_create_publish_get_delete(client, auth_headers):
    create = client.post(
        "/api/admin/posts",
        headers=auth_headers,
        json={"title": "测试文章A", "content_md": "# 标题\n正文内容", "status": "draft", "tag_names": ["测试标签"]},
    )
    assert create.status_code == 200
    post_id = create.json()["data"]["id"]
    slug = create.json()["data"]["slug"]
    assert create.json()["data"]["word_count"] > 0

    # 发布
    pub = client.post(f"/api/admin/posts/{post_id}/publish", headers=auth_headers, params={"publish": True})
    assert pub.status_code == 200
    assert pub.json()["data"]["status"] == "published"

    # 前台按 slug 可读
    get = client.get(f"/api/posts/{slug}")
    assert get.status_code == 200
    assert "content_md" in get.json()["data"]

    # 更新
    upd = client.patch(
        f"/api/admin/posts/{post_id}", headers=auth_headers, json={"title": "测试文章A-改", "summary": "新的摘要"}
    )
    assert upd.status_code == 200
    assert upd.json()["data"]["title"] == "测试文章A-改"

    # 删除
    dele = client.delete(f"/api/admin/posts/{post_id}", headers=auth_headers)
    assert dele.status_code == 200
    assert client.get(f"/api/posts/{slug}").status_code == 404


def test_duplicate_slug_rejected(client, auth_headers):
    r1 = client.post("/api/admin/posts", headers=auth_headers, json={"title": "唯一标题X", "content_md": "x"})
    assert r1.status_code == 200
    r2 = client.post("/api/admin/posts", headers=auth_headers, json={"title": "唯一标题X", "content_md": "y"})
    assert r2.status_code == 200
    slugs = {r1.json()["data"]["slug"], r2.json()["data"]["slug"]}
    assert len(slugs) == 2  # 自动追加序号


def test_overview_stats(client, auth_headers):
    resp = client.get("/api/stats/overview", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["published"] >= 3
    assert data["total_tags"] >= 1


def test_tag_filter_matches_name_and_slug(client, auth_headers):
    """标签筛选应同时兼容标签名（可能含大写/空格）与其 slug（小写）。

    复现缺陷：前端标签页传的是标签名 t.name，而后端早期仅按 Tag.slug 过滤，
    导致 name≠slug 的标签（如 "Transformer"→"transformer"）查不出数据。
    """
    create = client.post(
        "/api/admin/posts",
        headers=auth_headers,
        json={
            "title": "标签筛选验证文章",
            "content_md": "正文内容用于验证标签筛选。",
            "status": "published",
            "tag_names": ["Transformer"],
        },
    )
    assert create.status_code == 200
    pid = create.json()["data"]["id"]

    # 用标签名（混合大小写）查询应命中
    by_name = client.get("/api/posts", params={"tag": "Transformer"}).json()["data"]
    assert any(it["id"] == pid for it in by_name["items"]), "按标签名查询应命中"

    # 用 slug（小写）查询同样应命中
    by_slug = client.get("/api/posts", params={"tag": "transformer"}).json()["data"]
    assert any(it["id"] == pid for it in by_slug["items"]), "按标签 slug 查询应命中"

    client.delete(f"/api/admin/posts/{pid}", headers=auth_headers)


def test_sort_by_view_count_desc(client):
    """按浏览量排序（首页热门/搜索默认 Top10 依赖此能力）。"""
    resp = client.get("/api/posts", params={"sort": "view_count", "page_size": 20})
    assert resp.status_code == 200
    views = [it["view_count"] for it in resp.json()["data"]["items"]]
    assert views == sorted(views, reverse=True), "view_count 应降序"


def test_public_list_scoped_to_published(client, auth_headers):
    """归档页数据源契约：匿名列表仅含 published；page_size=100 合法（拉全量依赖此上限）。

    复现风险：管理员登录态下若不带 status，后端会返回全部状态（含草稿/归档），
    导致公开归档页混入未发布文章。前端已改为显式传 status=published，此处锁定后端契约。
    """
    draft = client.post(
        "/api/admin/posts",
        headers=auth_headers,
        json={"title": "归档不应出现的草稿", "content_md": "草稿正文", "status": "draft"},
    ).json()["data"]

    anon = client.get("/api/posts", params={"page_size": 100, "status": "published"}).json()["data"]
    assert all(it["status"] == "published" for it in anon["items"]), "status=published 应仅返回已发布"
    assert not any(it["id"] == draft["id"] for it in anon["items"]), "草稿不应出现在 published 列表"

    # page_size=100 是后端上限，归档页拉全量依赖它，必须 200 而非 422
    assert client.get("/api/posts", params={"page_size": 100}).status_code == 200

    client.delete(f"/api/admin/posts/{draft['id']}", headers=auth_headers)


def test_tag_filter_with_status_published(client, auth_headers):
    """标签页契约：tag + status=published 时，即使草稿带同名标签也不应出现在前台结果。"""
    pub = client.post(
        "/api/admin/posts",
        headers=auth_headers,
        json={"title": "标签状态验证-发布", "content_md": "x", "status": "published", "tag_names": ["状态标签Z"]},
    ).json()["data"]
    drf = client.post(
        "/api/admin/posts",
        headers=auth_headers,
        json={"title": "标签状态验证-草稿", "content_md": "x", "status": "draft", "tag_names": ["状态标签Z"]},
    ).json()["data"]

    items = client.get("/api/posts", params={"tag": "状态标签Z", "status": "published"}).json()["data"]["items"]
    ids = {it["id"] for it in items}
    assert pub["id"] in ids, "已发布文章应按标签命中"
    assert drf["id"] not in ids, "草稿不应出现在按 published 过滤的标签结果中"

    for pid in (pub["id"], drf["id"]):
        client.delete(f"/api/admin/posts/{pid}", headers=auth_headers)
