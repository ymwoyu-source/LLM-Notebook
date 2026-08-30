"""LLM Notebook 后端应用入口。"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routers import (
    auth,
    health,
    ideas,
    import_export,
    llm,
    notebooks,
    posts,
    settings,
)
from app.core.config import settings as app_settings
from app.core.errors import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.db.base import Base
from app.db.seed import seed_data
from app.db.session import SessionLocal, engine
from app.services.kernel_manager import kernel_pool

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging("DEBUG" if app_settings.APP_ENV == "dev" else "INFO")
    logger.info("启动 LLM Notebook v%s", app_settings.APP_VERSION)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_data(db)
    except Exception as exc:  # noqa: BLE001
        logger.warning("初始化示例数据失败：%s", exc)
    finally:
        db.close()

    await kernel_pool.start()
    try:
        yield
    finally:
        logger.info("正在关闭全部内核…")
        await kernel_pool.shutdown_all()
        logger.info("服务已停止")


def create_app() -> FastAPI:
    app = FastAPI(
        title="LLM Notebook API",
        description="个人博客 + AI 写作 + 在线 Jupyter 执行",
        version=app_settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if app_settings.APP_ENV == "dev" else app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(posts.router)
    app.include_router(notebooks.router)
    app.include_router(ideas.router)
    app.include_router(llm.router)
    app.include_router(settings.router)
    app.include_router(import_export.router)

    static_dir = Path(app_settings.STATIC_DIR)
    if static_dir.exists() and (static_dir / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str):
            """SPA 回退：非 API 路径一律返回 index.html。"""
            target = static_dir / full_path
            if full_path and target.exists() and target.is_file():
                return FileResponse(target)
            return FileResponse(static_dir / "index.html")

        logger.info("已挂载前端静态资源：%s", static_dir)

    return app


app = create_app()
