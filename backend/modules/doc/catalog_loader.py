"""Load ``DocData`` for the DCT catalog from the exam workspace database.

Read-only: runs inside the caller's session/transaction and never writes.
Confidential incident notes are masked unless explicitly requested.
"""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from backend.core.errors import NotFoundError
from backend.core.paths import WorkspacePaths
from backend.modules.cfg.models import Institution
from backend.modules.cfg.repository import CfgRepository
from backend.modules.com.repository import ComRepository
from backend.modules.doc.catalog import (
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
)
from backend.modules.doc.catalog import Session as DocSession
from backend.modules.doc.content import Letterhead
from backend.modules.evt.models import Exam
from backend.modules.evt.repository import EvtRepository
from backend.modules.mst.schemas import RoomLayoutConfig
from backend.modules.ops.repository import OpsRepository
from backend.modules.rom.repository import RomRepository
from backend.modules.sch.repository import SchRepository
from backend.modules.ses.repository import SesRepository
from backend.modules.tpl.repository import TplRepository

INCIDENT_LABELS = {
    "late": "Keterlambatan",
    "violation": "Pelanggaran",
    "technical": "Kendala teknis",
    "other": "Lainnya",
}
CONFIDENTIAL_MASK = "[Catatan rahasia disembunyikan]"


def _letterhead(
    session: Session, paths: WorkspacePaths, inst: Institution
) -> Letterhead:
    logo_path: str | None = None
    if inst.logo_asset_id:
        asset = CfgRepository().get_asset(session, inst.id, inst.logo_asset_id)
        if asset is not None:
            candidate = paths.assets_dir / asset.relative_path
            logo_path = str(candidate) if candidate.is_file() else None
    manual = [
        lh
        for lh in TplRepository().list_letterheads(session, inst.id)
        if lh.active and lh.mode == "manual"
    ]
    if manual:
        latest = max(manual, key=lambda lh: lh.version)
        lines = [
            str(x).strip()
            for x in json.loads(latest.config_json).get("header_lines", [])
            if str(x).strip()
        ]
        if lines:
            return Letterhead(
                name=lines[0],
                address=lines[1] if len(lines) > 1 else "",
                identity=" · ".join(lines[2:]),
                logo_path=logo_path,
            )
    ids = [
        f"NPSN {inst.npsn}" if inst.npsn else "",
        f"NSM {inst.nsm}" if inst.nsm else "",
    ]
    return Letterhead(
        name=inst.name,
        address=inst.address or "",
        identity=" · ".join(x for x in ids if x),
        logo_path=logo_path,
    )


def load_doc_data(
    session: Session,
    paths: WorkspacePaths,
    inst: Institution,
    exam: Exam,
    plan_id: str | None,
    *,
    include_confidential: bool = False,
) -> DocData:
    cfg, evt, ses = CfgRepository(), EvtRepository(), SesRepository()
    rom, sch, ops, com = (
        RomRepository(),
        SchRepository(),
        OpsRepository(),
        ComRepository(),
    )

    exam_type = cfg.get_exam_type(session, inst.id, exam.exam_type_id)
    year = cfg.get_year(session, inst.id, exam.year_id)
    people = {p.id: p for p in evt.list_people(session, exam.id)}

    participants: list[Participant] = []
    for pt in evt.list_participants(session, exam.id):
        person = people.get(pt.exam_person_id)
        if pt.eligibility != "eligible" or person is None:
            continue
        participants.append(
            Participant(
                id=pt.id,
                number=(pt.participant_number or "").strip(),
                code=person.code,
                name=person.display_name,
                class_label=person.class_label or "",
            )
        )

    rooms = []
    for rm in evt.list_rooms(session, exam.id):
        layout = RoomLayoutConfig.model_validate_json(rm.layout_json)
        rooms.append(
            Room(
                id=rm.id,
                code=rm.code,
                name=rm.name,
                capacity=rm.capacity_limit,
                rows=layout.rows,
                cols=layout.cols,
                board_position=layout.board_position,
            )
        )

    data = DocData(
        letterhead=_letterhead(session, paths, inst),
        exam_title=exam.title,
        exam_type_label=exam_type.label if exam_type else "",
        semester_label=exam.semester_label,
        year_label=year.label if year else "",
        starts_on=exam.starts_on,
        ends_on=exam.ends_on,
        participants=participants,
        rooms=rooms,
        staff=[
            Staff(id=p.id, code=p.code, name=p.display_name)
            for p in people.values()
            if p.kind == "staff"
        ],
    )
    data.signatories = [
        SignatoryInfo(
            role_key=s.role_key,
            role_label=s.role_label,
            name=s.signer_name,
            title=s.signer_title,
            nip=s.signer_nip,
            sort_order=s.sort_order,
        )
        for s in com.list_signatories(session, exam.id)
    ]

    pid = plan_id or exam.active_plan_id
    if pid is None:
        return data
    plan = ses.get_plan(session, exam.id, pid)
    if plan is None:
        raise NotFoundError("Plan jadwal tidak ditemukan untuk kegiatan ini.")
    data.plan_version = plan.version

    data.sessions = [
        DocSession(
            id=s.id,
            label=s.label,
            date=s.local_date,
            start=s.start_local,
            end=s.end_local,
            order=s.sort_order,
        )
        for s in ses.list_sessions(session, plan.id)
    ]
    data.room_sessions = [
        RoomSession(id=r.id, session_id=r.session_id, room_id=r.exam_room_id)
        for r in ses.list_room_sessions(session, plan.id)
    ]

    subjects = {s.id: s.name for s in evt.list_subjects(session, exam.id)}
    groups = {g.id: g.label for g in evt.list_groups(session, exam.id)}
    req_subject: dict[str, str] = {}
    for gid in groups:
        for req in evt.list_requirements(session, gid):
            req_subject[req.id] = subjects.get(req.exam_subject_id, "—")
    data.papers = [
        Paper(
            room_session_id=p.room_session_id,
            subject=req_subject.get(p.requirement_id, "—"),
            group=groups.get(p.group_id, "—"),
        )
        for p in ses.list_room_papers_for_plan(session, plan.id)
    ]

    data.seats = [
        Seat(
            id=s.id,
            room_id=s.exam_room_id,
            code=s.seat_code,
            row=s.desk_row,
            col=s.desk_col,
            index=s.seat_index,
            enabled=bool(s.enabled),
        )
        for s in rom.list_seats(session, plan.id)
    ]
    data.seat_assignments = [
        SeatAssignment(
            participant_id=a.participant_id, room_id=a.exam_room_id, seat_id=a.seat_id
        )
        for a in rom.list_plan_assignments(session, plan.id)
    ]
    data.sittings = [
        Sitting(
            id=s.id,
            room_session_id=s.room_session_id,
            participant_id=s.participant_id,
            seat_id=s.seat_id,
            subject=req_subject.get(s.requirement_id, "—"),
        )
        for s in rom.list_sittings(session, plan.id)
    ]

    slots = {s.id: s for s in sch.list_slots(session, plan.id)}
    data.duties = [
        Duty(
            room_session_id=slots[i.slot_id].room_session_id,
            role_code=slots[i.slot_id].role_code,
            staff_id=i.exam_person_id,
        )
        for i in sch.list_invigilations(session, plan.id)
        if i.slot_id in slots
    ]

    rs_ids = {r.id for r in data.room_sessions}
    sitting_ids = {s.id for s in data.sittings}
    data.attendance = {
        a.sitting_id: a.state
        for a in ops.list_participant_attendance(session, exam.id)
        if a.sitting_id in sitting_ids
    }
    data.remarks = {
        r.room_session_id: r.remarks
        for r in ops.list_session_reports(session, exam.id)
        if r.room_session_id in rs_ids
    }
    data.incidents = [
        IncidentNote(
            room_session_id=x.room_session_id,
            type_label=INCIDENT_LABELS.get(x.type_code, x.type_code),
            note=x.note
            if include_confidential or not x.confidential
            else CONFIDENTIAL_MASK,
            resolution=x.resolution,
        )
        for x in ops.list_incidents(session, exam.id)
        if x.room_session_id in rs_ids
    ]
    return data
