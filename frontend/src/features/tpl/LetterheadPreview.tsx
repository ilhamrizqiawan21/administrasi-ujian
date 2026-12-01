import type { LetterheadItem } from "./types";

/** Paper preview of the active letterhead (real header lines only). */
export function LetterheadPreview({ letterhead }: { letterhead: LetterheadItem | null }) {
  const cfg = (letterhead?.config ?? {}) as {
    header_lines?: string[];
    alignment?: "left" | "center" | "right";
    line_style?: string;
    paper_size?: string;
  };
  const lines = (cfg.header_lines ?? []).filter((l) => l.trim());
  return (
    <section className="uc-panel" aria-label="Pratinjau kop surat">
      <div className="uc-panel-head">
        <h2>Pratinjau kop aktif</h2>
        {cfg.paper_size && <span className="uc-badge">{cfg.paper_size}</span>}
      </div>
      <div className="uc-paper-stage">
        {letterhead?.mode === "manual" && lines.length > 0 ? (
          <div className="uc-paper">
            <div
              className={`uc-paper-kop${cfg.line_style === "single" ? " is-single" : ""}`}
              style={{ textAlign: cfg.alignment ?? "center" }}
            >
              <b>{lines[0].toUpperCase()}</b>
              {lines.slice(1).map((l) => (
                <span key={l}>{l}</span>
              ))}
            </div>
            <div className="uc-paper-body" aria-hidden="true">
              <i className="h" />
              <i />
              <i />
              <i style={{ width: "80%" }} />
              <i className="tb" />
              <i />
              <i style={{ width: "60%" }} />
            </div>
          </div>
        ) : (
          <p className="uc-sub">
            {letterhead
              ? "Kop berupa gambar; pratinjau tersedia pada dokumen yang dibuat."
              : "Belum ada kop aktif. Dokumen memakai nama dan alamat lembaga."}
          </p>
        )}
      </div>
    </section>
  );
}
