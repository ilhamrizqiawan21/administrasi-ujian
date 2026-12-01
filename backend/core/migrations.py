"""Programmatic Alembic migration runner with migration lock."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine

from backend.core.paths import WorkspaceLock

RevisionStatus = Literal["current", "older", "unknown"]

_MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def _alembic_config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(_MIGRATIONS_DIR))
    return cfg


def head_revision() -> str:
    """Return the single Alembic head revision shipped with this build."""
    head = ScriptDirectory.from_config(_alembic_config()).get_current_head()
    return head or ""


def revision_status(revision: str | None) -> RevisionStatus:
    """Classify a database revision against the shipped migration graph.

    ``older`` revisions can be upgraded to head; ``unknown`` revisions (empty,
    or created by a newer/foreign build) must never be opened by this build.
    """
    if not revision:
        return "unknown"
    script = ScriptDirectory.from_config(_alembic_config())
    if revision == script.get_current_head():
        return "current"
    known = {rev.revision for rev in script.walk_revisions()}
    return "older" if revision in known else "unknown"


def run_migrations(engine: Engine, *, lock_path: Path | None = None) -> None:
    """Apply Alembic migrations up to head under an optional migration lock."""
    cfg = _alembic_config()

    lock = WorkspaceLock(lock_path) if lock_path is not None else None
    if lock is not None:
        lock.acquire()
    try:
        with engine.begin() as connection:
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")
    finally:
        if lock is not None:
            lock.release()
