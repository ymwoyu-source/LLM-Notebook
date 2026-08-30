"""API 依赖注入：数据库会话、当前用户、管理员鉴权。"""
from typing import Iterator, Optional

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import SessionLocal


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _extract_token(request: Request) -> Optional[str]:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    # 兼容查询参数（便于 curl / 测试）
    token = request.query_params.get("token")
    return token


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _extract_token(request)
    if not token:
        raise UnauthorizedError("请先登录")
    payload = decode_access_token(token)
    if not payload:
        raise UnauthorizedError("登录状态已失效，请重新登录")
    user = db.get(User, int(payload.get("sub", 0)))
    if user is None:
        raise UnauthorizedError("用户不存在")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    # 单用户系统：所有登录用户即为管理员
    return user


def optional_user(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    token = _extract_token(request)
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload:
        return None
    return db.get(User, int(payload.get("sub", 0)))


def assert_guest_exec_allowed(db: Session, is_admin: bool) -> None:
    """访客执行代码的开关校验。"""
    if is_admin:
        return
    if not _guest_exec_enabled(db):
        raise ForbiddenError("站点未开启访客执行权限，请先登录")


def _guest_exec_enabled(db: Session) -> bool:
    from app.core.config import settings as app_settings
    from app.db.models import Setting

    row = db.get(Setting, "site")
    if row and isinstance(row.value, dict) and "allow_guest_exec" in row.value:
        return bool(row.value["allow_guest_exec"])
    return bool(app_settings.ALLOW_GUEST_EXEC)
