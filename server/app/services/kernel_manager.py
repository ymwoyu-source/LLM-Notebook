"""Jupyter 内核池：内核生命周期管理、代码执行、中断/重启与空闲回收。

设计要点：
- 使用同步 ``jupyter_client.KernelManager``，所有阻塞操作通过 ``asyncio.to_thread``
  投递到线程池，避免阻塞 FastAPI 的事件循环（在 Windows 上尤其重要）。
- 同一个 Notebook 复用同一个内核，从而支持变量共享。
- 执行过程中的消息通过线程安全的回调实时回传给异步侧，实现流式输出。
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from queue import Empty
from typing import Any, Callable, Dict, List, Optional

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# 需要 intercept 的危险模块（仅在安全模式启用时注入）
_SAFE_MODE_SETUP = r'''
import builtins as _builtins
class NotebookSecurityError(Exception):
    pass
def _blocked(name):
    def _f(*args, **kwargs):
        raise NotebookSecurityError(f"安全模式已禁用调用：{name}")
    return _f
try:
    import os as _os
    _os.system = _blocked("os.system")
    _os.remove = _blocked("os.remove")
    _os.rmdir = _blocked("os.rmdir")
    _os.unlink = _blocked("os.unlink")
except Exception:
    pass
try:
    import shutil as _shutil
    _shutil.rmtree = _blocked("shutil.rmtree")
except Exception:
    pass
try:
    import subprocess as _subprocess
    _subprocess.Popen = _blocked("subprocess.Popen")
    _subprocess.call = _blocked("subprocess.call")
    _subprocess.run = _blocked("subprocess.run")
except Exception:
    pass
'''

_VARIABLES_SNIPPET = r'''
import json as _json
try:
    _ip = get_ipython()  # type: ignore # noqa: F821
    _ns = dict(_ip.user_ns) if _ip is not None else {}
except Exception:
    _ns = {}
_out = []
for _k, _v in _ns.items():
    if _k.startswith("_"):
        continue
    try:
        _out.append({"name": _k, "type": type(_v).__name__, "repr": repr(_v)[:200]})
    except Exception:
        continue
print("__VARIABLES_JSON__" + _json.dumps(_out, ensure_ascii=False))
'''


@dataclass
class KernelSession:
    notebook_id: int
    km: Any
    kc: Any
    last_used: float = field(default_factory=time.time)
    busy: bool = False
    state: str = "idle"  # starting | idle | busy | dead
    kernel_id: str = ""
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class KernelPool:
    """全局内核池（应用生命周期内单例）。"""

    def __init__(self) -> None:
        self._sessions: Dict[int, KernelSession] = {}
        self._global_lock = asyncio.Lock()
        self._reaper_task: Optional[asyncio.Task] = None
        self.max_concurrent = settings.KERNEL_MAX_CONCURRENT
        self.idle_timeout = settings.KERNEL_IDLE_TIMEOUT
        self.exec_timeout = settings.KERNEL_EXEC_TIMEOUT
        self.kernel_name = settings.KERNEL_NAME

    # -------------------------------------------------------------- 生命周期
    async def start(self) -> None:
        if self._reaper_task is None or self._reaper_task.done():
            self._reaper_task = asyncio.create_task(self._reaper(), name="kernel-reaper")

    async def shutdown_all(self) -> None:
        if self._reaper_task and not self._reaper_task.done():
            self._reaper_task.cancel()
            try:
                await self._reaper_task
            except asyncio.CancelledError:
                pass
        for notebook_id in list(self._sessions):
            try:
                await self.shutdown(notebook_id)
            except Exception as exc:  # noqa: BLE001
                logger.warning("关闭内核失败 notebook=%s: %s", notebook_id, exc)
        self._sessions.clear()

    async def _reaper(self) -> None:
        while True:
            try:
                await asyncio.sleep(60)
                now = time.time()
                for notebook_id in list(self._sessions):
                    session = self._sessions.get(notebook_id)
                    if session is None or session.busy:
                        continue
                    if now - session.last_used > self.idle_timeout:
                        logger.info("内核空闲超时，回收 notebook=%s", notebook_id)
                        await self.shutdown(notebook_id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning("内核回收任务异常：%s", exc)

    # -------------------------------------------------------------- 会话管理
    def get(self, notebook_id: int) -> Optional[KernelSession]:
        return self._sessions.get(notebook_id)

    async def get_or_create(self, notebook_id: int, kernel_name: Optional[str] = None) -> KernelSession:
        async with self._global_lock:
            session = self._sessions.get(notebook_id)
            if session is not None and self._is_alive(session):
                return session
            if session is not None:
                await self._shutdown_session(session)
                self._sessions.pop(notebook_id, None)

            if len(self._sessions) >= self.max_concurrent:
                # LRU 回收
                victim_id = min(self._sessions, key=lambda k: self._sessions[k].last_used)
                logger.info("内核数达到上限，回收最久未使用 notebook=%s", victim_id)
                await self._shutdown_session(self._sessions[victim_id])
                self._sessions.pop(victim_id, None)

            session = await asyncio.to_thread(
                self._start_kernel_blocking, notebook_id, kernel_name or self.kernel_name
            )
            self._sessions[notebook_id] = session
            return session

    def _is_alive(self, session: KernelSession) -> bool:
        try:
            return bool(session.km.is_alive())
        except Exception:  # noqa: BLE001
            return False

    def _start_kernel_blocking(self, notebook_id: int, kernel_name: str) -> KernelSession:
        from jupyter_client.manager import KernelManager

        logger.info("启动内核 notebook=%s kernel=%s", notebook_id, kernel_name)
        km = KernelManager(kernel_name=kernel_name)
        km.start_kernel()
        kc = km.client()
        kc.start_channels()
        kc.wait_for_ready(timeout=settings.KERNEL_START_TIMEOUT)
        session = KernelSession(
            notebook_id=notebook_id,
            km=km,
            kc=kc,
            state="idle",
            kernel_id=getattr(km, "kernel_id", "") or "",
        )
        if settings.KERNEL_SAFE_MODE:
            self._run_setup(kc)
        return session

    def _run_setup(self, kc: Any) -> None:
        """同步执行一段初始化代码（安全模式），不收集输出。"""
        try:
            kc.execute(_SAFE_MODE_SETUP, store_history=False, silent=True)
            deadline = time.time() + 15
            while time.time() < deadline:
                try:
                    msg = kc.get_iopub_msg(timeout=1)
                except Empty:
                    continue
                if msg.get("msg_type") == "status" and msg["content"].get("execution_state") == "idle":
                    break
        except Exception as exc:  # noqa: BLE001
            logger.warning("安全模式初始化失败：%s", exc)

    async def _shutdown_session(self, session: KernelSession) -> None:
        def _close() -> None:
            try:
                session.kc.stop_channels()
            except Exception:  # noqa: BLE001
                pass
            try:
                session.km.shutdown_kernel(now=True)
            except Exception:  # noqa: BLE001
                pass
            try:
                session.km.cleanup_resources()
            except Exception:  # noqa: BLE001
                pass

        await asyncio.to_thread(_close)
        session.state = "dead"
        logger.info("内核已关闭 notebook=%s", session.notebook_id)

    async def shutdown(self, notebook_id: int) -> bool:
        async with self._global_lock:
            session = self._sessions.pop(notebook_id, None)
        if session is None:
            return False
        await self._shutdown_session(session)
        return True

    async def restart(self, notebook_id: int) -> KernelSession:
        async with self._global_lock:
            session = self._sessions.get(notebook_id)
        if session is None:
            return await self.get_or_create(notebook_id)

        def _restart() -> None:
            session.km.restart_kernel(now=True)
            try:
                session.kc.stop_channels()
            except Exception:  # noqa: BLE001
                pass
            session.kc = session.km.client()
            session.kc.start_channels()
            session.kc.wait_for_ready(timeout=settings.KERNEL_START_TIMEOUT)

        await asyncio.to_thread(_restart)
        session.state = "idle"
        session.last_used = time.time()
        if settings.KERNEL_SAFE_MODE:
            await asyncio.to_thread(self._run_setup, session.kc)
        return session

    async def interrupt(self, notebook_id: int) -> bool:
        session = self._sessions.get(notebook_id)
        if session is None:
            return False
        try:
            await asyncio.to_thread(session.km.interrupt_kernel)
            session.state = "idle"
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("中断内核失败 notebook=%s: %s", notebook_id, exc)
            return False

    # -------------------------------------------------------------- 状态查询
    def status(self, notebook_id: int) -> Dict[str, Any]:
        session = self._sessions.get(notebook_id)
        if session is None:
            return {
                "notebook_id": notebook_id,
                "state": "none",
                "kernel_id": "",
                "last_used": None,
                "execution_state": "unknown",
                "active_sessions": len(self._sessions),
                "max_sessions": self.max_concurrent,
            }
        state = "busy" if session.busy else ("idle" if self._is_alive(session) else "dead")
        return {
            "notebook_id": notebook_id,
            "state": state,
            "kernel_id": session.kernel_id,
            "last_used": session.last_used,
            "execution_state": state,
            "active_sessions": len(self._sessions),
            "max_sessions": self.max_concurrent,
        }

    def pool_status(self) -> Dict[str, Any]:
        return {
            "active": len(self._sessions),
            "max": self.max_concurrent,
            "details": [
                {
                    "notebook_id": s.notebook_id,
                    "state": "busy" if s.busy else "idle",
                    "kernel_id": s.kernel_id,
                    "idle_seconds": int(time.time() - s.last_used),
                }
                for s in self._sessions.values()
            ],
        }

    # -------------------------------------------------------------- 执行
    async def execute_stream(
        self,
        notebook_id: int,
        code: str,
        timeout: Optional[int] = None,
        kernel_name: Optional[str] = None,
    ):
        """流式执行代码，产出一系列事件字典。

        事件类型：``stream``（增量输出） / ``result``（完整结果） / ``error``。
        """
        timeout = timeout or self.exec_timeout
        try:
            session = await self.get_or_create(notebook_id, kernel_name)
        except Exception as exc:  # noqa: BLE001
            logger.exception("内核启动失败 notebook=%s", notebook_id)
            yield {"type": "error", "message": f"内核启动失败：{exc}", "code": 50001}
            return

        async with session.lock:
            session.busy = True
            session.state = "busy"
            session.last_used = time.time()
            loop = asyncio.get_running_loop()
            queue: "asyncio.Queue[Dict[str, Any]]" = asyncio.Queue()

            def emit(payload: Dict[str, Any]) -> None:
                loop.call_soon_threadsafe(queue.put_nowait, payload)

            try:
                runner = asyncio.to_thread(
                    self._execute_blocking, session, code, timeout, emit
                )
                task = asyncio.create_task(runner)
                finished = False
                while not finished:
                    try:
                        payload = await asyncio.wait_for(queue.get(), timeout=timeout + 15)
                    except asyncio.TimeoutError:
                        yield {
                            "type": "error",
                            "message": "执行超时且未收到内核响应，已中断",
                            "code": 50002,
                        }
                        await self.interrupt(notebook_id)
                        break
                    kind = payload.get("type")
                    if kind == "finish":
                        finished = True
                        yield {"type": "result", "result": payload["result"]}
                    else:
                        yield payload
                try:
                    await task
                except Exception as exc:  # noqa: BLE001
                    logger.warning("执行线程异常：%s", exc)
            finally:
                session.busy = False
                session.state = "idle"
                session.last_used = time.time()

    async def execute(
        self,
        notebook_id: int,
        code: str,
        timeout: Optional[int] = None,
        kernel_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """非流式执行：聚合成一次完整结果。"""
        result: Dict[str, Any] = {
            "status": "error",
            "outputs": [],
            "execution_count": None,
            "duration_ms": 0,
            "error": "内核未返回结果",
            "truncated": False,
        }
        async for event in self.execute_stream(notebook_id, code, timeout, kernel_name):
            if event.get("type") == "result":
                result = event["result"]
            elif event.get("type") == "error":
                result["status"] = "error"
                result["error"] = event.get("message", "执行失败")
        return result

    def _execute_blocking(
        self,
        session: KernelSession,
        code: str,
        timeout: int,
        emit: Callable[[Dict[str, Any]], None],
    ) -> None:
        """在线程中收集本次执行的全部 iopub 消息。"""
        started = time.time()
        outputs: List[Dict[str, Any]] = []
        truncated = False
        status = "ok"
        error_message = ""
        execution_count: Optional[int] = None

        def push_output(item: Dict[str, Any]) -> None:
            nonlocal truncated
            text = item.get("text", "")
            if isinstance(text, str) and len(text) > settings.KERNEL_MAX_OUTPUT_CHARS:
                item["text"] = text[: settings.KERNEL_MAX_OUTPUT_CHARS] + "\n... [输出已截断]"
                truncated = True
            outputs.append(item)
            emit({"type": "stream", "output": item})

        try:
            msg_id = session.kc.execute(code, store_history=True)
        except Exception as exc:  # noqa: BLE001
            emit(
                {
                    "type": "finish",
                    "result": {
                        "status": "error",
                        "outputs": [],
                        "execution_count": None,
                        "duration_ms": int((time.time() - started) * 1000),
                        "error": f"提交代码失败：{exc}",
                        "truncated": False,
                    },
                }
            )
            return

        deadline = time.time() + timeout
        interrupted = False

        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                status = "timeout"
                error_message = f"执行超时（超过 {timeout} 秒），已自动中断内核"
                interrupted = True
                try:
                    session.km.interrupt_kernel()
                except Exception:  # noqa: BLE001
                    pass
                break
            try:
                msg = session.kc.get_iopub_msg(timeout=min(remaining, 1.0))
            except Empty:
                continue
            except Exception as exc:  # noqa: BLE001
                status = "error"
                error_message = f"读取内核消息失败：{exc}"
                break

            if msg.get("parent_header", {}).get("msg_id") != msg_id:
                continue
            msg_type = msg.get("msg_type")
            content = msg.get("content", {})

            if msg_type == "stream":
                push_output(
                    {
                        "output_type": "stream",
                        "name": content.get("name", "stdout"),
                        "text": content.get("text", ""),
                    }
                )
            elif msg_type == "execute_result":
                execution_count = content.get("execution_count", execution_count)
                push_output(
                    {
                        "output_type": "execute_result",
                        "data": content.get("data", {}),
                        "metadata": content.get("metadata", {}),
                        "execution_count": content.get("execution_count"),
                        "text": content.get("data", {}).get("text/plain", ""),
                    }
                )
            elif msg_type == "display_data":
                push_output(
                    {
                        "output_type": "display_data",
                        "data": content.get("data", {}),
                        "metadata": content.get("metadata", {}),
                        "text": content.get("data", {}).get("text/plain", ""),
                    }
                )
            elif msg_type == "update_display_data":
                push_output(
                    {
                        "output_type": "display_data",
                        "data": content.get("data", {}),
                        "metadata": content.get("metadata", {}),
                        "text": content.get("data", {}).get("text/plain", ""),
                    }
                )
            elif msg_type == "error":
                status = "error"
                error_message = f"{content.get('ename', 'Error')}: {content.get('evalue', '')}"
                push_output(
                    {
                        "output_type": "error",
                        "ename": content.get("ename", ""),
                        "evalue": content.get("evalue", ""),
                        "traceback": content.get("traceback", []),
                        "text": "\n".join(_strip_ansi(t) for t in content.get("traceback", [])),
                    }
                )
            elif msg_type == "clear_output":
                outputs.clear()
                emit({"type": "clear"})
            elif msg_type == "status":
                if content.get("execution_state") == "idle":
                    break

        # 取 shell reply 以获得 execution_count 与最终状态
        if not interrupted:
            try:
                reply = session.kc.get_shell_msg(timeout=5)
                if reply.get("parent_header", {}).get("msg_id") == msg_id:
                    reply_content = reply.get("content", {})
                    execution_count = reply_content.get("execution_count", execution_count)
                    reply_status = reply_content.get("status")
                    if reply_status == "error" and status == "ok":
                        status = "error"
                        error_message = error_message or "代码执行抛出异常"
                    elif reply_status == "abort":
                        status = "aborted"
                        error_message = error_message or "执行被中断"
            except Exception:  # noqa: BLE001 - reply 获取失败不影响主结果
                pass

        emit(
            {
                "type": "finish",
                "result": {
                    "status": status,
                    "outputs": outputs,
                    "execution_count": execution_count,
                    "duration_ms": int((time.time() - started) * 1000),
                    "error": error_message if status != "ok" else "",
                    "truncated": truncated,
                },
            }
        )

    # -------------------------------------------------------------- 变量快照
    async def variables(self, notebook_id: int) -> List[Dict[str, Any]]:
        result = await self.execute(notebook_id, _VARIABLES_SNIPPET, timeout=20)
        for output in result.get("outputs", []):
            text = output.get("text") or ""
            marker = "__VARIABLES_JSON__"
            if marker in text:
                import json

                payload = text.split(marker, 1)[1].strip().splitlines()[0]
                try:
                    return json.loads(payload)
                except Exception:  # noqa: BLE001
                    return []
        return []


def _strip_ansi(text: str) -> str:
    import re

    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text or "")


# 全局单例
kernel_pool = KernelPool()
