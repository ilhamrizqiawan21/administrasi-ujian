# PyInstaller spec — REL-01 Windows x64 --onedir build (base for the installer).
# Build:  uv run pyinstaller packaging/ujian_cerdas.spec --noconfirm --clean
# Verify: dist/UjianCerdas/UjianCerdas.exe --native-smoke --smoke-report <path>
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
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="UjianCerdas",
    icon=ICON,
    console=False,
    disable_windowed_traceback=True,
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="UjianCerdas")
