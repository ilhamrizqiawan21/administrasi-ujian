"""doc.save_as: the user picks the location in a native dialog (fake here)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from test_dct_bridge import _call, _ok, _setup

from backend.modules.doc.service import suggested_filename


class FakeDialog:
    """Stands in for the Windows save dialog; records what it was shown."""

    def __init__(self, answer: str | None) -> None:
        self.answer = answer
        self.calls: list[tuple[str, str, list[str]]] = []

    def __call__(self, initial_dir: str, name: str, types: list[str]) -> str | None:
        self.calls.append((initial_dir, name, types))
        return self.answer


def _generate(api: Any, scoped: dict[str, str]) -> dict[str, Any]:
    return _ok(
        _call(api, "doc.generate", {**scoped, "doc_type": "dct.kartu_peserta"})
    )


def test_save_as_copies_archive_to_chosen_path(tmp_path: Path) -> None:
    api, inst, exam_id, plan_id = _setup(tmp_path / "ws")
    runtime = api._runtime  # noqa: SLF001 - test wires the desktop dialog
    assert runtime is not None
    scoped = {"institution_id": inst, "exam_id": exam_id, "plan_id": plan_id}
    run = _generate(api, scoped)
    ex = {"institution_id": inst, "exam_id": exam_id, "run_id": run["run_id"]}

    # No window (headless/browser): clear error instead of writing anywhere.
    res = _call(api, "doc.save_as", ex)
    assert res["ok"] is False and res["error"]["code"] == "UNAVAILABLE"

    # User picks a folder and a name without extension -> .pdf appended.
    out_dir = tmp_path / "Dokumen Ujian"
    out_dir.mkdir()
    dialog = FakeDialog(str(out_dir / "Kartu 7A"))
    runtime.save_dialog = dialog
    saved = _ok(_call(api, "doc.save_as", ex))
    assert saved["saved"] is True
    target = Path(saved["path"])
    assert target == out_dir / "Kartu 7A.pdf"
    assert target.read_bytes() == base64.b64decode(run["bytes_b64"])
    initial_dir, name, types = dialog.calls[0]
    assert name == "Kartu peserta - PAS Ganjil.pdf"
    assert types == ["PDF (*.pdf)"]
    # Archive copy stays for history/reprint.
    assert Path(run["output_path"]).is_file()

    # Next time the dialog opens in the last chosen folder.
    dialog.answer = None  # user cancels
    cancelled = _ok(_call(api, "doc.save_as", ex))
    assert cancelled == {"saved": False}
    assert dialog.calls[1][0] == str(out_dir)

    # Unwritable target (missing folder) -> friendly error, nothing left behind.
    dialog.answer = str(tmp_path / "tidak-ada" / "x.pdf")
    bad = _call(api, "doc.save_as", ex)
    assert bad["ok"] is False and bad["error"]["code"] == "PERMISSION_DENIED"

    # Unknown run id.
    missing = _call(api, "doc.save_as", {**ex, "run_id": "nope"})
    assert missing["ok"] is False and missing["error"]["code"] == "NOT_FOUND"


def test_suggested_filename_is_windows_safe() -> None:
    assert suggested_filename("dct.jadwal_ujian", "PAS: Ganjil/2026", "docx") == (
        "Jadwal ujian - PAS- Ganjil-2026.docx"
    )
    assert suggested_filename("legacy_type", "", "pdf") == "Legacy type.pdf"
