import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Archive,
  Copy,
  Eye,
  PackageCheck,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import type { ColumnDef } from "@tanstack/react-table";
import { DataTable } from "../../components/shared/DataTable";
import { Button, IconButton, TabButton } from "../../components/ui/Button";
import { StatusIndicator, useToast } from "../../components/ui/Feedback";
import {
  CheckboxField,
  DateField,
  SelectField,
  TextField,
} from "../../components/ui/FormFields";
import { CRUDModal } from "../../components/ui/Modal";
import { invokeBridge } from "../../lib/bridge";
import { examStateLabel } from "../../lib/labels";
import type {
  ArcEventDetailResponse,
  ArcEventItem,
  ArcFilterOption,
  ArcListResponse,
  ArcRetentionEvent,
  ArcRetentionPreviewResponse,
  ArcRetentionReviewResponse,
} from "./types";

interface ArchivePageProps {
  institutionId: string;
  onEventsChanged?: () => void;
}

function getErrMsg(err: unknown, fallback: string): string {
  return err instanceof Error ? err.message : fallback;
}

export function ArchivePage({ institutionId, onEventsChanged }: ArchivePageProps) {
  const { pushToast } = useToast();
  const [tab, setTab] = useState<"browser" | "retention">("browser");
  const [loading, setLoading] = useState(false);

  // Browser filters & data
  const [items, setItems] = useState<ArcEventItem[]>([]);
  const [years, setYears] = useState<ArcFilterOption[]>([]);
  const [examTypes, setExamTypes] = useState<ArcFilterOption[]>([]);
  const [yearFilter, setYearFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [stateFilter, setStateFilter] = useState("");

  // Read-only detail & package export
  const [detail, setDetail] = useState<ArcEventDetailResponse | null>(null);
  const [showDetailModal, setShowDetailModal] = useState(false);
  const [showPackageModal, setShowPackageModal] = useState(false);
  const [pkgTarget, setPkgTarget] = useState<ArcEventItem | null>(null);
  const [includePii, setIncludePii] = useState(false);
  const [includeDocs, setIncludeDocs] = useState(true);

  // Duplicate modal
  const [dupTarget, setDupTarget] = useState<ArcEventItem | null>(null);
  const [dupTitle, setDupTitle] = useState("");
  const [dupYearId, setDupYearId] = useState("");
  const [dupSemester, setDupSemester] = useState("Ganjil");
  const [dupStartsOn, setDupStartsOn] = useState("2026-12-01");
  const [dupEndsOn, setDupEndsOn] = useState("2026-12-06");

  // Retention state
  const [minAgeDays, setMinAgeDays] = useState(365);
  const [retention, setRetention] = useState<ArcRetentionReviewResponse | null>(null);
  const [purgePreview, setPurgePreview] = useState<ArcRetentionPreviewResponse | null>(
    null,
  );
  const [purgeAuthBy, setPurgeAuthBy] = useState("");
  const [purgeConfirmTitle, setPurgeConfirmTitle] = useState("");

  const loadBrowser = useCallback(async () => {
    setLoading(true);
    try {
      const res = await invokeBridge<ArcListResponse>("arc.events.list", {
        institution_id: institutionId,
        year_id: yearFilter || null,
        exam_type_id: typeFilter || null,
        state: stateFilter || null,
      });
      setItems(res.items);
      setYears(res.years);
      setExamTypes(res.exam_types);
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal memuat arsip kegiatan."), "error");
    } finally {
      setLoading(false);
    }
  }, [institutionId, yearFilter, typeFilter, stateFilter, pushToast]);

  const loadRetention = useCallback(async () => {
    setLoading(true);
    try {
      const res = await invokeBridge<ArcRetentionReviewResponse>(
        "arc.retention.review",
        {
          institution_id: institutionId,
          min_age_days: minAgeDays,
        },
      );
      setRetention(res);
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal memuat tinjauan retensi."), "error");
    } finally {
      setLoading(false);
    }
  }, [institutionId, minAgeDays, pushToast]);

  useEffect(() => {
    if (tab === "browser") {
      void loadBrowser();
    } else {
      void loadRetention();
    }
  }, [tab, loadBrowser, loadRetention]);

  const openDetail = useCallback(
    async (examId: string) => {
      try {
        const res = await invokeBridge<ArcEventDetailResponse>("arc.events.detail", {
          institution_id: institutionId,
          exam_id: examId,
        });
        setDetail(res);
        setShowDetailModal(true);
      } catch (err) {
        pushToast(getErrMsg(err, "Gagal memuat detail arsip."), "error");
      }
    },
    [institutionId, pushToast],
  );

  const handleArchiveEvent = useCallback(
    async (row: ArcEventItem) => {
      try {
        await invokeBridge("arc.events.archive", {
          institution_id: institutionId,
          exam_id: row.id,
        });
        pushToast(`Kegiatan "${row.title}" diarsipkan (read-only).`, "success");
        await loadBrowser();
        onEventsChanged?.();
      } catch (err) {
        pushToast(getErrMsg(err, "Gagal mengarsipkan kegiatan."), "error");
      }
    },
    [institutionId, loadBrowser, onEventsChanged, pushToast],
  );

  const handleExportPackage = async () => {
    if (!pkgTarget) return;
    try {
      const res = await invokeBridge<{ file_path: string; file_count: number }>(
        "arc.package.export",
        {
          institution_id: institutionId,
          exam_id: pkgTarget.id,
          include_personal_info: includePii,
          include_documents: includeDocs,
        },
      );
      pushToast(
        `Paket arsip ZIP dibuat (${res.file_count} file): ${res.file_path}`,
        "success",
      );
      setShowPackageModal(false);
      await loadBrowser();
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal membuat paket arsip ZIP."), "error");
    }
  };

  const handleVerifyPackage = async (packageId: string) => {
    try {
      const res = await invokeBridge<{ valid: boolean; checked_files: number }>(
        "arc.package.verify",
        {
          institution_id: institutionId,
          package_id: packageId,
        },
      );
      pushToast(
        res.valid
          ? `Manifest valid (${res.checked_files} file terverifikasi).`
          : "Verifikasi ZIP menemukan ketidakcocokan hash.",
        res.valid ? "success" : "error",
      );
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal memverifikasi paket arsip."), "error");
    }
  };

  const handleDuplicate = async () => {
    if (!dupTarget) return;
    try {
      const res = await invokeBridge<{ title: string }>("arc.events.duplicate", {
        institution_id: institutionId,
        source_exam_id: dupTarget.id,
        target_year_id: dupYearId || dupTarget.year_id,
        title: dupTitle.trim(),
        semester_label: dupSemester.trim(),
        starts_on: dupStartsOn,
        ends_on: dupEndsOn,
      });
      pushToast(
        `Kegiatan "${res.title}" diduplikasi sebagai DRAFT baru.`,
        "success",
      );
      setDupTarget(null);
      await loadBrowser();
      onEventsChanged?.();
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menduplikasi kegiatan."), "error");
    }
  };

  const openRetentionPreview = useCallback(
    async (examId: string) => {
      try {
        const res = await invokeBridge<ArcRetentionPreviewResponse>(
          "arc.retention.preview",
          {
            institution_id: institutionId,
            exam_id: examId,
          },
        );
        setPurgePreview(res);
        setPurgeAuthBy("");
        setPurgeConfirmTitle("");
      } catch (err) {
        pushToast(getErrMsg(err, "Gagal memuat pratinjau dampak."), "error");
      }
    },
    [institutionId, pushToast],
  );

  const handlePurge = async () => {
    if (!purgePreview) return;
    try {
      const res = await invokeBridge<{
        purged_title: string;
        backup: { file_path: string };
      }>("arc.retention.purge", {
        institution_id: institutionId,
        exam_id: purgePreview.exam_id,
        authorized_by: purgeAuthBy.trim(),
        confirm_title: purgeConfirmTitle.trim(),
      });
      pushToast(
        `Kegiatan "${res.purged_title}" dihapus setelah backup (${res.backup.file_path}).`,
        "success",
      );
      setPurgePreview(null);
      await loadRetention();
      onEventsChanged?.();
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menghapus kegiatan."), "error");
    }
  };

  const browserColumns = useMemo<ColumnDef<ArcEventItem>[]>(
    () => [
      { accessorKey: "title", header: "Kegiatan" },
      { accessorKey: "year_label", header: "Tahun Ajaran" },
      { accessorKey: "exam_type_label", header: "Jenis" },
      {
        accessorKey: "state",
        header: "Status",
        cell: ({ row }) => examStateLabel(row.original.state),
      },
      {
        accessorKey: "package_count",
        header: "Paket ZIP",
        cell: ({ row }) => <span>{row.original.package_count}</span>,
      },
      {
        id: "actions",
        header: "Aksi",
        cell: ({ row }) => {
          const item = row.original;
          return (
            <div className="uc-actions">
              <IconButton
                label="Lihat detail read-only"
                icon={<Eye size={16} aria-hidden="true" />}
                onClick={() => void openDetail(item.id)}
              />
              {item.state === "COMPLETED" && (
                <IconButton
                  label="Arsipkan kegiatan"
                  icon={<Archive size={16} aria-hidden="true" />}
                  onClick={() => void handleArchiveEvent(item)}
                />
              )}
              <IconButton
                label="Ekspor paket arsip ZIP"
                icon={<PackageCheck size={16} aria-hidden="true" />}
                onClick={() => {
                  setPkgTarget(item);
                  setIncludePii(false);
                  setIncludeDocs(true);
                  setShowPackageModal(true);
                }}
              />
              <IconButton
                label="Duplikasi kebijakan ke draf baru"
                icon={<Copy size={16} aria-hidden="true" />}
                onClick={() => {
                  setDupTarget(item);
                  setDupTitle(`${item.title} (Salinan)`);
                  setDupYearId(years[0]?.id ?? item.year_id);
                  setDupSemester(item.semester_label);
                }}
              />
            </div>
          );
        },
      },
    ],
    [handleArchiveEvent, openDetail, years],
  );

  const retentionColumns = useMemo<ColumnDef<ArcRetentionEvent>[]>(
    () => [
      { accessorKey: "title", header: "Kegiatan" },
      { accessorKey: "year_label", header: "Tahun" },
      {
        accessorKey: "state",
        header: "Status",
        cell: ({ row }) => examStateLabel(row.original.state),
      },
      { accessorKey: "ends_on", header: "Tanggal Selesai" },
      {
        accessorKey: "age_days",
        header: "Umur (Hari)",
        cell: ({ row }) => <span>{row.original.age_days} hari</span>,
      },
      {
        id: "eligible",
        header: "Kelayakan",
        cell: ({ row }) => (
          <StatusIndicator
            tone={row.original.eligible_for_purge ? "warning" : "neutral"}
            label={row.original.eligible_for_purge ? "Siap Retensi" : "Aktif/Baru"}
          />
        ),
      },
      {
        id: "actions",
        header: "Aksi",
        cell: ({ row }) => (
          <div className="uc-actions">
            <IconButton
              label="Pratinjau dampak & hapus"
              variant="destructive"
              icon={<Trash2 size={16} aria-hidden="true" />}
              onClick={() => void openRetentionPreview(row.original.id)}
            />
          </div>
        ),
      },
    ],
    [openRetentionPreview],
  );

  return (
    <>
      <div className="uc-toolbar-row">
        <div className="uc-tabs" role="tablist" aria-label="Bagian arsip">
          <TabButton selected={tab === "browser"} onClick={() => setTab("browser")}>
            Arsip &amp; paket
          </TabButton>
          <TabButton
            selected={tab === "retention"}
            onClick={() => setTab("retention")}
          >
            Retensi &amp; pembersihan
          </TabButton>
        </div>
        {loading && <StatusIndicator tone="neutral" label="Memuat..." />}
      </div>

      {tab === "browser" ? (
        <section className="uc-panel">
          <div className="uc-panel-head">
            <h2>Kegiatan</h2>
            <div className="uc-filters">
              <select
                className="uc-select"
                aria-label="Filter tahun ajaran"
                value={yearFilter}
                onChange={(e) => setYearFilter(e.target.value)}
              >
                <option value="">Semua tahun ajaran</option>
                {years.map((y) => (
                  <option key={y.id} value={y.id}>
                    {y.label}
                  </option>
                ))}
              </select>
              <select
                className="uc-select"
                aria-label="Filter jenis ujian"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
              >
                <option value="">Semua jenis ujian</option>
                {examTypes.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.label}
                  </option>
                ))}
              </select>
              <select
                className="uc-select"
                aria-label="Filter status kegiatan"
                value={stateFilter}
                onChange={(e) => setStateFilter(e.target.value)}
              >
                <option value="">Semua status</option>
                {(["ARCHIVED", "COMPLETED", "DRAFT"] as const).map((s) => (
                  <option key={s} value={s}>
                    {examStateLabel(s)}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <DataTable
            data={items}
            columns={browserColumns}
            searchPlaceholder="Cari judul atau semester..."
            emptyTitle="Belum ada kegiatan"
            emptyDescription="Kegiatan yang selesai dapat diarsipkan dari sini."
            getCellAlign={(id) =>
              id === "package_count"
                ? "num"
                : id === "state"
                  ? "center"
                  : id === "actions"
                    ? "actions"
                    : "left"
            }
          />
        </section>
      ) : (
        <section className="uc-panel">
          <div className="uc-panel-head">
            <h2>Kandidat retensi</h2>
            <div className="uc-filters">
              <label className="uc-label" htmlFor="arc-min-age">
                Umur minimum (hari)
              </label>
              <input
                id="arc-min-age"
                className="uc-input"
                type="number"
                min={0}
                value={minAgeDays}
                onChange={(e) => setMinAgeDays(Math.max(0, Number(e.target.value) || 0))}
              />
            </div>
          </div>
          <div className="uc-toolbar">
            {retention?.last_good_backup ? (
              <StatusIndicator
                tone="success"
                label={`Backup retensi terakhir: ${retention.last_good_backup.file_path}`}
              />
            ) : (
              <StatusIndicator
                tone="warning"
                label="Belum ada backup retensi; backup dibuat otomatis sebelum penghapusan."
              />
            )}
          </div>
          <DataTable
            data={retention?.events ?? []}
            columns={retentionColumns}
            searchPlaceholder="Cari kegiatan..."
            emptyTitle="Tidak ada kandidat retensi"
            emptyDescription="Belum ada kegiatan yang melewati umur minimum."
            getCellAlign={(id) =>
              id === "age_days"
                ? "num"
                : id === "state" || id === "eligible"
                  ? "center"
                  : id === "actions"
                    ? "actions"
                    : "left"
            }
          />
        </section>
      )}

      <CRUDModal
        open={showDetailModal && detail !== null}
        title={detail ? `Detail arsip: ${detail.exam.title}` : "Detail arsip"}
        onClose={() => setShowDetailModal(false)}
        cancelLabel="Tutup"
      >
        {detail && (
          <div className="uc-stack">
            <dl className="uc-kv is-flush">
              <dt>Status</dt>
              <dd>
                {examStateLabel(detail.exam.state)}
                {detail.exam.is_archived ? " · terkunci (hanya baca)" : ""}
              </dd>
              <dt>Periode</dt>
              <dd>
                {detail.exam.starts_on} s.d. {detail.exam.ends_on} (
                {detail.exam.year_label})
              </dd>
              <dt>Peserta</dt>
              <dd>{detail.counts.participants}</dd>
              <dt>Ruang</dt>
              <dd>{detail.counts.rooms}</dd>
              <dt>Mata pelajaran</dt>
              <dd>{detail.counts.subjects}</dd>
              <dt>Dokumen</dt>
              <dd>{detail.counts.documents}</dd>
              <dt>Versi LPJ</dt>
              <dd>{detail.counts.lpj_versions}</dd>
              <dt>Jurnal keuangan</dt>
              <dd>{detail.counts.ledger_entries}</dd>
            </dl>
            <div className="uc-stack is-tight">
              <strong>Paket ZIP terdaftar ({detail.packages.length})</strong>
              {detail.packages.length === 0 ? (
                <span className="uc-sub">Belum ada paket arsip ZIP.</span>
              ) : (
                detail.packages.map((p) => (
                  <div key={p.id} className="uc-toolbar-row">
                    <span>
                      {p.file_path} ({p.file_count} berkas)
                    </span>
                    <Button
                      size="sm"
                      onClick={() => void handleVerifyPackage(p.id)}
                    >
                      <ShieldCheck size={14} aria-hidden="true" />
                      Verifikasi hash
                    </Button>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </CRUDModal>

      <CRUDModal
        open={showPackageModal && pkgTarget !== null}
        title="Ekspor paket arsip ZIP"
        onClose={() => setShowPackageModal(false)}
        onSubmit={() => void handleExportPackage()}
        submitLabel="Buat paket ZIP"
      >
        <div className="uc-stack is-tight">
          <p>
            Kegiatan: <strong>{pkgTarget?.title}</strong>
          </p>
          <CheckboxField
            label="Sertakan berkas dokumen yang sudah dibuat"
            checked={includeDocs}
            onChange={(e) => setIncludeDocs(e.target.checked)}
          />
          <CheckboxField
            label="Sertakan daftar identitas peserta dan petugas"
            checked={includePii}
            onChange={(e) => setIncludePii(e.target.checked)}
          />
        </div>
      </CRUDModal>

      <CRUDModal
        open={dupTarget !== null}
        title="Duplikasi kebijakan ke kegiatan baru"
        onClose={() => setDupTarget(null)}
        onSubmit={() => void handleDuplicate()}
        submitLabel="Duplikasi sebagai draf"
      >
        <div className="uc-stack">
          <p className="uc-sub">
            Menyalin kebijakan, ruang, mapel, struktur panitia, kategori anggaran, dan
            aturan honor tanpa data peserta atau riwayat pelaksanaan.
          </p>
          <TextField
            label="Judul kegiatan baru"
            required
            value={dupTitle}
            onChange={(e) => setDupTitle(e.target.value)}
          />
          <SelectField
            label="Tahun ajaran tujuan"
            value={dupYearId}
            onChange={(e) => setDupYearId(e.target.value)}
            options={years.map((y) => ({ value: y.id, label: y.label }))}
          />
          <TextField
            label="Semester"
            value={dupSemester}
            onChange={(e) => setDupSemester(e.target.value)}
          />
          <div className="uc-field-grid">
            <DateField
              label="Tanggal mulai"
              value={dupStartsOn}
              onChange={(e) => setDupStartsOn(e.target.value)}
            />
            <DateField
              label="Tanggal selesai"
              value={dupEndsOn}
              onChange={(e) => setDupEndsOn(e.target.value)}
            />
          </div>
        </div>
      </CRUDModal>

      <CRUDModal
        open={purgePreview !== null}
        title="Hapus permanen kegiatan"
        onClose={() => setPurgePreview(null)}
        onSubmit={purgePreview?.can_purge ? () => void handlePurge() : undefined}
        submitLabel="Backup & hapus permanen"
      >
        {purgePreview && (
          <div className="uc-stack">
            <div className="uc-alert is-danger" role="alert">
              <strong>{purgePreview.exam_title}</strong>
              <span>
                {purgePreview.total_affected_rows} baris data akan dihapus permanen.
                Backup retensi dibuat otomatis sebelum penghapusan.
              </span>
              {purgePreview.blockers.length > 0 && (
                <ul>
                  {purgePreview.blockers.map((b) => (
                    <li key={b}>{b}</li>
                  ))}
                </ul>
              )}
            </div>
            <TextField
              label="Pejabat atau operator yang mengotorisasi"
              required
              value={purgeAuthBy}
              onChange={(e) => setPurgeAuthBy(e.target.value)}
            />
            <TextField
              label="Ketik ulang judul kegiatan untuk konfirmasi"
              required
              value={purgeConfirmTitle}
              onChange={(e) => setPurgeConfirmTitle(e.target.value)}
              placeholder={purgePreview.exam_title}
            />
          </div>
        )}
      </CRUDModal>
    </>
  );
}
