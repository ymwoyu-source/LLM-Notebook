from fastapi import APIRouter

from app.api.response import ok
from app.core.config import settings
from app.services.kernel_manager import kernel_pool

router = APIRouter(tags=["system"])


@router.get("/api/health")
def health():
    return ok(
        {
            "status": "ok",
            "version": settings.APP_VERSION,
            "env": settings.APP_ENV,
            "kernels": kernel_pool.pool_status(),
            "llm_provider": settings.LLM_PROVIDER,
        }
    )
