"""Fill a separate DEMO workspace with complete fictional data (development only).

Usage:
    uv run python -m app.dev_seed                # default demo workspace
    uv run python -m app.dev_seed --reset        # wipe and rebuild it
    uv run python -m app.main --workspace <path> # open the app on it

Everything goes through the typed bridge (same validation as the UI). All
names and identifiers are fictional. Never point this at a real workspace:
the target folder must be empty or already marked as a demo workspace.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from backend.bridge.api import BridgeApi
from backend.core.app_shell import AppRuntime, bootstrap_runtime

DEMO_MARKER = ".demo-workspace"


def default_demo_root() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "UjianCerdas-Demo"


FIRST = [
    "Ahmad",
    "Siti",
    "Budi",
    "Dewi",
    "Rizky",
    "Nur",
    "Fajar",
    "Aisyah",
    "Dimas",
    "Putri",
    "Bayu",
    "Intan",
    "Galih",
    "Laras",
    "Hendra",
    "Maya",
    "Yusuf",
    "Rina",
    "Arif",
    "Salsa",
    "Teguh",
    "Wulan",
    "Ilham",
    "Citra",
]
LAST = [
    "Pratama",
    "Lestari",
    "Saputra",
    "Rahmawati",
    "Hidayat",
    "Kusuma",
    "Wibowo",
    "Anggraini",
    "Firmansyah",
    "Puspita",
    "Nugroho",
    "Maharani",
]
SUBJECTS = [
    ("PAI", "Pendidikan Agama Islam"),
    ("BIN", "Bahasa Indonesia"),
    ("MAT", "Matematika"),
    ("IPA", "Ilmu Pengetahuan Alam"),
    ("IPS", "Ilmu Pengetahuan Sosial"),
    ("BIG", "Bahasa Inggris"),
]
TEACHERS = [
    "Drs. Suharto",
    "Sri Wahyuni, S.Pd.",
    "Bambang Irawan, S.Pd.",
    "Endang Susilowati, S.Pd.",
    "Agus Salim, S.Ag.",
    "Ratna Sari, S.Pd.",
    "Hadi Purnomo, S.Pd.",
    "Yuliana, S.Pd.",
    "Mulyadi, S.Pd.",
    "Fitri Handayani, S.S.",
    "Joko Santoso, S.Pd.",
    "Nurhayati, S.Pd.I.",
    "Wahyu Hidayat, S.Kom.",
    "Kartini, S.Pd.",
    "Supriyadi, S.Pd.",
    "Desi Ratnasari, S.Pd.",
]
CLASSES_PER_LEVEL = 2
STUDENTS_PER_CLASS = 16
EXAM_DAYS = ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]
SLOTS = [("07:30", "09:00"), ("09:30", "11:00")]


class Seeder:
    def __init__(self, runtime: AppRuntime) -> None:
        self.api = BridgeApi(runtime=runtime)
        self.runtime = runtime
        self.warnings: list[str] = []

    def call(self, method: str, payload: dict[str, Any] | None = None) -> Any:
        res = self.api.invoke(
            {"request_id": f"seed-{method}", "method": method, "payload": payload or {}}
        )
        if not res["ok"]:
            err = res["error"]
            detail = err.get("field_errors") or ""
            raise RuntimeError(f"{method}: {err['code']} {err['message']} {detail}")
        return res["data"]

    def optional(self, label: str, fn: Any) -> Any:
        try:
            return fn()
        except Exception as exc:  # demo data: keep going, report at the end
            self.warnings.append(f"{label}: {exc}")
            print(f"  ! {label} dilewati: {exc}")
            return None


def seed(runtime: AppRuntime) -> Seeder:
    s = Seeder(runtime)
    print("Lembaga & master data...")
    inst = s.call(
        "cfg.first_run.setup",
        {
            "name": "SMP Negeri 7 Nusantara (Demo)",
            "short_name": "SMPN 7 Nusantara",
            "npsn": "20999907",
            "address": "Jl. Pendidikan No. 7, Kota Nusantara",
            "level_preset": "SMP/MTs",
            "academic_year_label": "2026/2027",
        },
    )["institution"]["id"]
    sc = {"institution_id": inst}
    year = s.call("cfg.years.list", sc)["items"][0]["id"]
    exam_type = s.call("cfg.exam_types.list", sc)["items"][0]["id"]
    levels = s.call("cfg.levels.list", sc)["items"]

    s.optional(
        "kop surat",
        lambda: s.call(
            "tpl.letterheads.save_manual",
            {
                **sc,
                "name": "Kop resmi",
                "header_lines": [
                    "PEMERINTAH KOTA NUSANTARA",
                    "DINAS PENDIDIKAN",
                    "SMP NEGERI 7 NUSANTARA",
                    "Jl. Pendidikan No. 7, Kota Nusantara · NPSN 20999907",
                ],
            },
        ),
    )

    subject_ids: dict[str, str] = {}
    for code, name in SUBJECTS:
        subject_ids[code] = s.call(
            "mst.subjects.save", {**sc, "code": code, "name": name}
        )["subject"]["id"]

    staff_ids: list[str] = []
    for i, name in enumerate(TEACHERS, start=1):
        staff_ids.append(
            s.call(
                "mst.staff.save",
                {
                    **sc,
                    "staff_code": f"G{i:02d}",
                    "nip": f"19800101200{i:03d}1{i % 2 + 1:03d}",
                    "full_name": name,
                    "role": "teacher",
                },
            )["staff"]["id"]
        )
    staff_ids.append(
        s.call(
            "mst.staff.save",
            {**sc, "staff_code": "TU01", "full_name": "Slamet Riyadi", "role": "tu"},
        )["staff"]["id"]
    )

    for r in range(1, 7):
        s.call(
            "mst.rooms.save",
            {
                **sc,
                "code": f"R{r:02d}",
                "name": f"Ruang {r:02d}",
                "capacity_limit": 20,
                "mode": "paper",
                "layout": {"rows": 4, "cols": 5},
            },
        )

    nis = 2026001
    class_ids: list[str] = []
    for li, level in enumerate(levels[:3]):
        grade = 7 + li
        for c in range(CLASSES_PER_LEVEL):
            cls = s.call(
                "mst.classes.save",
                {
                    **sc,
                    "year_id": year,
                    "level_id": level["id"],
                    "name": f"{grade}{'ABCD'[c]}",
                },
            )["class_item"]["id"]
            class_ids.append(cls)
            for k in range(STUDENTS_PER_CLASS):
                idx = nis - 2026001
                full = f"{FIRST[idx % len(FIRST)]} {LAST[(idx * 7 + k) % len(LAST)]}"
                st = s.call(
                    "mst.students.save",
                    {
                        **sc,
                        "nis": str(nis),
                        "nisn": f"00{nis}{k % 10}",
                        "full_name": full,
                        "gender": "L" if idx % 2 == 0 else "P",
                    },
                )["student"]["id"]
                s.call(
                    "mst.enrollments.save",
                    {**sc, "year_id": year, "student_id": st, "class_id": cls},
                )
                nis += 1

    codes = [c for c, _ in SUBJECTS]
    for ci, cls in enumerate(class_ids):
        for si, code in enumerate(codes):
            teacher = staff_ids[(si * 2 + ci // 3) % len(TEACHERS)]
            s.call(
                "mst.teaching_assignments.save",
                {
                    **sc,
                    "staff_id": teacher,
                    "class_id": cls,
                    "subject_id": subject_ids[code],
                },
            )

    print("Kegiatan ujian, jadwal, denah, pengawas...")
    exam = s.call(
        "evt.exams.create",
        {
            **sc,
            "year_id": year,
            "exam_type_id": exam_type,
            "title": "PAS Ganjil 2026/2027",
            "semester_label": "Ganjil",
            "starts_on": EXAM_DAYS[0],
            "ends_on": EXAM_DAYS[-1],
        },
    )["exam"]
    ex = {**sc, "exam_id": exam["id"]}
    s.call(
        "evt.numbering.generate",
        {**ex, "expected_revision": exam["revision"], "prefix": "PAS"},
    )

    plan = s.call("ses.plans.create", ex)["plan"]
    pl = {**ex, "plan_id": plan["id"]}
    n = 1
    for day in EXAM_DAYS:
        for start, end in SLOTS:
            s.call(
                "ses.sessions.save",
                {
                    **pl,
                    "label": f"Sesi {n}",
                    "local_date": day,
                    "start_local": start,
                    "end_local": end,
                    "sort_order": n,
                },
            )
            n += 1
    detail = s.call("ses.plans.detail", pl)
    require_solved(
        "jadwal",
        s.call(
            "ses.schedule.auto_generate",
            {
                **pl,
                "expected_revision": detail["plan"]["revision"],
                "time_limit_sec": 60,
            },
        ),
    )
    print("  denah duduk (solver bisa butuh ~2 menit)...")
    rom = s.call("rom.seating.detail", pl)
    require_solved(
        "denah",
        s.call(
            "rom.seating.solve",
            {**pl, "expected_revision": rom["plan_revision"], "time_limit_sec": 180},
        ),
    )
    sch = s.call("sch.invigilation.detail", pl)
    require_solved(
        "pengawas",
        s.call(
            "sch.invigilation.solve",
            {**pl, "expected_revision": sch["plan_revision"], "time_limit_sec": 60},
        ),
    )
    s.call("ses.plans.validate", pl)
    plan_now = s.call("ses.plans.detail", pl)["plan"]
    s.optional(
        "terbitkan jadwal",
        lambda: s.call(
            "ses.plans.publish", {**pl, "expected_revision": plan_now["revision"]}
        ),
    )

    for target in ("PREPARATION", "READY", "RUNNING"):
        current = next(
            e for e in s.call("evt.exams.list", sc)["items"] if e["id"] == exam["id"]
        )
        s.optional(
            f"status kegiatan {target}",
            lambda c=current, t=target: s.call(
                "evt.exams.transition",
                {**ex, "expected_revision": c["revision"], "target_state": t},
            ),
        )

    print("Kepanitiaan, tugas, ekspedisi...")
    com = s.call("com.detail", ex)
    persons = list(com["staff"])
    s.optional("struktur panitia", lambda: seed_committee(s, ex, persons))
    s.optional(
        "penanda tangan",
        lambda: [
            s.call("com.signatories.save", {**ex, **sig})
            for sig in (
                {
                    "role_key": "kepala_sekolah",
                    "role_label": "Kepala Sekolah",
                    "signer_name": "Drs. H. Mukhlis Hidayat, M.Pd.",
                    "signer_title": "Kepala Sekolah",
                    "signer_nip": "196805121993031004",
                    "sort_order": 1,
                },
                {
                    "role_key": "ketua_panitia",
                    "role_label": "Ketua Panitia",
                    "signer_name": TEACHERS[0],
                    "signer_title": "Ketua Panitia",
                    "sort_order": 2,
                },
            )
        ],
    )
    s.optional(
        "rapat",
        lambda: [
            s.call("com.meetings.save", {**ex, **m})
            for m in (
                {
                    "title": "Rapat persiapan PAS",
                    "meeting_date": "2026-11-20",
                    "start_time": "13:00",
                    "end_time": "14:30",
                    "location": "Ruang guru",
                    "agenda": "Pembagian tugas panitia dan jadwal ujian",
                    "minutes": "Panitia dibentuk; jadwal disepakati 1–4 Desember.",
                },
                {
                    "title": "Rapat evaluasi hari pertama",
                    "meeting_date": "2026-12-01",
                    "start_time": "12:00",
                    "end_time": "13:00",
                    "location": "Ruang kepala sekolah",
                    "agenda": "Evaluasi pelaksanaan hari pertama",
                },
            )
        ],
    )
    s.optional(
        "program kerja",
        lambda: s.call(
            "com.program.save",
            {
                **ex,
                "basis_text": (
                    "Kalender pendidikan 2026/2027 dan keputusan kepala sekolah."
                ),
                "milestones": [
                    {"label": "Pembentukan panitia", "target_date": "2026-11-10"},
                    {"label": "Naskah soal masuk", "target_date": "2026-11-25"},
                    {"label": "Pelaksanaan PAS", "target_date": "2026-12-01"},
                ],
            },
        ),
    )
    s.optional("tugas panitia", lambda: s.call("tsk.presets.apply", ex))
    s.optional(
        "matriks ekspedisi",
        lambda: s.call("exp.matrix.generate", {**ex, "due_date": "2026-11-25"}),
    )
    s.optional("jumlah cetak", lambda: s.call("exp.print.compute", pl))

    print("Anggaran...")
    s.optional("anggaran", lambda: seed_finance(s, ex))

    print("Hari-H (sesi pertama)...")
    s.optional("pelaksanaan", lambda: seed_operations(s, pl))

    print("Dokumen...")
    s.optional("dokumen", lambda: seed_documents(s, pl))

    s.optional(
        "LPJ",
        lambda: seed_lpj(s, ex),
    )
    return s


def require_solved(label: str, result: dict[str, Any]) -> None:
    """Solvers report infeasible/timeout as data, not as a bridge error."""
    if result.get("ok") is False:
        raise RuntimeError(
            f"Solver {label} gagal ({result.get('status')}): "
            f"{result.get('diagnostics')}"
        )


def seed_committee(
    s: Seeder, ex: dict[str, Any], persons: list[dict[str, Any]]
) -> None:
    roles = [
        ("Ketua Panitia", "Mengoordinasikan seluruh kegiatan"),
        ("Sekretaris", "Administrasi dan surat-menyurat"),
        ("Bendahara", "Pengelolaan anggaran"),
        ("Koordinator Soal", "Penerimaan dan penggandaan naskah"),
        ("Anggota", "Pengawasan dan pelaksanaan"),
    ]
    role_ids = []
    for i, (name, job) in enumerate(roles):
        role_ids.append(
            s.call(
                "com.roles.save",
                {**ex, "name": name, "jobdesc": job, "sort_order": i},
            )["id"]
        )
    for i, person in enumerate(persons[:8]):
        s.call(
            "com.members.assign",
            {
                **ex,
                "role_id": role_ids[min(i, len(role_ids) - 1)],
                "exam_person_id": person["id"],
                "appointed_on": "2026-11-10",
            },
        )


def seed_finance(s: Seeder, ex: dict[str, Any]) -> None:
    cats = {}
    for label in ("Honorarium", "Penggandaan soal", "ATK", "Konsumsi"):
        cats[label] = s.call("fin.categories.save", {**ex, "label": label})["id"]
    bv = s.call("fin.budget.create_version", ex)["id"]
    lines = [
        ("Honorarium", "Honor pengawas", "48", "sesi", 50000),
        ("Honorarium", "Honor panitia", "8", "orang", 150000),
        ("Penggandaan soal", "Fotokopi naskah", "110", "eks", 3500),
        ("ATK", "Map, amplop, label", "1", "paket", 450000),
        ("Konsumsi", "Snack pengawas", "48", "kotak", 15000),
    ]
    for cat, desc, qty, unit, rate in lines:
        s.call(
            "fin.budget.save_line",
            {
                **ex,
                "budget_version_id": bv,
                "category_id": cats[cat],
                "description": desc,
                "qty_decimal": qty,
                "unit": unit,
                "unit_rate_idr": rate,
            },
        )
    s.call("fin.budget.approve", {**ex, "budget_version_id": bv})
    entries = [
        ("Honorarium", "income", 6000000, "2026-11-15", "BOS-2026-11", "Dana BOS"),
        (
            "Penggandaan soal",
            "expense",
            385000,
            "2026-11-26",
            "NOTA-014",
            "Toko Cahaya",
        ),
        ("ATK", "expense", 420000, "2026-11-27", "NOTA-015", "Toko Cahaya"),
        ("Konsumsi", "expense", 360000, "2026-12-01", "NOTA-016", "Kantin Sekolah"),
    ]
    for cat, kind, amount, date, ref, payee in entries:
        entry = s.call(
            "fin.ledger.save",
            {
                **ex,
                "category_id": cats[cat],
                "kind": kind,
                "amount_idr": amount,
                "entry_date": date,
                "reference": ref,
                "payee": payee,
            },
        )["id"]
        s.call("fin.ledger.post", {**ex, "entry_id": entry})
    s.call(
        "fin.honor.save_rule",
        {
            **ex,
            "role_code": "invigilator",
            "unit_type": "session",
            "rate_idr": 50000,
            "effective_date": "2026-11-01",
        },
    )


def seed_operations(s: Seeder, pl: dict[str, Any]) -> None:
    ops = s.call("ops.detail", pl)
    exam_scope = {"institution_id": pl["institution_id"], "exam_id": pl["exam_id"]}
    # Day 1, first session: finished with attendance, minutes and one incident.
    todays = [rs for rs in ops["room_sessions"] if rs["session_label"] == "Sesi 1"]
    for i, rs in enumerate(todays):
        s.call(
            "ops.room_session.state",
            {
                **pl,
                "room_session_id": rs["room_session_id"],
                "actual_state": "finished",
            },
        )
        sittings = [st["sitting_id"] for st in rs.get("sittings", [])]
        if sittings:
            present = sittings[1:] if i == 0 else sittings
            s.call(
                "ops.students.attendance",
                {**exam_scope, "sitting_ids": present, "state": "present"},
            )
            if i == 0:
                s.call(
                    "ops.students.attendance",
                    {**exam_scope, "sitting_ids": sittings[:1], "state": "sick"},
                )
        s.call(
            "ops.reports.save",
            {
                **pl,
                "room_session_id": rs["room_session_id"],
                "remarks": "Ujian berjalan tertib.",
            },
        )
    if todays:
        s.call(
            "ops.incidents.record",
            {
                **exam_scope,
                "room_session_id": todays[0]["room_session_id"],
                "type_code": "late",
                "severity": "low",
                "note": "Satu peserta terlambat 10 menit karena hujan.",
                "resolution": "Diizinkan masuk, waktu tidak ditambah.",
            },
        )


def seed_documents(s: Seeder, pl: dict[str, Any]) -> None:
    for doc_type, fmt, final in (
        ("dct.jadwal_ujian", "pdf", True),
        ("dct.kartu_peserta", "pdf", False),
        ("dct.daftar_hadir_peserta", "pdf", False),
        ("dct.denah_duduk", "pdf", False),
        ("dct.jadwal_pengawas", "xlsx", False),
    ):
        s.optional(
            f"dokumen {doc_type}",
            lambda d=doc_type, f=fmt, fi=final: s.call(
                "doc.generate", {**pl, "doc_type": d, "format": f, "is_final": fi}
            ),
        )


def seed_lpj(s: Seeder, ex: dict[str, Any]) -> None:
    lpj = s.call("lpj.detail", ex)
    ver = lpj["active_version"]["id"]
    s.call(
        "lpj.sections.save",
        {
            **ex,
            "lpj_version_id": ver,
            "section_key": "intro",
            "narrative": (
                "Puji syukur atas terselenggaranya Penilaian Akhir Semester Ganjil "
                "2026/2027 di SMP Negeri 7 Nusantara. Laporan ini memuat ringkasan "
                "pelaksanaan, keuangan, dan evaluasi kegiatan."
            ),
        },
    )
    s.call(
        "lpj.evaluations.save",
        {
            **ex,
            "lpj_version_id": ver,
            "issue_title": "Peserta terlambat karena hujan",
            "resolution": "Diizinkan masuk tanpa tambahan waktu",
            "recommendation": "Siapkan jalur masuk tertutup saat musim hujan",
            "pic_name": TEACHERS[0],
        },
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Isi workspace DEMO dengan data fiktif."
    )
    parser.add_argument("--workspace", type=Path, default=default_demo_root())
    parser.add_argument(
        "--reset", action="store_true", help="Hapus workspace demo lalu buat ulang."
    )
    args = parser.parse_args(argv)
    root: Path = args.workspace.resolve()

    if root.exists() and any(root.iterdir()):
        if not (root / DEMO_MARKER).exists():
            print(
                f"Menolak: {root} berisi data dan bukan workspace demo.",
                file=sys.stderr,
            )
            return 2
        if not args.reset:
            print(
                f"Workspace demo sudah ada di {root}. "
                "Pakai --reset untuk membuat ulang."
            )
            return 1
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / DEMO_MARKER).write_text("Workspace data demo fiktif.\n", encoding="utf-8")

    runtime = bootstrap_runtime(workspace_root=root)
    try:
        result = seed(runtime)
    finally:
        runtime.shutdown()

    print(f"\nSelesai. Workspace demo: {root}")
    print(f"Dokumen hasil generate: {root / 'exports'}")
    if result.warnings:
        print(f"{len(result.warnings)} langkah opsional dilewati (lihat di atas).")
    print(f'Buka aplikasi: uv run python -m app.main --workspace "{root}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
