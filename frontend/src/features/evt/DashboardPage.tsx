import { useEffect, useState, type ReactNode } from "react";
import {
  CalendarClock,
  Check,
  DoorOpen,
  Files,
  ListChecks,
  ShieldCheck,
  Users,
} from "lucide-react";
import { Button } from "../../components/ui/Button";
import { LoadingSkeleton, StatePanel } from "../../components/ui/Feedback";
import { TimeAxis, toMinutes, type TimeBlock } from "../../components/shared/TimeAxis";
import { shortDate } from "../../components/shared/EventStrip";
import { invokeBridge } from "../../lib/bridge";
import type { DocCatalog } from "../doc/types";
import type { PlanDetail, PlanItem } from "../ses/types";
import type { ExamDashboardData, ExamItem } from "./types";

export interface DashboardPageProps {
  institutionId: string;
  activeExam: ExamItem | null;
  onNavigate: (route: string) => void;
  /** ISO date used as "today"; injectable for tests. */
  today?: string;
}

interface DashData {
  dash: ExamDashboardData;
  plan: PlanDetail | null;
  catalog: DocCatalog | null;
}

const DAY_LONG = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
const MONTH_LONG = [
  "Januari", "Februari", "Maret", "April", "Mei", "Juni",
  "Juli", "Agustus", "September", "Oktober", "November", "Desember",
];

export function longDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  return `${DAY_LONG[dt.getDay()]}, ${d} ${MONTH_LONG[m - 1]} ${y}`;
}

function localToday(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

async function loadAll(institutionId: string, exam: ExamItem): Promise<DashData> {
  const scope = { institution_id: institutionId, exam_id: exam.id };
  const [dash, plans, catalog] = await Promise.all([
    invokeBridge<ExamDashboardData>("evt.exams.dashboard", scope),
    invokeBridge<{ items: PlanItem[] }>("ses.plans.list", scope).catch(() => ({
      items: [] as PlanItem[],
    })),
    invokeBridge<DocCatalog>("doc.catalog", scope).catch(() => null),
  ]);
  const chosen =
    plans.items.find((p) => p.state === "published") ??
    [...plans.items].sort((a, b) => b.version - a.version)[0];
  const plan = chosen
    ? await invokeBridge<PlanDetail>("ses.plans.detail", {
        ...scope,
        plan_id: chosen.id,
      }).catch(() => null)
    : null;
  return { dash, plan, catalog };
}

interface BlockerItem {
  title: string;
  detail: string;
  route: string;
  action: string;
}

interface StageBlockers {
  number: string;
  label: string;
  ok: boolean;
  okText: string;
  items: BlockerItem[];
}

export function buildBlockers(data: DashData): StageBlockers[] {
  const { dash, plan, catalog } = data;
  const prep = dash.checklist
    .filter((c) => !c.done)
    .map((c) => ({ title: c.label, detail: c.detail, route: c.route, action: "Buka" }));
  const schedule: BlockerItem[] = [];
  if (!plan) {
    schedule.push({
      title: "Jadwal ujian belum dibuat",
      detail: "Buat plan dan sesi ujian.",
      route: "/timetable",
      action: "Buat jadwal",
    });
  } else {
    if (plan.sessions.length === 0) {
      schedule.push({
        title: "Belum ada sesi ujian",
        detail: `Plan v${plan.plan.version} masih kosong.`,
        route: "/timetable",
        action: "Tambah sesi",
      });
    }
    if (plan.plan.state !== "published") {
      schedule.push({
        title: `Jadwal v${plan.plan.version} belum diterbitkan`,
        detail: "Validasi lalu terbitkan agar dokumen memakai jadwal final.",
        route: "/timetable",
        action: "Tinjau",
      });
    }
  }
  const docs = (catalog?.types ?? [])
    .filter((t) => !t.ready)
    .map((t) => ({
      title: t.title,
      detail: t.missing[0] ?? "Data belum lengkap.",
      route: "/documents",
      action: "Lengkapi",
    }));
  return [
    {
      number: "02",
      label: "Persiapan",
      ok: prep.length === 0,
      okText: "Peserta, ruang, dan kebutuhan mapel lengkap",
      items: prep,
    },
    {
      number: "03",
      label: "Penjadwalan",
      ok: schedule.length === 0,
      okText: "Jadwal diterbitkan",
      items: schedule,
    },
    {
      number: "05",
      label: "Dokumen",
      ok: catalog !== null && docs.length === 0,
      okText: catalog ? "Semua dokumen P0 siap cetak" : "Katalog dokumen belum tersedia",
      items: docs,
    },
  ];
}

/** Category map (DESIGN_SYSTEM rule 11): VII ungu, VIII biru, IX teal.
    Other groups get remaining chart tokens; colour always paired with label. */
export function levelCategory(label: string, index: number): number {
  const l = ` ${label.toUpperCase()} `;
  if (/[^A-Z0-9](IX|9|XII|12|VI|6|III|3)[^A-Z0-9]/.test(l)) return 1;
  if (/[^A-Z0-9](VIII|8|XI|11|V|5|II|2)[^A-Z0-9]/.test(l)) return 3;
  if (/[^A-Z0-9](VII|7|X|10|IV|4|I|1)[^A-Z0-9]/.test(l)) return 6;
  return [2, 4, 5][index % 3];
}

/** Grade prefix of a class/group label ("8B" -> "8", "IX A" -> "IX"). */
function gradeOf(label: string): string {
  const m = label.trim().match(/^(\d+|[IVX]+)/i);
  return m ? m[1].toUpperCase() : label;
}

/**
 * Next exam day on or after today. Classes taking the same subject in the
 * same session share one card ("Matematika · 7A, 7B · 2 ruang"); cards only
 * sit side by side when their times overlap, so a day with many classes
 * stays readable in the narrow agenda column.
 */
export function buildAgenda(plan: PlanDetail | null, today: string) {
  if (!plan || plan.sessions.length === 0) return null;
  const dates = [...new Set(plan.sessions.map((s) => s.local_date))].sort();
  const day = dates.find((d) => d >= today);
  if (!day) return null;
  const sessions = plan.sessions
    .filter((s) => s.local_date === day)
    .sort((a, b) => a.start_local.localeCompare(b.start_local));
  const reqById = new Map(plan.requirements.map((r) => [r.id, r]));

  type Item = Omit<TimeBlock, "lane">;
  const items: Item[] = [];
  for (const s of sessions) {
    const bySubject = new Map<string, { groups: Set<string>; rooms: Set<string> }>();
    for (const p of plan.papers.filter((x) => x.session_id === s.id)) {
      const req = reqById.get(p.requirement_id);
      if (!req) continue;
      const entry = bySubject.get(req.subject_name) ?? {
        groups: new Set<string>(),
        rooms: new Set<string>(),
      };
      entry.groups.add(req.group_label);
      entry.rooms.add(p.exam_room_id);
      bySubject.set(req.subject_name, entry);
    }
    for (const [subject, { groups, rooms }] of [...bySubject].sort((a, b) =>
      a[0].localeCompare(b[0], "id"),
    )) {
      const labels = [...groups].sort((a, b) => a.localeCompare(b, "id", { numeric: true }));
      const grades = new Set(labels.map(gradeOf));
      items.push({
        id: `${s.id}-${subject}`,
        start: s.start_local,
        end: s.end_local,
        title: subject,
        sub: `${labels.join(", ")} · ${rooms.size} ruang`,
        // Category colour only when the card is a single grade (rule 11).
        category: grades.size === 1 ? levelCategory(labels[0], 0) : undefined,
        accent: grades.size > 1,
      });
    }
    if (bySubject.size === 0) {
      items.push({
        id: s.id,
        start: s.start_local,
        end: s.end_local,
        title: `${s.label} · mapel belum ditempatkan`,
      });
    }
  }

  // Interval packing: first lane whose previous card has ended.
  const laneEnds: number[] = [];
  const blocks: TimeBlock[] = items.map((it) => {
    const start = toMinutes(it.start);
    let lane = laneEnds.findIndex((end) => end <= start);
    if (lane === -1) {
      lane = laneEnds.length;
      laneEnds.push(0);
    }
    laneEnds[lane] = toMinutes(it.end);
    return { ...it, lane };
  });
  return { day, laneCount: Math.max(1, laneEnds.length), blocks };
}

function LedgerCell({
  cat,
  icon,
  label,
  value,
  suffix,
  foot,
  onClick,
}: {
  cat: number;
  icon: ReactNode;
  label: string;
  value: ReactNode;
  suffix?: string;
  foot: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      className="uc-lc"
      style={{ ["--cat" as string]: `var(--chart-${cat})` }}
      onClick={onClick}
    >
      <span className="uc-lc-h">
        {icon}
        {label}
      </span>
      <span className="uc-lc-v">
        {value}
        {suffix && <small>{suffix}</small>}
      </span>
      <span className="uc-lc-f">{foot}</span>
    </button>
  );
}

export function DashboardPage({
  institutionId,
  activeExam,
  onNavigate,
  today = localToday(),
}: DashboardPageProps) {
  const [data, setData] = useState<DashData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeExam) {
      setData(null);
      return;
    }
    let active = true;
    setData(null);
    setError(null);
    loadAll(institutionId, activeExam)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Gagal memuat ringkasan.");
      });
    return () => {
      active = false;
    };
  }, [institutionId, activeExam]);

  if (!activeExam) {
    return (
      <section className="uc-panel">
        <StatePanel
          kind="empty"
          title="Belum ada kegiatan ujian aktif"
          description="Buat kegiatan ujian untuk membekukan peserta dan ruang, lalu susun jadwal."
          actionLabel="Buka kegiatan ujian"
          onAction={() => onNavigate("/events")}
        />
      </section>
    );
  }

  if (error) {
    return (
      <section className="uc-panel" role="alert">
        <StatePanel kind="error" title="Ringkasan gagal dimuat" description={error} />
      </section>
    );
  }

  if (!data) {
    return (
      <section className="uc-panel" aria-busy="true">
        <div className="uc-panel-body">
          <LoadingSkeleton rows={4} />
        </div>
      </section>
    );
  }

  const { dash, plan, catalog } = data;
  const c = dash.counts;
  const examDays = plan ? new Set(plan.sessions.map((s) => s.local_date)).size : 0;
  const stages = buildBlockers(data);
  const pending = stages.reduce((n, s) => n + s.items.length, 0);
  const agenda = buildAgenda(plan, today);
  const docsReady = catalog ? catalog.types.filter((t) => t.ready).length : 0;
  const iconProps = { size: 16, strokeWidth: 1.75, "aria-hidden": true } as const;

  return (
    <>
      <div className={`uc-ledger${catalog ? " is-5" : " is-4"}`}>
        <LedgerCell
          cat={6}
          icon={<Users {...iconProps} />}
          label="Peserta"
          value={c.participants}
          foot={`${c.numbered_participants} bernomor · ${c.groups} kelompok`}
          onClick={() => onNavigate("/events")}
        />
        <LedgerCell
          cat={3}
          icon={<DoorOpen {...iconProps} />}
          label="Ruang"
          value={c.rooms}
          foot={`kapasitas ${c.total_capacity} kursi`}
          onClick={() => onNavigate("/seating")}
        />
        <LedgerCell
          cat={1}
          icon={<ShieldCheck {...iconProps} />}
          label="Pengawas"
          value={c.staff}
          foot="staf tersedia di kegiatan"
          onClick={() => onNavigate("/invigilation")}
        />
        <LedgerCell
          cat={3}
          icon={<CalendarClock {...iconProps} />}
          label="Sesi"
          value={plan?.sessions.length ?? 0}
          foot={plan ? `${examDays} hari ujian · plan v${plan.plan.version}` : "jadwal belum dibuat"}
          onClick={() => onNavigate("/timetable")}
        />
        {catalog && (
          <LedgerCell
            cat={4}
            icon={<Files {...iconProps} />}
            label="Dokumen"
            value={docsReady}
            suffix={`/${catalog.types.length}`}
            foot={`${catalog.types.length - docsReady} belum siap cetak`}
            onClick={() => onNavigate("/documents")}
          />
        )}
      </div>

      <div className="uc-cols">
        <section className="uc-panel" style={{ ["--cat" as string]: "var(--chart-5)" }}>
          <div className="uc-panel-head">
            <h2 className="uc-panel-title">
              <ListChecks size={18} strokeWidth={1.75} aria-hidden="true" />
              Penghalang kesiapan
            </h2>
            {pending > 0 ? (
              <span className="uc-badge is-warning">{pending} perlu tindakan</span>
            ) : (
              <span className="uc-badge is-success">Siap</span>
            )}
          </div>
          <div>
            {stages.map((st) => (
              <div key={st.number} className={`uc-bl-stage ${st.ok ? "is-ok" : "is-warn"}`}>
                <span className="uc-bl-sn" aria-hidden="true">
                  {st.ok ? <Check size={16} /> : st.number}
                </span>
                <div>
                  <div className="uc-bl-hd">
                    <b>{st.label}</b>
                    <span className="uc-bl-m">
                      {st.ok ? st.okText : `${st.items.length} hal`}
                    </span>
                  </div>
                  {st.items.map((it) => (
                    <div key={it.title} className="uc-bl-item">
                      <span className="uc-bl-t">
                        <b>{it.title}</b>
                        <small>{it.detail}</small>
                      </span>
                      <Button size="sm" onClick={() => onNavigate(it.route)}>
                        {it.action}
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="uc-panel" style={{ ["--cat" as string]: "var(--chart-3)" }}>
          <div className="uc-panel-head">
            <h2 className="uc-panel-title">
              <CalendarClock size={18} strokeWidth={1.75} aria-hidden="true" />
              {agenda
                ? `${agenda.day === today ? "Hari ini" : "Hari ujian berikutnya"} · ${longDate(agenda.day).split(",")[0]}, ${shortDate(agenda.day)}`
                : "Agenda ujian"}
            </h2>
            <Button size="sm" variant="neutral" onClick={() => onNavigate("/timetable")}>
              Jadwal lengkap
            </Button>
          </div>
          <div className="uc-panel-body">
            {agenda ? (
              <TimeAxis
                ariaLabel={`Agenda ${longDate(agenda.day)}`}
                lanes={Array.from({ length: agenda.laneCount }, () => null)}
                blocks={agenda.blocks.map((b) => ({ ...b, onClick: () => onNavigate("/timetable") }))}
              />
            ) : (
              <StatePanel
                kind="empty"
                title={plan ? "Tidak ada sesi mendatang" : "Jadwal belum dibuat"}
                description={
                  plan
                    ? "Semua sesi pada plan ini sudah lewat."
                    : "Agenda muncul setelah sesi ujian dibuat."
                }
              />
            )}
          </div>
        </section>
      </div>
    </>
  );
}
