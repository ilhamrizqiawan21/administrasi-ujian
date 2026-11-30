# Changelog
## Unreleased — 2026-11-30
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
