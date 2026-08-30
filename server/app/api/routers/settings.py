from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, optional_user, require_admin
from app.api.response import ok
from app.core.config import settings as app_settings
from app.core.errors import AppError, ErrorCode
from app.db.models import Setting, User
from app.schemas.setting import (
    KernelSettings,
    LLMSettings,
    SettingsOut,
    SettingsUpdate,
    SiteSettings,
    TestLLMRequest,
)
from app.services.llm_service import LLMService

router = APIRouter(prefix="/api", tags=["settings"])

DEFAULT_SECTIONS = {
    "site": SiteSettings(
        site_title=app_settings.SITE_TITLE,
        site_description=app_settings.SITE_DESCRIPTION,
        author_name=app_settings.AUTHOR_NAME,
        author_bio=app_settings.AUTHOR_BIO,
        author_avatar=app_settings.AUTHOR_AVATAR,
        allow_guest_exec=app_settings.ALLOW_GUEST_EXEC,
    ),
    "llm": LLMSettings(
        provider=app_settings.LLM_PROVIDER,
        base_url=app_settings.LLM_BASE_URL,
        api_key=app_settings.LLM_API_KEY,
        model=app_settings.LLM_MODEL,
        temperature=app_settings.LLM_TEMPERATURE,
        max_tokens=app_settings.LLM_MAX_TOKENS,
        timeout=app_settings.LLM_TIMEOUT,
    ),
    "kernel": KernelSettings(
        kernel_name=app_settings.KERNEL_NAME,
        max_concurrent=app_settings.KERNEL_MAX_CONCURRENT,
        idle_timeout=app_settings.KERNEL_IDLE_TIMEOUT,
        exec_timeout=app_settings.KERNEL_EXEC_TIMEOUT,
        safe_mode=app_settings.KERNEL_SAFE_MODE,
        max_output_chars=app_settings.KERNEL_MAX_OUTPUT_CHARS,
    ),
}


def _read_section(db: Session, name: str) -> Dict[str, Any]:
    row = db.get(Setting, name)
    data = dict(DEFAULT_SECTIONS[name].model_dump())
    if row and isinstance(row.value, dict):
        data.update(row.value)
    return data


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:3]}****{value[-4:]}"


@router.get("/settings", response_model=dict)
def get_settings_api(
    db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    llm_raw = _read_section(db, "llm")
    llm_display = dict(llm_raw)
    llm_display["api_key"] = mask_secret(str(llm_raw.get("api_key") or ""))
    return ok(
        SettingsOut(
            site=SiteSettings(**_read_section(db, "site")),
            llm=LLMSettings(**llm_display),
            kernel=KernelSettings(**_read_section(db, "kernel")),
            llm_configured=bool(llm_raw.get("provider") == "openai" and llm_raw.get("api_key")),
        ).model_dump()
    )


@router.put("/settings", response_model=dict)
def update_settings(
    payload: SettingsUpdate, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    updates = payload.model_dump(exclude_unset=True)
    for name, value in updates.items():
        if value is None:
            continue
        current = _read_section(db, name)
        new_value = {k: v for k, v in value.items() if v is not None}
        # 脱敏值 / 空值不回写，保留已保存的真实密钥
        if name == "llm":
            ak = new_value.get("api_key")
            if isinstance(ak, str) and (not ak.strip() or "****" in ak):
                new_value.pop("api_key")
        current.update(new_value)
        row = db.get(Setting, name)
        if row is None:
            row = Setting(key=name, value=current)
            db.add(row)
        else:
            row.value = current
    db.commit()
    _apply_runtime_settings(db)
    return ok({"updated": list(updates.keys())})


def _apply_runtime_settings(db: Session) -> None:
    """把内核相关配置热更新到内核池。"""
    from app.services.kernel_manager import kernel_pool

    kernel_cfg = _read_section(db, "kernel")
    kernel_pool.max_concurrent = int(kernel_cfg.get("max_concurrent") or app_settings.KERNEL_MAX_CONCURRENT)
    kernel_pool.idle_timeout = int(kernel_cfg.get("idle_timeout") or app_settings.KERNEL_IDLE_TIMEOUT)
    kernel_pool.exec_timeout = int(kernel_cfg.get("exec_timeout") or app_settings.KERNEL_EXEC_TIMEOUT)
    kernel_pool.kernel_name = str(kernel_cfg.get("kernel_name") or app_settings.KERNEL_NAME)
    app_settings.KERNEL_SAFE_MODE = bool(kernel_cfg.get("safe_mode"))


@router.post("/settings/test-llm", response_model=dict)
async def test_llm(
    payload: TestLLMRequest, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    overrides = {
        k: v
        for k, v in {
            "provider": payload.provider,
            "base_url": payload.base_url,
            "api_key": payload.api_key,
            "model": payload.model,
        }.items()
        if v
    }
    service = LLMService(db, overrides=overrides)
    if service.get_config().get("provider") == "openai" and not service.get_config().get("api_key"):
        raise AppError(ErrorCode.LLM_NOT_CONFIGURED, "请先填写 API Key", 400)
    try:
        result = await service.chat_once([{"role": "user", "content": payload.prompt}], max_tokens=256)
    except AppError as exc:
        return ok({"success": False, "message": exc.message, "latency_ms": 0})
    except Exception as exc:  # noqa: BLE001
        return ok({"success": False, "message": f"调用失败：{exc}", "latency_ms": 0})
    return ok({"success": True, "message": result["content"][:500], "latency_ms": result["latency_ms"]})


@router.get("/site-info", response_model=dict)
def site_info(db: Session = Depends(get_db), current_user=Depends(optional_user)):
    """前台可用的公开站点信息。"""
    site = _read_section(db, "site")
    return ok(
        {
            "site_title": site.get("site_title") or app_settings.SITE_TITLE,
            "site_description": site.get("site_description") or app_settings.SITE_DESCRIPTION,
            "author_name": site.get("author_name") or app_settings.AUTHOR_NAME,
            "author_bio": site.get("author_bio") or app_settings.AUTHOR_BIO,
            "author_avatar": site.get("author_avatar") or app_settings.AUTHOR_AVATAR,
            "allow_guest_exec": bool(site.get("allow_guest_exec")),
            "is_admin": current_user is not None,
        }
    )
