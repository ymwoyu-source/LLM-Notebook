from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.response import ok
from app.core.errors import AppError, ErrorCode
from app.core.security import create_access_token, verify_password
from app.db.models import User
from app.schemas.auth import LoginRequest, LoginResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])

# 简易登录失败限流：username -> (失败次数, 冷却截止时间戳)
_FAILED_ATTEMPTS: dict[str, tuple[int, float]] = {}
MAX_ATTEMPTS = 5
COOLDOWN_SECONDS = 60


@router.post("/login", response_model=dict)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    import time

    attempts, until = _FAILED_ATTEMPTS.get(payload.username, (0, 0.0))
    if attempts >= MAX_ATTEMPTS and time.time() < until:
        raise AppError(ErrorCode.FORBIDDEN, f"登录失败次数过多，请 {int(until - time.time())} 秒后重试", 403)

    user: User | None = db.query(User).filter(User.username == payload.username).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        attempts += 1
        _FAILED_ATTEMPTS[payload.username] = (attempts, time.time() + COOLDOWN_SECONDS)
        raise AppError(ErrorCode.BAD_CREDENTIALS, "用户名或密码错误", 401)

    _FAILED_ATTEMPTS.pop(payload.username, None)
    token = create_access_token(user.id)
    return ok(LoginResponse(access_token=token, user=UserOut.model_validate(user)).model_dump())


@router.get("/me", response_model=dict)
def me(user: User = Depends(get_current_user)):
    return ok(UserOut.model_validate(user).model_dump())


@router.post("/logout", response_model=dict)
def logout():
    # 无状态 JWT：前端清除本地 token 即可
    return ok({"logged_out": True})
