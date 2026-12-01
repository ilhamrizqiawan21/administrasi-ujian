import { useCallback, useEffect, useMemo, useState } from "react";
import { Download, Eye, FolderOpen, RefreshCw } from "lucide-react";
import { Button, ExportActionGroup, IconButton } from "../../components/ui/Button";
import {
  LoadingSkeleton,
  StatePanel,
  StatusIndicator,
  useToast,
} from "../../components/ui/Feedback";
import { SelectField } from "../../components/ui/FormFields";
import { CRUDModal } from "../../components/ui/Modal";
import { PageActions } from "../../components/shared/PageActions";
import { invokeBridge } from "../../lib/bridge";
import type { ExamItem } from "../evt/types";
import type {
  DocCatalog,
  DocCatalogType,
  DocDetail,
  DocFormat,
  PaperSize,
} from "./types";

interface DocumentCenterPageProps {
  institutionId: string;
  activeExam: ExamItem | null;
}

type ThumbKind = "cards" | "table" | "plan" | "letter";

const LANDSCAPE = new Set([
  "dct.denah_duduk",
  "dct.jadwal_pengawas",
  "dct.label_ruangan",
]);

export function thumbKind(id: string): ThumbKind {
  if (/kartu|nomor_meja|label_ruangan/.test(id)) return "cards";
  if (/denah/.test(id)) return "plan";
  if (/surat|berita_acara/.test(id)) return "letter";
  return "table";
}

const SCOPE_LABEL: Record<DocCatalogType["scope"], string> = {
  event: "Seluruh kegiatan",
  room: "Ruang",
  room_session: "Ruang & sesi",
  staff: "Pengawas",
  class: "Kelas",
};

const SCOPE_KEY: Record<Exclude<DocCatalogType["scope"], "event">, string> = {
  room: "room_id",
  room_session: "room_session_id",
  staff: "staff_id",
  class: "class_label",
};

const FORMAT_LABEL: Record<DocFormat, string> = {
  pdf: "PDF",
  docx: "Word (DOCX)",
  xlsx: "Excel (XLSX)",
};

function getErrMsg(err: unknown, fallback: string): string {
  return err instanceof Error ? err.message : fallback;
}

function PaperThumb({ t }: { t: DocCatalogType }) {
  const kind = thumbKind(t.id);
  const orient = LANDSCAPE.has(t.id) ? "is-ls" : "is-pt";
  const many = t.scope !== "event";
  return (
    <div className={`uc-thumb ${orient}${many ? " is-stack" : ""}`} aria-hidden="true">
      <i className="k" />
      <i className="h" />
      {kind === "cards" ? (
        <div className="g">
          <i />
          <i />
          <i />
          <i />
        </div>
      ) : kind === "plan" ? (
        <div className="g is-plan">
          {Array.from({ length: 8 }, (_, i) => (
            <i key={i} />
          ))}
        </div>
      ) : kind === "table" ? (
        <>
          <i className="tb" />
          <i />
          <i style={{ width: "70%" }} />
        </>
      ) : (
        <>
          <i />
          <i />
          <i style={{ width: "80%" }} />
          <i />
          <i style={{ width: "60%" }} />
        </>
      )}
      {t.missing.length > 0 && <span className="warn">{t.missing.length}</span>}
    </div>
  );
}

interface GenerateState {
  type: DocCatalogType;
  format: DocFormat;
  paper: PaperSize;
  scopeValue: string;
  mode: "preview" | "final";
}

export function DocumentCenterPage({
  institutionId,
  activeExam,
}: DocumentCenterPageProps) {
  const { pushToast } = useToast();
  const [view, setView] = useState<"shelf" | "history">("shelf");
  const [catalog, setCatalog] = useState<DocCatalog | null>(null);
  const [detail, setDetail] = useState<DocDetail | null>(null);
  const [category, setCategory] = useState<string>("Semua");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [gen, setGen] = useState<GenerateState | null>(null);
  const [generating, setGenerating] = useState(false);

  const load = useCallback(async () => {
    if (!activeExam) return;
    setLoadError(null);
    const scope = { institution_id: institutionId, exam_id: activeExam.id };
    try {
      const [cat, det] = await Promise.all([
        invokeBridge<DocCatalog>("doc.catalog", scope),
        invokeBridge<DocDetail>("doc.detail", scope),
      ]);
      setCatalog(cat);
      setDetail(det);
    } catch (err) {
      setLoadError(getErrMsg(err, "Gagal memuat katalog dokumen."));
    }
  }, [institutionId, activeExam]);

  useEffect(() => {
    setCatalog(null);
    void load();
  }, [load]);

  const categories = useMemo(() => {
    const counts = new Map<string, number>();
    for (const t of catalog?.types ?? []) {
      counts.set(t.category, (counts.get(t.category) ?? 0) + 1);
    }
    return [["Semua", catalog?.types.length ?? 0] as const, ...counts.entries()];
  }, [catalog]);

  const titles = useMemo(
    () => new Map((catalog?.types ?? []).map((t) => [t.id, t.title])),
    [catalog]
  );

  function openGenerate(t: DocCatalogType, format: DocFormat = t.formats[0]) {
    setGen({ type: t, format, paper: "A4", scopeValue: "", mode: "preview" });
  }

  async function runGenerate(state: GenerateState) {
    if (!activeExam) return;
    const { type } = state;
    const scope: Record<string, string> = {};
    if (type.scope !== "event" && state.scopeValue) {
      scope[SCOPE_KEY[type.scope]] = state.scopeValue;
    }
    setGenerating(true);
    try {
      const res = await invokeBridge<{
        run_id: string;
        status: string;
        document_number: string | null;
        output_path: string;
        missing?: string[];
      }>("doc.generate", {
        institution_id: institutionId,
        exam_id: activeExam.id,
        doc_type: type.id,
        format: state.format,
        paper_size: state.paper,
        is_final: state.mode === "final",
        scope,
      });
      setGen(null);
      void load();
      const label =
        state.mode === "final"
          ? `${type.title} final${res.document_number ? ` ${res.document_number}` : ""}`
          : `Pratinjau ${type.title}`;
      // Ask where to save right away; the archive copy stays in Riwayat.
      await saveRunAs(res.run_id, label);
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal membuat dokumen."), "error");
    } finally {
      setGenerating(false);
    }
  }

  async function saveRunAs(runId: string, label: string) {
    if (!activeExam) return;
    try {
      const res = await invokeBridge<{ saved: boolean; path?: string }>("doc.save_as", {
        institution_id: institutionId,
        exam_id: activeExam.id,
        run_id: runId,
      });
      if (res.saved && res.path) {
        pushToast(`${label} disimpan ke ${res.path}`, "success");
      } else {
        pushToast(
          `${label} dibuat. Penyimpanan dibatalkan; dokumen tetap ada di Riwayat.`,
          "info"
        );
      }
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menyimpan dokumen."), "error");
    }
  }

  async function handleReprint(runId: string) {
    if (!activeExam) return;
    try {
      const res = await invokeBridge<{ output_hash: string }>("doc.reprint", {
        institution_id: institutionId,
        exam_id: activeExam.id,
        run_id: runId,
      });
      pushToast(`Arsip utuh dan siap dicetak ulang (hash ${res.output_hash.slice(0, 8)}).`, "info");
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal memuat arsip dokumen."), "error");
    }
  }

  if (!activeExam) {
    return (
      <section className="uc-panel">
        <StatePanel
          kind="empty"
          title="Belum ada kegiatan ujian aktif"
          description="Dokumen dibuat dari data kegiatan aktif."
        />
      </section>
    );
  }

  const shown = (catalog?.types ?? []).filter(
    (t) => category === "Semua" || t.category === category
  );
  const scopeOpts =
    gen && gen.type.scope !== "event" ? catalog?.scope_options[gen.type.scope] ?? [] : [];
  const needsSingle = gen?.mode === "final" && gen.type.numbered;

  return (
    <>
      <PageActions>
        <div className="uc-seg" role="group" aria-label="Tampilan">
          <button
            type="button"
            aria-pressed={view === "shelf"}
            onClick={() => setView("shelf")}
          >
            Rak
          </button>
          <button
            type="button"
            aria-pressed={view === "history"}
            onClick={() => setView("history")}
          >
            Riwayat
          </button>
        </div>
        <Button size="sm" onClick={() => void load()}>
          <RefreshCw size={14} aria-hidden="true" />
          Muat ulang
        </Button>
      </PageActions>

      {loadError && (
        <section className="uc-panel" role="alert">
          <StatePanel kind="error" title="Katalog gagal dimuat" description={loadError} />
        </section>
      )}

      {view === "shelf" ? (
        <div className="uc-cols is-side">
          <section className="uc-panel" style={{ ["--cat" as string]: "var(--chart-4)" }}>
            <div className="uc-panel-head">
              <h2 className="uc-panel-title">
                <FolderOpen size={18} strokeWidth={1.75} aria-hidden="true" />
                Kelompok
              </h2>
            </div>
            <nav className="uc-doc-cats" aria-label="Kelompok dokumen">
              {categories.map(([name, n]) => (
                <button
                  key={name}
                  type="button"
                  aria-current={category === name ? "true" : undefined}
                  onClick={() => setCategory(name)}
                >
                  {name}
                  <span className="n">{n}</span>
                </button>
              ))}
            </nav>
          </section>

          {catalog === null && !loadError ? (
            <section className="uc-panel" aria-busy="true">
              <div className="uc-panel-body">
                <LoadingSkeleton rows={4} />
              </div>
            </section>
          ) : (
            <div className="uc-shelf" aria-label="Rak dokumen">
              {shown.map((t) => (
                <article key={t.id} className="uc-doc">
                  <div className="area">
                    <PaperThumb t={t} />
                  </div>
                  <span className="nm">{t.title}</span>
                  <span className="mt">
                    {t.code} · {LANDSCAPE.has(t.id) ? "lanskap" : "tegak"} ·{" "}
                    {SCOPE_LABEL[t.scope].toLowerCase()}
                  </span>
                  <span>
                    {t.ready ? (
                      <span className="uc-badge is-success">Siap</span>
                    ) : (
                      <span className="uc-badge is-danger" title={t.missing.join(" ")}>
                        {t.missing.length} data kurang
                      </span>
                    )}
                  </span>
                  <div className="ft">
                    <IconButton
                      label={`Buat ${t.title}`}
                      icon={<Eye size={16} aria-hidden="true" />}
                      onClick={() => openGenerate(t)}
                    />
                    <ExportActionGroup
                      onExportWord={
                        t.formats.includes("docx") ? () => openGenerate(t, "docx") : undefined
                      }
                      onExportPdf={
                        t.formats.includes("pdf") ? () => openGenerate(t, "pdf") : undefined
                      }
                      onExportExcel={
                        t.formats.includes("xlsx") ? () => openGenerate(t, "xlsx") : undefined
                      }
                    />
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      ) : (
        <section className="uc-panel">
          <div className="uc-table-wrap">
            <table className="uc-table" aria-label="Riwayat Dokumen">
              <thead>
                <tr>
                  <th>Dokumen</th>
                  <th>Format</th>
                  <th>Status</th>
                  <th>Nomor</th>
                  <th>Sinkronisasi</th>
                  <th>Aksi</th>
                </tr>
              </thead>
              <tbody>
                {(detail?.runs ?? []).length === 0 && (
                  <tr>
                    <td colSpan={6} className="uc-td-center">
                      Belum ada dokumen yang dibuat.
                    </td>
                  </tr>
                )}
                {(detail?.runs ?? []).map((r) => (
                  <tr key={r.id}>
                    <td className="uc-td-left">{titles.get(r.doc_type) ?? r.doc_type}</td>
                    <td className="uc-td-center">{r.format.toUpperCase()}</td>
                    <td className="uc-td-center">
                      <span className={`uc-badge ${r.status === "final" ? "is-primary" : ""}`}>
                        {r.status === "final" ? "Final" : "Pratinjau"}
                      </span>
                    </td>
                    <td className="uc-td-center">{r.document_number ?? "—"}</td>
                    <td className="uc-td-center">
                      <StatusIndicator
                        tone={r.is_stale ? "warning" : "success"}
                        label={r.is_stale ? "Data berubah" : "Mutakhir"}
                      />
                    </td>
                    <td className="uc-td-center">
                      <div className="uc-actions">
                        <IconButton
                          label="Simpan ke…"
                          icon={<Download size={16} aria-hidden="true" />}
                          onClick={() =>
                            void saveRunAs(r.id, titles.get(r.doc_type) ?? r.doc_type)
                          }
                        />
                        <Button size="sm" onClick={() => void handleReprint(r.id)}>
                          Cetak ulang
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <CRUDModal
        open={gen !== null}
        title={gen ? `Buat ${gen.type.title}` : ""}
        onClose={() => setGen(null)}
        onSubmit={() => gen && void runGenerate(gen)}
        submitLabel={gen?.mode === "final" ? "Terbitkan final" : "Buat pratinjau"}
        submitting={generating}
      >
        {gen && (
          <div className="uc-field-grid">
            {gen.type.missing.length > 0 && (
              <div className="uc-alert is-danger" role="alert" style={{ gridColumn: "1 / -1" }}>
                <b>{gen.type.missing.length} data belum lengkap</b>
                <ul>
                  {gen.type.missing.map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
                <span>Pratinjau tetap bisa dibuat; dokumen final ditolak sampai data lengkap.</span>
              </div>
            )}
            {gen.type.scope !== "event" && (
              <SelectField
                label={SCOPE_LABEL[gen.type.scope]}
                value={gen.scopeValue}
                onChange={(e) => setGen({ ...gen, scopeValue: e.target.value })}
                options={[
                  ...(needsSingle ? [] : [{ value: "", label: "Semua" }]),
                  ...scopeOpts.map((o) => ({ value: o.id, label: o.label })),
                ]}
                hint={
                  needsSingle
                    ? "Dokumen bernomor diterbitkan satu per orang."
                    : undefined
                }
              />
            )}
            <SelectField
              label="Format"
              value={gen.format}
              onChange={(e) => setGen({ ...gen, format: e.target.value as DocFormat })}
              options={gen.type.formats.map((f) => ({ value: f, label: FORMAT_LABEL[f] }))}
            />
            <SelectField
              label="Ukuran kertas"
              value={gen.paper}
              onChange={(e) => setGen({ ...gen, paper: e.target.value as PaperSize })}
              options={[
                { value: "A4", label: "A4 (210 × 297 mm)" },
                { value: "F4", label: "F4 (215 × 330 mm)" },
              ]}
            />
            <SelectField
              label="Jenis keluaran"
              value={gen.mode}
              onChange={(e) => {
                const mode = e.target.value as GenerateState["mode"];
                const first = scopeOpts[0]?.id ?? "";
                setGen({
                  ...gen,
                  mode,
                  scopeValue:
                    mode === "final" && gen.type.numbered && !gen.scopeValue
                      ? first
                      : gen.scopeValue,
                });
              }}
              options={[
                { value: "preview", label: "Pratinjau (tanpa nomor)" },
                {
                  value: "final",
                  label: gen.type.numbered ? "Final bernomor & diarsipkan" : "Final & diarsipkan",
                },
              ]}
            />
          </div>
        )}
      </CRUDModal>
    </>
  );
}
