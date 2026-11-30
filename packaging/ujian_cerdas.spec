# PyInstaller spec — REL-01 Windows x64 --onedir build.
# Build:  uv run pyinstaller packaging/ujian_cerdas.spec --noconfirm --clean
# Verify: dist/UjianCerdas/UjianCerdas.exe --native-smoke --smoke-report <path>
# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, copy_metadata

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "frontend" / "dist"), "frontend/dist"),
    (str(ROOT / "backend" / "migrations"), "backend/migrations"),
    (str(ROOT / "backend" / "legal" / "eula_id.md"), "backend/legal"),
]
binaries = []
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
    "pywebview", "ortools", "sqlalchemy", "alembic", "pydantic",
    "docxtpl", "reportlab", "openpyxl", "pythonnet",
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

a = Analysis(
    [str(ROOT / "app" / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "pytest", "mypy"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="UjianCerdas",
    icon=str(ROOT / "packaging" / "app.ico"),
    console=False,
    disable_windowed_traceback=True,
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="UjianCerdas")
