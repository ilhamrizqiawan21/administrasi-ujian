import "@testing-library/jest-dom/vitest";
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { ToastProvider } from "./components/ui/Feedback";
import { DocumentCenterPage } from "./features/doc/DocumentCenterPage";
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

describe("DOC-01..DOC-09 Document Center UI", () => {
  it("renders the document shelf from doc.catalog and keeps the run history", async () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <DocumentCenterPage institutionId="inst-mock-1" activeExam={MOCK_EXAM} />
        </ToastProvider>
      </ThemeProvider>
    );

    const shelf = await screen.findByLabelText("Rak dokumen");
    expect(within(shelf).getByText("Kartu peserta")).toBeInTheDocument();
    expect(within(shelf).getAllByText("Siap")).toHaveLength(4);
    expect(within(shelf).getAllByText("1 data kurang")).toHaveLength(2);

    // category filter
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Kelompok dokumen" })).getByRole("button", {
        name: /^Jadwal/,
      })
    );
    expect(within(shelf).queryByText("Kartu peserta")).not.toBeInTheDocument();
    expect(within(shelf).getByText("Jadwal ujian")).toBeInTheDocument();

    // generate dialog lists missing data and offers only supported formats
    fireEvent.click(screen.getByRole("button", { name: "Buat Jadwal ujian" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("1 data belum lengkap")).toBeInTheDocument();
    const fmt = within(dialog).getByLabelText("Format") as HTMLSelectElement;
    expect([...fmt.options].map((o) => o.value)).toEqual(["pdf", "xlsx"]);

    // history view keeps reprint
    fireEvent.click(screen.getByRole("button", { name: "Riwayat" }));
    await waitFor(() => {
      expect(screen.getByLabelText("Riwayat Dokumen")).toBeInTheDocument();
    });
    expect(screen.getByText("001/UJN/2026")).toBeInTheDocument();
  });

  it("asks where to save after generating and from the history", async () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <DocumentCenterPage institutionId="inst-mock-1" activeExam={MOCK_EXAM} />
        </ToastProvider>
      </ThemeProvider>
    );
    const shelf = await screen.findByLabelText("Rak dokumen");
    fireEvent.click(within(shelf).getByRole("button", { name: "Buat Kartu peserta" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Buat pratinjau" }));
    // mock save dialog answers with a Documents path
    expect(
      await screen.findByText(/Pratinjau Kartu peserta disimpan ke C:.+Documents/)
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Riwayat" }));
    const history = await screen.findByLabelText("Riwayat Dokumen");
    fireEvent.click(within(history).getAllByRole("button", { name: "Simpan ke…" })[0]);
    await waitFor(() => {
      expect(screen.getAllByText(/disimpan ke C:/).length).toBeGreaterThanOrEqual(2);
    });
  });
});
