"""Unit tests for native smoke acceptance evaluation (FND-01 / QA-07)."""

from __future__ import annotations

from typing import Any

from app.native_smoke import evaluate


def _ok_probe() -> dict[str, Any]:
    return {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/158.0 Edg/158.0",
        "root_children": 1,
        "info": {"ok": True, "data": {}},
        "health": {"ok": True, "data": {}},
        "solver": {
            "ok": True,
            "data": {"solver_status": "OPTIMAL", "fk_enforced": True},
        },
    }


def test_passes_on_full_probe() -> None:
    assert evaluate({"probe": _ok_probe()}) == []


def test_empty_probe_fails_every_check() -> None:
    failures = evaluate({"probe": {}})
    assert "renderer is not Edge WebView2" in failures
    assert "frontend did not render" in failures
    assert "solver not OPTIMAL" in failures


def test_probe_error_is_reported() -> None:
    assert evaluate({"probe": {"error": "pywebview api not ready"}}) == [
        "pywebview api not ready"
    ]


def test_non_edge_renderer_rejected() -> None:
    probe = _ok_probe()
    probe["user_agent"] = "Mozilla/5.0 (Windows NT 10.0) Trident/7.0"
    assert evaluate({"probe": probe}) == ["renderer is not Edge WebView2"]


def test_solver_and_fk_regressions_detected() -> None:
    probe = _ok_probe()
    probe["solver"]["data"] = {"solver_status": "INFEASIBLE", "fk_enforced": False}
    assert evaluate({"probe": probe}) == [
        "solver not OPTIMAL",
        "sqlite FK not enforced",
    ]


def test_packaging_regressions_detected() -> None:
    probe = _ok_probe()
    probe["eula_chars"] = 0
    probe["info"] = {
        "ok": True,
        "data": {"packages": {"alembic": "unknown", "ortools": "9.15"}},
    }
    assert evaluate({"probe": probe}) == [
        "EULA text not bundled",
        "package metadata missing: alembic",
    ]
