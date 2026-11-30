import "@testing-library/jest-dom/vitest";
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import { ToastProvider } from "./components/ui/Feedback";
import { SeatingPage } from "./features/rom/SeatingPage";
import { ThemeProvider } from "./lib/theme";

const MOCK_EXAM = {
  id: "exam-mock-1",
  institution_id: "inst-mock-1",
  year_id: "yr-1",
  exam_type_id: "et-1",
  title: "SAS Ganjil",
  semester_label: "Ganjil",
  mode: "paper" as const,
  starts_on: "2026-11-30",
  ends_on: "2026-12-08",
  state: "DRAFT" as const,
  snapshot_revision: 1,
  revision: 1,
  config: {},
};

describe("ROM-01..ROM-08 Seating & Denah UI", () => {
  it("renders empty state when no active exam is selected", () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <SeatingPage institutionId="inst-mock-1" activeExam={null} />
        </ToastProvider>
      </ThemeProvider>
    );
    expect(
      screen.getByText(/Pilih atau buat kegiatan ujian terlebih dahulu/i)
    ).toBeInTheDocument();
  });

  it("renders room list, room plan, diagnostics, and accessible seat table", async () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <SeatingPage institutionId="inst-mock-1" activeExam={MOCK_EXAM} />
        </ToastProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Denah R01 · Ruang 01/i)).toBeInTheDocument();
    });

    const plan = screen.getByRole("group", { name: "Meja peserta" });
    const desk = within(plan).getByRole("button", { name: /^Meja R1C1S1, akses khusus: Siswa Satu/ });
    expect(desk).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(desk);
    expect(desk).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(/Pilih kursi tujuan/)).toBeInTheDocument();
    fireEvent.click(desk);
    expect(desk).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByLabelText("Daftar Kursi Ruang")).toBeInTheDocument();
    expect(screen.getByText("Siswa Satu (001)")).toBeInTheDocument();
    expect(screen.getByText(/Alokasi Otomatis/)).toBeInTheDocument();

    // Open layout editor modal (ROM-01)
    fireEvent.click(screen.getByRole("button", { name: /Atur Grid/i }));
    expect(screen.getByText(/Atur Tata Letak R01/i)).toBeInTheDocument();
  });
});
