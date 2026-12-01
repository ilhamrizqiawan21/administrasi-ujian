import "@testing-library/jest-dom/vitest";
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { ToastProvider } from "./components/ui/Feedback";
import { MasterDataPage } from "./features/mst/MasterDataPage";
import { ThemeProvider } from "./lib/theme";

describe("MST-01..MST-08 Master Data UI", () => {
  it("renders students with leading zeros and switches tabs", async () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <MasterDataPage institutionId="inst-mock-1" />
        </ToastProvider>
      </ThemeProvider>
    );

    expect(await screen.findByText("0001")).toBeInTheDocument();
    expect(screen.getAllByText("Nabila Putri").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("tab", { name: /Staf & Guru/ }));
    expect(await screen.findByText("Ahmad Fauzi")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Kualitas Data/ }));
    expect(
      await screen.findByText("Tidak ada temuan kualitas data")
    ).toBeInTheDocument();
  });

  it("shows the inspector with the participant ticket for the selected student", async () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <MasterDataPage
            institutionId="inst-mock-1"
            tab="students"
            activeExam={{
              id: "exam-mock-1",
              institution_id: "inst-mock-1",
              year_id: "yr-1",
              exam_type_id: "et-1",
              title: "SAS Ganjil",
              semester_label: "Ganjil",
              mode: "paper",
              starts_on: "2026-11-30",
              ends_on: "2026-12-08",
              state: "PREPARATION",
              config: {},
              revision: 1,
            }}
          />
        </ToastProvider>
      </ThemeProvider>
    );
    const insp = await screen.findByRole("complementary", { name: "Detail siswa terpilih" });
    expect(within(insp).getByText("Nabila Putri")).toBeInTheDocument();
    expect(await within(insp).findByText("SAS-07-001")).toBeInTheDocument();
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
    const row = screen.getAllByRole("row").find((r) => r.textContent?.includes("0001"));
    expect(row).toHaveAttribute("aria-selected", "true");
  });
});
