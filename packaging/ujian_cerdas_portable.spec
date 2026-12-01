# PyInstaller spec — portable single-file EXE (no install, data next to the exe).
# Build:  uv run pyinstaller packaging/ujian_cerdas_portable.spec --noconfirm --clean
# Result: dist/UjianCerdas-Portable.exe; data in .\UjianCerdas-Data\ beside it.
# -*- mode: python ; coding: utf-8 -*-
import sys

sys.path.insert(0, SPECPATH)
from spec_common import ENTRY, EXCLUDES, ICON, ROOT, collect_inputs  # noqa: E402

datas, binaries, hiddenimports = collect_inputs()

a = Analysis(
    [ENTRY],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=EXCLUDES,
    runtime_hooks=[str(ROOT / "packaging" / "rthook_portable.py")],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="UjianCerdas-Portable",
    icon=ICON,
    console=False,
    disable_windowed_traceback=True,
    upx=False,
    runtime_tmpdir=None,
    version=None,
)
