import json


def parse_sse(text: str) -> dict:
    """把 SSE 文本解析为 {event: payload} 列表。"""
    events = {}
    blocks = [b for b in text.split("\n\n") if b.strip()]
    for block in blocks:
        event = None
        data_lines = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())
        if not event:
            continue
        payload = "\n".join(data_lines)
        try:
            events.setdefault(event, []).append(json.loads(payload))
        except json.JSONDecodeError:
            events.setdefault(event, []).append(payload)
    return events


def test_generate_mock_sse_and_save(client, auth_headers):
    resp = client.post(
        "/api/ideas/generate",
        json={"idea": "用一句话解释注意力机制", "style": "popular", "length": "short", "with_code": False},
    )
    assert resp.status_code == 200
    events = parse_sse(resp.text)
    assert "meta" in events, events.keys()
    assert "delta" in events, events.keys()
    assert "done" in events, events.keys()

    done = events["done"][0]
    assert done.get("title")
    assert done.get("content_md")
    run_id = done["run_id"]

    # 保存为文章
    save = client.post(
        f"/api/ideas/{run_id}/save",
        headers=auth_headers,
        json={
            "title": done["title"],
            "summary": done.get("summary", ""),
            "content_md": done["content_md"],
            "tags": done.get("tags", []),
            "status": "published",
        },
    )
    assert save.status_code == 200, save.text
    slug = save.json()["data"]["slug"]
    # 前台可读
    get = client.get(f"/api/posts/{slug}")
    assert get.status_code == 200


def test_idea_history_and_delete(client, auth_headers):
    resp = client.get("/api/ideas", headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert len(items) >= 1
    run_id = items[0]["id"]
    assert client.delete(f"/api/ideas/{run_id}", headers=auth_headers).status_code == 200


def test_refine_sse(client, auth_headers):
    # 构造一条生成记录
    create = client.post(
        "/api/ideas/generate",
        json={"idea": "写一个 Python 装饰器教程", "length": "standard", "with_code": True},
    )
    run_id = parse_sse(create.text)["done"][0]["run_id"]
    content = parse_sse(create.text)["done"][0]["content_md"]

    resp = client.post(
        f"/api/ideas/{run_id}/refine",
        headers=auth_headers,
        json={"content_md": content, "action": "summary"},
    )
    assert resp.status_code == 200
    events = parse_sse(resp.text)
    assert "done" in events
