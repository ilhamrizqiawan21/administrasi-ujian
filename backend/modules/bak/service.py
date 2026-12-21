"""Transactional service layer for BAK-01..BAK-04."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import sqlite3
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from backend.core.db import create_sqlite_engine, session_scope
from backend.core.errors import AppError, ConflictError, NotFoundError, StorageError
from backend.core.migrations import head_revision, revision_status, run_migrations
from backend.core.paths import WorkspacePaths
from backend.modules.bak.models import BackupRecord, BackupScheduleSetting
from backend.modules.bak.repository import BakRepository
from backend.modules.bak.schemas import (
    BakCreatePayload,
    BakRecoveryPayload,
    BakRestorePayload,
    BakScheduleRunPayload,
    BakScheduleSavePayload,
    BakScopedPayload,
    BakVerifyPayload,
)
from backend.modules.cfg.models import Institution
from backend.modules.doc.models import DocumentRun
from backend.modules.doc.service import sanitize_filename
from backend.modules.evt.models import AuditEvent, Exam
from backend.modules.mst.models import Staff, Student

_EXPORT_SUFFIXES = {".pdf", ".docx", ".xlsx", ".zip"}


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


def _safe_zip_member(name: str) -> str:
    normalized = name.replace("\\", "/").lstrip("/")
    pure = PurePosixPath(normalized)
    if not normalized or ".." in pure.parts or pure.is_absolute():
        raise StorageError(f"Nama entri ZIP tidak aman: '{name}'.")
    return pure.as_posix()


def _resolve_under_root(root: Path, rel_or_abs: str) -> Path:
    root_resolved = root.resolve()
    candidate = Path(rel_or_abs)
    resolved = (
        candidate.resolve()
        if candidate.is_absolute()
        else (root_resolved / candidate).resolve()
    )
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise StorageError("Akses path di luar workspace ditolak.") from exc
    return resolved


def _check_export_members(
    archive: zipfile.ZipFile,
    manifest: dict[str, Any],
    stage: Path | None = None,
) -> None:
    declared = manifest.get("exports", [])
    if not isinstance(declared, list):
        raise StorageError("Metadata ekspor pada manifest tidak valid.")
    names = archive.namelist()
    seen: set[str] = set()
    for item in declared:
        if not isinstance(item, dict):
            raise StorageError("Metadata berkas ekspor tidak valid.")
        member = str(item.get("path", ""))
        prefix, sep, filename = member.partition("/")
        if (
            prefix != "exports"
            or not sep
            or not filename
            or filename.startswith(".")
            or "/" in filename
            or "\\" in filename
            or ":" in filename
            or Path(filename).suffix.lower() not in _EXPORT_SUFFIXES
            or member in seen
            or names.count(member) != 1
        ):
            raise StorageError("Entri ekspor pada backup tidak valid.")
        seen.add(member)
        info = archive.getinfo(member)
        if (
            info.is_dir()
            or (info.external_attr >> 16) & 0o170000 == 0o120000
            or info.file_size != item.get("byte_size")
        ):
            raise StorageError("Ukuran atau tipe berkas ekspor tidak cocok.")
        checksum = hashlib.sha256()
        with archive.open(info) as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                checksum.update(chunk)
        if checksum.hexdigest() != item.get("sha256"):
            raise StorageError("Checksum berkas ekspor tidak cocok.")
        if stage is not None:
            stage.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, (stage / filename).open("xb") as dest:
                shutil.copyfileobj(source, dest)


def _parse_json_dict(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except ValueError:
        return {}


_log = logging.getLogger("ujian_cerdas.bak")

# Only these kinds are eligible for automatic retention pruning. Manual and
# safety backups (pre_restore) are never deleted silently (BAK-02).
SCHEDULED_KINDS = ("scheduled_startup", "scheduled_close")


def _current_schema_revision(session: Session) -> str:
    try:
        row = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
        return str(row or "")
    except Exception:
        return ""


def _sqlite_file_revision(conn: sqlite3.Connection) -> str:
    try:
        row = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.Error:
        return ""
    return str(row[0]) if row and row[0] else ""


def _sqlite_integrity_errors(conn: sqlite3.Connection) -> list[str]:
    errors: list[str] = []
    qc = conn.execute("PRAGMA quick_check").fetchone()
    if not qc or qc[0] != "ok":
        errors.append("SQLite quick_check gagal.")
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        errors.append("Terdeteksi pelanggaran foreign key.")
    return errors


def _unknown_revision_message(revision: str) -> str:
    shown = revision or "(kosong)"
    return (
        f"Revisi skema backup '{shown}' tidak dikenali aplikasi ini; "
        "kemungkinan dibuat oleh versi aplikasi yang lebih baru."
    )


class BakService:
    """Service for Backup, Schedule, Restore Wizard, and Crash Recovery."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        paths: WorkspacePaths,
    ) -> None:
        self._session_factory = session_factory
        self._paths = paths
        self._repo = BakRepository()

    def _require_institution(
        self, session: Session, institution_id: str
    ) -> Institution:
        inst = session.get(Institution, institution_id)
        if inst is None:
            raise NotFoundError("Lembaga tidak ditemukan.")
        return inst

    def _append_audit(
        self,
        session: Session,
        *,
        institution_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        summary: dict[str, Any],
    ) -> None:
        session.add(
            AuditEvent(
                id=_new_id(),
                institution_id=institution_id,
                exam_id=None,
                actor="operator",
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                at=_now_iso(),
                change_summary_json=json.dumps(summary, ensure_ascii=False),
                correlation_id="-",
            )
        )

    def _stage_sqlite_snapshot(self, session: Session, dest_sqlite: Path) -> None:
        """Use SQLite backup API to create a consistent DB snapshot."""
        dest_sqlite.parent.mkdir(parents=True, exist_ok=True)
        raw_conn = session.connection().connection.dbapi_connection
        if not isinstance(raw_conn, sqlite3.Connection):
            raise StorageError("Koneksi SQLite tidak tersedia untuk backup.")
        if raw_conn.in_transaction:
            # Python's sqlite3 backup retries BUSY forever; fail fast instead.
            raise StorageError(
                "Snapshot backup harus diambil sebelum ada perubahan dalam transaksi.",
                code="INTERNAL",
            )
        dst = sqlite3.connect(str(dest_sqlite))
        try:
            raw_conn.backup(dst)
        finally:
            dst.close()

    def _build_backup_zip(
        self,
        session: Session,
        *,
        institution_id: str,
        kind: str,
        output_filename: str | None = None,
    ) -> BackupRecord:
        self._paths.backups_dir.mkdir(parents=True, exist_ok=True)
        self._paths.temp_dir.mkdir(parents=True, exist_ok=True)

        stage_id = _new_id()
        stage_db = self._paths.temp_dir / f".stage_bak_{stage_id}.sqlite"
        stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        raw_name = output_filename or f"backup_{kind}_{stamp}_{stage_id[:6]}.zip"
        safe_name = sanitize_filename(raw_name)
        if not safe_name.lower().endswith(".zip"):
            safe_name = f"{safe_name}.zip"

        final_zip = self._paths.backups_dir / safe_name
        temp_zip = self._paths.temp_dir / f".tmp_{stage_id}_{safe_name}"

        try:
            self._stage_sqlite_snapshot(session, stage_db)
            db_bytes = stage_db.read_bytes()
            db_hash = hashlib.sha256(db_bytes).hexdigest()

            asset_entries: list[tuple[str, bytes, str]] = []
            if self._paths.assets_dir.exists():
                for asset_path in sorted(self._paths.assets_dir.rglob("*")):
                    if not asset_path.is_file():
                        continue
                    rel = asset_path.relative_to(self._paths.assets_dir).as_posix()
                    member = _safe_zip_member(f"assets/{rel}")
                    raw_asset = asset_path.read_bytes()
                    asset_hash = hashlib.sha256(raw_asset).hexdigest()
                    asset_entries.append((member, raw_asset, asset_hash))

            export_entries: list[tuple[Path, dict[str, Any]]] = []
            for export_path in sorted(self._paths.exports_dir.iterdir()):
                if (
                    not export_path.is_file()
                    or export_path.is_symlink()
                    or export_path.name.startswith(".")
                    or export_path.suffix.lower() not in _EXPORT_SUFFIXES
                ):
                    continue
                with export_path.open("rb") as source:
                    digest = hashlib.file_digest(source, "sha256").hexdigest()
                export_entries.append(
                    (
                        export_path,
                        {
                            "path": f"exports/{export_path.name}",
                            "sha256": digest,
                            "byte_size": export_path.stat().st_size,
                        },
                    )
                )

            schema_rev = _current_schema_revision(session)
            counts = {
                "institutions": int(
                    session.scalar(select(func.count()).select_from(Institution)) or 0
                ),
                "students": int(
                    session.scalar(select(func.count()).select_from(Student)) or 0
                ),
                "staff": int(
                    session.scalar(select(func.count()).select_from(Staff)) or 0
                ),
                "exams": int(
                    session.scalar(select(func.count()).select_from(Exam)) or 0
                ),
                "documents": int(
                    session.scalar(select(func.count()).select_from(DocumentRun)) or 0
                ),
            }
            manifest = {
                "schema_version": "1.0",
                "app_version": "0.1.0",
                "schema_revision": schema_rev,
                "institution_id": institution_id,
                "kind": kind,
                "created_at": _now_iso(),
                "db": {
                    "path": "db/database.sqlite",
                    "sha256": db_hash,
                    "byte_size": len(db_bytes),
                },
                "assets": [
                    {
                        "path": member,
                        "sha256": asset_hash,
                        "byte_size": len(raw_asset),
                    }
                    for member, raw_asset, asset_hash in asset_entries
                ],
                "exports": [entry for _, entry in export_entries],
                "counts": counts,
            }
            manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode(
                "utf-8"
            )

            with zipfile.ZipFile(
                temp_zip, mode="w", compression=zipfile.ZIP_DEFLATED
            ) as zf:
                zf.writestr("manifest.json", manifest_bytes)
                zf.writestr("db/database.sqlite", db_bytes)
                for member, raw_asset, _ in asset_entries:
                    zf.writestr(member, raw_asset)
                for export_path, entry in export_entries:
                    zf.write(export_path, entry["path"])

            os.replace(temp_zip, final_zip)
            zip_bytes = final_zip.read_bytes()
            zip_sha = hashlib.sha256(zip_bytes).hexdigest()
            rel_zip = final_zip.relative_to(self._paths.root).as_posix()

            rec = BackupRecord(
                id=_new_id(),
                institution_id=institution_id,
                kind=kind,
                file_path=rel_zip,
                sha256=zip_sha,
                byte_size=len(zip_bytes),
                schema_revision=schema_rev,
                status="valid",
                error_message="",
                manifest_json=manifest_bytes.decode("utf-8"),
                created_at=_now_iso(),
            )
            session.add(rec)
            return rec
        finally:
            stage_db.unlink(missing_ok=True)
            temp_zip.unlink(missing_ok=True)

    def create_backup(self, payload: BakCreatePayload) -> dict[str, Any]:
        """Create a consistent SQLite + assets atomic ZIP backup (BAK-01)."""
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            rec = self._build_backup_zip(
                session,
                institution_id=payload.institution_id,
                kind=payload.kind,
                output_filename=payload.output_filename,
            )
            self._append_audit(
                session,
                institution_id=payload.institution_id,
                action="bak.create",
                entity_type="backup_record",
                entity_id=rec.id,
                summary={"kind": rec.kind, "file_path": rec.file_path},
            )
            return self._serialize_backup(rec)

    def _serialize_backup(self, rec: BackupRecord) -> dict[str, Any]:
        exists = False
        try:
            exists = _resolve_under_root(self._paths.root, rec.file_path).exists()
        except StorageError:
            exists = False
        return {
            "id": rec.id,
            "institution_id": rec.institution_id,
            "kind": rec.kind,
            "file_path": rec.file_path,
            "sha256": rec.sha256,
            "byte_size": rec.byte_size,
            "schema_revision": rec.schema_revision,
            "status": rec.status,
            "error_message": rec.error_message,
            "exists_on_disk": exists,
            "created_at": rec.created_at,
        }

    def list_backups(self, payload: BakScopedPayload) -> dict[str, Any]:
        """List recorded backups for an institution (BAK-01)."""
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            rows = self._repo.list_backups(session, payload.institution_id)
            return {"items": [self._serialize_backup(r) for r in rows]}

    def _inspect_backup_zip(self, zip_path: Path) -> dict[str, Any]:
        """Validate ZIP entries, checksums, SQLite integrity, and counts."""
        errors: list[str] = []
        manifest: dict[str, Any] = {}
        counts: dict[str, int] = {}
        db_revision = ""
        rev_status = "unknown"

        if not zip_path.exists() or not zip_path.is_file():
            return {
                "valid": False,
                "errors": ["File backup ZIP tidak ditemukan."],
                "manifest": {},
                "counts": {},
                "schema_revision": "",
                "needs_migration": False,
            }

        stage_db = self._paths.temp_dir / f".verify_{_new_id()}.sqlite"
        self._paths.temp_dir.mkdir(parents=True, exist_ok=True)

        try:
            with zipfile.ZipFile(zip_path, mode="r") as zf:
                names = zf.namelist()
                for info in zf.infolist():
                    try:
                        _safe_zip_member(info.filename)
                    except StorageError as exc:
                        errors.append(str(exc))
                    if (info.external_attr >> 16) & 0o170000 == 0o120000:
                        errors.append(f"Symlink di dalam ZIP ditolak: {info.filename}")

                if "manifest.json" not in names:
                    errors.append("manifest.json tidak ditemukan di dalam ZIP.")
                else:
                    manifest = _parse_json_dict(
                        zf.read("manifest.json").decode("utf-8")
                    )
                    db_meta = manifest.get("db", {})
                    if not isinstance(db_meta, dict):
                        errors.append("Metadata db pada manifest tidak valid.")
                    else:
                        db_member = str(db_meta.get("path", "db/database.sqlite"))
                        expected_db_hash = str(db_meta.get("sha256", ""))
                        if db_member not in names:
                            errors.append(f"Database hilang dari ZIP: {db_member}")
                        else:
                            db_bytes = zf.read(db_member)
                            actual_db_hash = hashlib.sha256(db_bytes).hexdigest()
                            if actual_db_hash != expected_db_hash:
                                errors.append("Checksum database tidak cocok.")
                            else:
                                stage_db.write_bytes(db_bytes)
                                conn = sqlite3.connect(str(stage_db))
                                try:
                                    qc = conn.execute("PRAGMA quick_check").fetchone()
                                    fkc = conn.execute(
                                        "PRAGMA foreign_key_check"
                                    ).fetchall()
                                    if not qc or qc[0] != "ok":
                                        errors.append(
                                            "SQLite quick_check gagal pada backup."
                                        )
                                    if fkc:
                                        errors.append(
                                            "Deteksi pelanggaran foreign key "
                                            "pada backup."
                                        )
                                    db_revision = _sqlite_file_revision(conn)
                                    rev_status = revision_status(db_revision)
                                    if rev_status == "unknown":
                                        errors.append(
                                            _unknown_revision_message(db_revision)
                                        )
                                    for tbl in (
                                        "institutions",
                                        "students",
                                        "staff",
                                        "exams",
                                        "document_runs",
                                    ):
                                        try:
                                            cnt = conn.execute(
                                                f"SELECT COUNT(*) FROM {tbl}"
                                            ).fetchone()
                                            counts[tbl] = int(cnt[0]) if cnt else 0
                                        except sqlite3.Error:
                                            counts[tbl] = 0
                                finally:
                                    conn.close()

                    _check_export_members(zf, manifest)
                    assets_meta = manifest.get("assets", [])
                    if isinstance(assets_meta, list):
                        for item in assets_meta:
                            if not isinstance(item, dict):
                                continue
                            rel = str(item.get("path", ""))
                            expected_hash = str(item.get("sha256", ""))
                            if rel not in names:
                                errors.append(f"Aset hilang dari ZIP: {rel}")
                                continue
                            actual_hash = hashlib.sha256(zf.read(rel)).hexdigest()
                            if actual_hash != expected_hash:
                                errors.append(f"Checksum aset tidak cocok: {rel}")
        except (zipfile.BadZipFile, OSError, UnicodeDecodeError, StorageError) as exc:
            errors.append(f"File backup rusak atau bukan ZIP valid: {exc}")
        finally:
            stage_db.unlink(missing_ok=True)

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "manifest": manifest,
            "counts": counts,
            "schema_revision": db_revision,
            "needs_migration": rev_status == "older",
        }

    def verify_backup(self, payload: BakVerifyPayload) -> dict[str, Any]:
        """Verify backup ZIP integrity and checksums (BAK-01)."""
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            target_path_str = payload.file_path
            if payload.backup_id:
                rec = self._repo.get_backup(session, payload.backup_id)
                if rec is None or rec.institution_id != payload.institution_id:
                    raise NotFoundError("Catatan backup tidak ditemukan.")
                target_path_str = rec.file_path
            if not target_path_str:
                raise NotFoundError("Path atau ID backup wajib diisi.")
            zip_path = _resolve_under_root(self._paths.root, target_path_str)
            result = self._inspect_backup_zip(zip_path)
            return {
                "file_path": target_path_str,
                "valid": result["valid"],
                "errors": result["errors"],
                "manifest": result["manifest"],
                "counts": result["counts"],
            }

    def get_schedule(self, payload: BakScopedPayload) -> dict[str, Any]:
        """Get backup schedule & retention settings (BAK-02)."""
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            setting = self._repo.get_schedule(session, payload.institution_id)
            if setting is None:
                return {
                    "institution_id": payload.institution_id,
                    "auto_on_startup": True,
                    "auto_on_close": True,
                    "retention_count": 7,
                    "last_run_at": None,
                    "last_status": "idle",
                    "last_error": "",
                }
            return {
                "institution_id": setting.institution_id,
                "auto_on_startup": bool(setting.auto_on_startup),
                "auto_on_close": bool(setting.auto_on_close),
                "retention_count": setting.retention_count,
                "last_run_at": setting.last_run_at,
                "last_status": setting.last_status,
                "last_error": setting.last_error,
            }

    def save_schedule(self, payload: BakScheduleSavePayload) -> dict[str, Any]:
        """Save backup schedule & retention settings (BAK-02)."""
        now = _now_iso()
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            setting = self._repo.get_schedule(session, payload.institution_id)
            if setting is None:
                setting = BackupScheduleSetting(
                    institution_id=payload.institution_id,
                    auto_on_startup=1 if payload.auto_on_startup else 0,
                    auto_on_close=1 if payload.auto_on_close else 0,
                    retention_count=payload.retention_count,
                    last_run_at=None,
                    last_status="idle",
                    last_error="",
                    updated_at=now,
                )
                session.add(setting)
            else:
                setting.auto_on_startup = 1 if payload.auto_on_startup else 0
                setting.auto_on_close = 1 if payload.auto_on_close else 0
                setting.retention_count = payload.retention_count
                setting.updated_at = now
            session.flush()
            return {
                "institution_id": setting.institution_id,
                "auto_on_startup": bool(setting.auto_on_startup),
                "auto_on_close": bool(setting.auto_on_close),
                "retention_count": setting.retention_count,
                "last_run_at": setting.last_run_at,
                "last_status": setting.last_status,
                "last_error": setting.last_error,
            }

    def run_scheduled_backup(self, payload: BakScheduleRunPayload) -> dict[str, Any]:
        """Execute periodic backup without deleting last good backup (BAK-02)."""
        now = _now_iso()
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            existing = self._repo.get_schedule(session, payload.institution_id)

            def _ensure_setting() -> BackupScheduleSetting:
                if existing is not None:
                    return existing
                created = BackupScheduleSetting(
                    institution_id=payload.institution_id,
                    auto_on_startup=1,
                    auto_on_close=1,
                    retention_count=7,
                    last_run_at=None,
                    last_status="idle",
                    last_error="",
                    updated_at=now,
                )
                session.add(created)
                session.flush()
                return created

            if payload.simulate_failure:
                setting = _ensure_setting()
                setting.last_run_at = now
                setting.last_status = "failed"
                setting.last_error = "Simulasi kegagalan backup terjadwal."
                setting.updated_at = now
                return {
                    "executed": False,
                    "status": "failed",
                    "error": setting.last_error,
                    "pruned_count": 0,
                }

            kind = (
                "scheduled_startup"
                if payload.trigger == "startup"
                else "scheduled_close"
            )
            # Snapshot first: the SQLite backup API cannot read from a
            # connection that already holds uncommitted writes.
            rec = self._build_backup_zip(
                session, institution_id=payload.institution_id, kind=kind
            )
            setting = _ensure_setting()
            session.flush()
            setting.last_run_at = now
            setting.last_status = "ok"
            setting.last_error = ""
            setting.updated_at = now

            # Prune only scheduled backups; the new backup (newest) is always
            # among the kept ones, so the last good backup is never deleted.
            scheduled_valid = [
                r
                for r in self._repo.list_backups(session, payload.institution_id)
                if r.status == "valid" and r.kind in SCHEDULED_KINDS
            ]
            keep_n = max(1, setting.retention_count)
            files_to_delete: list[str] = []
            for old in scheduled_valid[keep_n:]:
                files_to_delete.append(old.file_path)
                session.delete(old)

            result: dict[str, Any] = {
                "executed": True,
                "status": "ok",
                "backup": self._serialize_backup(rec),
                "pruned_count": len(files_to_delete),
            }

        # Delete pruned files only after the DB transaction committed, so a
        # failed commit never leaves records pointing at missing files.
        for rel_path in files_to_delete:
            try:
                _resolve_under_root(self._paths.root, rel_path).unlink(missing_ok=True)
            except (StorageError, OSError):
                _log.warning("Gagal menghapus file backup lama: %s", rel_path)
        return result

    def run_auto_backups(
        self, trigger: Literal["startup", "close"]
    ) -> list[dict[str, Any]]:
        """Run startup/close backups for every institution that enabled them.

        Failures are recorded on the schedule setting (visible in the UI) and
        never propagate, so they cannot block application startup or close.
        """
        with session_scope(self._session_factory) as session:
            institution_ids = list(session.scalars(select(Institution.id)).all())
            enabled: list[str] = []
            for inst_id in institution_ids:
                setting = self._repo.get_schedule(session, inst_id)
                if setting is None:
                    enabled.append(inst_id)  # defaults: both triggers on
                elif trigger == "startup" and setting.auto_on_startup:
                    enabled.append(inst_id)
                elif trigger == "close" and setting.auto_on_close:
                    enabled.append(inst_id)

        results: list[dict[str, Any]] = []
        for inst_id in enabled:
            try:
                res = self.run_scheduled_backup(
                    BakScheduleRunPayload(institution_id=inst_id, trigger=trigger)
                )
            except Exception as exc:
                message = exc.message if isinstance(exc, AppError) else str(exc)
                error = f"Backup otomatis ({trigger}) gagal: {message}"
                _log.exception("Backup otomatis gagal untuk lembaga %s", inst_id)
                self._mark_schedule_failed(inst_id, error)
                res = {
                    "executed": False,
                    "status": "failed",
                    "error": error,
                    "pruned_count": 0,
                }
            results.append({"institution_id": inst_id, **res})
        return results

    def _mark_schedule_failed(self, institution_id: str, error: str) -> None:
        now = _now_iso()
        try:
            with session_scope(self._session_factory) as session:
                setting = self._repo.get_schedule(session, institution_id)
                if setting is None:
                    setting = BackupScheduleSetting(
                        institution_id=institution_id,
                        auto_on_startup=1,
                        auto_on_close=1,
                        retention_count=7,
                        updated_at=now,
                    )
                    session.add(setting)
                setting.last_run_at = now
                setting.last_status = "failed"
                setting.last_error = error
                setting.updated_at = now
        except Exception:
            _log.exception("Gagal mencatat status backup otomatis")

    def preview_restore(self, payload: BakRestorePayload) -> dict[str, Any]:
        """Validate backup ZIP and preview restore counts (BAK-03)."""
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            zip_path = _resolve_under_root(self._paths.root, payload.file_path)
            inspected = self._inspect_backup_zip(zip_path)
            return {
                "file_path": payload.file_path,
                "can_restore": inspected["valid"],
                "errors": inspected["errors"],
                "manifest": inspected["manifest"],
                "counts": inspected["counts"],
                "schema_revision": inspected["schema_revision"],
                "needs_migration": inspected["needs_migration"],
            }

    def apply_restore(self, payload: BakRestorePayload) -> dict[str, Any]:
        """Stage, migrate & verify backup, then swap with automatic rollback (BAK-03).

        Ordering guarantees:
        1. Every check (checksum, schema revision, migration, integrity) runs on
           a staged copy; a failure there leaves the live DB untouched.
        2. A pre-restore backup ZIP and a rollback snapshot are written first.
        3. The swap uses the SQLite backup API in a single step (one write
           transaction on the live DB). Any failure after the swap (post-swap
           verification, asset copy, bookkeeping) restores the rollback
           snapshot before the error is reported.
        """
        zip_path = _resolve_under_root(self._paths.root, payload.file_path)
        inspected = self._inspect_backup_zip(zip_path)
        if not inspected["valid"]:
            raise ConflictError(
                "Backup tidak valid atau rusak; database saat ini tidak diubah: "
                + "; ".join(inspected["errors"])
            )
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)

        stage_dir = self._paths.temp_dir / f".restore_stage_{_new_id()}"
        stage_db = stage_dir / "database.sqlite"
        stage_assets = stage_dir / "assets"
        stage_exports = stage_dir / "exports"
        added_exports: list[Path] = []
        rollback_db = stage_dir / "rollback.sqlite"
        try:
            stage_dir.mkdir(parents=True, exist_ok=True)
            self._extract_backup(zip_path, stage_db, stage_assets, stage_exports)
            migrated = self._prepare_staged_db(stage_db)

            with session_scope(self._session_factory) as session:
                pre_bak = self._build_backup_zip(
                    session, institution_id=payload.institution_id, kind="pre_restore"
                )
                session.flush()
                pre_bak_row = self._backup_row_values(pre_bak)
            # Snapshot after the commit above (a connection with uncommitted
            # writes cannot be a backup source), so rollback keeps that record.
            with session_scope(self._session_factory) as session:
                self._stage_sqlite_snapshot(session, rollback_db)

            self._copy_sqlite_into_live(stage_db)
            try:
                live_errors = self._live_db_errors()
                if live_errors:
                    raise ConflictError(
                        "Verifikasi pasca-restore gagal: " + "; ".join(live_errors)
                    )
                self._restore_exports(stage_exports, added_exports)
                self._restore_assets(stage_assets)
                with session_scope(self._session_factory) as session:
                    self._record_restore(
                        session,
                        institution_id=payload.institution_id,
                        pre_bak_row=pre_bak_row,
                        source_file_path=payload.file_path,
                        migrated=migrated,
                    )
            except Exception as exc:
                _log.exception("Restore gagal setelah swap; mengembalikan database")
                self._copy_sqlite_into_live(rollback_db)
                for added in added_exports:
                    try:
                        added.unlink(missing_ok=True)
                    except OSError:
                        # Simpan jejak kegagalan tanpa menutupi galat restore.
                        _log.exception("Gagal membatalkan salinan ekspor: %s", added)
                reason = exc.message if isinstance(exc, AppError) else str(exc)
                raise StorageError(
                    "Restore dibatalkan dan database dikembalikan ke kondisi "
                    f"sebelumnya: {reason}. Backup pengaman: "
                    f"{pre_bak_row['file_path']}.",
                    code="CONFLICT",
                ) from exc

            return {
                "restored": True,
                "source_file_path": payload.file_path,
                "migrated": migrated,
                "pre_restore_backup": self._serialize_row(pre_bak_row),
                "counts": inspected["counts"],
            }
        finally:
            shutil.rmtree(stage_dir, ignore_errors=True)

    def _extract_backup(
        self, zip_path: Path, stage_db: Path, stage_assets: Path, stage_exports: Path
    ) -> None:
        with zipfile.ZipFile(zip_path, mode="r") as zf:
            manifest = _parse_json_dict(zf.read("manifest.json").decode("utf-8"))
            db_meta = manifest.get("db", {})
            raw_member = (
                db_meta.get("path", "db/database.sqlite")
                if isinstance(db_meta, dict)
                else "db/database.sqlite"
            )
            stage_db.write_bytes(zf.read(_safe_zip_member(str(raw_member))))
            _check_export_members(zf, manifest, stage_exports)
            for info in zf.infolist():
                safe_member = _safe_zip_member(info.filename)
                if safe_member.startswith("assets/") and not info.is_dir():
                    rel_asset = safe_member[len("assets/") :]
                    target_asset = _resolve_under_root(stage_assets, rel_asset)
                    target_asset.parent.mkdir(parents=True, exist_ok=True)
                    target_asset.write_bytes(zf.read(info.filename))

    def _prepare_staged_db(self, stage_db: Path) -> bool:
        """Upgrade an older staged DB to head and verify it. Returns migrated."""
        conn = sqlite3.connect(str(stage_db))
        try:
            revision = _sqlite_file_revision(conn)
        finally:
            conn.close()

        status = revision_status(revision)
        if status == "unknown":
            raise ConflictError(
                _unknown_revision_message(revision) + " Database saat ini tidak diubah."
            )
        migrated = status == "older"
        if migrated:
            engine = create_sqlite_engine(stage_db, enable_wal=False)
            try:
                run_migrations(engine)
            except Exception as exc:
                raise ConflictError(
                    "Migrasi skema backup lama gagal; database saat ini tidak "
                    f"diubah: {exc}"
                ) from exc
            finally:
                engine.dispose()

        conn = sqlite3.connect(str(stage_db))
        try:
            errors = _sqlite_integrity_errors(conn)
            if _sqlite_file_revision(conn) != head_revision():
                errors.append("Revisi skema staging tidak sama dengan aplikasi.")
        finally:
            conn.close()
        if errors:
            raise ConflictError(
                "Verifikasi staging restore gagal; database saat ini tidak diubah: "
                + "; ".join(errors)
            )
        return migrated

    def _copy_sqlite_into_live(self, source_db: Path) -> None:
        """Copy a SQLite file over the live DB in one backup step (atomic)."""
        session = self._session_factory()
        try:
            raw_conn = session.connection().connection.dbapi_connection
            if not isinstance(raw_conn, sqlite3.Connection):
                raise StorageError("Koneksi SQLite tidak tersedia untuk restore.")
            if raw_conn.in_transaction:
                raise StorageError("Koneksi database masih memiliki transaksi aktif.")
            src_conn = sqlite3.connect(str(source_db))
            try:
                src_conn.backup(raw_conn, pages=-1)
            finally:
                src_conn.close()
        finally:
            session.close()

    def _live_db_errors(self) -> list[str]:
        session = self._session_factory()
        try:
            raw_conn = session.connection().connection.dbapi_connection
            if not isinstance(raw_conn, sqlite3.Connection):
                return ["Koneksi SQLite tidak tersedia."]
            errors = _sqlite_integrity_errors(raw_conn)
            if _sqlite_file_revision(raw_conn) != head_revision():
                errors.append("Revisi skema database tidak sama dengan aplikasi.")
            return errors
        finally:
            session.close()

    def _restore_assets(self, stage_assets: Path) -> None:
        if not stage_assets.exists():
            return
        self._paths.assets_dir.mkdir(parents=True, exist_ok=True)
        for asset_file in stage_assets.rglob("*"):
            if not asset_file.is_file():
                continue
            rel = asset_file.relative_to(stage_assets)
            dest = self._paths.assets_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(asset_file, dest)

    def _restore_exports(self, stage: Path, added: list[Path]) -> None:
        if not stage.exists():
            return
        for source in sorted(stage.iterdir()):
            dest = self._paths.exports_dir / source.name
            if dest.is_symlink():
                raise StorageError("Tautan di folder ekspor tidak dapat ditimpa.")
            if dest.exists():
                with dest.open("rb") as current, source.open("rb") as original:
                    same = hashlib.file_digest(current, "sha256").digest() == (
                        hashlib.file_digest(original, "sha256").digest()
                    )
                if not same:
                    raise StorageError(
                        f"Ekspor '{source.name}' sudah ada dengan isi berbeda."
                    )
                continue
            with dest.open("xb") as target:
                added.append(dest)
                with source.open("rb") as original:
                    shutil.copyfileobj(original, target)

    @staticmethod
    def _backup_row_values(rec: BackupRecord) -> dict[str, Any]:
        return {
            "id": rec.id,
            "institution_id": rec.institution_id,
            "kind": rec.kind,
            "file_path": rec.file_path,
            "sha256": rec.sha256,
            "byte_size": rec.byte_size,
            "schema_revision": rec.schema_revision,
            "status": rec.status,
            "error_message": rec.error_message,
            "manifest_json": rec.manifest_json,
            "created_at": rec.created_at,
        }

    def _serialize_row(self, row: dict[str, Any]) -> dict[str, Any]:
        return self._serialize_backup(BackupRecord(**row))

    def _record_restore(
        self,
        session: Session,
        *,
        institution_id: str,
        pre_bak_row: dict[str, Any],
        source_file_path: str,
        migrated: bool,
    ) -> None:
        """Re-register the pre-restore backup and audit in the restored DB.

        The pre-restore record was written to the old DB, which the swap has
        replaced. If the institution does not exist in the restored data the
        ZIP still exists on disk; only the bookkeeping rows are skipped.
        """
        if session.get(Institution, institution_id) is None:
            _log.warning(
                "Lembaga %s tidak ada di data hasil restore; catatan dilewati.",
                institution_id,
            )
            return
        if self._repo.get_backup(session, pre_bak_row["id"]) is None:
            session.add(BackupRecord(**pre_bak_row))
        self._append_audit(
            session,
            institution_id=institution_id,
            action="backup.restore",
            entity_type="backup",
            entity_id=pre_bak_row["id"],
            summary={
                "source_file_path": source_file_path,
                "pre_restore_backup": pre_bak_row["file_path"],
                "migrated": migrated,
            },
        )

    def diagnose_recovery(self, payload: BakScopedPayload) -> dict[str, Any]:
        """Inspect DB integrity, interrupted jobs, and temp artifacts (BAK-04)."""
        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            qc = session.execute(text("PRAGMA quick_check")).fetchone()
            fkc = session.execute(text("PRAGMA foreign_key_check")).fetchall()
            integrity_ok = bool(qc and qc[0] == "ok")
            fk_ok = len(fkc) == 0

            stale_jobs = session.execute(
                text(
                    "SELECT id, job_type, status, updated_at FROM jobs "
                    "WHERE status IN ('queued', 'running')"
                )
            ).fetchall()
            interrupted_jobs = [
                {
                    "id": str(row[0]),
                    "job_type": str(row[1]),
                    "status": str(row[2]),
                    "updated_at": str(row[3]),
                }
                for row in stale_jobs
            ]

            temp_files: list[str] = []
            for base_dir in (self._paths.temp_dir, self._paths.exports_dir):
                if base_dir.exists():
                    for p in base_dir.rglob(".tmp_*"):
                        temp_files.append(p.relative_to(self._paths.root).as_posix())

            missing_docs: list[str] = []
            for doc in session.scalars(
                select(DocumentRun).where(
                    DocumentRun.institution_id == payload.institution_id
                )
            ).all():
                try:
                    resolved = _resolve_under_root(self._paths.root, doc.output_path)
                    if not resolved.exists():
                        missing_docs.append(doc.output_path)
                except StorageError:
                    missing_docs.append(doc.output_path)

            guidance: list[str] = []
            if interrupted_jobs:
                guidance.append(
                    f"Ditemukan {len(interrupted_jobs)} job terhenti; "
                    "jalankan pembersihan untuk menandai status interrupted."
                )
            if temp_files:
                guidance.append(
                    f"Ditemukan {len(temp_files)} file sementara (.tmp_*); "
                    "bersihkan agar tidak menyisakan artefak parsial."
                )
            if not integrity_ok or not fk_ok:
                guidance.append(
                    "Integritas database bermasalah; gunakan Wizard Restore "
                    "dari backup valid terakhir."
                )
            if not guidance:
                guidance.append(
                    "Sistem sehat: tidak ada job terhenti, file sementara, "
                    "atau pelanggaran integritas."
                )

            return {
                "healthy": integrity_ok
                and fk_ok
                and len(interrupted_jobs) == 0
                and len(temp_files) == 0,
                "integrity_ok": integrity_ok,
                "foreign_keys_ok": fk_ok,
                "interrupted_jobs": interrupted_jobs,
                "temp_files": temp_files,
                "missing_document_outputs": missing_docs,
                "guidance": guidance,
            }

    def repair_recovery(self, payload: BakRecoveryPayload) -> dict[str, Any]:
        """Clean interrupted jobs & temp files safely (BAK-04)."""
        now = _now_iso()
        cleaned_jobs = 0
        cleaned_files = 0

        with session_scope(self._session_factory) as session:
            self._require_institution(session, payload.institution_id)
            if payload.mark_interrupted_jobs:
                res = session.execute(
                    text(
                        "UPDATE jobs SET status = 'interrupted', "
                        "error_code = 'INTERRUPTED_RECOVERY', updated_at = :now "
                        "WHERE status IN ('queued', 'running')"
                    ),
                    {"now": now},
                )
                cleaned_jobs = int(getattr(res, "rowcount", 0) or 0)

            if payload.clean_temp_files:
                for base_dir in (self._paths.temp_dir, self._paths.exports_dir):
                    if base_dir.exists():
                        for p in list(base_dir.rglob(".tmp_*")):
                            if p.is_file():
                                p.unlink(missing_ok=True)
                                cleaned_files += 1
                            elif p.is_dir():
                                shutil.rmtree(p, ignore_errors=True)
                                cleaned_files += 1

            self._append_audit(
                session,
                institution_id=payload.institution_id,
                action="bak.recovery.repair",
                entity_type="workspace",
                entity_id=payload.institution_id,
                summary={
                    "cleaned_jobs": cleaned_jobs,
                    "cleaned_temp_files": cleaned_files,
                },
            )

        diag = self.diagnose_recovery(
            BakScopedPayload(institution_id=payload.institution_id)
        )
        return {
            "cleaned_jobs": cleaned_jobs,
            "cleaned_temp_files": cleaned_files,
            "diagnostics": diag,
        }
