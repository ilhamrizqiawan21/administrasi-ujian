"""Built-in document catalog (DCT) — P0 pilot documents.

Builders are pure functions over ``DocData`` (no ORM) and return ``DocContent``
that the PDF/DOCX/XLSX renderers turn into identical outputs. Scope filters
restrict content to the selected room, room-session, staff member or class;
an unknown scope id is rejected, never silently widened. Missing critical data
is reported in ``DocContent.missing`` instead of being guessed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from backend.core.errors import ValidationError
from backend.modules.doc.content import (
    Card,
    CardGrid,
    DocContent,
    Heading,
    KeyValues,
    Letterhead,
    PageBreak,
    Para,
    Signatures,
    Signer,
    TableBlock,
    fmt_date,
    fmt_date_full,
    fmt_date_long,
    fmt_time,
)

ScopeKind = Literal["event", "room", "room_session", "staff", "class"]
OutFormat = Literal["pdf", "docx", "xlsx"]

ROLE_LABELS = {
    "primary": "Pengawas 1",
    "secondary": "Pengawas 2",
    "proctor": "Proktor",
    "backup": "Cadangan",
}
ATTENDANCE_LABELS = {
    "present": "Hadir",
    "late": "Terlambat",
    "sick": "Sakit",
    "excused": "Izin",
    "absent": "Alpa",
    "unrecorded": "Belum dicatat",
}
HEAD_KEYS = ("kepala_sekolah", "kepala_madrasah", "headmaster", "kepala")
CHAIR_KEYS = ("ketua_panitia", "ketua")


# ------------------------------------------------------------------ data


@dataclass(frozen=True)
class Participant:
    id: str
    number: str
    code: str
    name: str
    class_label: str


@dataclass(frozen=True)
class Room:
    id: str
    code: str
    name: str
    capacity: int
    rows: int = 0
    cols: int = 0
    board_position: str = "top"


@dataclass(frozen=True)
class Session:
    id: str
    label: str
    date: str
    start: str
    end: str
    order: int = 0


@dataclass(frozen=True)
class RoomSession:
    id: str
    session_id: str
    room_id: str


@dataclass(frozen=True)
class Paper:
    room_session_id: str
    subject: str
    group: str


@dataclass(frozen=True)
class Seat:
    id: str
    room_id: str
    code: str
    row: int
    col: int
    index: int = 0
    enabled: bool = True


@dataclass(frozen=True)
class Sitting:
    id: str
    room_session_id: str
    participant_id: str
    seat_id: str
    subject: str


@dataclass(frozen=True)
class SeatAssignment:
    participant_id: str
    room_id: str
    seat_id: str


@dataclass(frozen=True)
class Staff:
    id: str
    code: str
    name: str


@dataclass(frozen=True)
class Duty:
    room_session_id: str
    role_code: str
    staff_id: str


@dataclass(frozen=True)
class IncidentNote:
    room_session_id: str
    type_label: str
    note: str
    resolution: str


@dataclass(frozen=True)
class SignatoryInfo:
    role_key: str
    role_label: str
    name: str
    title: str
    nip: str
    sort_order: int = 0


@dataclass
class DocData:
    letterhead: Letterhead
    exam_title: str
    exam_type_label: str
    semester_label: str
    year_label: str
    starts_on: str
    ends_on: str
    plan_version: int | None = None
    participants: list[Participant] = field(default_factory=list)
    rooms: list[Room] = field(default_factory=list)
    sessions: list[Session] = field(default_factory=list)
    room_sessions: list[RoomSession] = field(default_factory=list)
    papers: list[Paper] = field(default_factory=list)
    seats: list[Seat] = field(default_factory=list)
    seat_assignments: list[SeatAssignment] = field(default_factory=list)
    sittings: list[Sitting] = field(default_factory=list)
    staff: list[Staff] = field(default_factory=list)
    duties: list[Duty] = field(default_factory=list)
    attendance: dict[str, str] = field(default_factory=dict)  # sitting_id -> state
    remarks: dict[str, str] = field(default_factory=dict)  # room_session_id -> text
    incidents: list[IncidentNote] = field(default_factory=list)
    signatories: list[SignatoryInfo] = field(default_factory=list)

    # ---- lookups
    def participant(self, pid: str) -> Participant | None:
        return next((p for p in self.participants if p.id == pid), None)

    def room(self, rid: str) -> Room | None:
        return next((r for r in self.rooms if r.id == rid), None)

    def session(self, sid: str) -> Session | None:
        return next((s for s in self.sessions if s.id == sid), None)

    def room_session(self, rsid: str) -> RoomSession | None:
        return next((r for r in self.room_sessions if r.id == rsid), None)

    def staff_member(self, sid: str) -> Staff | None:
        return next((s for s in self.staff if s.id == sid), None)

    def seat(self, sid: str) -> Seat | None:
        return next((s for s in self.seats if s.id == sid), None)

    def ordered_room_sessions(self) -> list[RoomSession]:
        rooms = {r.id: r.code for r in self.rooms}

        def key(rs: RoomSession) -> tuple[str, str, int, str]:
            s = self.session(rs.session_id)
            return (
                s.date if s else "",
                s.start if s else "",
                s.order if s else 0,
                rooms.get(rs.room_id, ""),
            )

        return sorted(self.room_sessions, key=key)

    def subjects_for(self, rsid: str) -> list[str]:
        out: list[str] = []
        for p in self.papers:
            if p.room_session_id == rsid and p.subject not in out:
                out.append(p.subject)
        return out

    def duties_for(self, rsid: str) -> list[Duty]:
        order = list(ROLE_LABELS)
        return sorted(
            (d for d in self.duties if d.room_session_id == rsid),
            key=lambda d: order.index(d.role_code) if d.role_code in order else 99,
        )

    def sittings_for(self, rsid: str) -> list[Sitting]:
        rows = [s for s in self.sittings if s.room_session_id == rsid]
        return sorted(rows, key=lambda s: _seat_sort(self.seat(s.seat_id)))

    def exam_period(self) -> str:
        if self.starts_on == self.ends_on:
            return fmt_date_full(self.starts_on)
        return f"{fmt_date_full(self.starts_on)} – {fmt_date_full(self.ends_on)}"

    def signer(self, keys: tuple[str, ...]) -> Signer | None:
        for k in keys:
            for s in self.signatories:
                if s.role_key == k and s.name.strip():
                    return Signer(s.role_label, s.name, s.title, s.nip)
        return None


def _seat_sort(seat: Seat | None) -> tuple[int, int, int, str]:
    if seat is None:
        return (9999, 9999, 0, "")
    return (seat.row, seat.col, seat.index, seat.code)


# ----------------------------------------------------------------- scope


@dataclass(frozen=True)
class Scope:
    room_id: str | None = None
    room_session_id: str | None = None
    staff_id: str | None = None
    class_label: str | None = None
    mode: Literal["blank", "actual"] = "blank"
    place: str = ""
    issued_on: str = ""


def parse_scope(raw: dict[str, Any]) -> Scope:
    allowed = {f for f in Scope.__dataclass_fields__}
    unknown = set(raw) - allowed
    if unknown:
        raise ValidationError(f"Scope tidak dikenal: {', '.join(sorted(unknown))}.")
    mode = raw.get("mode", "blank")
    if mode not in ("blank", "actual"):
        raise ValidationError("Mode harus 'blank' atau 'actual'.")
    return Scope(
        room_id=raw.get("room_id") or None,
        room_session_id=raw.get("room_session_id") or None,
        staff_id=raw.get("staff_id") or None,
        class_label=raw.get("class_label") or None,
        mode=mode,
        place=str(raw.get("place", "")).strip(),
        issued_on=str(raw.get("issued_on", "")).strip(),
    )


def _rooms_in_scope(d: DocData, sc: Scope) -> list[Room]:
    rooms = sorted(d.rooms, key=lambda r: r.code)
    if sc.room_id is None:
        return rooms
    picked = [r for r in rooms if r.id == sc.room_id]
    if not picked:
        raise ValidationError("Ruang pada scope tidak ditemukan di kegiatan ini.")
    return picked


def _room_sessions_in_scope(d: DocData, sc: Scope) -> list[RoomSession]:
    items = d.ordered_room_sessions()
    if sc.room_session_id is not None:
        items = [r for r in items if r.id == sc.room_session_id]
        if not items:
            raise ValidationError("Ruang-sesi pada scope tidak ditemukan di plan.")
    if sc.room_id is not None:
        _rooms_in_scope(d, sc)
        items = [r for r in items if r.room_id == sc.room_id]
    return items


def _staff_in_scope(d: DocData, sc: Scope) -> list[Staff]:
    on_duty = {x.staff_id for x in d.duties}
    staff = sorted((s for s in d.staff if s.id in on_duty), key=lambda s: s.name)
    if sc.staff_id is None:
        return staff
    if d.staff_member(sc.staff_id) is None:
        raise ValidationError("Pengawas pada scope tidak ditemukan di kegiatan ini.")
    return [s for s in staff if s.id == sc.staff_id] or [
        s for s in d.staff if s.id == sc.staff_id
    ]


def _classes_in_scope(d: DocData, sc: Scope) -> list[str]:
    classes = sorted({p.class_label for p in d.participants if p.class_label})
    if sc.class_label is None:
        return classes
    if sc.class_label not in classes:
        raise ValidationError("Kelas pada scope tidak memiliki peserta ujian.")
    return [sc.class_label]


# --------------------------------------------------------------- helpers


def _base(d: DocData, title: str, **kw: Any) -> DocContent:
    sub = f"{d.exam_title} · Tahun Pelajaran {d.year_label}".strip(" ·")
    return DocContent(title=title, letterhead=d.letterhead, subtitle=sub, **kw)


def _session_cells(s: Session | None) -> tuple[str, str, str]:
    if s is None:
        return ("—", "—", "—")
    return (fmt_date_long(s.date), s.label, f"{fmt_time(s.start)}–{fmt_time(s.end)}")


def _place_date(d: DocData, sc: Scope) -> str:
    when = fmt_date_full(sc.issued_on or d.starts_on)
    return f"{sc.place}, {when}" if sc.place else when


def _head_signature(d: DocData, sc: Scope, content: DocContent) -> Signatures:
    head = d.signer(HEAD_KEYS)
    if head is None:
        content.missing.append("Penanda tangan Kepala Sekolah/Madrasah belum diisi.")
        return Signatures([], _place_date(d, sc))
    return Signatures([head], _place_date(d, sc))


def _head_and_chair(d: DocData, sc: Scope, content: DocContent) -> Signatures:
    """Indonesian letter convention: 'Mengetahui' head left, chair right."""
    signers: list[Signer] = []
    chair = d.signer(CHAIR_KEYS)
    head = d.signer(HEAD_KEYS)
    if head is None:
        content.missing.append("Penanda tangan Kepala Sekolah/Madrasah belum diisi.")
    elif chair is not None:
        signers.append(
            Signer(f"Mengetahui, {head.role_label}", head.name, head.title, head.nip)
        )
    else:
        signers.append(head)
    if chair is not None:
        signers.append(chair)
    return Signatures(signers, _place_date(d, sc))


def _missing_numbers(parts: list[Participant], content: DocContent) -> None:
    n = sum(1 for p in parts if not p.number.strip())
    if n:
        content.missing.append(f"{n} peserta belum memiliki nomor peserta.")


def _duty_rows(d: DocData, staff_id: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for rs in d.ordered_room_sessions():
        for duty in d.duties_for(rs.id):
            if duty.staff_id != staff_id:
                continue
            day, label, time = _session_cells(d.session(rs.session_id))
            room = d.room(rs.room_id)
            rows.append(
                [
                    str(len(rows) + 1),
                    day,
                    time,
                    label,
                    room.code if room else "—",
                    ", ".join(d.subjects_for(rs.id)) or "—",
                    ROLE_LABELS.get(duty.role_code, duty.role_code),
                ]
            )
    return rows


_DUTY_HEADERS = ["No", "Hari/Tanggal", "Waktu", "Sesi", "Ruang", "Mapel", "Peran"]
_DUTY_WIDTHS = [0.4, 1.8, 1.1, 0.8, 0.7, 1.6, 0.9]
_DUTY_ALIGN: list[Any] = ["center", "left", "center", "center", "center", "left"]


def _require_plan(d: DocData, content: DocContent) -> bool:
    if d.plan_version is None:
        content.missing.append("Belum ada plan jadwal aktif untuk kegiatan ini.")
        return False
    return True


# --------------------------------------------------------------- builders


def build_surat_tugas(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Surat Tugas Mengawas Ujian")
    c.subtitle = ""
    if not _require_plan(d, c):
        return c
    staff = _staff_in_scope(d, sc)
    if not staff:
        c.missing.append("Belum ada penugasan pengawas pada plan.")
    head = d.signer(HEAD_KEYS)
    if head is None:
        c.missing.append("Penanda tangan Kepala Sekolah/Madrasah belum diisi.")
    for i, st in enumerate(staff):
        if i:
            c.blocks.append(PageBreak())
        c.blocks += [
            Para(
                "Yang bertanda tangan di bawah ini, Kepala "
                f"{d.letterhead.name}, menugaskan kepada:"
            ),
            KeyValues([("Nama", st.name), ("Kode pegawai", st.code or "—")]),
            Para(
                f"untuk melaksanakan tugas sebagai pengawas {d.exam_title} "
                f"Tahun Pelajaran {d.year_label} yang dilaksanakan pada "
                f"{d.exam_period()}, dengan rincian sebagai berikut:",
                "left",
            ),
            TableBlock(
                _DUTY_HEADERS,
                _duty_rows(d, st.id),
                _DUTY_ALIGN,
                _DUTY_WIDTHS,
                "Tidak ada jadwal mengawas.",
            ),
            Para(
                "Demikian surat tugas ini dibuat untuk dilaksanakan dengan penuh "
                "tanggung jawab."
            ),
            Signatures([head] if head else [], _place_date(d, sc)),
        ]
    return c


def build_jadwal_individu(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Jadwal Mengawas")
    if not _require_plan(d, c):
        return c
    staff = _staff_in_scope(d, sc)
    if not staff:
        c.missing.append("Belum ada penugasan pengawas pada plan.")
    for i, st in enumerate(staff):
        if i:
            c.blocks.append(PageBreak())
        c.blocks += [
            KeyValues([("Nama", st.name), ("Kode pegawai", st.code or "—")]),
            TableBlock(
                _DUTY_HEADERS,
                _duty_rows(d, st.id),
                _DUTY_ALIGN,
                _DUTY_WIDTHS,
                "Tidak ada jadwal mengawas.",
            ),
        ]
    return c


def build_nominasi(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Daftar Nominasi Peserta")
    classes = _classes_in_scope(d, sc)
    if not d.participants:
        c.missing.append("Belum ada peserta ujian.")
    for cls in classes:
        parts = sorted(
            (p for p in d.participants if p.class_label == cls),
            key=lambda p: (p.number or "~", p.name),
        )
        _missing_numbers(parts, c)
        c.blocks += [
            Heading(f"Kelas {cls}"),
            TableBlock(
                ["No", "No. Peserta", "NIS", "Nama Peserta", "Kelas"],
                [
                    [str(i), p.number or "—", p.code, p.name, p.class_label]
                    for i, p in enumerate(parts, start=1)
                ],
                ["center", "center", "center", "left", "center"],
                [0.5, 1.6, 1.1, 3.2, 0.8],
            ),
        ]
    c.blocks.append(_head_signature(d, sc, c))
    return c


def _participant_rooms(d: DocData) -> dict[str, tuple[Room, Seat | None]]:
    out: dict[str, tuple[Room, Seat | None]] = {}
    for a in d.seat_assignments:
        room = d.room(a.room_id)
        if room is not None:
            out[a.participant_id] = (room, d.seat(a.seat_id))
    return out


def build_kartu_peserta(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Kartu Peserta Ujian")
    placement = _participant_rooms(d)
    parts = sorted(d.participants, key=lambda p: (p.number or "~", p.name))
    if sc.room_id is not None:
        _rooms_in_scope(d, sc)
        parts = [
            p
            for p in parts
            if p.id in placement and placement[p.id][0].id == sc.room_id
        ]
    if sc.class_label is not None:
        _classes_in_scope(d, sc)
        parts = [p for p in parts if p.class_label == sc.class_label]
    if not parts:
        c.missing.append("Tidak ada peserta pada scope ini.")
    _missing_numbers(parts, c)
    cards = []
    for p in parts:
        room = placement.get(p.id)
        where = f"Ruang {room[0].code}" if room else "Ruang belum ditetapkan"
        cards.append(
            Card(
                [p.number or "—", p.name, f"Kelas {p.class_label} · {where}"],
                caption=f"{d.exam_type_label or d.exam_title} · {d.exam_period()}",
            )
        )
    c.blocks.append(CardGrid(cards, columns=2))
    return c


def build_daftar_ruang(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Daftar Ruang dan Peserta")
    if not _require_plan(d, c):
        return c
    rooms = _rooms_in_scope(d, sc)
    by_room: dict[str, list[tuple[Seat | None, Participant]]] = {}
    for a in d.seat_assignments:
        p = d.participant(a.participant_id)
        if p is not None:
            by_room.setdefault(a.room_id, []).append((d.seat(a.seat_id), p))
    if not d.seat_assignments:
        c.missing.append("Penempatan peserta ke ruang belum dibuat.")
    for i, room in enumerate(rooms):
        if i:
            c.blocks.append(PageBreak())
        entries = sorted(by_room.get(room.id, []), key=lambda e: _seat_sort(e[0]))
        _missing_numbers([p for _, p in entries], c)
        c.blocks += [
            Heading(f"Ruang {room.code} — {room.name}"),
            KeyValues(
                [
                    ("Kapasitas", f"{room.capacity} peserta"),
                    ("Jumlah peserta", f"{len(entries)} peserta"),
                ]
            ),
            TableBlock(
                ["No", "No. Kursi", "No. Peserta", "Nama Peserta", "Kelas"],
                [
                    [
                        str(n),
                        seat.code if seat else "—",
                        p.number or "—",
                        p.name,
                        p.class_label,
                    ]
                    for n, (seat, p) in enumerate(entries, start=1)
                ],
                ["center", "center", "center", "left", "center"],
                [0.5, 0.9, 1.6, 3.2, 0.8],
            ),
        ]
    return c


def build_nomor_meja(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Nomor Meja Peserta")
    if not _require_plan(d, c):
        return c
    rooms = {r.id for r in _rooms_in_scope(d, sc)}
    entries = []
    for a in d.seat_assignments:
        p, room, seat = (
            d.participant(a.participant_id),
            d.room(a.room_id),
            d.seat(a.seat_id),
        )
        if p is None or room is None or a.room_id not in rooms:
            continue
        entries.append((room.code, _seat_sort(seat), p, room, seat))
    entries.sort(key=lambda e: (e[0], e[1]))
    if not entries:
        c.missing.append("Penempatan peserta ke ruang belum dibuat.")
    _missing_numbers([e[2] for e in entries], c)
    cards = [
        Card(
            [p.number or "—", p.name, f"Kelas {p.class_label}"],
            caption=f"Ruang {room.code} · Meja {seat.code if seat else '—'}",
        )
        for _, _, p, room, seat in entries
    ]
    c.blocks.append(CardGrid(cards, columns=2, large=True))
    return c


def build_daftar_hadir(d: DocData, sc: Scope) -> DocContent:
    title = "Daftar Hadir Peserta"
    c = _base(d, title)
    if not _require_plan(d, c):
        return c
    items = _room_sessions_in_scope(d, sc)
    if not items:
        c.missing.append("Belum ada ruang-sesi pada plan.")
    actual = sc.mode == "actual"
    for i, rs in enumerate(items):
        if i:
            c.blocks.append(PageBreak())
        s, room = d.session(rs.session_id), d.room(rs.room_id)
        day, label, time = _session_cells(s)
        sittings = d.sittings_for(rs.id)
        rows: list[list[str]] = []
        for n, st in enumerate(sittings, start=1):
            p = d.participant(st.participant_id)
            seat = d.seat(st.seat_id)
            state = d.attendance.get(st.id, "unrecorded")
            last = ATTENDANCE_LABELS.get(state, state) if actual else ""
            rows.append(
                [
                    str(n),
                    seat.code if seat else "—",
                    p.number if p and p.number else "—",
                    p.name if p else "—",
                    p.class_label if p else "—",
                    st.subject,
                    "" if actual else f"{n}.",
                    last,
                ]
            )
            if actual and state == "unrecorded":
                c.missing.append(
                    f"Ruang {room.code if room else '?'} {label}: "
                    "ada peserta belum dicatat kehadirannya."
                )
        c.blocks += [
            KeyValues(
                [
                    ("Ruang", f"{room.code} — {room.name}" if room else "—"),
                    ("Hari/Tanggal", day),
                    ("Sesi/Waktu", f"{label}, {time}"),
                    ("Mata Pelajaran", ", ".join(d.subjects_for(rs.id)) or "—"),
                ]
            ),
            TableBlock(
                [
                    "No",
                    "Kursi",
                    "No. Peserta",
                    "Nama Peserta",
                    "Kelas",
                    "Mapel",
                    "Tanda Tangan",
                    "Keterangan",
                ],
                rows,
                ["center", "center", "center", "left", "center", "left", "left"],
                [0.55, 0.75, 1.3, 2.6, 0.75, 1.2, 1.3, 1.3],
            ),
            Para(
                "Jumlah peserta seharusnya: "
                f"{len(sittings)}. Hadir: ...... Tidak hadir: ......"
                if not actual
                else _count_line(d, sittings)
            ),
            _invigilator_signatures(d, rs, sc),
        ]
    # attendance gaps are reported once per room-session
    c.missing[:] = list(dict.fromkeys(c.missing))
    return c


def _count_line(d: DocData, sittings: list[Sitting]) -> str:
    states = [d.attendance.get(s.id, "unrecorded") for s in sittings]
    present = sum(1 for x in states if x in ("present", "late"))
    unrec = states.count("unrecorded")
    return (
        f"Jumlah peserta seharusnya: {len(states)}. Hadir: {present}. "
        f"Tidak hadir: {len(states) - present - unrec}. Belum dicatat: {unrec}."
    )


def _invigilator_signatures(d: DocData, rs: RoomSession, sc: Scope) -> Signatures:
    signers = []
    for duty in d.duties_for(rs.id):
        if duty.role_code not in ("primary", "secondary"):
            continue
        st = d.staff_member(duty.staff_id)
        if st is not None:
            signers.append(Signer(ROLE_LABELS[duty.role_code], st.name))
    s = d.session(rs.session_id)
    when = fmt_date_full(s.date) if s else ""
    return Signatures(signers, f"{sc.place}, {when}" if sc.place else when)


def build_denah(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Denah Tempat Duduk", orientation="landscape")
    if not _require_plan(d, c):
        return c
    rooms = _rooms_in_scope(d, sc)
    placed = {a.seat_id: a.participant_id for a in d.seat_assignments}
    for i, room in enumerate(rooms):
        if i:
            c.blocks.append(PageBreak())
        seats = [s for s in d.seats if s.room_id == room.id]
        if not seats or room.rows < 1 or room.cols < 1:
            c.missing.append(f"Ruang {room.code}: tata letak kursi belum dibuat.")
            continue
        grid = [["" for _ in range(room.cols)] for _ in range(room.rows)]
        for s in sorted(seats, key=_seat_sort):
            if not (1 <= s.row <= room.rows and 1 <= s.col <= room.cols):
                continue
            pid = placed.get(s.id)
            p = d.participant(pid) if pid else None
            text = (
                "(nonaktif)"
                if not s.enabled
                else (f"{p.number or '—'}\n{p.name}" if p else "(kosong)")
            )
            cell = grid[s.row - 1][s.col - 1]
            grid[s.row - 1][s.col - 1] = (
                f"{cell}\n{s.code}: {text}" if cell else f"{s.code}: {text}"
            )
        rows = [[f"Baris {r + 1}", *grid[r]] for r in range(room.rows)]
        board = Para("[ PAPAN TULIS / MEJA PENGAWAS ]", "center")
        c.blocks.append(Heading(f"Ruang {room.code} — {room.name}"))
        if room.board_position == "top":
            c.blocks.append(board)
        c.blocks.append(
            TableBlock(
                ["", *[f"Kolom {k + 1}" for k in range(room.cols)]],
                rows,
                ["center"] * (room.cols + 1),
                [0.45, *([1.0] * room.cols)],
            )
        )
        if room.board_position != "top":
            c.blocks.append(board)
        c.blocks.append(
            Para(
                f"Keterangan: format sel 'kode kursi: nomor peserta / nama'. "
                f"Jumlah terisi {sum(1 for s in seats if s.id in placed)} "
                f"dari {sum(1 for s in seats if s.enabled)} kursi aktif."
            )
        )
    return c


def build_label_ruangan(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Label Ruangan", orientation="landscape")
    rooms = _rooms_in_scope(d, sc)
    if not rooms:
        c.missing.append("Belum ada ruang ujian.")
    for i, room in enumerate(rooms):
        if i:
            c.blocks.append(PageBreak())
        c.blocks.append(
            CardGrid(
                [
                    Card(
                        [f"RUANG {room.code}", room.name],
                        caption=f"Kapasitas {room.capacity} peserta · {d.exam_title}",
                    )
                ],
                columns=1,
                large=True,
                headline_pt=96,
            )
        )
    return c


def build_jadwal_ujian(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Jadwal Ujian")
    if not _require_plan(d, c):
        return c
    rows: list[list[str]] = []
    for s in sorted(d.sessions, key=lambda x: (x.date, x.start, x.order)):
        rs_ids = {r.id for r in d.room_sessions if r.session_id == s.id}
        pairs: dict[str, list[str]] = {}
        for p in d.papers:
            if p.room_session_id in rs_ids:
                groups = pairs.setdefault(p.subject, [])
                if p.group not in groups:
                    groups.append(p.group)
        day, label, time = _session_cells(s)
        if not pairs:
            rows.append([str(len(rows) + 1), day, label, time, "—", "—"])
        for subj, groups in pairs.items():
            rows.append(
                [str(len(rows) + 1), day, label, time, subj, ", ".join(sorted(groups))]
            )
    if not d.sessions:
        c.missing.append("Belum ada sesi ujian pada plan.")
    c.blocks += [
        TableBlock(
            ["No", "Hari/Tanggal", "Sesi", "Waktu", "Mata Pelajaran", "Kelompok"],
            rows,
            ["center", "left", "center", "center", "left", "left"],
            [0.4, 1.8, 0.8, 1.1, 1.8, 1.6],
        ),
        _head_and_chair(d, sc, c),
    ]
    return c


def build_jadwal_pengawas(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Jadwal Pengawas Ujian", orientation="landscape")
    if not _require_plan(d, c):
        return c
    rows: list[list[str]] = []
    unfilled = 0
    for rs in d.ordered_room_sessions():
        day, label, time = _session_cells(d.session(rs.session_id))
        room = d.room(rs.room_id)
        duties = d.duties_for(rs.id)
        names = [
            f"{ROLE_LABELS.get(x.role_code, x.role_code)}: "
            f"{(d.staff_member(x.staff_id) or Staff('', '', '—')).name}"
            for x in duties
        ]
        if not duties:
            unfilled += 1
        rows.append(
            [
                str(len(rows) + 1),
                day,
                label,
                time,
                room.code if room else "—",
                ", ".join(d.subjects_for(rs.id)) or "—",
                "\n".join(names) or "Belum ditugaskan",
            ]
        )
    if unfilled:
        c.missing.append(f"{unfilled} ruang-sesi belum memiliki pengawas.")
    c.blocks += [
        TableBlock(
            ["No", "Hari/Tanggal", "Sesi", "Waktu", "Ruang", "Mapel", "Pengawas"],
            rows,
            ["center", "left", "center", "center", "center", "left", "left"],
            [0.4, 1.8, 0.7, 1.1, 0.7, 1.6, 2.6],
        ),
        _head_and_chair(d, sc, c),
    ]
    return c


def build_jadwal_kelas(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Jadwal Ujian per Kelas")
    if not _require_plan(d, c):
        return c
    classes = _classes_in_scope(d, sc)
    by_class: dict[str, set[str]] = {}
    for p in d.participants:
        by_class.setdefault(p.class_label, set()).add(p.id)
    for i, cls in enumerate(classes):
        if i:
            c.blocks.append(PageBreak())
        seen: dict[tuple[str, str], list[str]] = {}
        for st in d.sittings:
            if st.participant_id not in by_class.get(cls, set()):
                continue
            rs = d.room_session(st.room_session_id)
            if rs is None:
                continue
            room = d.room(rs.room_id)
            rooms = seen.setdefault((rs.session_id, st.subject), [])
            if room and room.code not in rooms:
                rooms.append(room.code)
        rows = []
        ordered = sorted(
            seen.items(),
            key=lambda kv: _session_sort(d.session(kv[0][0])) + (kv[0][1],),
        )
        for n, ((sid, subj), rooms) in enumerate(ordered, start=1):
            day, label, time = _session_cells(d.session(sid))
            rows.append([str(n), day, label, time, subj, ", ".join(sorted(rooms))])
        if not rows:
            c.missing.append(f"Kelas {cls}: belum ada jadwal duduk peserta.")
        c.blocks += [
            Heading(f"Kelas {cls}"),
            TableBlock(
                ["No", "Hari/Tanggal", "Sesi", "Waktu", "Mata Pelajaran", "Ruang"],
                rows,
                ["center", "left", "center", "center", "left", "center"],
                [0.4, 1.8, 0.8, 1.1, 1.8, 1.0],
            ),
        ]
    return c


def _session_sort(s: Session | None) -> tuple[str, str, int]:
    return (s.date, s.start, s.order) if s else ("", "", 0)


def build_jadwal_ruang(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Jadwal Ujian per Ruang")
    if not _require_plan(d, c):
        return c
    rooms = _rooms_in_scope(d, sc)
    for i, room in enumerate(rooms):
        if i:
            c.blocks.append(PageBreak())
        rows: list[list[str]] = []
        for rs in d.ordered_room_sessions():
            if rs.room_id != room.id:
                continue
            day, label, time = _session_cells(d.session(rs.session_id))
            staff = [
                (d.staff_member(x.staff_id) or Staff("", "", "—")).name
                for x in d.duties_for(rs.id)
            ]
            rows.append(
                [
                    str(len(rows) + 1),
                    day,
                    label,
                    time,
                    ", ".join(d.subjects_for(rs.id)) or "—",
                    str(len(d.sittings_for(rs.id))),
                    ", ".join(staff) or "Belum ditugaskan",
                ]
            )
        c.blocks += [
            Heading(f"Ruang {room.code} — {room.name}"),
            TableBlock(
                ["No", "Hari/Tanggal", "Sesi", "Waktu", "Mapel", "Peserta", "Pengawas"],
                rows,
                ["center", "left", "center", "center", "left", "center", "left"],
                [0.4, 1.8, 0.7, 1.1, 1.5, 0.7, 2.0],
                "Ruang ini tidak dipakai pada plan.",
            ),
        ]
    return c


def build_berita_acara(d: DocData, sc: Scope) -> DocContent:
    c = _base(d, "Berita Acara Pelaksanaan Ujian")
    if not _require_plan(d, c):
        return c
    items = _room_sessions_in_scope(d, sc)
    if not items:
        c.missing.append("Belum ada ruang-sesi pada plan.")
    for i, rs in enumerate(items):
        if i:
            c.blocks.append(PageBreak())
        s, room = d.session(rs.session_id), d.room(rs.room_id)
        day, label, time = _session_cells(s)
        subjects = ", ".join(d.subjects_for(rs.id)) or "—"
        sittings = d.sittings_for(rs.id)
        states = {x.id: d.attendance.get(x.id, "unrecorded") for x in sittings}
        present = sum(1 for v in states.values() if v in ("present", "late"))
        unrec = sum(1 for v in states.values() if v == "unrecorded")
        where = f"Ruang {room.code} ({room.name})" if room else "—"
        if unrec:
            c.missing.append(
                f"{where} {label}: {unrec} peserta belum dicatat kehadirannya."
            )
        absent_rows: list[list[str]] = []
        for x in sittings:
            st = states[x.id]
            if st in ("present", "late", "unrecorded"):
                continue
            p = d.participant(x.participant_id)
            absent_rows.append(
                [
                    str(len(absent_rows) + 1),
                    p.number if p and p.number else "—",
                    p.name if p else "—",
                    ATTENDANCE_LABELS.get(st, st),
                ]
            )
        notes = [x for x in d.incidents if x.room_session_id == rs.id]
        c.blocks += [
            Para(
                f"Pada hari ini {day}, {label} pukul {time}, telah diselenggarakan "
                f"{d.exam_title} mata pelajaran {subjects} di {where}.",
            ),
            KeyValues(
                [
                    ("Jumlah peserta seharusnya", str(len(sittings))),
                    ("Hadir", str(present)),
                    ("Tidak hadir", str(len(sittings) - present - unrec)),
                    ("Belum dicatat", str(unrec)),
                ]
            ),
            Heading("Peserta tidak hadir"),
            TableBlock(
                ["No", "No. Peserta", "Nama Peserta", "Keterangan"],
                absent_rows,
                ["center", "center", "left", "center"],
                [0.5, 1.6, 3.2, 1.2],
                "Nihil.",
            ),
            Heading("Catatan selama pelaksanaan"),
            TableBlock(
                ["No", "Jenis", "Catatan", "Tindak lanjut"],
                [
                    [str(n), x.type_label, x.note, x.resolution or "—"]
                    for n, x in enumerate(notes, start=1)
                ],
                ["center", "left", "left", "left"],
                [0.5, 1.0, 3.0, 2.0],
                "Ujian berjalan tertib, tidak ada kejadian khusus.",
            ),
        ]
        remark = d.remarks.get(rs.id, "").strip()
        if remark:
            c.blocks.append(Para(f"Keterangan: {remark}"))
        sig = _invigilator_signatures(d, rs, sc)
        if not sig.signers:
            c.missing.append(f"{where} {label}: pengawas belum ditugaskan.")
        c.blocks.append(sig)
    return c


# ----------------------------------------------------------------- registry


@dataclass(frozen=True)
class DocType:
    id: str
    code: str
    title: str
    category: str
    scope: ScopeKind
    formats: tuple[OutFormat, ...]
    numbered: bool
    builder: Callable[[DocData, Scope], DocContent]


CATALOG: dict[str, DocType] = {
    t.id: t
    for t in (
        DocType(
            "dct.surat_tugas_pengawas",
            "DCT-11",
            "Surat tugas mengawas",
            "Surat",
            "staff",
            ("pdf", "docx"),
            True,
            build_surat_tugas,
        ),
        DocType(
            "dct.nominasi_peserta",
            "DCT-20",
            "Daftar nominasi peserta",
            "Peserta",
            "class",
            ("pdf", "xlsx"),
            False,
            build_nominasi,
        ),
        DocType(
            "dct.kartu_peserta",
            "DCT-21",
            "Kartu peserta",
            "Peserta",
            "room",
            ("pdf",),
            False,
            build_kartu_peserta,
        ),
        DocType(
            "dct.daftar_ruang_peserta",
            "DCT-22",
            "Daftar ruang dan peserta",
            "Peserta",
            "room",
            ("pdf", "xlsx"),
            False,
            build_daftar_ruang,
        ),
        DocType(
            "dct.nomor_meja",
            "DCT-23",
            "Nomor meja",
            "Peserta",
            "room",
            ("pdf",),
            False,
            build_nomor_meja,
        ),
        DocType(
            "dct.daftar_hadir_peserta",
            "DCT-24",
            "Daftar hadir peserta",
            "Peserta",
            "room_session",
            ("pdf", "docx", "xlsx"),
            False,
            build_daftar_hadir,
        ),
        DocType(
            "dct.denah_duduk",
            "DCT-26",
            "Denah duduk",
            "Ruang",
            "room",
            ("pdf",),
            False,
            build_denah,
        ),
        DocType(
            "dct.label_ruangan",
            "DCT-28",
            "Label ruangan",
            "Ruang",
            "room",
            ("pdf",),
            False,
            build_label_ruangan,
        ),
        DocType(
            "dct.jadwal_ujian",
            "DCT-30",
            "Jadwal ujian",
            "Jadwal",
            "event",
            ("pdf", "xlsx"),
            False,
            build_jadwal_ujian,
        ),
        DocType(
            "dct.jadwal_pengawas",
            "DCT-31",
            "Jadwal pengawas",
            "Jadwal",
            "event",
            ("pdf", "xlsx"),
            False,
            build_jadwal_pengawas,
        ),
        DocType(
            "dct.jadwal_kelas",
            "DCT-32",
            "Jadwal per kelas",
            "Jadwal",
            "class",
            ("pdf", "xlsx"),
            False,
            build_jadwal_kelas,
        ),
        DocType(
            "dct.jadwal_ruang",
            "DCT-33",
            "Jadwal per ruang",
            "Jadwal",
            "room",
            ("pdf", "xlsx"),
            False,
            build_jadwal_ruang,
        ),
        DocType(
            "dct.jadwal_individu_pengawas",
            "DCT-34",
            "Jadwal individu pengawas",
            "Jadwal",
            "staff",
            ("pdf",),
            False,
            build_jadwal_individu,
        ),
        DocType(
            "dct.berita_acara",
            "DCT-35",
            "Berita acara",
            "Pelaksanaan",
            "room_session",
            ("pdf", "docx"),
            False,
            build_berita_acara,
        ),
    )
}


def get_doc_type(doc_id: str) -> DocType:
    t = CATALOG.get(doc_id)
    if t is None:
        raise ValidationError(f"Jenis dokumen '{doc_id}' tidak dikenal.")
    return t


def build_content(doc_id: str, data: DocData, raw_scope: dict[str, Any]) -> DocContent:
    return get_doc_type(doc_id).builder(data, parse_scope(raw_scope))


def scope_options(d: DocData) -> dict[str, list[dict[str, str]]]:
    """Selectable scope values for the catalog UI."""
    rs_opts = []
    for rs in d.ordered_room_sessions():
        s, room = d.session(rs.session_id), d.room(rs.room_id)
        rs_opts.append(
            {
                "id": rs.id,
                "label": (
                    f"{room.code if room else '?'} · {s.label if s else '?'} · "
                    f"{fmt_date(s.date) if s else ''}"
                ),
            }
        )
    on_duty = {x.staff_id for x in d.duties}
    return {
        "room": [
            {"id": r.id, "label": f"{r.code} — {r.name}"}
            for r in sorted(d.rooms, key=lambda r: r.code)
        ],
        "room_session": rs_opts,
        "staff": [
            {"id": s.id, "label": s.name}
            for s in sorted(d.staff, key=lambda s: s.name)
            if s.id in on_duty
        ],
        "class": [
            {"id": c, "label": c}
            for c in sorted({p.class_label for p in d.participants if p.class_label})
        ],
    }


def catalog_entries(d: DocData) -> list[dict[str, Any]]:
    """Catalog with readiness computed on the full (unfiltered) scope."""
    out = []
    for t in CATALOG.values():
        content = t.builder(d, Scope())
        out.append(
            {
                "id": t.id,
                "code": t.code,
                "title": t.title,
                "category": t.category,
                "scope": t.scope,
                "formats": list(t.formats),
                "numbered": t.numbered,
                "missing": content.missing,
                "ready": not content.missing,
            }
        )
    return out
