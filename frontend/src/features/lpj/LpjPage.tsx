import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { CheckCircle2, FileDown, FileText, Paperclip, Plus, Save } from "lucide-react";
import { DataTable } from "../../components/shared/DataTable";
import { PageActions } from "../../components/shared/PageActions";
import { Button, TabButton } from "../../components/ui/Button";
import {
  LoadingSkeleton,
  StatePanel,
  StatusIndicator,
  useToast,
} from "../../components/ui/Feedback";
import {
  CheckboxField,
  SelectField,
  TextAreaField,
  TextField,
} from "../../components/ui/FormFields";
import { CRUDModal } from "../../components/ui/Modal";
import { invokeBridge } from "../../lib/bridge";
import type { ExamItem } from "../evt/types";
import type { LpjAttachmentItem, LpjDetail, LpjEvaluationItem } from "./types";

const evaluationColumns: ColumnDef<LpjEvaluationItem, unknown>[] = [
  { accessorKey: "issue_title", header: "Temuan" },
  {
    accessorKey: "resolution",
    header: "Solusi",
    cell: ({ row }) => row.original.resolution || "–",
  },
  {
    accessorKey: "recommendation",
    header: "Rekomendasi",
    cell: ({ row }) => row.original.recommendation || "–",
  },
  {
    accessorKey: "pic_name",
    header: "Penanggung jawab",
    cell: ({ row }) => row.original.pic_name || "–",
  },
];

const attachmentColumns: ColumnDef<LpjAttachmentItem, unknown>[] = [
  { accessorKey: "title", header: "Lampiran" },
  {
    accessorKey: "file_path",
    header: "Berkas",
    cell: ({ row }) =>
      row.original.included
        ? row.original.file_path || "–"
        : `Dikecualikan: ${row.original.exclusion_reason || "–"}`,
  },
  {
    id: "status",
    header: "Status",
    cell: ({ row }) => {
      const att = row.original;
      return (
        <StatusIndicator
          tone={!att.included ? "neutral" : att.file_exists ? "success" : "destructive"}
          label={!att.included ? "Dikecualikan" : att.file_exists ? "Tersedia" : "Hilang"}
        />
      );
    },
  },
];

interface LpjPageProps {
  institutionId: string;
  activeExam: ExamItem | null;
}

function getErrMsg(err: unknown, fallback: string): string {
  return err instanceof Error ? err.message : fallback;
}

function fmtIdr(val: number): string {
  return `Rp ${val.toLocaleString("id-ID")}`;
}

export function LpjPage({ institutionId, activeExam }: LpjPageProps) {
  const { pushToast } = useToast();
  const [detail, setDetail] = useState<LpjDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<"sections" | "evaluation" | "attachments">("sections");
  const [selectedVersionId, setSelectedVersionId] = useState<string>("");
  const [selectedSectionKey, setSelectedSectionKey] = useState<string>("intro");
  const [narrativeDraft, setNarrativeDraft] = useState<string>("");

  // Evaluation modal
  const [showEvalModal, setShowEvalModal] = useState(false);
  const [evalIssue, setEvalIssue] = useState("");
  const [evalRes, setEvalRes] = useState("");
  const [evalRec, setEvalRec] = useState("");
  const [evalPic, setEvalPic] = useState("");
  const [evalIncidentId, setEvalIncidentId] = useState("");

  // Attachment modal
  const [showAttModal, setShowAttModal] = useState(false);
  const [attTitle, setAttTitle] = useState("");
  const [attDocRunId, setAttDocRunId] = useState("");
  const [attPath, setAttPath] = useState("");
  const [attIncluded, setAttIncluded] = useState(true);
  const [attExclusion, setAttExclusion] = useState("");

  const load = useCallback(
    async (verId?: string) => {
      if (!activeExam) return;
      setLoading(true);
      try {
        const res = await invokeBridge<LpjDetail>("lpj.detail", {
          institution_id: institutionId,
          exam_id: activeExam.id,
          lpj_version_id: verId || selectedVersionId || null,
        });
        setDetail(res);
        setSelectedVersionId(res.active_version.id);
        const sec =
          res.sections.find((s) => s.key === selectedSectionKey) ?? res.sections[0];
        if (sec) {
          setSelectedSectionKey(sec.key);
          setNarrativeDraft(sec.narrative);
        }
      } catch (err) {
        pushToast(getErrMsg(err, "Gagal memuat data LPJ."), "error");
      } finally {
        setLoading(false);
      }
    },
    [institutionId, activeExam, selectedVersionId, selectedSectionKey, pushToast],
  );

  useEffect(() => {
    void load();
  }, [activeExam?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!activeExam) {
    return (
      <section className="uc-panel">
        <StatePanel
          kind="empty"
          title="Belum ada kegiatan aktif"
          description="Pilih kegiatan ujian aktif terlebih dahulu untuk menyusun LPJ."
        />
      </section>
    );
  }

  const activeVer = detail?.active_version;
  const totals = detail?.snapshot.derived_totals;
  const checks = detail?.snapshot.policy_checks;
  const missingAttachments = detail?.missing_attachments ?? [];
  const selectedSection = detail?.sections.find((s) => s.key === selectedSectionKey);
  const readinessIssues: string[] = [];
  if (checks && checks.draft_ledger_count > 0) {
    readinessIssues.push(`${checks.draft_ledger_count} transaksi kas masih draf.`);
  }
  if (checks && !checks.signatories_valid) {
    readinessIssues.push(
      `Penanda tangan wajib belum lengkap: ${checks.missing_signatories.join(", ")}.`,
    );
  }
  if (missingAttachments.length > 0) {
    readinessIssues.push(
      `Lampiran belum tersedia di disk: ${missingAttachments.join(", ")}.`,
    );
  }

  const handleSelectSection = (key: string) => {
    setSelectedSectionKey(key);
    const sec = detail?.sections.find((s) => s.key === key);
    setNarrativeDraft(sec?.narrative ?? "");
  };

  const handleSaveSection = async () => {
    if (!activeVer) return;
    try {
      const updated = await invokeBridge<LpjDetail>("lpj.sections.save", {
        institution_id: institutionId,
        exam_id: activeExam.id,
        lpj_version_id: activeVer.id,
        section_key: selectedSectionKey,
        narrative: narrativeDraft,
      });
      setDetail(updated);
      setSelectedVersionId(updated.active_version.id);
      pushToast(
        updated.active_version.id !== activeVer.id
          ? `Revisi baru v${updated.active_version.version} dibuat dan narasi disimpan.`
          : "Narasi bagian LPJ disimpan.",
        "success",
      );
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menyimpan narasi LPJ."), "error");
    }
  };

  const handleSaveEval = async () => {
    if (!activeVer) return;
    try {
      const updated = await invokeBridge<LpjDetail>("lpj.evaluations.save", {
        institution_id: institutionId,
        exam_id: activeExam.id,
        lpj_version_id: activeVer.id,
        incident_id: evalIncidentId || null,
        issue_title: evalIssue,
        resolution: evalRes,
        recommendation: evalRec,
        pic_name: evalPic,
        notes: "",
        sort_order: (detail?.evaluations.length ?? 0) + 1,
      });
      setDetail(updated);
      setSelectedVersionId(updated.active_version.id);
      setShowEvalModal(false);
      setEvalIssue("");
      setEvalRes("");
      setEvalRec("");
      setEvalPic("");
      pushToast("Evaluasi ditambahkan ke LPJ.", "success");
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menyimpan evaluasi."), "error");
    }
  };

  const handleSaveAttachment = async () => {
    if (!activeVer) return;
    try {
      const updated = await invokeBridge<LpjDetail>("lpj.attachments.save", {
        institution_id: institutionId,
        exam_id: activeExam.id,
        lpj_version_id: activeVer.id,
        doc_run_id: attDocRunId || null,
        title: attTitle,
        file_path: attPath,
        included: attIncluded,
        exclusion_reason: attIncluded ? "" : attExclusion,
        sort_order: (detail?.attachments.length ?? 0) + 1,
      });
      setDetail(updated);
      setSelectedVersionId(updated.active_version.id);
      setShowAttModal(false);
      setAttTitle("");
      setAttDocRunId("");
      setAttPath("");
      setAttIncluded(true);
      setAttExclusion("");
      pushToast("Lampiran LPJ diperbarui.", "success");
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menyimpan lampiran."), "error");
    }
  };

  const handleFinalize = async () => {
    if (!activeVer) return;
    try {
      const updated = await invokeBridge<LpjDetail>("lpj.finalize", {
        institution_id: institutionId,
        exam_id: activeExam.id,
        lpj_version_id: activeVer.id,
      });
      setDetail(updated);
      pushToast(`LPJ v${updated.active_version.version} berhasil difinalisasi.`, "success");
    } catch (err) {
      pushToast(getErrMsg(err, "Finalisasi LPJ ditolak."), "error");
    }
  };

  const handleExport = async (format: "pdf" | "docx") => {
    if (!activeVer) return;
    try {
      const res = await invokeBridge<{ output_path: string; version: number }>(
        "lpj.export",
        {
          institution_id: institutionId,
          exam_id: activeExam.id,
          lpj_version_id: activeVer.id,
          format,
          paper_size: "A4",
        },
      );
      pushToast(
        `Ekspor LPJ v${res.version} (${format.toUpperCase()}) tersimpan di ${res.output_path}.`,
        "success",
      );
      void load(activeVer.id);
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal mengekspor LPJ."), "error");
    }
  };

  const versionOptions =
    detail?.versions.map((v) => ({
      value: v.id,
      label: `v${v.version} · ${v.state === "final" ? "final" : "draf"}`,
    })) ?? [];

  return (
    <>
      <PageActions>
        {activeVer?.state === "draft" && (
          <Button variant="primary" onClick={() => void handleFinalize()}>
            <CheckCircle2 size={16} aria-hidden="true" />
            Finalisasi LPJ
          </Button>
        )}
        <Button onClick={() => void handleExport("pdf")} disabled={!activeVer}>
          <FileDown size={16} aria-hidden="true" />
          Ekspor PDF
        </Button>
        <Button onClick={() => void handleExport("docx")} disabled={!activeVer}>
          <FileText size={16} aria-hidden="true" />
          Ekspor DOCX
        </Button>
      </PageActions>

      <div className="uc-toolbar-row">
        <div className="uc-filters">
          {detail && (
            <select
              className="uc-select"
              aria-label="Versi LPJ"
              value={activeVer?.id ?? ""}
              onChange={(e) => void load(e.target.value)}
            >
              {versionOptions.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          )}
          {activeVer && (
            <StatusIndicator
              tone={activeVer.state === "final" ? "success" : "warning"}
              label={activeVer.state === "final" ? "Final" : "Draf"}
            />
          )}
        </div>
      </div>

      {totals && (
        <div className="uc-ledger is-4">
          <div className="uc-lc is-static">
            <div className="uc-lc-h">Peserta terdaftar / hadir</div>
            <div className="uc-lc-v">
              {totals.participants_eligible}
              <small> / {totals.participant_present}</small>
            </div>
          </div>
          <div className="uc-lc is-static">
            <div className="uc-lc-h">RAB disetujui</div>
            <div className="uc-lc-v">{fmtIdr(totals.rab_approved_idr)}</div>
          </div>
          <div className="uc-lc is-static">
            <div className="uc-lc-h">Saldo akhir kas</div>
            <div className="uc-lc-v">{fmtIdr(totals.ledger_closing_balance_idr)}</div>
          </div>
          <div className="uc-lc is-static">
            <div className="uc-lc-h">Total honor</div>
            <div className="uc-lc-v">{fmtIdr(totals.honor_total_idr)}</div>
            <div className="uc-lc-f">{totals.incidents_total} insiden tercatat</div>
          </div>
        </div>
      )}

      {readinessIssues.length > 0 && (
        <div className="uc-alert is-warning" role="status">
          <strong>Belum siap difinalisasi</strong>
          <ul>
            {readinessIssues.map((issue) => (
              <li key={issue}>{issue}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="uc-tabs" role="tablist" aria-label="Bagian LPJ">
        {(
          [
            ["sections", "Bagian & narasi"],
            ["evaluation", `Evaluasi (${detail?.evaluations.length ?? 0})`],
            ["attachments", `Lampiran (${detail?.attachments.length ?? 0})`],
          ] as const
        ).map(([k, label]) => (
          <TabButton key={k} selected={tab === k} onClick={() => setTab(k)}>
            {label}
          </TabButton>
        ))}
      </div>

      {loading && !detail ? (
        <section className="uc-panel">
          <div className="uc-panel-body">
            <LoadingSkeleton rows={4} />
          </div>
        </section>
      ) : tab === "sections" && detail ? (
        <div className="uc-cols is-side">
          <section className="uc-panel">
            <div className="uc-panel-head">
              <h2>Bagian LPJ</h2>
            </div>
            <nav className="uc-doc-cats" aria-label="Bagian LPJ">
              {detail.sections.map((sec) => (
                <button
                  key={sec.key}
                  type="button"
                  aria-current={selectedSectionKey === sec.key ? "true" : undefined}
                  onClick={() => handleSelectSection(sec.key)}
                >
                  {sec.title}
                </button>
              ))}
            </nav>
          </section>
          <section className="uc-panel">
            <div className="uc-panel-head">
              <h2>{selectedSection?.title ?? "Narasi"}</h2>
              <Button
                variant="primary"
                size="sm"
                onClick={() => void handleSaveSection()}
              >
                <Save size={14} aria-hidden="true" />
                Simpan narasi
              </Button>
            </div>
            <div className="uc-panel-body">
              <TextAreaField
                label="Narasi"
                rows={14}
                value={narrativeDraft}
                onChange={(e) => setNarrativeDraft(e.target.value)}
                hint="Angka rekap peserta dan keuangan diambil dari data resmi dan tidak berubah oleh narasi."
              />
            </div>
          </section>
        </div>
      ) : tab === "evaluation" && detail ? (
        <section className="uc-panel">
          <div className="uc-panel-head">
            <h2>Evaluasi pelaksanaan</h2>
            <Button variant="primary" size="sm" onClick={() => setShowEvalModal(true)}>
              <Plus size={14} aria-hidden="true" />
              Tambah evaluasi
            </Button>
          </div>
          <DataTable
            data={detail.evaluations}
            columns={evaluationColumns}
            searchPlaceholder="Cari temuan..."
            emptyTitle="Belum ada evaluasi"
            emptyDescription="Catat temuan, solusi, dan rekomendasi pelaksanaan."
          />
        </section>
      ) : tab === "attachments" && detail ? (
        <section className="uc-panel">
          <div className="uc-panel-head">
            <h2>Daftar lampiran</h2>
            <Button variant="primary" size="sm" onClick={() => setShowAttModal(true)}>
              <Paperclip size={14} aria-hidden="true" />
              Tambah lampiran
            </Button>
          </div>
          <DataTable
            data={detail.attachments}
            columns={attachmentColumns}
            searchPlaceholder="Cari lampiran..."
            emptyTitle="Belum ada lampiran"
            emptyDescription="Tambahkan dokumen terbit atau berkas pendukung LPJ."
            getCellAlign={(id) => (id === "status" ? "center" : "left")}
          />
        </section>
      ) : null}

      <CRUDModal
        open={showEvalModal}
        title="Tambah evaluasi LPJ"
        onClose={() => setShowEvalModal(false)}
        onSubmit={() => void handleSaveEval()}
        isDirty={Boolean(evalIssue || evalRes || evalRec || evalPic)}
      >
        <div className="uc-stack">
          <TextField
            label="Judul temuan"
            required
            value={evalIssue}
            onChange={(e) => setEvalIssue(e.target.value)}
          />
          <SelectField
            label="Tautan insiden"
            hint="Opsional"
            value={evalIncidentId}
            onChange={(e) => setEvalIncidentId(e.target.value)}
            options={[
              { value: "", label: "Tidak ditautkan" },
              ...(detail?.available_incidents.map((inc) => ({
                value: inc.id,
                label: `${inc.type_code}: ${inc.summary}`,
              })) ?? []),
            ]}
          />
          <TextField
            label="Solusi"
            value={evalRes}
            onChange={(e) => setEvalRes(e.target.value)}
          />
          <TextField
            label="Rekomendasi"
            value={evalRec}
            onChange={(e) => setEvalRec(e.target.value)}
          />
          <TextField
            label="Penanggung jawab"
            value={evalPic}
            onChange={(e) => setEvalPic(e.target.value)}
          />
        </div>
      </CRUDModal>

      <CRUDModal
        open={showAttModal}
        title="Tambah lampiran LPJ"
        onClose={() => setShowAttModal(false)}
        onSubmit={() => void handleSaveAttachment()}
        isDirty={Boolean(attTitle || attDocRunId || attPath)}
      >
        <div className="uc-stack">
          <TextField
            label="Judul lampiran"
            required
            value={attTitle}
            onChange={(e) => setAttTitle(e.target.value)}
          />
          <SelectField
            label="Dokumen terbit"
            hint="Pilih dokumen yang sudah dibuat, atau isi path berkas di bawah."
            value={attDocRunId}
            onChange={(e) => {
              setAttDocRunId(e.target.value);
              const dr = detail?.available_doc_runs.find(
                (d) => d.id === e.target.value,
              );
              if (dr) {
                setAttPath(dr.output_path);
                if (!attTitle) setAttTitle(`${dr.doc_type} (${dr.format})`);
              }
            }}
            options={[
              { value: "", label: "Berkas lain (isi path)" },
              ...(detail?.available_doc_runs.map((d) => ({
                value: d.id,
                label: `${d.doc_type} (${d.format.toUpperCase()}) · ${d.status === "final" ? "final" : "pratinjau"}`,
              })) ?? []),
            ]}
          />
          <TextField
            label="Path berkas"
            value={attPath}
            onChange={(e) => setAttPath(e.target.value)}
          />
          <CheckboxField
            label="Sertakan dalam paket lampiran final"
            checked={attIncluded}
            onChange={(e) => setAttIncluded(e.target.checked)}
          />
          {!attIncluded && (
            <TextField
              label="Alasan pengecualian"
              required
              value={attExclusion}
              onChange={(e) => setAttExclusion(e.target.value)}
            />
          )}
        </div>
      </CRUDModal>
    </>
  );
}
