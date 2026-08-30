"""统一错误码与业务异常。"""
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ErrorCode:
    OK = 0

    # 1xxxx 认证与授权
    UNAUTHORIZED = 10001  # 未登录
    BAD_CREDENTIALS = 10002  # 用户名或密码错误
    FORBIDDEN = 10003  # 无权限
    TOKEN_EXPIRED = 10004

    # 2xxxx 资源
    NOT_FOUND = 20001
    ALREADY_EXISTS = 20002
    CONFLICT = 20003

    # 3xxxx 参数
    INVALID_PARAM = 30001

    # 4xxxx LLM
    LLM_NOT_CONFIGURED = 40001
    LLM_CALL_FAILED = 40002
    LLM_TIMEOUT = 40003
    LLM_PARSE_FAILED = 40004

    # 5xxxx 内核
    KERNEL_START_FAILED = 50001
    KERNEL_EXEC_TIMEOUT = 50002
    KERNEL_UNAVAILABLE = 50003
    KERNEL_BUSY = 50004
    KERNEL_LIMIT_REACHED = 50005

    # 9xxxx 其它
    INTERNAL_ERROR = 90001


class AppError(Exception):
    """业务异常：会被全局异常处理器转为统一 JSON 响应。"""

    def __init__(
        self,
        code: int,
        message: str,
        status_code: int = 400,
        data: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.data = data


class NotFoundError(AppError):
    def __init__(self, message: str = "资源不存在") -> None:
        super().__init__(ErrorCode.NOT_FOUND, message, 404)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "请先登录") -> None:
        super().__init__(ErrorCode.UNAUTHORIZED, message, 401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "没有权限执行该操作") -> None:
        super().__init__(ErrorCode.FORBIDDEN, message, 403)


def error_response(code: int, message: str, data: Any = None) -> dict:
    return {"code": code, "message": message, "data": data}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response(exc.code, exc.message, exc.data),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = ErrorCode.NOT_FOUND if exc.status_code == 404 else ErrorCode.INVALID_PARAM
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response(code, str(exc.detail)),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=error_response(ErrorCode.INVALID_PARAM, "参数校验失败", exc.errors()),
        )

    @app.exception_handler(Exception)
    async def _unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=error_response(ErrorCode.INTERNAL_ERROR, f"服务器内部错误：{exc}"),
        )
