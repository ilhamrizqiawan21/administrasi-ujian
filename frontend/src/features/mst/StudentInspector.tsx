import { Pencil, Trash2 } from "lucide-react";
import { Button, IconButton } from "../../components/ui/Button";
import type { ExamParticipantItem } from "../evt/types";
import type { StudentItem } from "./types";

export interface StudentInspectorProps {
  student: StudentItem | null;
  className: string | null;
  examTitle: string | null;
  participant: ExamParticipantItem | null;
  onEdit: () => void;
  onDelete: () => void;
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join("");
}

/** Inspector for the selected student with the participant ticket (mockup). */
export function StudentInspector({
  student,
  className,
  examTitle,
  participant,
  onEdit,
  onDelete,
}: StudentInspectorProps) {
  if (!student) {
    return (
      <aside className="uc-panel uc-insp" aria-label="Detail siswa terpilih">
        <p className="uc-sub" style={{ padding: 16 }}>
          Pilih baris siswa untuk melihat detail dan tiket peserta.
        </p>
      </aside>
    );
  }
  return (
    <aside className="uc-panel uc-insp" aria-label="Detail siswa terpilih">
      <div className="uc-insp-h">
        <span className="uc-insp-av" aria-hidden="true">
          {initials(student.full_name)}
        </span>
        <div>
          <b>{student.full_name}</b>
          <span className="uc-sub">
            {className ?? "Belum ada kelas"} · NIS {student.nis ?? "—"}
          </span>
        </div>
      </div>
      {participant ? (
        <div className="uc-ticket" aria-label="Tiket peserta">
          <div className="uc-ticket-h">
            <span className="uc-sub">Nomor peserta</span>
            <b>{participant.participant_number ?? "Belum bernomor"}</b>
          </div>
          <div className="uc-ticket-b">
            <div>
              <small>Kelas</small>
              <b>{participant.class_label ?? "—"}</b>
            </div>
            <div>
              <small>Jenjang</small>
              <b>{participant.level_label ?? "—"}</b>
            </div>
            <div>
              <small>Status</small>
              <b>{participant.eligibility === "eligible" ? "Ikut" : "Tidak ikut"}</b>
            </div>
          </div>
        </div>
      ) : (
        <div style={{ padding: 16 }}>
          <span className="uc-badge">Tidak terdaftar di kegiatan aktif</span>
          {examTitle && (
            <p className="uc-sub" style={{ marginTop: 8 }}>
              Siswa tidak ada di snapshot peserta {examTitle}.
            </p>
          )}
        </div>
      )}
      <dl className="uc-kv">
        <dt>NISN</dt>
        <dd>{student.nisn ?? "—"}</dd>
        <dt>Jenis kelamin</dt>
        <dd>{student.gender === "P" ? "Perempuan" : student.gender === "L" ? "Laki-laki" : "—"}</dd>
        <dt>Status</dt>
        <dd>{student.active ? "Aktif" : "Nonaktif"}</dd>
      </dl>
      <div className="uc-insp-f">
        <IconButton
          label={`Hapus ${student.full_name}`}
          variant="destructive"
          icon={<Trash2 size={16} aria-hidden="true" />}
          onClick={onDelete}
        />
        <Button size="sm" variant="primary" onClick={onEdit}>
          <Pencil size={14} aria-hidden="true" />
          Ubah
        </Button>
      </div>
    </aside>
  );
}
