"""Automatic backups bound to application startup and close (BAK-02)."""

from __future__ import annotations

import threading
from collections.abc import Callable

from backend.core.app_shell import AppRuntime
from backend.core.errors import AppError
from backend.core.jobs import JobContext
from backend.modules.bak.service import BakService

AUTO_BACKUP_SCOPE = "bak.auto"
STARTUP_WAIT_SEC = 120.0


def start_startup_backup(runtime: AppRuntime) -> str | None:
    """Queue the startup backup as a background job; returns its job id."""
    service = BakService(runtime.session_factory, runtime.paths)

    def _job(_ctx: JobContext) -> dict[str, object]:
        return {"results": service.run_auto_backups("startup")}

    try:
        record = runtime.job_runner.submit(
            "bak.auto_startup", _job, scope_key=AUTO_BACKUP_SCOPE
        )
    except AppError as exc:
        runtime.logger.warning("Backup otomatis startup tidak dijadwalkan: %s", exc)
        return None
    return record.job_id


def make_runtime_closer(
    runtime: AppRuntime, startup_job_id: str | None
) -> Callable[[], None]:
    """Return an idempotent, thread-safe close hook: close backup, then shutdown.

    The window ``closed`` event and the main-thread ``finally`` may both call
    it; the lock makes the second caller wait until the first has finished so
    the engine is never disposed while the close backup is still running.
    """
    lock = threading.Lock()
    done = False

    def _close() -> None:
        nonlocal done
        with lock:
            if done:
                return
            done = True
            try:
                if startup_job_id is not None:
                    runtime.job_runner.wait(startup_job_id, timeout=STARTUP_WAIT_SEC)
                BakService(runtime.session_factory, runtime.paths).run_auto_backups(
                    "close"
                )
            except Exception:
                runtime.logger.exception("Backup otomatis saat menutup gagal")
            finally:
                runtime.shutdown()

    return _close
