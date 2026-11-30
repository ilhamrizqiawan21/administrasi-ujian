"""DCT P0 catalog through the bridge with real plan, seating and invigilation."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from typing import Any

from backend.bridge.api import BridgeApi
from backend.core.app_shell import bootstrap_runtime


def _call(
    api: BridgeApi, method: str, payload: dict[str, Any] | None = None
) -> dict[str, Any]:
    return api.invoke(
        {"request_id": f"req-{method}", "method": method, "payload": payload or {}}
    )


def _ok(res: dict[str, Any]) -> dict[str, Any]:
    assert res["ok"] is True, res.get("error")
    data: dict[str, Any] = res["data"]
    return data


def _setup(tmp_path: Path) -> tuple[BridgeApi, str, str, str]:
    runtime = bootstrap_runtime(workspace_root=tmp_path, institution_slug="dct")
    api = BridgeApi(runtime=runtime)
    inst = _ok(
        _call(
            api,
            "cfg.first_run.setup",
            {
                "name": "SMPN 1 Nusantara",
                "level_preset": "SMP/MTs",
                "academic_year_label": "2026/2027",
            },
        )
    )["institution"]["id"]
    year = _ok(_call(api, "cfg.years.list", {"institution_id": inst}))["items"][0]
    et = _ok(_call(api, "cfg.exam_types.list", {"institution_id": inst}))["items"][0]
    lvl = _ok(_call(api, "cfg.levels.list", {"institution_id": inst}))["items"][0]
    cls = _ok(
        _call(
            api,
            "mst.classes.save",
            {
                "institution_id": inst,
                "year_id": year["id"],
                "level_id": lvl["id"],
                "name": "7A",
            },
        )
    )["class_item"]["id"]
    for i in range(1, 4):
        st = _ok(
            _call(
                api,
                "mst.students.save",
                {"institution_id": inst, "nis": f"100{i}", "full_name": f"Siswa {i}"},
            )
        )["student"]["id"]
        _ok(
            _call(
                api,
                "mst.enrollments.save",
                {
                    "institution_id": inst,
                    "year_id": year["id"],
                    "student_id": st,
                    "class_id": cls,
                },
            )
        )
    _ok(
        _call(
            api,
            "mst.staff.save",
            {
                "institution_id": inst,
                "staff_code": "G01",
                "full_name": "Guru Satu",
                "role": "teacher",
            },
        )
    )
    _ok(
        _call(
            api,
            "mst.subjects.save",
            {"institution_id": inst, "code": "MAT", "name": "Matematika"},
        )
    )
    _ok(
        _call(
            api,
            "mst.rooms.save",
            {
                "institution_id": inst,
                "code": "R01",
                "name": "Ruang 01",
                "capacity_limit": 10,
                "mode": "paper",
            },
        )
    )
    exam = _ok(
        _call(
            api,
            "evt.exams.create",
            {
                "institution_id": inst,
                "year_id": year["id"],
                "exam_type_id": et["id"],
                "title": "PAS Ganjil",
                "semester_label": "Ganjil",
                "starts_on": "2026-12-01",
                "ends_on": "2026-12-05",
            },
        )
    )["exam"]
    _ok(
        _call(
            api,
            "evt.numbering.generate",
            {
                "institution_id": inst,
                "exam_id": exam["id"],
                "expected_revision": exam["revision"],
                "prefix": "PAS",
            },
        )
    )
    plan = _ok(
        _call(api, "ses.plans.create", {"institution_id": inst, "exam_id": exam["id"]})
    )["plan"]
    scoped = {"institution_id": inst, "exam_id": exam["id"], "plan_id": plan["id"]}
    _ok(
        _call(
            api,
            "ses.sessions.save",
            {
                **scoped,
                "label": "Sesi 1",
                "local_date": "2026-12-01",
                "start_local": "07:30",
                "end_local": "09:00",
            },
        )
    )
    _ok(
        _call(
            api,
            "ses.schedule.auto_generate",
            {**scoped, "expected_revision": plan["revision"] + 1},
        )
    )
    rom = _ok(_call(api, "rom.seating.detail", scoped))
    _ok(
        _call(
            api,
            "rom.seating.solve",
            {**scoped, "expected_revision": rom["plan_revision"]},
        )
    )
    sch = _ok(_call(api, "sch.invigilation.detail", scoped))
    _ok(
        _call(
            api,
            "sch.invigilation.solve",
            {**scoped, "expected_revision": sch["plan_revision"]},
        )
    )
    return api, inst, exam["id"], plan["id"]


def test_dct_catalog_generate_final_and_stale(tmp_path: Path) -> None:
    api, inst, exam_id, plan_id = _setup(tmp_path)
    scoped = {"institution_id": inst, "exam_id": exam_id, "plan_id": plan_id}

    cat = _ok(_call(api, "doc.catalog", scoped))
    types = {t["code"]: t for t in cat["types"]}
    assert len(types) == 14
    assert cat["plan_version"] == 1
    opts = cat["scope_options"]
    assert [r["label"] for r in opts["room"]] == ["R01 — Ruang 01"]
    assert len(opts["room_session"]) == 1
    assert [s["label"] for s in opts["staff"]] == ["Guru Satu"]
    # no headmaster signatory yet -> signed docs not ready
    assert not types["DCT-30"]["ready"]
    assert types["DCT-22"]["ready"], types["DCT-22"]["missing"]

    # preview in every supported format renders and is archived with hash
    for t in cat["types"]:
        for fmt in t["formats"]:
            res = _ok(
                _call(
                    api,
                    "doc.generate",
                    {**scoped, "doc_type": t["id"], "format": fmt},
                )
            )
            raw = base64.b64decode(res["bytes_b64"])
            assert hashlib.sha256(raw).hexdigest() == res["output_hash"]
            assert Path(res["output_path"]).read_bytes() == raw
            assert res["status"] == "preview"

    # unsupported format rejected
    bad = _call(
        api,
        "doc.generate",
        {**scoped, "doc_type": "dct.kartu_peserta", "format": "xlsx"},
    )
    assert bad["ok"] is False and bad["error"]["code"] == "VALIDATION"

    # final blocked while headmaster signatory missing
    blocked = _call(
        api,
        "doc.generate",
        {**scoped, "doc_type": "dct.jadwal_ujian", "is_final": True},
    )
    assert blocked["ok"] is False and blocked["error"]["code"] == "CONFLICT"
    assert "Kepala" in blocked["error"]["message"]

    _ok(
        _call(
            api,
            "com.signatories.save",
            {
                "institution_id": inst,
                "exam_id": exam_id,
                "role_key": "kepala_sekolah",
                "role_label": "Kepala Sekolah",
                "signer_name": "Drs. Kepala",
                "signer_title": "Kepala Sekolah",
            },
        )
    )
    final = _ok(
        _call(
            api,
            "doc.generate",
            {**scoped, "doc_type": "dct.jadwal_ujian", "is_final": True},
        )
    )
    assert final["status"] == "final" and final["document_number"] is None

    # numbered letter: one person per number
    staff_id = opts["staff"][0]["id"]
    many = _call(
        api,
        "doc.generate",
        {**scoped, "doc_type": "dct.surat_tugas_pengawas", "is_final": True},
    )
    assert many["ok"] is False and many["error"]["code"] == "VALIDATION"
    letter = _ok(
        _call(
            api,
            "doc.generate",
            {
                **scoped,
                "doc_type": "dct.surat_tugas_pengawas",
                "format": "docx",
                "is_final": True,
                "scope": {"staff_id": staff_id, "place": "Nusantara"},
            },
        )
    )
    assert letter["document_number"] == "001/UJN/2026"
    letter2 = _ok(
        _call(
            api,
            "doc.generate",
            {
                **scoped,
                "doc_type": "dct.surat_tugas_pengawas",
                "is_final": True,
                "scope": {"staff_id": staff_id},
            },
        )
    )
    assert letter2["document_number"] == "002/UJN/2026"

    # berita acara cannot finalize while attendance unrecorded
    ba = _call(
        api,
        "doc.generate",
        {**scoped, "doc_type": "dct.berita_acara", "is_final": True},
    )
    assert ba["ok"] is False and ba["error"]["code"] == "CONFLICT"

    # stale detection: final jadwal is fresh, then a data change makes it stale
    def stale_of(run_id: str) -> bool:
        runs = _ok(
            _call(api, "doc.detail", {"institution_id": inst, "exam_id": exam_id})
        )["runs"]
        return bool(next(r for r in runs if r["id"] == run_id)["is_stale"])

    assert stale_of(final["run_id"]) is False
    _ok(
        _call(
            api,
            "com.signatories.save",
            {
                "institution_id": inst,
                "exam_id": exam_id,
                "role_key": "kepala_sekolah",
                "role_label": "Kepala Sekolah",
                "signer_name": "Dr. Kepala Baru",
                "signer_title": "Kepala Sekolah",
            },
        )
    )
    assert stale_of(final["run_id"]) is True

    # reprint returns archived bytes unchanged
    rp = _ok(
        _call(
            api,
            "doc.reprint",
            {"institution_id": inst, "exam_id": exam_id, "run_id": final["run_id"]},
        )
    )
    assert rp["output_hash"] == final["output_hash"]
