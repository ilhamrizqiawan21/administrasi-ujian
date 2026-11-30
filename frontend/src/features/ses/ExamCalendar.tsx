import { axisWindow, TimeAxis, type TimeBlock } from "../../components/shared/TimeAxis";
import { levelCategory } from "../evt/DashboardPage";
import type { PlanDetail, ScheduleConflict } from "./types";

const DAY_SHORT = ["Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"];
const MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];

export interface CalendarDay {
  date: string;
  blocks: TimeBlock[];
}

export interface CalendarModel {
  groups: string[];
  days: CalendarDay[];
  window: [number, number];
}

/** Day columns × group lanes from real sessions and placed papers. */
export function buildCalendar(
  detail: PlanDetail,
  conflicts: ScheduleConflict[] = []
): CalendarModel {
  const reqById = new Map(detail.requirements.map((r) => [r.id, r]));
  const groups = [...new Set(detail.requirements.map((r) => r.group_label))].sort();
  const conflictIds = new Set(conflicts.flatMap((c) => c.conflicting_ids));
  const dates = [...new Set(detail.sessions.map((s) => s.local_date))].sort();
  const days: CalendarDay[] = dates.map((date) => {
    const blocks: TimeBlock[] = [];
    for (const s of detail.sessions.filter((x) => x.local_date === date)) {
      const byKey = new Map<string, { rooms: Set<string>; locked: boolean; conflict: boolean }>();
      for (const p of detail.papers.filter((x) => x.session_id === s.id)) {
        const req = reqById.get(p.requirement_id);
        if (!req) continue;
        const key = `${req.group_label}|${req.subject_name}`;
        const cur = byKey.get(key) ?? { rooms: new Set<string>(), locked: false, conflict: false };
        cur.rooms.add(p.exam_room_id);
        cur.locked ||= p.locked;
        cur.conflict ||= conflictIds.has(p.id) || conflictIds.has(s.id);
        byKey.set(key, cur);
      }
      for (const [key, v] of byKey) {
        const [group, subject] = key.split("|");
        const lane = Math.max(0, groups.indexOf(group));
        blocks.push({
          id: `${s.id}-${key}`,
          lane,
          start: s.start_local,
          end: s.end_local,
          title: subject,
          sub: `${s.label} · ${v.rooms.size} ruang`,
          category: levelCategory(group, lane),
          locked: v.locked,
          conflict: v.conflict,
        });
      }
      if (byKey.size === 0) {
        blocks.push({
          id: s.id,
          lane: 0,
          start: s.start_local,
          end: s.end_local,
          title: `${s.label} · belum ada mapel`,
          conflict: conflictIds.has(s.id),
        });
      }
    }
    return { date, blocks };
  });
  return {
    groups: groups.length ? groups : ["Sesi"],
    days,
    window: axisWindow(days.flatMap((d) => d.blocks)),
  };
}

export function ExamCalendar({
  detail,
  conflicts,
  onSelect,
}: {
  detail: PlanDetail;
  conflicts: ScheduleConflict[];
  onSelect?: () => void;
}) {
  const model = buildCalendar(detail, conflicts);
  if (model.days.length === 0) {
    return <p className="uc-sub" style={{ padding: 16 }}>Belum ada sesi pada revisi ini.</p>;
  }
  return (
    <>
      <div className="uc-cal-wrap">
        <div
          className="uc-cal"
          style={{ ["--days" as string]: model.days.length }}
          role="group"
          aria-label="Kalender jadwal ujian"
        >
          <div className="uc-cal-corner" />
          {model.days.map((d) => {
            const [y, m, dd] = d.date.split("-").map(Number);
            const dt = new Date(y, m - 1, dd);
            return (
              <div key={`h-${d.date}`} className="uc-cal-dh">
                <b>{dd}</b>
                <small>
                  {DAY_SHORT[dt.getDay()]} · {MONTH_SHORT[m - 1]}
                </small>
              </div>
            );
          })}
          <div className="uc-cal-axis">
            <TimeAxis ariaLabel="Jam" lanes={[]} blocks={[]} window={model.window} />
          </div>
          {model.days.map((d) => (
            <div key={d.date} className="uc-cal-col">
              <TimeAxis
                ariaLabel={`Jadwal ${d.date}`}
                window={model.window}
                showAxis={false}
                lanes={model.groups.map((g, i) => (
                  <span
                    key={g}
                    className="uc-tagc"
                    style={{ ["--cat" as string]: `var(--chart-${levelCategory(g, i)})` }}
                  >
                    {g}
                  </span>
                ))}
                blocks={d.blocks.map((b) => ({ ...b, onClick: onSelect }))}
              />
            </div>
          ))}
        </div>
      </div>
      <div className="uc-cal-legend">
        <span>Garis putus merah: konflik jadwal</span>
        <span>Kotak kecil di pojok: mapel terkunci</span>
        <span>Warna jalur mengikuti jenjang</span>
      </div>
    </>
  );
}
