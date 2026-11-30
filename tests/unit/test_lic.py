"""LIC-01: freeware distribution terms (ADR-008)."""

from __future__ import annotations

import re

from backend.bridge.api import BridgeApi
from backend.legal import DISTRIBUTION, EULA_STATUS, legal_terms, load_eula_text


def test_distribution_is_freeware() -> None:
    assert DISTRIBUTION == "freeware"
    assert EULA_STATUS in {"draft", "approved"}


def test_eula_text_covers_required_terms() -> None:
    text = load_eula_text().lower()
    required = [
        "tanpa biaya",
        "tanpa aktivasi",
        "redistribusi",
        "tidak mengirim data",
        "tanpa jaminan",
        "dukungan",
        "versi mayor berikutnya mungkin",
        "tidak ada penagihan berlaku surut",
    ]
    for phrase in required:
        assert phrase in text, phrase


def test_eula_has_no_placeholder_copy_or_dangling_sections() -> None:
    text = load_eula_text()
    for banned in ("contoh", "dummy", "sample", "lorem", "TODO", "{{"):
        assert banned.lower() not in text.lower(), banned
    sections = [int(n) for n in re.findall(r"^## (\d+)\.", text, re.MULTILINE)]
    assert sections == list(range(1, len(sections) + 1))
    # Section 8 promises that sections 1, 2, 4 and 7 cannot be reduced.
    assert max(sections) >= 8


def test_eula_does_not_promise_licensing_or_telemetry() -> None:
    text = load_eula_text().lower()
    for phrase in ("kode aktivasi", "nomor seri", "masa trial", "telemetri aktif"):
        assert phrase not in text, phrase


def test_bridge_app_legal_returns_terms() -> None:
    api = BridgeApi()
    res = api.invoke({"method": "app.legal", "request_id": "lic-1", "payload": {}})
    assert res["ok"] is True
    data = res["data"]
    terms = legal_terms()
    assert data == {
        "distribution": "freeware",
        "eula_version": terms.eula_version,
        "eula_status": terms.eula_status,
        "eula_text": terms.eula_text,
    }


def test_bridge_app_info_reports_distribution() -> None:
    api = BridgeApi()
    res = api.invoke({"method": "app.info", "request_id": "lic-2", "payload": {}})
    assert res["ok"] is True
    assert res["data"]["distribution"] == "freeware"


def test_bridge_app_legal_rejects_unexpected_payload() -> None:
    api = BridgeApi()
    res = api.invoke(
        {"method": "app.legal", "request_id": "lic-3", "payload": {"x": 1}}
    )
    assert res["ok"] is False
