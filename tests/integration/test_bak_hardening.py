"""Invariant tests for backup/restore hardening (BAK-02, BAK-03).

- Restore never leaves the live DB modified when it fails, before or after swap.
- Unknown (newer/foreign) schema revisions are rejected without touching data.
- Older schema revisions are migrated on the staged copy before the swap.
- Retention only prunes scheduled backups; manual/pre_restore are kept.
- Startup/close auto backups honour settings and record failures visibly.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from sqlalchemy import text

from backend.bridge.api import BridgeApi
from backend.core.app_shell import AppRuntime, bootstrap_runtime
from backend.core.db import create_sqlite_engine, session_scope
from backend.core.migrations import _alembic_config, head_revision
from backend.modules.bak.lifecycle import make_runtime_closer, start_startup_backup
from backend.modules.bak.service import BakService

OLDER_REVISION = "0016_arc_tables"


def _call(
    api: BridgeApi, method: str, payload: dict[str, Any] | None = None
) -> dict[str, Any]:
    return api.invoke(
        {"request_id": f"req-{method}", "method": method, "payload": payload or {}}
    )


@pytest.fixture()
def env(tmp_path: Path) -> Iterator[tuple[AppRuntime, BridgeApi, str]]:
    runtime = bootstrap_runtime(workspace_root=tmp_path, institution_slug="hard")
    api = BridgeApi(runtime=runtime)
    inst_id = _call(
        api,
        "cfg.first_run.setup",
        {
            "name": "SMPN 9 Uji",
            "level_preset": "SMP/MTs",
            "academic_year_label": "2026/2027",
        },
    )["data"]["institution"]["id"]
    try:
        yield runtime, api, inst_id
    finally:
        runtime.shutdown()


def _add_student(api: BridgeApi, inst_id: str, nis: str, name: str) -> None:
    res = _call(
        api,
        "mst.students.save",
        {"institution_id": inst_id, "nis": nis, "full_name": name, "active": True},
    )
    assert res["ok"] is True, res


def _student_names(api: BridgeApi, inst_id: str) -> list[str]:
    items = _call(api, "mst.students.list", {"institution_id": inst_id})["data"][
        "items"
    ]
    return sorted(i["full_name"] for i in items)


def _write_backup_zip(target: Path, db_file: Path) -> None:
    """Write a structurally valid backup ZIP around an arbitrary SQLite file."""
    db_bytes = db_file.read_bytes()
    manifest = {
        "schema_version": "1.0",
        "db": {
            "path": "db/database.sqlite",
            "sha256": hashlib.sha256(db_bytes).hexdigest(),
            "byte_size": len(db_bytes),
        },
        "assets": [],
    }
    with zipfile.ZipFile(target, "w") as zf:
        zf.writestr("manifest.json", json.dumps(manifest))
        zf.writestr("db/database.sqlite", db_bytes)


def _extract_db(zip_path: Path, dest: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        dest.write_bytes(zf.read("db/database.sqlite"))
    return dest


def _live_revision(runtime: AppRuntime) -> str:
    with session_scope(runtime.session_factory) as session:
        return str(
            session.execute(text("SELECT version_num FROM alembic_version")).scalar()
        )


def test_failure_after_swap_rolls_back_live_db(
    env: tuple[AppRuntime, BridgeApi, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, api, inst_id = env
    _add_student(api, inst_id, "001", "Siti")
    bak = _call(api, "bak.create", {"institution_id": inst_id})["data"]
    _add_student(api, inst_id, "002", "Agus")

    def _boom(self: BakService, stage_assets: Path) -> None:
        raise OSError("disk penuh (simulasi)")

    monkeypatch.setattr(BakService, "_restore_assets", _boom)
    res = _call(
        api,
        "bak.restore.apply",
        {"institution_id": inst_id, "file_path": bak["file_path"]},
    )
    assert res["ok"] is False
    assert res["error"]["code"] == "CONFLICT"
    assert "dikembalikan" in res["error"]["message"]
    # Live DB is exactly as before the restore attempt.
    assert _student_names(api, inst_id) == ["Agus", "Siti"]
    # The pre-restore safety backup exists and is registered.
    kinds = [
        b["kind"]
        for b in _call(api, "bak.list", {"institution_id": inst_id})["data"]["items"]
    ]
    assert "pre_restore" in kinds
    assert not list(runtime.paths.temp_dir.glob(".restore_stage_*"))


def test_successful_restore_keeps_pre_restore_record(
    env: tuple[AppRuntime, BridgeApi, str],
) -> None:
    runtime, api, inst_id = env
    _add_student(api, inst_id, "001", "Siti")
    bak = _call(api, "bak.create", {"institution_id": inst_id})["data"]
    _add_student(api, inst_id, "002", "Agus")

    res = _call(
        api,
        "bak.restore.apply",
        {"institution_id": inst_id, "file_path": bak["file_path"]},
    )
    assert res["ok"] is True, res
    assert res["data"]["migrated"] is False
    assert _student_names(api, inst_id) == ["Siti"]
    pre_id = res["data"]["pre_restore_backup"]["id"]
    listed = _call(api, "bak.list", {"institution_id": inst_id})["data"]["items"]
    assert pre_id in {b["id"] for b in listed}
    assert (
        runtime.paths.root / res["data"]["pre_restore_backup"]["file_path"]
    ).exists()


def test_unknown_schema_revision_is_rejected(
    env: tuple[AppRuntime, BridgeApi, str], tmp_path: Path
) -> None:
    runtime, api, inst_id = env
    bak = _call(api, "bak.create", {"institution_id": inst_id})["data"]
    db_copy = _extract_db(runtime.paths.root / bak["file_path"], tmp_path / "n.sqlite")
    conn = sqlite3.connect(db_copy)
    conn.execute("UPDATE alembic_version SET version_num = '9999_from_future'")
    conn.commit()
    conn.close()
    _write_backup_zip(runtime.paths.backups_dir / "future.zip", db_copy)
    _add_student(api, inst_id, "001", "Siti")

    preview = _call(
        api,
        "bak.restore.preview",
        {"institution_id": inst_id, "file_path": "backups/future.zip"},
    )["data"]
    assert preview["can_restore"] is False
    assert any("9999_from_future" in e for e in preview["errors"])

    res = _call(
        api,
        "bak.restore.apply",
        {"institution_id": inst_id, "file_path": "backups/future.zip"},
    )
    assert res["ok"] is False
    assert _student_names(api, inst_id) == ["Siti"]
    assert _live_revision(runtime) == head_revision()


def test_older_schema_revision_is_migrated_on_stage(
    env: tuple[AppRuntime, BridgeApi, str], tmp_path: Path
) -> None:
    runtime, api, inst_id = env
    old_db = tmp_path / "old.sqlite"
    engine = create_sqlite_engine(old_db, enable_wal=False)
    try:
        cfg = _alembic_config()
        with engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, OLDER_REVISION)
    finally:
        engine.dispose()
    _write_backup_zip(runtime.paths.backups_dir / "old.zip", old_db)

    preview = _call(
        api,
        "bak.restore.preview",
        {"institution_id": inst_id, "file_path": "backups/old.zip"},
    )["data"]
    assert preview["can_restore"] is True, preview
    assert preview["needs_migration"] is True

    res = _call(
        api,
        "bak.restore.apply",
        {"institution_id": inst_id, "file_path": "backups/old.zip"},
    )
    assert res["ok"] is True, res
    assert res["data"]["migrated"] is True
    assert _live_revision(runtime) == head_revision()
    # The old backup has no institutions; bookkeeping was skipped, data intact.
    db_health = runtime.health()["db"]
    assert isinstance(db_health, dict)
    assert db_health["ok"] is True


def test_retention_only_prunes_scheduled_backups(
    env: tuple[AppRuntime, BridgeApi, str],
) -> None:
    runtime, api, inst_id = env
    manual = _call(api, "bak.create", {"institution_id": inst_id})["data"]
    _call(
        api,
        "bak.schedule.save",
        {"institution_id": inst_id, "retention_count": 1},
    )
    for _ in range(3):
        run = _call(
            api, "bak.schedule.run", {"institution_id": inst_id, "trigger": "close"}
        )
        assert run["ok"] is True, run
    assert run["data"]["pruned_count"] == 1

    listed = _call(api, "bak.list", {"institution_id": inst_id})["data"]["items"]
    by_kind: dict[str, int] = {}
    for b in listed:
        by_kind[b["kind"]] = by_kind.get(b["kind"], 0) + 1
        assert (runtime.paths.root / b["file_path"]).exists()
    assert by_kind == {"manual": 1, "scheduled_close": 1}
    assert manual["id"] in {b["id"] for b in listed}
    # Exactly the listed files remain on disk (pruned files were deleted).
    on_disk = {p.name for p in runtime.paths.backups_dir.glob("*.zip")}
    assert on_disk == {Path(b["file_path"]).name for b in listed}


def test_auto_backups_honour_settings_and_record_failures(
    env: tuple[AppRuntime, BridgeApi, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, api, inst_id = env
    service = BakService(runtime.session_factory, runtime.paths)
    _call(
        api,
        "bak.schedule.save",
        {"institution_id": inst_id, "auto_on_startup": False, "auto_on_close": True},
    )
    assert service.run_auto_backups("startup") == []

    results = service.run_auto_backups("close")
    assert [r["status"] for r in results] == ["ok"]
    assert results[0]["backup"]["kind"] == "scheduled_close"

    def _fail(*_args: Any, **_kwargs: Any) -> Any:
        raise OSError("izin ditolak (simulasi)")

    monkeypatch.setattr(BakService, "_build_backup_zip", _fail)
    failed = service.run_auto_backups("close")  # must not raise
    assert failed[0]["status"] == "failed"
    sched = _call(api, "bak.schedule.get", {"institution_id": inst_id})["data"]
    assert sched["last_status"] == "failed"
    assert "izin ditolak" in sched["last_error"]


def test_lifecycle_runs_startup_and_close_backups(tmp_path: Path) -> None:
    runtime = bootstrap_runtime(workspace_root=tmp_path, institution_slug="life")
    api = BridgeApi(runtime=runtime)
    inst_id = _call(
        api,
        "cfg.first_run.setup",
        {
            "name": "SMPN 10 Uji",
            "level_preset": "SMP/MTs",
            "academic_year_label": "2026/2027",
        },
    )["data"]["institution"]["id"]

    job_id = start_startup_backup(runtime)
    assert job_id is not None
    close = make_runtime_closer(runtime, job_id)
    close()
    close()  # idempotent: second call is a no-op
    assert runtime.closed is True
    assert runtime.job_runner.get_status(job_id)["status"] == "succeeded"

    reopened = bootstrap_runtime(workspace_root=tmp_path, institution_slug="life")
    try:
        kinds = sorted(
            b["kind"]
            for b in BakService(reopened.session_factory, reopened.paths).list_backups(
                _scoped(inst_id)
            )["items"]
        )
        assert kinds == ["scheduled_close", "scheduled_startup"]
    finally:
        reopened.shutdown()


def _scoped(inst_id: str) -> Any:
    from backend.modules.bak.schemas import BakScopedPayload

    return BakScopedPayload(institution_id=inst_id)


def test_restore_brings_back_archive_file(
    env: tuple[AppRuntime, BridgeApi, str],
) -> None:
    runtime, api, inst_id = env
    file = runtime.paths.exports_dir / "arsip.pdf"
    file.write_bytes(b"arsip sintetis")
    backup = _call(api, "bak.create", {"institution_id": inst_id})
    assert backup["ok"] is True, backup
    rel = backup["data"]["file_path"]
    with zipfile.ZipFile(runtime.paths.root / rel) as archive:
        assert archive.read("exports/arsip.pdf") == b"arsip sintetis"

    file.unlink()
    restored = _call(
        api, "bak.restore.apply", {"institution_id": inst_id, "file_path": rel}
    )
    assert restored["ok"] is True, restored
    assert file.read_bytes() == b"arsip sintetis"

    file.write_bytes(b"ekspor lokal lain")
    rejected = _call(
        api, "bak.restore.apply", {"institution_id": inst_id, "file_path": rel}
    )
    assert rejected["ok"] is False
    assert file.read_bytes() == b"ekspor lokal lain"
