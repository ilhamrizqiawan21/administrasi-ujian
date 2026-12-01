"""Native window smoke check (FND-01 / QA-07).

Opens the real frontend build in a pywebview window, drives the JS -> Python
bridge from inside the page and reports renderer, DOM and bridge results.
Reused against the PyInstaller build to verify the packaged app.
"""

from __future__ import annotations

import json
import platform
import sys
import threading
import time
from importlib import metadata
from pathlib import Path
from typing import Any

import webview

from backend.bridge.api import BridgeApi
from backend.core.app_shell import bootstrap_runtime

_BRIDGE_PROBE_JS = """
(async () => {
  const deadline = Date.now() + 15000;
  while (!(window.pywebview && window.pywebview.api && window.pywebview.api.invoke)) {
    if (Date.now() > deadline) return { error: "pywebview api not ready" };
    await new Promise((r) => setTimeout(r, 100));
  }
  while (!document.getElementById("root") ||
         document.getElementById("root").childElementCount === 0) {
    if (Date.now() > deadline) return { error: "react root not rendered" };
    await new Promise((r) => setTimeout(r, 100));
  }
  const call = (method, n) => window.pywebview.api.invoke(
    { method, request_id: "native-smoke-" + n, payload: {} });
  const t0 = performance.now();
  const info = await call("app.info", 1);
  const health = await call("app.health", 2);
  const solver = await call("spike.solver_ping", 3);
  const legal = await call("app.legal", 4);
  return {
    user_agent: navigator.userAgent,
    title: document.title,
    root_children: document.getElementById("root").childElementCount,
    bridge_roundtrip_ms: Math.round(performance.now() - t0),
    info, health, solver,
    eula_chars: legal.ok ? (legal.data.eula_text || "").length : 0,
    eula_version: legal.ok ? legal.data.eula_version : null,
  };
})()
"""


def _versions() -> dict[str, str]:
    out = {"python": platform.python_version(), "os": platform.platform()}
    for pkg in ("pywebview", "ortools", "sqlalchemy", "alembic", "pythonnet"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = "missing"
    return out


def evaluate(result: dict[str, Any]) -> list[str]:
    """Return list of failed acceptance checks (empty = pass)."""
    failures: list[str] = []
    probe = result.get("probe") or {}
    if probe.get("error"):
        return [str(probe["error"])]
    if "Edg/" not in str(probe.get("user_agent", "")):
        failures.append("renderer is not Edge WebView2")
    if not probe.get("root_children"):
        failures.append("frontend did not render")
    for key in ("info", "health", "solver"):
        if not (probe.get(key) or {}).get("ok"):
            failures.append(f"bridge call {key} failed")
    solver = (probe.get("solver") or {}).get("data") or {}
    if solver.get("solver_status") != "OPTIMAL":
        failures.append("solver not OPTIMAL")
    if not solver.get("fk_enforced"):
        failures.append("sqlite FK not enforced")
    if "eula_chars" in probe and not probe.get("eula_chars"):
        failures.append("EULA text not bundled")
    pkgs = ((probe.get("info") or {}).get("data") or {}).get("packages") or {}
    missing = sorted(
        k for k, v in pkgs.items() if v in ("missing", "unknown", "", None)
    )
    if missing:
        failures.append("package metadata missing: " + ", ".join(missing))
    return failures


def run_native_smoke(
    index_html: Path, report_path: Path | None, workspace: Path | None = None
) -> int:
    started = time.perf_counter()
    runtime = bootstrap_runtime(workspace_root=workspace)
    result: dict[str, Any] = {
        "versions": _versions(),
        "entry": index_html.name,
        "workspace": str(runtime.paths.root),
    }
    try:
        api = BridgeApi(runtime=runtime)
        window = webview.create_window(
            "Ujian Cerdas — Native Smoke",
            url=index_html.as_uri(),
            js_api=api,
            width=1366,
            height=768,
        )
        assert window is not None

        def _drive() -> None:
            try:
                window.events.loaded.wait(30)
                result["window_loaded_s"] = round(time.perf_counter() - started, 2)
                done = threading.Event()

                def _on_probe(value: Any) -> None:
                    result["probe"] = value
                    done.set()

                window.evaluate_js(_BRIDGE_PROBE_JS, _on_probe)
                if not done.wait(30):
                    result["probe"] = {"error": "bridge probe timed out"}
                result["gui"] = getattr(webview, "renderer", None)
            except Exception as exc:  # report, never hang the smoke run
                result["probe"] = {"error": f"{type(exc).__name__}: {exc}"}
            finally:
                window.destroy()

        webview.start(_drive, gui="edgechromium", debug=False)
    finally:
        runtime.shutdown()

    failures = evaluate(result)
    result["failures"] = failures
    result["status"] = "PASS" if not failures else "FAIL"
    result["total_s"] = round(time.perf_counter() - started, 2)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if report_path is not None:
        report_path.write_text(text, encoding="utf-8")
    print(text, file=sys.stdout)
    return 0 if not failures else 1
