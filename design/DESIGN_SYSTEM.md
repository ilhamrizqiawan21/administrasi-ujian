# Visual system — Ujian Cerdas / Mocha Soft
Source reviewed: [standar-ui-project](https://github.com/ilhamrizqiawan21/standar-ui-project/tree/main/admin-panel-standards), 24 Nov 2026, tree 87490c183b9d57b2600e3daa986171e84df4ab5c. Read global README + rules 01–07 and `.agents/skills/admin-panel-ui/SKILL.md` before UI work. Inventory recommends ShadCN Admin for React/TS; use component patterns not copy branding or paid assets. This project file is a link + override, not duplicate of global standards.

## Project override and intent
Desktop workspace, not SaaS web. Concept "Meja Panitia": navigation follows the exam lifecycle instead of a generic admin menu. Two-tier brown sidebar (override of rule 02 centered topbar nav): a 76 px **stage rail** (01 Ringkasan, 02 Persiapan, 03 Jadwal, 04 Hari-H, 05 Dokumen, 06 Laporan; Sistem at the bottom) with a warning pip on stages that need action, and a 216 px **stage pane** listing that stage's pages with live meta (counts, warning count, check when done) plus a readiness bar. The active rail tab joins the pane. Hamburger hides the pane (rail stays; clicking a stage then opens its first page); <=1024 px starts collapsed; <=800 px the whole sidebar is a drawer. Topbar: hamburger, breadcrumb, event selector, notifications, theme switch, operator avatar. Under it an **event strip** shows H-n, the preparation span, each exam day, a "Hari ini" marker and the next session — visible on every page. Page headers carry an eyebrow with the stage number. Breadcrumb on every page. Indonesian formal concise UI; no `contoh`, `dummy`, `sample` in production UI. No external shortcuts, excessive onboarding or explanatory clutter.

## Theme preset: Mocha Soft (`mocha-soft`) — owner decision 30 Nov 2026
Owner asked for a soft (not dense) brown sidebar. Brown is used for rail, pane and primary; body stays near-neutral (chroma 0.003) to comply with upstream rule 08 (no cream/beige/sepia body, sidebar or topbar). Accent is teal (hue opposite brown) for highlights and the active-item marker only, never for status. Replaces the earlier Ocean Ledger navy direction. Font: Plus Jakarta Sans (bundle `@fontsource-variable/plus-jakarta-sans` locally at implementation; no CDN), fallback Segoe UI/system-ui. Icons: Lucide stroke 1.75. Mockup: [`mockup.html`](mockup.html).

| Token | Light | Dark |
|---|---|---|
| `--background` | `oklch(0.975 0.003 60)` #f8f6f5 | `oklch(0.19 0.012 55)` #18120f |
| `--card` | `oklch(1 0 0)` #ffffff | `oklch(0.23 0.014 55)` #221b17 |
| `--foreground` | `oklch(0.25 0.02 55)` #291f18 | `oklch(0.95 0.006 60)` #f2eeea |
| `--muted-foreground` | `oklch(0.5 0.02 55)` #6d6059 | `oklch(0.74 0.015 60)` #b2a9a2 |
| `--border` | `oklch(0.905 0.008 60)` #e4deda | `oklch(0.33 0.014 55)` #3b342f |
| `--primary` | `oklch(0.5 0.07 55)` #82583b | `oklch(0.76 0.07 60)` #d3a784 |
| `--primary-foreground` | `oklch(0.99 0.003 60)` #fdfbfa | `oklch(0.2 0.02 55)` #1d140d |
| `--accent` | `oklch(0.74 0.08 205)` #69bac3 | `oklch(0.78 0.08 210)` #77c6d4 |
| `--accent-foreground` | `oklch(0.24 0.04 215)` #02242b | `oklch(0.2 0.03 215)` #04191e |
| `--rail` | `oklch(0.41 0.045 55)` #5e4433 | `oklch(0.2 0.02 55)` #1d140d |
| `--sidebar` (pane) | `oklch(0.48 0.045 55)` #725745 | `oklch(0.25 0.025 55)` #2b1f16 |
| `--sidebar-foreground` | `oklch(0.99 0.003 60)` #fdfbfa | `oklch(0.95 0.006 60)` #f2eeea |
| `--sidebar-muted` | `oklch(0.89 0.015 60)` #e3d9d1 | `oklch(0.77 0.015 60)` #bcb2ab |
| `--sidebar-active` | `oklch(0.55 0.05 58)` #8b6e57 | `oklch(0.33 0.035 58)` #433123 |
| `--sidebar-active-foreground` | `oklch(0.99 0.003 60)` #fdfbfa | `oklch(0.97 0.004 60)` #f7f4f2 |
| export Word / PDF / Excel | #2b5797 / #c0392b / #1e7145 | #6c9be0 / #ef7b6e / #4fbf83 |

Status (`--success/--warning/--destructive/--info`), `--chart-1..6` and `--table-header` (8%/16% primary over card) use the upstream shared tokens (`themes/presets/README.md`).

Contrast (WCAG, computed from the values above): foreground/background 14.9 · 16.0; muted/background 5.6 · 8.0; primary-foreground/primary 6.0 · 8.3; accent-foreground/accent 7.3 · 9.2; foreground/rail 8.7 · 15.7; foreground/pane 6.4 · 13.9; muted/pane 4.8 · 7.7; foreground/active item ≥ 4.6 · 10.6. All ≥ 4.5:1.

### Category map (rule 11)
| Information | Token | Lucide icon |
|---|---|---|
| Peserta / siswa, kelas VII | `--chart-6` ungu | `users` |
| Ruang, jadwal, kelas VIII | `--chart-3` biru | `door-open`, `calendar-clock` |
| Pengawas, kelas IX | `--chart-1` teal | `shield-check` |
| Dokumen, template, ekspedisi berkas | `--chart-4` kuning tua | `files` |
| Keuangan | `--chart-2` oranye | `wallet` |
| Panitia, tugas, kesiapan | `--chart-5` magenta | `list-checks` |

Jenjang colours are always paired with a text label (VII/VIII/IX), never colour only. Status never uses category colours.

Validate contrast programmatically for all pairs (text 4.5:1, large text and UI indicators 3:1 target); token pairs not automatically guaranteed. Derive hover/active/focus/disabled from semantic palette; accessible contrast constraints and reject invalid custom palettes. Branding presets offered in Settings: Mocha Soft (default), Teal Fresh, Indigo Pulse, Emerald Night. Theme persisted per institution/user; preview/reset/import/export JSON with schema/version, no arbitrary CSS. Allow logo/app name/favicon (window/taskbar icon separate platform capability), base/accent/semantic colors, typography allowlist, density, radius 6–8 default, layout visibility and theme.

## Dimensions & components
Spacing 4/8/12/16/20/24/32; radius 6–8px; single subtle border, minimal shadow for modal only. Desktop 1366×768 baseline; sidebar 236px collapsed 64px, topbar 56px, breadcrumb strip 32px; padding 20px, content max 1600px; at <=1024 compact rail; <=800 drawer. Tables own horizontal scroll, sticky header, min row 40px; header center, text left, numeric right, status/action center; Actions right, icon-only View/Edit/Delete with tooltips/aria-label, neutral edit/view red delete. Export Word/PDF/Excel icon-only differentiated by format color, labels if ambiguity. Buttons 32/36/40 high, 14px medium, square icon buttons, focus visible, loading disables duplicate submit. Forms centered modal backdrop, focus trap, Escape and focus return, dirty confirmation; large editors (denah, template) full workspace with explicit override, not CRUD forms. Responsive modal may fill narrow screen. Destructive confirm centered overlay never in table/header; explain impact. Toast top-right/bottom adaptive not cover modal, short, dismissible, aria-live; form errors inline. No split-screen login; if optional local lock, centered form/password visibility.

## Navigation/IA
Stages and pages: 01 Ringkasan (Hari ini, Kegiatan ujian) · 02 Persiapan (Master data: Siswa, Guru & staf, Kelas, Mata pelajaran, Ruang; Kepanitiaan: Struktur panitia, Tugas & tenggat, Rapat; Perangkat soal: Ekspedisi soal) · 03 Jadwal (Jadwal ujian, Denah ruang, Jadwal pengawas) · 04 Hari-H (Monitoring, Presensi, Berita acara, Ujian susulan) · 05 Dokumen (Pusat dokumen, Studio template) · 06 Laporan (Anggaran: RAB & realisasi, Honorarium; Pelaporan: LPJ, Arsip) · Sistem (Pengaturan, Backup & pemulihan, Tentang — freeware terms, ADR-008). Rail icons per stage; pane items without icons (rule 01). Event context always visible, switching warns if unsaved. Breadcrumb includes event/feature/current page. Topbar only event selector/theme/help/profile and hamburger, no clutter. Preserve scroll/filter per route.

## UI screen blueprint
- Dashboard ("Hari ini"): one ledger strip of counts (no KPI card row, no greeting banner), readiness blockers grouped by stage number with one action each, and tomorrow's agenda on a time axis with lanes Panitia/VII/VIII/IX. No invented percentages.
- Signature patterns: time-axis calendar for the exam timetable (day columns × jenjang lanes, locked and conflicting blocks marked), real room plan for denah (board, supervisor desk, windows, door, aisle, desks with chairs), document shelf with paper thumbnails showing size/orientation and missing-field count, list + inspector for master data with a participant ticket (nomor peserta, ruang, meja).
- Master table: search/filter/selection/import preview/export/pagination; create/edit modal; no hidden critical actions.
- Schedule: date/session grid with room rows and mapel/pengawas; filters by grade/day/staff, workload sidebar, conflicts list, locks; generate draft then review/publish.
- Seating: room list/occupancy, canvas with board and desk labels, rule panel, conflicts/soft penalty, lock/swap, keyboard accessible table alternative, print preview.
- Expedition: matrix per class/mapel and item, status text, version attachment modal.
- Document center: categorized table, scope selector, paper template and output, PDF preview and missing field warnings; avoid render on every keystroke.
- Finance: summary & ledger, RAB version, totals; exact currency with numeric alignment, no decorative charts.
- LPJ: section outline + editable narrative + derived read-only summary, attachments and publish gate.
- Settings: branding live preview, contrast errors, restore default, backups and about/EULA (licensing deferred, ADR-008). All async screens have loading/empty/error/success/permission/offline/disabled states; offline normal state not alarming. Reduced motion 0ms; normal 120–180ms easing, no animated KPI counters.

Mockup `mockup.html` (Meja Panitia · Mocha Soft, 30 Nov 2026) is a standalone offline browser reference: all pages above plus a component sheet (`#components`), theme toggle, stage rail/pane with collapse and drawer, event strip, event selector, CRUD/confirm dialogs, toasts, row inspector, seat swap. Fictional fixtures only, not connected to Python. Screenshots in `screenshots/` and `components/` predate Mocha Soft and are outdated until regenerated. See backlog for production requirements. Verify screenshots at 1366×768, 1440×900, 1024×768 and 125%/150% DPI; keyboard, focus, table header and contrast review. Do not copy mockup inline styles directly into production: extract tokens and components.
