"""Shared PyInstaller inputs for the onedir and portable onefile specs."""

from __future__ import annotations

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, copy_metadata

ROOT = Path(__file__).resolve().parent.parent
ICON = str(ROOT / "packaging" / "app.ico")
ENTRY = str(ROOT / "app" / "main.py")
EXCLUDES = ["tkinter", "matplotlib", "pytest", "mypy"]


def collect_inputs() -> tuple[list, list, list]:
    datas = [
        (str(ROOT / "frontend" / "dist"), "frontend/dist"),
        (str(ROOT / "backend" / "migrations"), "backend/migrations"),
        (str(ROOT / "backend" / "legal" / "eula_id.md"), "backend/legal"),
        # Window/taskbar icon used by webview.start(icon=...).
        (ICON, "packaging"),
    ]
    binaries: list = []
    hiddenimports = ["alembic", "sqlalchemy.dialects.sqlite"]

    # Packages with native libs, data files or dynamic imports.
    for pkg in ("ortools", "webview", "clr_loader", "pythonnet"):
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    for pkg in ("docx", "docxtpl", "reportlab", "openpyxl", "segno", "alembic"):
        datas += collect_data_files(pkg)
    # Version metadata reported by app.info (Tentang/Diagnostik).
    for dist in (
        "pywebview",
        "ortools",
        "sqlalchemy",
        "alembic",
        "pydantic",
        "docxtpl",
        "reportlab",
        "openpyxl",
        "pythonnet",
    ):
        datas += copy_metadata(dist)

    # Backend modules are imported by name through the bridge registry/migrations.
    hiddenimports += [
        f"backend.modules.{m.name}.{f.stem}"
        for m in (ROOT / "backend" / "modules").iterdir()
        if m.is_dir() and (m / "__init__.py").exists()
        for f in m.glob("*.py")
        if f.stem != "__init__"
    ]
    return datas, binaries, hiddenimports
