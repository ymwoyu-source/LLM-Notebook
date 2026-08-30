from typing import Any

from app.core.errors import error_response  # noqa: F401  (便于统一导入)


def ok(data: Any = None, message: str = "ok") -> dict:
    return {"code": 0, "message": message, "data": data}


def page(items: list, total: int, page_no: int, page_size: int) -> dict:
    return ok({"items": items, "total": total, "page": page_no, "page_size": page_size})
