# Mockup verification

## Meja Panitia · Mocha Soft mockup — 30 Nov 2026 (current)
`design/mockup.html` rebuilt twice the same day: first with preset Mocha Soft, then restructured into the "Meja Panitia" concept (stage rail + pane, event strip, time-axis schedule, room plan, document shelf, list + inspector) after owner feedback that the first version looked too mainstream. Soft brown sidebar, neutral body, following upstream standar-ui-project rules 01–08 and 11 (local copy at commit 74f022d). Self-contained: Lucide icons inlined from local `lucide-react` 1.79.0 (ISC), no remote assets.

Checked so far:
- Token contrast computed from OKLCH values (all text pairs ≥ 4.5:1, see DESIGN_SYSTEM.md).
- Inline script passes `node --check`; every referenced icon name exists.

Not yet checked (pending owner instruction): browser render, screenshots at 1366×768 / 1024×768 / narrow, dark mode visual review, keyboard and focus walk-through. Plus Jakarta Sans is not installed on this machine and the mockup does not bundle it, so it falls back to Segoe UI/system-ui. `screenshots/`, `components/` and `visual-index.html` still show the previous Ocean Ledger mockup.

## Previous Ocean Ledger mockup — 24 Nov 2026 (superseded)
Chromium via Playwright; 20 routes rendered without page errors; 25 screen/state PNG and 12 component PNG captured. Not tested: real backend, solver, export, installer, WebView2, full contrast/keyboard/DPI audit.
