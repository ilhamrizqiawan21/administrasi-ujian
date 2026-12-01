import "@testing-library/jest-dom/vitest";
import { describe, expect, it } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { ToastProvider } from "./components/ui/Feedback";
import { AboutPage, renderTerms } from "./features/lic/AboutPage";
import { ThemeProvider } from "./lib/theme";

describe("LIC-01 AboutPage", () => {
  it("shows freeware status, version and the terms from app.legal", async () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <AboutPage
            info={{
              app_version: "0.1.0",
              bridge_version: "1",
              platform: "test",
              distribution: "freeware",
            }}
          />
        </ToastProvider>
      </ThemeProvider>,
    );

    expect(screen.getByText("Freeware")).toBeInTheDocument();
    expect(screen.getByText(/Versi 0\.1\.0/)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Gratis tanpa aktivasi.")).toBeInTheDocument();
    });
    expect(screen.getByText("1. Hak penggunaan")).toBeInTheDocument();
    expect(screen.getByText("Versi 1.0 · draf")).toBeInTheDocument();
  });
});

describe("LIC-01 renderTerms", () => {
  it("renders headings, ordered lists and paragraphs without injecting HTML", () => {
    const { container } = render(
      <div>
        {renderTerms(
          "# Judul\n\nParagraf <b>satu</b>\nlanjutan.\n\n## 2. Bagian\n\n1. Butir A\n2. Butir B\n",
        )}
      </div>,
    );
    expect(container.querySelector("h3")?.textContent).toBe("2. Bagian");
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("p")?.textContent).toBe(
      "Paragraf <b>satu</b> lanjutan.",
    );
    expect(container.querySelector("b")).toBeNull();
    expect(screen.queryByText("Judul")).toBeNull();
  });
});
