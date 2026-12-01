import { describe, expect, it } from "vitest";
import { buildAgenda } from "./features/evt/DashboardPage";
import type { PlanDetail } from "./features/ses/types";

// Demo-like day: six classes, two subjects run in parallel per session.
function demoPlan(): PlanDetail {
  const groups = ["7A", "7B", "8A", "8B", "9A", "9B"];
  const subjects = ["Ilmu Pengetahuan Alam", "Bahasa Inggris", "Bahasa Indonesia"];
  const requirements = groups.flatMap((g) =>
    subjects.map((sub) => ({ id: `${g}-${sub}`, group_label: g, subject_name: sub })),
  );
  const sessions = [
    { id: "s1", label: "Sesi 1", local_date: "2026-12-01", start_local: "07:30", end_local: "09:00" },
    { id: "s2", label: "Sesi 2", local_date: "2026-12-01", start_local: "09:30", end_local: "11:00" },
  ];
  const papers = [
    ...["7A", "7B", "8A"].map((g, i) => ({ session_id: "s1", requirement_id: `${g}-Ilmu Pengetahuan Alam`, exam_room_id: `r${i}` })),
    ...["8B", "9A", "9B"].map((g, i) => ({ session_id: "s1", requirement_id: `${g}-Bahasa Inggris`, exam_room_id: `r${i + 3}` })),
    ...["8B", "9A", "9B"].map((g, i) => ({ session_id: "s2", requirement_id: `${g}-Bahasa Indonesia`, exam_room_id: `r${i}` })),
  ];
  return { sessions, requirements, papers } as unknown as PlanDetail;
}

describe("dashboard agenda", () => {
  it("merges classes sharing a subject and only splits lanes for overlaps", () => {
    const agenda = buildAgenda(demoPlan(), "2026-12-01");
    expect(agenda).not.toBeNull();
    if (!agenda) return;
    // 6 classes but only 2 parallel subjects -> 2 lanes, not 6
    expect(agenda.laneCount).toBe(2);
    expect(agenda.blocks).toHaveLength(3);
    const ipa = agenda.blocks.find((b) => b.title === "Ilmu Pengetahuan Alam");
    expect(ipa?.sub).toBe("7A, 7B, 8A · 3 ruang");
    expect(ipa?.accent).toBe(true); // mixed grades -> primary, no category
    expect(ipa?.category).toBeUndefined();
    const bin = agenda.blocks.find((b) => b.title === "Bahasa Indonesia");
    expect(bin?.lane).toBe(0); // later session reuses the first lane
    const lanesS1 = agenda.blocks
      .filter((b) => b.start === "07:30")
      .map((b) => b.lane)
      .sort();
    expect(lanesS1).toEqual([0, 1]);
  });
});
