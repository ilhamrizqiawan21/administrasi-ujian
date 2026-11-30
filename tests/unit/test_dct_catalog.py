"""DCT P0 catalog: scope, required data, long names and openable outputs.

Builders are pure, so a small synthetic exam (2 rooms, 2 sessions, 2 classes,
2 invigilators) proves scope isolation and missing-data rules without a DB.
"""

from __future__ import annotations

import io
import re
from typing import Any

import pytest
from docx import Document
from openpyxl import load_workbook

from backend.core.errors import ValidationError
from backend.modules.doc.catalog import (
    CATALOG,
    DocData,
    Duty,
    IncidentNote,
    Paper,
    Participant,
    Room,
    RoomSession,
    Seat,
    SeatAssignment,
    SignatoryInfo,
    Sitting,
    Staff,
    build_content,
    catalog_entries,
    scope_options,
)
from backend.modules.doc.catalog import Session as DSession
from backend.modules.doc.content import (
    CardGrid,
    DocContent,
    KeyValues,
    Letterhead,
    Para,
    Signatures,
    TableBlock,
)
from backend.modules.doc.content_render import (
    render_content_docx,
    render_content_pdf,
    render_content_xlsx,
)

LONG_NAME = (
    "Muhammad Abdurrahman Al-Fatih Nugroho Wicaksono Prasetyo Hadiningrat "
    "Kusumawardhana"
)


def make_data(*, numbered: bool = True, with_head: bool = True) -> DocData:
    parts = [
        Participant("p1", "7-001" if numbered else "", "1001", "Ani Lestari", "7A"),
        Participant("p2", "7-002", "1002", LONG_NAME, "7A"),
        Participant("p3", "7-003", "1003", "Budi Santoso", "7B"),
        Participant("p4", "7-004", "1004", "Citra Dewi", "7B"),
    ]
    rooms = [
        Room("r1", "R01", "Ruang Satu", 2, rows=1, cols=2),
        Room("r2", "R02", "Ruang Dua", 2, rows=1, cols=2, board_position="bottom"),
    ]
    seats = [
        Seat("s11", "r1", "A1", 1, 1),
        Seat("s12", "r1", "A2", 1, 2),
        Seat("s21", "r2", "A1", 1, 1),
        Seat("s22", "r2", "A2", 1, 2),
    ]
    assign = [
        SeatAssignment("p1", "r1", "s11"),
        SeatAssignment("p2", "r1", "s12"),
        SeatAssignment("p3", "r2", "s21"),
        SeatAssignment("p4", "r2", "s22"),
    ]
    sessions = [
        DSession("x1", "Sesi 1", "2026-12-01", "07:30", "09:00", 1),
        DSession("x2", "Sesi 2", "2026-12-01", "09:30", "11:00", 2),
    ]
    rss = [
        RoomSession("rs11", "x1", "r1"),
        RoomSession("rs21", "x1", "r2"),
        RoomSession("rs12", "x2", "r1"),
    ]
    papers = [
        Paper("rs11", "Matematika", "Kelas 7"),
        Paper("rs21", "Matematika", "Kelas 7"),
        Paper("rs12", "Bahasa Indonesia", "Kelas 7"),
    ]
    sittings = [
        Sitting("t1", "rs11", "p1", "s11", "Matematika"),
        Sitting("t2", "rs11", "p2", "s12", "Matematika"),
        Sitting("t3", "rs21", "p3", "s21", "Matematika"),
        Sitting("t4", "rs21", "p4", "s22", "Matematika"),
        Sitting("t5", "rs12", "p1", "s11", "Bahasa Indonesia"),
        Sitting("t6", "rs12", "p2", "s12", "Bahasa Indonesia"),
    ]
    staff = [Staff("g1", "G01", "Guru Satu"), Staff("g2", "G02", "Guru Dua")]
    duties = [
        Duty("rs11", "primary", "g1"),
        Duty("rs21", "primary", "g2"),
        Duty("rs12", "primary", "g2"),
    ]
    sigs = [SignatoryInfo("ketua_panitia", "Ketua Panitia", "Dra. Ketua", "", "")]
    if with_head:
        sigs.append(
            SignatoryInfo(
                "kepala_sekolah", "Kepala Sekolah", "Drs. Kepala", "Kepala", "1970"
            )
        )
    return DocData(
        letterhead=Letterhead("SMP Contoh", "Jl. Contoh 1", "NPSN 00000000"),
        exam_title="Sumatif Akhir Semester Ganjil",
        exam_type_label="SAS",
        semester_label="Ganjil",
        year_label="2026/2027",
        starts_on="2026-12-01",
        ends_on="2026-12-05",
        plan_version=1,
        participants=parts,
        rooms=rooms,
        sessions=sessions,
        room_sessions=rss,
        papers=papers,
        seats=seats,
        seat_assignments=assign,
        sittings=sittings,
        staff=staff,
        duties=duties,
        attendance={"t1": "present", "t2": "sick", "t3": "present", "t4": "present"},
        remarks={"rs11": "Tertib"},
        incidents=[IncidentNote("rs11", "Keterlambatan", "Datang 07.40", "Dicatat")],
        signatories=sigs,
    )


def text_of(c: DocContent) -> str:
    out = [c.title, c.subtitle, c.number]
    for b in c.blocks:
        if isinstance(b, TableBlock):
            out += [" | ".join(r) for r in b.rows]
        elif isinstance(b, Para):
            out.append(b.text)
        elif isinstance(b, KeyValues):
            out += [f"{k}: {v}" for k, v in b.items]
        elif isinstance(b, CardGrid):
            out += [" / ".join(card.lines + [card.caption]) for card in b.cards]
        elif isinstance(b, Signatures):
            out += [s.name for s in b.signers]
    return "\n".join(out)


def test_catalog_covers_all_p0_ids() -> None:
    codes = {t.code for t in CATALOG.values()}
    assert codes == {
        "DCT-11",
        "DCT-20",
        "DCT-21",
        "DCT-22",
        "DCT-23",
        "DCT-24",
        "DCT-26",
        "DCT-28",
        "DCT-30",
        "DCT-31",
        "DCT-32",
        "DCT-33",
        "DCT-34",
        "DCT-35",
    }
    assert all(t.id.startswith("dct.") for t in CATALOG.values())


def test_complete_data_has_no_missing_except_unrecorded_attendance() -> None:
    entries = {e["code"]: e for e in catalog_entries(make_data())}
    not_ready = {k for k, e in entries.items() if not e["ready"]}
    # rs12 has no attendance yet -> berita acara must not finalize
    assert not_ready == {"DCT-35"}
    assert "belum dicatat" in " ".join(entries["DCT-35"]["missing"])


@pytest.mark.parametrize(
    ("doc_id", "scope", "present", "absent"),
    [
        ("dct.daftar_ruang_peserta", {"room_id": "r1"}, ["Ani"], ["Budi", "Citra"]),
        ("dct.kartu_peserta", {"room_id": "r2"}, ["Budi", "Citra"], ["Ani"]),
        ("dct.kartu_peserta", {"class_label": "7A"}, ["Ani"], ["Budi"]),
        ("dct.nomor_meja", {"room_id": "r2"}, ["Citra"], ["Ani"]),
        ("dct.daftar_hadir_peserta", {"room_session_id": "rs21"}, ["Budi"], ["Ani"]),
        ("dct.berita_acara", {"room_session_id": "rs11"}, ["Guru Satu"], ["Budi"]),
        ("dct.surat_tugas_pengawas", {"staff_id": "g1"}, ["R01"], ["R02"]),
        ("dct.jadwal_individu_pengawas", {"staff_id": "g2"}, ["R02"], ["Guru Satu"]),
        ("dct.jadwal_kelas", {"class_label": "7B"}, ["R02"], ["Bahasa"]),
        ("dct.jadwal_ruang", {"room_id": "r2"}, ["Guru Dua"], ["Bahasa"]),
        ("dct.denah_duduk", {"room_id": "r1"}, ["7-001"], ["7-003"]),
        ("dct.nominasi_peserta", {"class_label": "7B"}, ["Citra"], ["Ani"]),
    ],
)
def test_scope_restricts_content(
    doc_id: str, scope: dict[str, Any], present: list[str], absent: list[str]
) -> None:
    text = text_of(build_content(doc_id, make_data(), scope))
    for word in present:
        assert word in text, word
    for word in absent:
        assert word not in text, word


@pytest.mark.parametrize(
    "scope",
    [
        {"room_id": "nope"},
        {"room_session_id": "nope"},
        {"staff_id": "nope"},
        {"class_label": "9Z"},
        {"unknown_key": "x"},
        {"mode": "maybe"},
    ],
)
def test_invalid_scope_rejected(scope: dict[str, Any]) -> None:
    doc_by_key = {
        "room_id": "dct.daftar_ruang_peserta",
        "room_session_id": "dct.daftar_hadir_peserta",
        "staff_id": "dct.surat_tugas_pengawas",
        "class_label": "dct.jadwal_kelas",
    }
    doc_id = doc_by_key.get(next(iter(scope)), "dct.daftar_hadir_peserta")
    with pytest.raises(ValidationError):
        build_content(doc_id, make_data(), scope)


def test_missing_participant_number_is_reported_not_guessed() -> None:
    c = build_content("dct.kartu_peserta", make_data(numbered=False), {})
    assert any("nomor peserta" in m for m in c.missing)
    assert "7-000" not in text_of(c)


def test_missing_headmaster_blocks_signed_documents() -> None:
    data = make_data(with_head=False)
    for doc_id in (
        "dct.surat_tugas_pengawas",
        "dct.jadwal_ujian",
        "dct.nominasi_peserta",
    ):
        c = build_content(doc_id, data, {})
        assert any("Kepala" in m for m in c.missing), doc_id


def test_no_plan_reports_missing_for_plan_documents() -> None:
    data = make_data()
    data.plan_version = None
    c = build_content("dct.jadwal_ujian", data, {})
    assert c.missing == ["Belum ada plan jadwal aktif untuk kegiatan ini."]


def test_attendance_actual_mode_shows_states_and_counts() -> None:
    c = build_content(
        "dct.daftar_hadir_peserta",
        make_data(),
        {"room_session_id": "rs11", "mode": "actual"},
    )
    text = text_of(c)
    assert "Sakit" in text and "Hadir: 1" in text and "Belum dicatat: 0" in text
    assert not c.missing


def test_berita_acara_counts_and_incidents() -> None:
    c = build_content("dct.berita_acara", make_data(), {"room_session_id": "rs11"})
    kv = next(b for b in c.blocks if isinstance(b, KeyValues))
    assert dict(kv.items) == {
        "Jumlah peserta seharusnya": "2",
        "Hadir": "1",
        "Tidak hadir": "1",
        "Belum dicatat": "0",
    }
    text = text_of(c)
    assert "Datang 07.40" in text and "Tertib" in text and LONG_NAME in text


def test_jadwal_pengawas_flags_unstaffed_room_session() -> None:
    data = make_data()
    data.duties = [d for d in data.duties if d.room_session_id != "rs12"]
    c = build_content("dct.jadwal_pengawas", data, {})
    assert c.missing == ["1 ruang-sesi belum memiliki pengawas."]
    assert "Belum ditugaskan" in text_of(c)


def test_scope_options_list_only_staff_on_duty() -> None:
    data = make_data()
    data.staff.append(Staff("g3", "G03", "Guru Libur"))
    opts = scope_options(data)
    assert [o["label"] for o in opts["staff"]] == ["Guru Dua", "Guru Satu"]
    assert [o["id"] for o in opts["class"]] == ["7A", "7B"]
    assert len(opts["room_session"]) == 3


def _pdf_pages(raw: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b", raw))


@pytest.mark.parametrize("doc_id", sorted(CATALOG))
@pytest.mark.parametrize("paper", ["A4", "F4"])
def test_every_format_renders_and_opens(doc_id: str, paper: str) -> None:
    t = CATALOG[doc_id]
    content = build_content(doc_id, make_data(), {})
    for fmt in t.formats:
        if fmt == "pdf":
            raw = render_content_pdf(content, paper)
            assert raw.startswith(b"%PDF")
            assert _pdf_pages(raw) >= 1
        elif fmt == "docx":
            doc = Document(io.BytesIO(render_content_docx(content, paper)))
            body = "\n".join(p.text for p in doc.paragraphs) + "\n".join(
                c.text for tb in doc.tables for row in tb.rows for c in row.cells
            )
            assert content.title.upper() in body.upper()
        else:
            wb = load_workbook(io.BytesIO(render_content_xlsx(content)))
            assert wb.sheetnames
            values = [
                str(v)
                for ws in wb.worksheets
                for row in ws.iter_rows(values_only=True)
                for v in row
                if v is not None
            ]
            assert values


def test_long_name_kept_whole_in_pdf_cards() -> None:
    content = build_content("dct.kartu_peserta", make_data(), {"class_label": "7A"})
    assert LONG_NAME in text_of(content)
    raw = render_content_pdf(content)
    assert _pdf_pages(raw) == 1


def test_multi_room_documents_break_pages_per_room() -> None:
    raw = render_content_pdf(build_content("dct.label_ruangan", make_data(), {}))
    assert _pdf_pages(raw) == 2
    raw = render_content_pdf(build_content("dct.surat_tugas_pengawas", make_data(), {}))
    assert _pdf_pages(raw) == 2
