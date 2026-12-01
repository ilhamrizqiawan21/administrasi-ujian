import { useEffect, useState, type ReactElement } from "react";
import type { ExamItem } from "../../features/evt/types";
import type { PlanDetail, PlanItem, SessionItem } from "../../features/ses/types";
import { invokeBridge } from "../../lib/bridge";

const DAY_SHORT = ["Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"];
const MONTH_SHORT = [
  "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
  "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
];

function parseDate(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}

function dayDiff(from: string, to: string): number {
  return Math.round((parseDate(to).getTime() - parseDate(from).getTime()) / 86400000);
}

export function shortDate(iso: string): string {
  const d = parseDate(iso);
  return `${d.getDate()} ${MONTH_SHORT[d.getMonth()]}`;
}

/** ``2026-11-30``..``2026-12-08`` -> ``30 Nov – 8 Des 2026`` */
export function dateRange(start: string, end: string): string {
  const ys = start.slice(0, 4);
  const ye = end.slice(0, 4);
  return ys === ye
    ? `${shortDate(start)} – ${shortDate(end)} ${ye}`
    : `${shortDate(start)} ${ys} – ${shortDate(end)} ${ye}`;
}

export interface TimelineDay {
  date: string;
  day: number;
  weekday: string;
  isToday: boolean;
  isPast: boolean;
}

export interface Timeline {
  badge: string;
  phase: "before" | "during" | "after";
  days: TimelineDay[];
  todayIndex: number; // insert "Hari ini" before days[todayIndex]; -1 = not shown
  next: { date: string; time: string } | null;
  scheduleKnown: boolean;
}

/** Pure timeline model; exam days come from real session dates, never guessed. */
export function buildTimeline(
  exam: Pick<ExamItem, "starts_on" | "ends_on">,
  sessions: Pick<SessionItem, "local_date" | "start_local">[],
  today: string
): Timeline {
  const dates = [...new Set(sessions.map((s) => s.local_date))].sort();
  const days: TimelineDay[] = dates.map((date) => {
    const d = parseDate(date);
    return {
      date,
      day: d.getDate(),
      weekday: DAY_SHORT[d.getDay()],
      isToday: date === today,
      isPast: date < today,
    };
  });
  const toStart = dayDiff(today, exam.starts_on);
  const phase = toStart > 0 ? "before" : today > exam.ends_on ? "after" : "during";
  let badge: string;
  if (phase === "before") badge = `H-${toStart}`;
  else if (phase === "after") badge = "Selesai";
  else badge = `Hari ke-${dayDiff(exam.starts_on, today) + 1}`;

  const firstFuture = days.findIndex((d) => d.date >= today);
  let todayIndex = -1;
  if (phase !== "after" && !days.some((d) => d.isToday)) {
    todayIndex = firstFuture === -1 ? days.length : firstFuture;
  }

  const upcoming = sessions
    .filter((s) => s.local_date >= today)
    .sort((a, b) =>
      `${a.local_date}${a.start_local}`.localeCompare(`${b.local_date}${b.start_local}`)
    )[0];

  return {
    badge,
    phase,
    days,
    todayIndex,
    next: upcoming
      ? { date: upcoming.local_date, time: upcoming.start_local.replace(":", ".") }
      : null,
    scheduleKnown: days.length > 0,
  };
}

/** One-line phase sentence for page descriptions. */
export function examPhaseText(
  exam: Pick<ExamItem, "title" | "starts_on" | "ends_on">,
  today: string
): string {
  const toStart = dayDiff(today, exam.starts_on);
  if (toStart > 0) {
    return `${toStart} hari sebelum ${exam.title}. Selesaikan penghalang di bawah sebelum sesi pertama.`;
  }
  if (today > exam.ends_on) return `${exam.title} telah selesai.`;
  return `Hari ke-${dayDiff(exam.starts_on, today) + 1} ${exam.title}.`;
}

export function localToday(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function useExamSessions(institutionId: string, exam: ExamItem | null) {
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  useEffect(() => {
    if (!exam || !institutionId) {
      setSessions([]);
      return;
    }
    let active = true;
    (async () => {
      const plans = await invokeBridge<{ items: PlanItem[] }>("ses.plans.list", {
        institution_id: institutionId,
        exam_id: exam.id,
      });
      const plan =
        plans.items.find((p) => p.state === "published") ??
        [...plans.items].sort((a, b) => b.version - a.version)[0];
      if (!plan) return [];
      const detail = await invokeBridge<PlanDetail>("ses.plans.detail", {
        institution_id: institutionId,
        exam_id: exam.id,
        plan_id: plan.id,
      });
      return detail.sessions;
    })()
      .then((items) => {
        if (active) setSessions(items ?? []);
      })
      .catch(() => {
        if (active) setSessions([]);
      });
    return () => {
      active = false;
    };
  }, [institutionId, exam]);
  return sessions;
}

export interface EventStripProps {
  institutionId: string;
  exam: ExamItem | null;
}

export function EventStrip({ institutionId, exam }: EventStripProps) {
  const sessions = useExamSessions(institutionId, exam);
  if (!exam) {
    return (
      <div className="uc-strip" aria-label="Linimasa kegiatan">
        <span className="uc-strip-next">Belum ada kegiatan ujian aktif.</span>
      </div>
    );
  }
  const today = localToday();
  const t = buildTimeline(exam, sessions, today);
  const todayMarker = (
    <span key="today" className="uc-strip-today">
      Hari ini
    </span>
  );
  const items: ReactElement[] = [];
  t.days.forEach((d, i) => {
    if (i === t.todayIndex) items.push(todayMarker);
    items.push(
      <span
        key={d.date}
        className={`uc-strip-seg is-day${d.isPast ? " is-done" : ""}${d.isToday ? " is-current" : ""}`}
        aria-current={d.isToday ? "date" : undefined}
      >
        <b>{d.day}</b>
        {d.weekday}
      </span>
    );
  });
  if (t.todayIndex >= t.days.length && t.days.length > 0) items.push(todayMarker);

  return (
    <div className="uc-strip" aria-label="Linimasa kegiatan">
      <div className="uc-strip-badge">
        <b>{t.badge}</b>
        <span>{exam.title}</span>
      </div>
      <div className="uc-strip-track">
        <span className={`uc-strip-seg${t.phase !== "before" ? " is-done" : ""}`}>
          Persiapan · s.d. {shortDate(exam.starts_on)}
        </span>
        {t.scheduleKnown ? (
          items
        ) : (
          <>
            {t.phase === "before" && todayMarker}
            <span className="uc-strip-seg is-day is-empty">
              {shortDate(exam.starts_on)} – {shortDate(exam.ends_on)} · jadwal sesi belum dibuat
            </span>
          </>
        )}
      </div>
      {t.next && (
        <span className="uc-strip-next">
          Sesi berikutnya{" "}
          <b>
            {t.next.date === today ? "hari ini" : shortDate(t.next.date)} {t.next.time}
          </b>
        </span>
      )}
    </div>
  );
}
