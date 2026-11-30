import { describe, expect, it } from "vitest";
import { buildTimeline, dateRange } from "./components/shared/EventStrip";
import { levelCategory } from "./features/evt/DashboardPage";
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
  });

  it("maps jenjang labels to the design category colours", () => {
    expect(levelCategory("Kelas 7", 0)).toBe(6);
    expect(levelCategory("VIII", 0)).toBe(3);
    expect(levelCategory("Kelas IX", 0)).toBe(1);
    expect(levelCategory("Kelas 12 IPA", 0)).toBe(1);
    expect(levelCategory("Paket C", 0)).toBe(2);
  });
});
