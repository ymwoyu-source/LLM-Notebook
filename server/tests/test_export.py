def test_export_post_markdown(client, auth_headers):
    # 先创建文章
    create = client.post(
        "/api/admin/posts", headers=auth_headers, json={"title": "导出测试B", "content_md": "# 你好\n世界"}
    )
    post_id = create.json()["data"]["id"]
    resp = client.get(f"/api/export/post/{post_id}.md", headers=auth_headers)
    assert resp.status_code == 200
    assert "title: 导出测试B" in resp.text
    assert resp.headers["content-type"].startswith("text/markdown")


def test_import_markdown(client, auth_headers):
    md = "---\ntitle: 导入文章C\nslug: import-c\nstatus: draft\ntags: [导入]\n---\n\n# 正文\n这是导入的内容\n"
    files = {"file": ("import-c.md", md.encode("utf-8"), "text/markdown")}
    resp = client.post("/api/import/markdown", headers=auth_headers, files=files)
    assert resp.status_code == 200, resp.text
    slug = resp.json()["data"]["slug"]
    get = client.get(f"/api/posts/{slug}")
    # draft 状态下匿名不可读
    assert get.status_code == 404
    get_auth = client.get(f"/api/admin/posts/{resp.json()['data']['id']}", headers=auth_headers)
    assert get_auth.status_code == 200


def test_export_site_zip(client, auth_headers):
    resp = client.get("/api/export/site.zip", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/zip")
