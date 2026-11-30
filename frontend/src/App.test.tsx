import "@testing-library/jest-dom/vitest";
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { App } from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { ToastProvider } from "./components/ui/Feedback";
import { ThemeProvider } from "./lib/theme";

function Boom(): never {
  throw new Error("Simulated render crash");
}

function renderWithProviders() {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <App />
      </ToastProvider>
    </ThemeProvider>
  );
}

describe("FND-09 Frontend bootstrap", () => {
  it("renders ErrorBoundary fallback when child throws", () => {
    render(
      <ErrorBoundary>
        <Boom />
      </ErrorBoundary>
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Simulated render crash"
    );
  });

  it("navigates via hash routes between Dashboard and Diagnostik", async () => {
    renderWithProviders();
    expect(await screen.findByText(/Kesiapan Pelaksanaan/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sistem" }));
    expect(window.location.hash).toBe("#/pengaturan");
    fireEvent.click(await screen.findByRole("button", { name: "Diagnostik" }));
    expect(window.location.hash).toBe("#/diagnostik");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Diagnostik runtime" })
    ).toBeInTheDocument();
  });

  it("shows six numbered stages and route-driven master data pages", async () => {
    window.location.hash = "#/";
    renderWithProviders();
    await screen.findByText(/Kesiapan Pelaksanaan/);
    const rail = screen.getByRole("navigation", { name: "Tahap kegiatan" });
    for (const label of ["Ringkasan", "Persiapan", "Jadwal", "Hari-H", "Dokumen", "Laporan"]) {
      expect(
        within(rail).getByRole("button", { name: new RegExp(label) })
      ).toBeInTheDocument();
    }
    window.location.hash = "#/master";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Siswa" })
    ).toBeInTheDocument();
    const pane = screen.getByRole("navigation", { name: "Halaman Persiapan" });
    expect(within(pane).getByRole("button", { name: "Siswa" })).toHaveAttribute(
      "aria-current",
      "page"
    );
    window.location.hash = "#/";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
});
