# Changelog
## Unreleased — 2026-11-30
- **Choose where documents are saved** (2026-12-01): after "Buat pratinjau/Terbitkan final" in Pusat dokumen the Windows "Simpan sebagai" dialog opens and the document is copied to the chosen path (atomic write, `.pdf/.docx/.xlsx` appended if missing, friendly error for unwritable targets). Riwayat has a "Simpan ke…" action per run. The last folder is remembered per workspace (`config/dokumen.json`, default Documents). New bridge method `doc.save_as` opens the dialog itself (`AppRuntime.save_dialog`, set by `app.main`), so the path never comes from the web view; returns `UNAVAILABLE` without a window. The archive copy in `exports/` stays for history, hashed reprint, LPJ and archive packages. Tests: `tests/integration/test_doc_save_as.py`, `src/doc.test.tsx`.
- **App logo** (2026-12-01): original mark replaces the stock Lucide clipboard — exam sheet with a folded teal corner and a bold check on the Mocha brown tile. One geometry in `packaging/make_icon.py` generates `app.ico` (16–256 px, each size rendered from vector), `app.png`, `frontend/src/assets/logo.svg` (sidebar) and `frontend/public/favicon.svg`. The native window now sets `webview.start(icon=...)` so dev runs no longer show the python.exe icon; the icon is bundled under `packaging/` in builds.
- **Portable single-file EXE** (2026-12-01): `packaging/ujian_cerdas_portable.spec` builds `UjianCerdas-Portable.exe` (onefile). A runtime hook sets `UJIAN_CERDAS_PORTABLE=1`, and `app.main` then keeps the workspace in `UjianCerdas-Data\` next to the exe (no AppData, runs from a flash drive). Shared inputs moved to `packaging/spec_common.py`; the onedir spec (installer base) uses the same list. `.gitignore` now allows `packaging/*.spec`. `--native-smoke` now uses the same workspace (portable folder or `--workspace`). Verified: `UjianCerdas-Portable.exe` (84 MB) copied to an empty folder → `--native-smoke` PASS (WebView2 158, bridge 194 ms, DB integrity ok, CP-SAT OPTIMAL), data created in `UjianCerdas-Data\` beside the exe; embedded exe icon checked. Cold start ~30 s on first run (onefile extraction + Defender scan).
- **Ringkasan agenda layout** (2026-12-01): with many classes the "Hari ini" agenda had one lane per class (6 lanes of ~45 px) and one card per class, so cards piled up. `buildAgenda` now merges classes taking the same subject in a session into one card ("Bahasa Inggris · 8B, 9A, 9B · 3 ruang") and packs cards into lanes only when times overlap (demo day: 2 lanes). Mixed-grade cards use the primary colour, single-grade cards keep the grade category colour. `TimeAxis`: `accent` blocks, lane header hidden when lanes are unlabeled, time and detail on separate lines, titles wrap to two lines. Tests: `src/agenda.test.ts`, updated `src/evt.test.tsx`; vitest 51 passed. Verified in the native window on the demo workspace.
- **Dev demo data** (2026-12-01): `uv run python -m app.dev_seed [--reset] [--workspace PATH]` fills a separate demo workspace (default `%LOCALAPPDATA%\UjianCerdas-Demo`, guarded by a `.demo-workspace` marker; refuses non-demo folders) through the bridge with fictional data: institution + letterhead, 6 subjects, 17 staff, 6 rooms, 6 classes × 16 students with enrollments and teaching assignments, exam PAS Ganjil 1–4 Dec (state RUNNING) with numbering, 8 sessions, solved timetable/seating/invigilation, published plan, committee roles/members/signatories/meetings/program, task preset, expedition matrix and print counts, RAB approved + posted ledger + honor rule, day-1 session 1 finished with attendance, minutes and an incident, 5 generated documents, LPJ narrative and evaluation. `app.main` gained `--workspace PATH`. Finding: seating for 96 participants returns UNKNOWN at the default 30 s limit and needs ~2 min to reach OPTIMAL; the seeder uses 180 s.
- **UI audit fixes (high)** — 2026-12-01:
  - LPJ page rebuilt on shared components: it used ~200 Tailwind classes while Tailwind is not installed, so it rendered unstyled. Now header actions via `PageActions`, `uc-ledger` totals, readiness `uc-alert`, section list + `TextAreaField`, evaluations/attachments as `DataTable`, modal forms with `TextField`/`SelectField`/`CheckboxField` and dirty guard.
  - Backup and Archive pages used undefined classes (`page-stack`, `card-surface`, `toolbar-row`, `field-block`, …): rebuilt on `uc-panel`/`uc-filters`/`uc-kv`/`uc-alert` and shared fields; Indonesian labels for backup kinds and exam states (`lib/labels.ts`). Restore now shows a preview (counts, errors, "older version will be migrated" from `needs_migration`) and then a destructive `ConfirmDialog` explaining that the whole workspace is replaced; restore-from-row is the primary path, manual path input is a labelled secondary field.
  - `ErrorBoundary` used retired spike classes; now a centered `uc-panel` (`.uc-fatal`).
  - `window.confirm` removed: AppShell unsaved-changes guard (navigate / switch event) and `CRUDModal` discard use `ConfirmDialog`. `CRUDModal` close button and Cancel now also respect `isDirty`.
  - Bug fix: `CRUDModal`'s focus effect depended on `onClose`/`isDirty`, so a parent re-render while typing moved focus back to the first field; focus lifecycle now runs only on open/close.
  - New shared pieces: `TextAreaField`, `CheckboxField`, `.uc-stack`, `.uc-check`, `textarea.uc-input`, `.uc-kv.is-flush`, `.uc-lc.is-static`; nested `uc-panel` (DataTable inside a titled panel) shares one frame.
  - Guard test `frontend/src/design-guard.test.ts`: every `className` must exist in the shared CSS and no native confirm/alert (Vitest now processes CSS: `test.css: true`). Tests: vitest 50 passed (21 files), eslint, tsc, `vite build` OK. Visual check at 1366×768 light/dark for LPJ, Backup, Archive.
- **BAK hardening** (audit fixes for BAK-02/03, branch `feat/BAK-05-backup-hardening`):
  - Restore (`bak.restore.apply`) now extracts, migrates and verifies a staged copy before touching the live DB, writes a pre-restore backup and a rollback snapshot, swaps in one SQLite backup step, and on any failure after the swap (post-swap integrity/revision check, asset copy, bookkeeping) automatically restores the snapshot and returns `CONFLICT` naming the safety backup. Previously a post-swap failure could not be rolled back. The pre-restore backup record and a `backup.restore` audit event are re-registered in the restored DB.
  - Schema revision check: backups with an unknown (newer/foreign) Alembic revision are rejected in preview and apply; older revisions are upgraded on the staged copy (`needs_migration` in preview, `migrated` in apply). New helpers `head_revision()` / `revision_status()` in `backend/core/migrations.py`.
  - Retention prunes only `scheduled_*` backups (manual and `pre_restore` are never deleted); pruned files are deleted after the DB commit.
  - Auto backup on startup (background job) and close is now actually wired (`backend/modules/bak/lifecycle.py`, `app/main.py`); failures are recorded on the schedule setting and never block startup/close. `JobRunner.wait()` added.
  - Bug fix: a scheduled backup without an existing schedule row hung forever (snapshot taken after an uncommitted insert; Python's `sqlite3.backup` retries BUSY indefinitely). The snapshot now runs before any write, and `_stage_sqlite_snapshot` fails fast if the connection holds uncommitted writes.
  - Tests: `tests/integration/test_bak_hardening.py` (7). `uv run pytest -q` 146 passed; ruff, ruff format, mypy strict clean.
- **REL-01** (done): Windows x64 PyInstaller `--onedir` build via `packaging/ujian_cerdas.spec` (bundles `frontend/dist`, `backend/migrations` sources, `backend/legal/eula_id.md`, OR-Tools/pywebview/pythonnet natives, docx/reportlab/openpyxl/segno data, version metadata; windowed, icon `packaging/app.ico` generated by `packaging/make_icon.py`). The built exe passes `--native-smoke`, which now also checks the bundled EULA (`app.legal`) and package metadata (fails on `unknown`). No external URLs in the frontend bundle.
- **UI migration slice 11 — Studio template**: Kop surat tab shows a paper preview (`LetterheadPreview`) of the active manual letterhead next to its versions, using the real header lines, alignment and rule style; mode labels in Indonesian. The mockup's full template editor (variables, live paper editing) is not built: there is no editable-template backend yet (TPL-07 P2), and a non-functional editor would be fake UI.
- **UI migration slice 10 — pages split per mockup IA**: Kepanitiaan (Struktur panitia, Program kerja, Rapat, Penanda tangan), Hari-H (Monitoring, Presensi, Presensi petugas, Insiden & susulan) and Anggaran (RAB & realisasi, Buku kas, Honorarium) are separate pane items/routes; `ExecutionPage`, `FinancePage`, `CommitteePage` accept a route-driven `tab` and hide their internal tab bar (same pattern as master data). "Verifikasi penutupan" moved to the page header; emptied toolbar wrappers collapse. Attendance states shown in Indonesian.
- **UI migration slice 9 — header actions & Indonesian labels**: primary actions moved into the page header (`PageActions`) on Jadwal ujian (generate/validasi/terbitkan), Denah ruang and Jadwal pengawas; inline filter row `.uc-filters` (pengawas filters no longer stack). Raw codes replaced with Indonesian labels: plan states (`lib/labels.ts`, 6 places), invigilator roles (Pengawas 1/2, Proktor, Cadangan), room-session states (Terjadwal/Berlangsung/Selesai), ISO dates → short dates in pengawas and pelaksanaan tables.
- **UI migration slice 8 — page actions & numerics**: `PageActions` portals a page's primary actions into the shell header (right side, per mockup); used on master data and Pusat dokumen. Currency cells in finance right-aligned with tabular numerals.
- **UI migration slice 7 — master list + inspector**: Siswa shows the table beside a sticky `StudentInspector` (initials, class, NIS; participant ticket with nomor peserta/kelas/jenjang/status from `evt.participants.list` of the active exam matched by NIS; NISN, gender, status; delete + edit). `DataTable` gained `onRowClick`/`selectedRowId` (click or Enter, aria-selected, highlighted row).
- **UI migration slice 6 — room plan**: Denah ruang uses a DOM `RoomPlan` (`features/rom/RoomPlan.tsx`) instead of the Konva canvas: walls, windows, door, board and invigilator desk (board top/bottom), aisle between desk columns (>=4 cols), one keyboard-operable button per seat with jenjang colour, locked/empty/accessible states and two-click swap (existing `handleSeatAction`). The Konva canvas read non-existent tokens and always rendered the old teal; `konva`/`react-konva` dependencies removed.
- **UI migration slice 5 — exam calendar**: Jadwal ujian opens on a time-axis calendar (`features/ses/ExamCalendar.tsx`, pure `buildCalendar`): day columns from real session dates, lanes per group in jenjang colours, blocks per subject with session and room count, dashed red outline for validation conflicts, corner mark for locked papers, neutral block for sessions without papers. The editable room grid remains as "Kisi ruang" (segmented control). `TimeAxis` gained shared window, optional axis, lock/conflict flags.
- **UI migration slice 4 — consistency & accessibility**: shared `TabButton` (role=tab, aria-selected, roving tabindex with Arrow/Home/End) + `.uc-tabs` underline style replaces ad-hoc primary/secondary button rows on 11 pages (arsip, backup, kepanitiaan, ekspedisi, keuangan, pelaksanaan, pengawas, template, LPJ, pengaturan, master); task view toggle is a segmented control (aria-pressed). Undefined classes fixed: `uc-panel-header` (28 uses) unified to `uc-panel-head`, `uc-label` defined. Contrast test now validates the Mocha Soft palette (`MOCHA_SOFT_PALETTE`, 10 text pairs × 2 themes, all ≥ 4.5:1) instead of the retired Ocean Ledger palette.
- **UI migration slice 3 — Pusat dokumen shelf**: DocumentCenterPage now reads `doc.catalog`: category list, shelf of paper thumbnails (portrait/landscape, stacked when per-scope, red count of missing data), readiness badge, icon-only export buttons per supported format. "Buat dokumen" dialog: scope picker from `scope_options` (numbered final forces one person), format limited to the type's formats, A4/F4, preview vs final; missing data listed before generating. "Riwayat" view keeps runs with stale flag, number and reprint. Legacy generator form removed from the UI (legacy `doc_type` paths still exist in the backend). Gap: generated files are saved to the workspace exports folder and named in a toast; opening them from the app needs a dedicated bridge method.
- **UI migration slice 2 — "Hari ini"**: dashboard rebuilt per mockup: page title is today's long date with phase sentence; ledger strip (Peserta, Ruang, Pengawas, Sesi, Dokumen from `doc.catalog`; no invented percentages, Anggaran omitted until a finance summary exists); readiness blockers grouped by stage (02 checklist, 03 plan missing/unpublished, 05 catalog items with first missing reason) each with one action; agenda for today or next exam day on a reusable `TimeAxis` (lanes per group, jenjang colours VII/VIII/IX per category map via `levelCategory`). New `styles/patterns.css`. Mock bridge gained `doc.catalog` and richer plan data for dev.
- **UI migration to "Meja Panitia" · Mocha Soft — slice 1 (shell & tokens)**: `tokens.css` now carries the Mocha Soft OKLCH tokens (light/dark) from DESIGN_SYSTEM.md, with legacy names aliased (also defines `--color-*` names that feature pages referenced but were never declared). Plus Jakarta Sans bundled locally via `@fontsource-variable/plus-jakarta-sans` 5.3.0 (OFL-1.1, no CDN). New `AppShell`: 76 px stage rail (01–06 + Sistem, warning pip) + 216 px page pane (sections, live meta, readiness bar from real `evt.exams.dashboard` checklist), topbar with breadcrumb/event selector/theme, event strip (`EventStrip`: H-n / Hari ke-n, preparation span, exam days from real session dates, "Hari ini" marker, next session), page header with stage eyebrow. IA in `lib/navigation.ts` replaces route ternaries; master data split into `/master/{siswa,guru,kelas,mapel,ruang,kualitas}` (`/master` aliased). Responsive: <=1024 pane hidden, <=800 drawer. Base buttons/panels/tables/inputs/tooltip/toast restyled to the mockup. Tests: `src/shell.test.tsx`, updated `App.test.tsx`. Page bodies (Hari ini ledger, time-axis calendar, room plan, document shelf, list+inspector) follow in later slices.
- **DCT P0** (DCT-11, 20–24, 26, 28, 30–35): built-in document catalog `backend/modules/doc/catalog.py` (pure builders over `DocData`) + `catalog_loader.py` (read-only DB loader; confidential incidents masked). New bridge `doc.catalog` (readiness + scope options); `doc.generate` dispatches `dct.*` to PDF/DOCX/XLSX via `content_render`. Scope filters (room, room-session, staff, class) reject unknown ids; missing data (participant numbers, headmaster signer, plan, seating, invigilators, unrecorded attendance) blocks final and shows a PRATINJAU banner in preview; numbered surat tugas finalized one person per number. Content hash drives stale detection per scope. Layout reviewed on rendered PDFs (A4/F4, landscape denah/jadwal pengawas/label, long names, 'Mengetahui' signature convention). Tests: `tests/unit/test_dct_catalog.py` (57), `tests/integration/test_dct_bridge.py`.
- **FND-01** (done): native Windows x64 smoke. New `--native-smoke [--smoke-report PATH]` mode (`app/native_smoke.py`) opens the real frontend build in WebView2, drives `app.info`/`app.health`/`spike.solver_ping` from JS and fails on non-Edge renderer, missing render, bridge, solver or FK regressions; reusable for the PyInstaller build (REL-01/QA-07). Result PASS: WebView2 158, bridge 95 ms, CP-SAT OPTIMAL. Window title no longer says "Stack Spike". Tests `tests/unit/test_native_smoke.py`.
- **Windows portability**: `test_readonly_workspace_rejected` uses an `icacls` deny ACL on Windows (directory read-only attribute is ignored there); DCT renderer mypy/ruff fixes. LIC-01 tests now run: pytest 80 passed, vitest 34 passed.
- **LIC-01** (done, owner approved): freeware EULA `backend/legal/eula_id.md` (status approved) loaded via `backend.legal`; new bridge method `app.legal`; `app.info` reports `distribution: freeware`; About page `/tentang` renders the terms without HTML injection; tests `tests/unit/test_lic.py`, `frontend/src/lic.test.tsx` (pass, 2026-11-30); bridge contract and release notes updated.
- **ADR-008** (owner decision): v1 distributed as freeware without activation; Rp150.000 pricing removed. LIC-01 repurposed to freeware EULA; LIC-02..04 and UIX-38 DEFERRED until a paid major version is decided; REL-06 renamed Public release gate. Docs updated: README, PRD, ARCHITECTURE, TESTING, RELEASE, ROADMAP, bridge contract, design system, backlog.
- **Design**: new theme preset Mocha Soft (soft brown sidebar, neutral body, teal accent, Plus Jakarta Sans, Lucide 1.75) replaces Ocean Ledger; `design/mockup.html` rebuilt for all routes plus component sheet; `DESIGN_SYSTEM.md` tokens, contrast, category map and navigation IA updated; `MOCKUP_QA.md` records what is and is not verified.
- **Design**: mockup restructured into concept "Meja Panitia" (owner: first version too mainstream): two-tier brown sidebar (stage rail + page pane with status meta), event timeline strip, stage-numbered page eyebrow, "Hari ini" dashboard with blockers per stage and time-axis agenda, time-axis exam calendar, room-plan denah, document shelf with paper thumbnails, master data list + inspector with participant ticket.

## 0.1.0-bak — 2026-11-26
- **BAK-01..BAK-04**: Implemented Backup & Recovery vertical slice:
  - Alembic migration `0017_bak_tables` (`backup_records`, `backup_schedule_settings`).
  - `backend/modules/bak/{models,schemas,repository,service}.py` and bridge methods `bak.*`.
  - `frontend/src/features/bak/{types.ts,BackupPage.tsx}` wired into `App.tsx` (`/backup`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (68/68), `eslint`, `tsc`, `vitest` (`bak.test.tsx`), and `vite build`.

## 0.1.0-arc — 2026-11-26
- **ARC-01..ARC-04**: Implemented Archive, Package, Duplicate & Retention vertical slice:
  - Alembic migration `0016_arc_tables` (`archive_packages`, `retention_backups`).
  - `backend/modules/arc/{models,schemas,repository,service}.py` and bridge methods `arc.*`.
  - `frontend/src/features/arc/{types.ts,ArchivePage.tsx}` wired into `App.tsx` (`/archive`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (64/64), `eslint`, `tsc`, `vitest` (`arc.test.tsx`), and `vite build`.

## 0.1.0-lpj — 2026-11-25
- **LPJ-01..LPJ-05**: Implemented Reporting & LPJ vertical slice:
  - Alembic migration `0015_lpj_tables` (`lpj_versions`, `lpj_evaluations`, `lpj_attachments`).
  - `backend/modules/lpj/{models,schemas,repository,service}.py` and bridge methods `lpj.*`.
  - `frontend/src/features/lpj/{types.ts,LpjPage.tsx}` wired into `App.tsx` (`/lpj`).
  - Verified with `ruff`, `mypy --strict`, `pytest`, `eslint`, `tsc`, `vitest` (`lpj.test.tsx`), and `vite build`.

## 0.1.0-fin — 2026-11-25
- **FIN-01..FIN-08**: Implemented Budget, Finance & Honorarium vertical slice:
  - Alembic migration `0014_fin_tables` (`budget_categories`, `budget_versions`, `budget_lines`, `ledger_entries`, `honor_rules`, `honor_lines`).
  - `backend/modules/fin/{models,schemas,repository,service}.py` and bridge methods `fin.*`.
  - `frontend/src/features/fin/{types.ts,FinancePage.tsx}` wired into `App.tsx` (`/finance`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (57/57), `eslint`, `tsc`, `vitest` (`fin.test.tsx`), and `vite build`.

## 0.1.0-doc — 2026-11-25
- **DOC-01..DOC-09**: Implemented Document Engine vertical slice:
  - Alembic migration `0013_doc_tables` (`document_runs`, `document_numbers`).
  - `backend/modules/doc/{models,schemas,repository,renderers,service}.py` and bridge methods `doc.*`.
  - `frontend/src/features/doc/{types.ts,DocumentCenterPage.tsx}` wired into `App.tsx` (`/documents`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (53/53), `eslint`, `tsc`, `vitest` (`doc.test.tsx`), and `vite build`.

## 0.1.0-tpl — 2026-11-25
- **TPL-01..TPL-06**: Implemented Template & Branding vertical slice:
  - Alembic migration `0012_tpl_tables` (`letterheads`, `templates`, `theme_profiles`).
  - `backend/modules/tpl/{models,schemas,repository,service}.py` and bridge methods `tpl.*`.
  - `frontend/src/features/tpl/{types.ts,TemplatesPage.tsx}` wired into `App.tsx` (`/templates`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (50/50), `eslint`, `tsc`, `vitest` (`tpl.test.tsx`), and `vite build`.

## 0.1.0-ops — 2026-11-25
- **OPS-01..OPS-08 (Gate G3 Operations & Admin complete)**: Implemented Exam Execution vertical slice:
  - Alembic migration `0011_ops_tables` (`room_session_states`, `participant_attendance`, `staff_attendance`, `committee_attendance`, `session_reports`, `incidents`, `makeup_links`).
  - `backend/modules/ops/{models,schemas,repository,service}.py` and bridge methods `ops.*`.
  - `frontend/src/features/ops/{types.ts,ExecutionPage.tsx}` wired into `App.tsx` (`/execution`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (46/46), `eslint`, `tsc`, `vitest` (`ops.test.tsx`), and `vite build`.

## 0.1.0-exp — 2026-11-25
- **EXP-01..EXP-06**: Implemented Ekspedisi & Bahan vertical slice:
  - Alembic migration `0010_exp_tables` (`submission_items`, `submission_versions`, `print_quantities`, `handovers`).
  - `backend/modules/exp/{models,schemas,repository,service}.py` and bridge methods `exp.*`.
  - `frontend/src/features/exp/{types.ts,ExpeditionPage.tsx}` wired into `App.tsx` (`/expedition`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (44/44), `eslint`, `tsc`, `vitest` (`exp.test.tsx`), and `vite build`.

## 0.1.0-tsk — 2026-11-25
- **TSK-01..TSK-05**: Implemented Tasks & Timeline vertical slice:
  - Alembic migration `0009_tsk_tables` (`tasks`, `task_dependencies`).
  - `backend/modules/tsk/{models,schemas,repository,service}.py` and bridge methods `tsk.*`.
  - `frontend/src/features/tsk/{types.ts,TasksPage.tsx}` wired into `App.tsx` (`/tasks`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (41/41), `eslint`, `tsc`, `vitest` (`tsk.test.tsx`), and `vite build`.

## 0.1.0-com — 2026-11-25
- **COM-01..COM-06**: Implemented Committee & Meetings vertical slice:
  - Alembic migration `0008_com_tables` (`committee_roles`, `committee_members`, `program_kerja`, `meetings`, `meeting_attendance`, `exam_signatories`).
  - `backend/modules/com/{models,schemas,repository,service}.py` and bridge methods `com.*`.
  - `frontend/src/features/com/{types.ts,CommitteePage.tsx}` wired into `App.tsx` (`/committee`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (38/38), `eslint`, `tsc`, `vitest` (`com.test.tsx`), and `vite build`.

## 0.1.0-sch — 2026-11-25
- **SCH-01..SCH-08 (Gate G2 Automation complete)**: Implemented Invigilation Scheduling vertical slice:
  - Alembic migration `0007_sch_tables` (`staff_availability`, `staff_profiles`, `invigilation_slots`, `invigilations`, `invigilation_reserves`, `solver_runs`).
  - `backend/modules/sch/{models,schemas,repository,validator,solver,service}.py` and bridge methods `sch.*`.
  - `frontend/src/features/sch/{types.ts,InvigilationPage.tsx}` (schedule grid, rule editor, workload panel, reserve stand-by) wired into `App.tsx` (`/invigilation`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (35/35), `eslint`, `tsc`, `vitest` (`sch.test.tsx`), and `vite build`.

## 0.1.0-rom — 2026-11-25
- **ROM-01..ROM-08**: Implemented Room Allocation & Denah vertical slice:
  - Alembic migration `0006_rom_tables` (`seats`, `plan_seat_assignments`, `participant_sittings`).
  - `backend/modules/rom/{models,schemas,repository,validator,solver,service}.py` and bridge methods `rom.*`.
  - `frontend/src/features/rom/{types.ts,SeatingPage.tsx}` (`konva` + `react-konva` canvas, accessible table swap, layout editor, diagnostics, print context) wired into `App.tsx` (`/seating`).
  - Verified with `ruff`, `mypy --strict`, `pytest` (32/32), `eslint`, `tsc`, `vitest` (20/20), and `vite build`.

## 0.1.0-ses — 2026-11-25
- **SES-01..SES-07**: Implemented Exam Timetable vertical slice:
  - Alembic migration `0005_ses_tables` (`plans`, `sessions`, `room_sessions`, `room_papers`).
  - `backend/modules/ses/{models,schemas,repository,validator,solver,service}.py` and bridge methods `ses.*`.
  - `frontend/src/features/ses/{types.ts,TimetablePage.tsx}` wired into `App.tsx`.
  - Verified with `ruff`, `mypy --strict`, `pytest` (27/27), `eslint`, `tsc`, `vitest` (18/18), and `vite build`.

## 0.1.0-evt — 2026-11-25
- **EVT-01..EVT-07 (Gate G1 Core complete)**: Implemented Exam Workspace vertical slice.

## 0.1.0-mst — 2026-11-25
- **MST-01..MST-08**: Implemented Master Data vertical slice.

## 0.1.0-cfg — 2026-11-25
- **CFG-01..CFG-06**: Implemented Configuration & Onboarding vertical slice.

## 0.1.0-ui — 2026-11-25
- **UI-01..UI-12**: Implemented Ocean Ledger modern anti-slop design system and shared components.

## 0.1.0-fnd — 2026-11-24
- **FND-03..FND-09**: Completed Foundation layer.

## 0.1.0-fnd02 — 2026-11-24
- **FND-02**: Added modular backend package layout, `ruff` + `mypy --strict`, `eslint`, and CI.

## 0.1.0-spike (FND-01, in progress) — 2026-11-24
- Initialized Git repository on branch `feat/FND-01-stack-spike` with `.gitignore` and locked dependencies.

## 0.1 inception — 2026-11-24
Initial product design, UI direction, logical schema, backlog, AI instructions, contracts, fixtures and standalone mockup.
