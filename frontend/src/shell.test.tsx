import { describe, expect, it } from "vitest";
import { buildTimeline, dateRange } from "./components/shared/EventStrip";
import { levelCategory } from "./features/evt/DashboardPage";
import { buildCalendar } from "./features/ses/ExamCalendar";
import { STAGES, normalizeRoute, resolvePage } from "./lib/navigation";

const exam = { starts_on: "2026-12-01", ends_on: "2026-12-07" };
const sessions = [
  { local_date: "2026-12-01", start_local: "07:30" },
  { local_date: "2026-12-01", start_local: "09:30" },
  { local_date: "2026-12-02", start_local: "07:30" },
  { local_date: "2026-12-07", start_local: "07:30" },
];

describe("Meja Panitia shell", () => {
  it("counts down before the exam and puts 'Hari ini' before the first day", () => {
    const t = buildTimeline(exam, sessions, "2026-11-30");
    expect(t.badge).toBe("H-1");
    expect(t.phase).toBe("before");
    expect(t.days.map((d) => `${d.day} ${d.weekday}`)).toEqual([
      "1 Sel",
      "2 Rab",
      "7 Sen",
    ]);
    expect(t.todayIndex).toBe(0);
    expect(t.next).toEqual({ date: "2026-12-01", time: "07.30" });
  });

  it("marks the current exam day instead of inserting a separate marker", () => {
    const t = buildTimeline(exam, sessions, "2026-12-02");
    expect(t.badge).toBe("Hari ke-2");
    expect(t.todayIndex).toBe(-1);
    expect(t.days.find((d) => d.isToday)?.date).toBe("2026-12-02");
    expect(t.days[0].isPast).toBe(true);
  });

  it("places 'Hari ini' between exam days on a day without sessions", () => {
    const t = buildTimeline(exam, sessions, "2026-12-04");
    expect(t.todayIndex).toBe(2);
    expect(t.next?.date).toBe("2026-12-07");
  });

  it("never invents exam days when no sessions are scheduled", () => {
    const t = buildTimeline(exam, [], "2026-11-20");
    expect(t.scheduleKnown).toBe(false);
    expect(t.days).toEqual([]);
    expect(t.next).toBeNull();
  });

  it("formats date ranges in Indonesian short form", () => {
    expect(dateRange("2026-11-30", "2026-12-08")).toBe("30 Nov – 8 Des 2026");
    expect(dateRange("2026-12-28", "2027-01-04")).toBe("28 Des 2026 – 4 Jan 2027");
  });

  it("reports finished events", () => {
    const t = buildTimeline(exam, sessions, "2026-12-10");
    expect(t.badge).toBe("Selesai");
    expect(t.todayIndex).toBe(-1);
  });

  it("maps every route to exactly one stage page", () => {
    const routes = STAGES.flatMap((s) => s.sections.flatMap((x) => x.pages.map((p) => p.route)));
    expect(new Set(routes).size).toBe(routes.length);
    expect(resolvePage("/seating").stage.number).toBe("03");
    expect(resolvePage("/master/guru").section).toBe("Master data");
    expect(normalizeRoute("/master")).toBe("/master/siswa");
    expect(resolvePage("/unknown").page.route).toBe("/");
    expect(resolvePage("/execution/presensi").stage.number).toBe("04");
    expect(resolvePage("/finance/honor").section).toBe("Anggaran");
    expect(resolvePage("/committee/rapat").page.title).toBe("Rapat & notulen");
  });

  it("maps jenjang labels to the design category colours", () => {
    expect(levelCategory("Kelas 7", 0)).toBe(6);
    expect(levelCategory("VIII", 0)).toBe(3);
    expect(levelCategory("Kelas IX", 0)).toBe(1);
    expect(levelCategory("Kelas 12 IPA", 0)).toBe(1);
    expect(levelCategory("Paket C", 0)).toBe(2);
  });

  it("builds calendar days from sessions with lock and conflict flags", () => {
    const req = (id: string, group: string, subject: string) => ({
      id, group_id: group, group_label: group, exam_subject_id: subject,
      subject_code: subject, subject_name: subject, duration_min: 90, mode: "paper",
    });
    const ses = (id: string, date: string) => ({
      id, plan_id: "p", label: "Sesi 1", local_date: date, starts_at: "", ends_at: "",
      start_local: "07:30", end_local: "09:00", sort_order: 1, mode: "paper" as const, revision: 1,
    });
    const model = buildCalendar(
      {
        plan: {} as never,
        session_overlaps: [],
        rooms: [],
        sessions: [ses("s1", "2026-12-02"), ses("s2", "2026-12-01")],
        requirements: [req("r1", "Kelas 7", "IPA"), req("r2", "Kelas 8", "IPS")],
        papers: [
          { id: "pa", room_session_id: "x", session_id: "s1", exam_room_id: "R1", requirement_id: "r1", group_id: "Kelas 7", locked: true },
          { id: "pb", room_session_id: "y", session_id: "s1", exam_room_id: "R2", requirement_id: "r1", group_id: "Kelas 7", locked: false },
        ],
      },
      [{ code: "X", message: "", conflicting_ids: ["pb"], resolution_path: "" }]
    );
    expect(model.days.map((d) => d.date)).toEqual(["2026-12-01", "2026-12-02"]);
    expect(model.groups).toEqual(["Kelas 7", "Kelas 8"]);
    expect(model.days[0].blocks[0].title).toBe("Sesi 1 · belum ada mapel");
    const ipa = model.days[1].blocks[0];
    expect(ipa).toMatchObject({ title: "IPA", lane: 0, locked: true, conflict: true, sub: "Sesi 1 · 2 ruang" });
    expect(model.window).toEqual([420, 540]);
  });
});
