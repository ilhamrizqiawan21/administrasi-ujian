# Agent handoff
Status: FND-02..09, UI-01..12, CFG-01..06, MST-01..08, EVT-01..07, SES-01..07, ROM-01..08, SCH-01..08, COM-01..06, TSK-01..05, EXP-01..06, OPS-01..08, TPL-01..06, DOC-01..09, FIN-01..08, LPJ-01..05, ARC-01..04, and BAK-01..04 completed; FND-01 Windows x64 native WebView2 + PyInstaller smoke and TPL-07 (P2 Visual canvas) pending.
- Current gate: G6 Backup & Recovery complete; next: `LIC-01` (freeware EULA, needs owner approval). LIC-02..04 DEFERRED (ADR-008).
- Owner decisions: v1 freeware, no activation (ADR-008, 2026-11-30; future major may be paid, no retroactive charge, no speculative license hooks in v1); offline desktop; Python backend + React/TS with PyWebView; no plain-white-dominant UI; modern and anti-slop UI direction.
- Technical decisions:
  - Alembic migration `0017_bak_tables`: `backup_records`, `backup_schedule_settings`.
  - `BakService`: SQLite backup API + asset manifest atomic ZIP (`bak.create`, `bak.verify`), scheduled startup/close backup with visible failures and safe retention that never deletes the last good backup (`bak.schedule.*`), staged restore wizard with pre-restore backup and corrupt-ZIP rejection (`bak.restore.*`), and crash recovery diagnostics/cleanup for interrupted jobs and `.tmp_*` files (`bak.recovery.*`).
  - Frontend: `BackupPage` (`frontend/src/features/bak/`) wired into `AppShell` (`/backup`).
- Tests run:
  - `uv run ruff check .` & `uv run ruff format --check .`
  - `uv run mypy app backend tests`
  - `uv run pytest -q` (68 passed)
  - `XDG_DATA_HOME=/tmp/ujian-cerdas-selftest uv run python -m app.main --self-test`
  - `npm --prefix frontend run lint`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run test -- src/bak.test.tsx`, `npm --prefix frontend run build`
- Known gaps:
  - Native Windows x64 `pywebview` (EdgeChromium/WebView2) window launch and `PyInstaller --onedir` remain to be executed on Windows x64.
- LIC-01 (done, owner approved 2026-11-30): EULA draft `backend/legal/eula_id.md` + `backend/legal/__init__.py` (`DISTRIBUTION`, `EULA_VERSION`, `EULA_STATUS=approved`), bridge `app.legal` and `distribution` in `app.info`, `AboutPage` (`frontend/src/features/lic/`) at `/tentang`. Tests added, not yet run. Installer display belongs to REL-02; PyInstaller must bundle `backend/legal/eula_id.md` (REL-01).
- DCT (in progress, not wired): `backend/modules/doc/content.py` (DocContent blocks, Indonesian date/time/IDR format) and `backend/modules/doc/content_render.py` (PDF/DOCX/XLSX from DocContent: letterhead+logo, A4/F4, orientation, repeat headers, cards, signatures, page numbers). Not yet used or tested.
- Next DCT step: `backend/modules/doc/catalog.py` with DocData loader (active plan, sessions, room sessions, room papers→subject/group, sittings, seats, invigilations, attendance) and builders for P0 types under IDs `dct.*` (DCT-11, 20–24, 26, 28, 30–35); dispatch `dct.*` in `DocService` (legacy `kartu_peserta`/`daftar_hadir` stay untouched for existing tests), add `doc.catalog` bridge method, tests. Missing data → `DocContent.missing` (preview warns, final rejects).
- Environment moving to Windows: also run FND-01 native smoke, REL-01 PyInstaller (bundle `backend/legal/eula_id.md`).
