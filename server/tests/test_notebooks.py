def test_notebook_crud(client, auth_headers):
    create = client.post(
        "/api/notebooks",
        headers=auth_headers,
        json={"title": "测试笔记本", "content": {"cells": [{"cell_type": "code", "source": "1+1"}]}},
    )
    assert create.status_code == 200
    nb_id = create.json()["data"]["id"]

    get = client.get(f"/api/notebooks/{nb_id}")
    assert get.status_code == 200
    assert get.json()["data"]["title"] == "测试笔记本"
    cells = get.json()["data"]["content"]["cells"]
    assert len(cells) == 1

    # 追加 cell
    add = client.post(f"/api/notebooks/{nb_id}/cells", headers=auth_headers, json={"cell_type": "code", "source": "2+2"})
    assert add.status_code == 200
    assert len(add.json()["data"]["content"]["cells"]) == 2

    # 更新 cell
    upd = client.patch(
        f"/api/notebooks/{nb_id}/cells/0", headers=auth_headers, json={"source": "print('hello')"}
    )
    assert upd.status_code == 200
    assert upd.json()["data"]["content"]["cells"][0]["source"] == "print('hello')"

    # 移动
    move = client.post(
        f"/api/notebooks/{nb_id}/cells/0/move", headers=auth_headers, json={"direction": "down"}
    )
    assert move.status_code == 200
    assert move.json()["data"]["content"]["cells"][1]["source"] == "print('hello')"

    # 删除 cell
    dele = client.delete(f"/api/notebooks/{nb_id}/cells/1", headers=auth_headers)
    assert dele.status_code == 200
    assert len(dele.json()["data"]["content"]["cells"]) == 1

    # 重命名
    rename = client.patch(f"/api/notebooks/{nb_id}", headers=auth_headers, json={"title": "改名笔记本"})
    assert rename.status_code == 200

    # 删除
    destroy = client.delete(f"/api/notebooks/{nb_id}", headers=auth_headers)
    assert destroy.status_code == 200
