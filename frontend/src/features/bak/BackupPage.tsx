import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArchiveRestore,
  DatabaseBackup,
  RefreshCw,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import type { ColumnDef } from "@tanstack/react-table";
import { DataTable } from "../../components/shared/DataTable";
import { PageActions } from "../../components/shared/PageActions";
import { Button, IconButton, TabButton } from "../../components/ui/Button";
import { StatusIndicator, useToast } from "../../components/ui/Feedback";
import { CheckboxField, TextField } from "../../components/ui/FormFields";
import { ConfirmDialog, CRUDModal } from "../../components/ui/Modal";
import { invokeBridge } from "../../lib/bridge";
import { backupKindLabel } from "../../lib/labels";
import type {
  BackupRecordItem,
  BackupScheduleItem,
  RecoveryDiagnostics,
  RestorePreviewResult,
} from "./types";

interface BackupPageProps {
  institutionId: string;
  onRestored?: () => void;
}

function getErrMsg(err: unknown, fallback: string): string {
  return err instanceof Error ? err.message : fallback;
}

export function BackupPage({ institutionId, onRestored }: BackupPageProps) {
  const { pushToast } = useToast();
  const [tab, setTab] = useState<"backups" | "schedule" | "recovery">("backups");
  const [loading, setLoading] = useState(false);

  // Backups & Restore
  const [backups, setBackups] = useState<BackupRecordItem[]>([]);
  const [restorePreview, setRestorePreview] = useState<RestorePreviewResult | null>(
    null,
  );
  const [manualPath, setManualPath] = useState("");
  const [restoreConfirmOpen, setRestoreConfirmOpen] = useState(false);
  const [restoring, setRestoring] = useState(false);

  // Schedule
  const [schedule, setSchedule] = useState<BackupScheduleItem | null>(null);
  const [autoStartup, setAutoStartup] = useState(true);
  const [autoClose, setAutoClose] = useState(true);
  const [retentionCount, setRetentionCount] = useState(7);

  // Recovery
  const [diag, setDiag] = useState<RecoveryDiagnostics | null>(null);

  const loadBackups = useCallback(async () => {
    setLoading(true);
    try {
      const res = await invokeBridge<{ items: BackupRecordItem[] }>("bak.list", {
        institution_id: institutionId,
      });
      setBackups(res.items);
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal memuat daftar backup."), "error");
    } finally {
      setLoading(false);
    }
  }, [institutionId, pushToast]);

  const loadSchedule = useCallback(async () => {
    setLoading(true);
    try {
      const res = await invokeBridge<BackupScheduleItem>("bak.schedule.get", {
        institution_id: institutionId,
      });
      setSchedule(res);
      setAutoStartup(res.auto_on_startup);
      setAutoClose(res.auto_on_close);
      setRetentionCount(res.retention_count);
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal memuat jadwal backup."), "error");
    } finally {
      setLoading(false);
    }
  }, [institutionId, pushToast]);

  const loadRecovery = useCallback(async () => {
    setLoading(true);
    try {
      const res = await invokeBridge<RecoveryDiagnostics>(
        "bak.recovery.diagnose",
        { institution_id: institutionId },
      );
      setDiag(res);
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal memuat diagnostik pemulihan."), "error");
    } finally {
      setLoading(false);
    }
  }, [institutionId, pushToast]);

  useEffect(() => {
    if (tab === "backups") void loadBackups();
    else if (tab === "schedule") void loadSchedule();
    else void loadRecovery();
  }, [tab, loadBackups, loadSchedule, loadRecovery]);

  const handleCreateBackup = async () => {
    try {
      const res = await invokeBridge<BackupRecordItem>("bak.create", {
        institution_id: institutionId,
        kind: "manual",
      });
      pushToast(`Backup ZIP berhasil dibuat: ${res.file_path}`, "success");
      await loadBackups();
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal membuat backup."), "error");
    }
  };

  const handleVerify = useCallback(
    async (backupId: string) => {
      try {
        const res = await invokeBridge<{ valid: boolean; errors: string[] }>(
          "bak.verify",
          { institution_id: institutionId, backup_id: backupId },
        );
        pushToast(
          res.valid
            ? "Backup valid: checksum dan integritas SQLite terverifikasi."
            : `Backup bermasalah: ${res.errors.join("; ")}`,
          res.valid ? "success" : "error",
        );
      } catch (err) {
        pushToast(getErrMsg(err, "Gagal memverifikasi backup."), "error");
      }
    },
    [institutionId, pushToast],
  );

  const handlePreviewRestore = useCallback(
    async (filePath: string) => {
      try {
        const res = await invokeBridge<RestorePreviewResult>(
          "bak.restore.preview",
          { institution_id: institutionId, file_path: filePath },
        );
        setRestorePreview(res);
      } catch (err) {
        pushToast(getErrMsg(err, "Gagal memvalidasi file backup."), "error");
      }
    },
    [institutionId, pushToast],
  );

  const handleApplyRestore = async () => {
    if (!restorePreview) return;
    setRestoring(true);
    try {
      await invokeBridge("bak.restore.apply", {
        institution_id: institutionId,
        file_path: restorePreview.file_path,
      });
      pushToast("Data berhasil dipulihkan. Backup pengaman sudah dibuat.", "success");
      setRestoreConfirmOpen(false);
      setRestorePreview(null);
      await loadBackups();
      onRestored?.();
    } catch (err) {
      setRestoreConfirmOpen(false);
      pushToast(getErrMsg(err, "Gagal memulihkan data."), "error");
    } finally {
      setRestoring(false);
    }
  };

  const handleSaveSchedule = async () => {
    try {
      const res = await invokeBridge<BackupScheduleItem>("bak.schedule.save", {
        institution_id: institutionId,
        auto_on_startup: autoStartup,
        auto_on_close: autoClose,
        retention_count: retentionCount,
      });
      setSchedule(res);
      pushToast("Pengaturan jadwal backup disimpan.", "success");
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menyimpan jadwal backup."), "error");
    }
  };

  const handleRunScheduled = async () => {
    try {
      const res = await invokeBridge<{ status: string; pruned_count: number }>(
        "bak.schedule.run",
        { institution_id: institutionId, trigger: "startup" },
      );
      pushToast(
        `Backup terjadwal selesai (${res.status}), ${res.pruned_count} arsip lama dipangkas.`,
        res.status === "ok" ? "success" : "error",
      );
      await loadSchedule();
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menjalankan backup terjadwal."), "error");
    }
  };

  const handleRepair = async () => {
    try {
      const res = await invokeBridge<{
        cleaned_jobs: number;
        cleaned_temp_files: number;
        diagnostics: RecoveryDiagnostics;
      }>("bak.recovery.repair", {
        institution_id: institutionId,
        clean_temp_files: true,
        mark_interrupted_jobs: true,
      });
      setDiag(res.diagnostics);
      pushToast(
        `Pemulihan selesai: ${res.cleaned_jobs} job terhenti, ${res.cleaned_temp_files} file sementara dibersihkan.`,
        "success",
      );
    } catch (err) {
      pushToast(getErrMsg(err, "Gagal menjalankan pemulihan."), "error");
    }
  };

  const columns = useMemo<ColumnDef<BackupRecordItem>[]>(
    () => [
      { accessorKey: "file_path", header: "Berkas backup" },
      {
        accessorKey: "kind",
        header: "Jenis",
        cell: ({ row }) => backupKindLabel(row.original.kind),
      },
      {
        accessorKey: "byte_size",
        header: "Ukuran",
        cell: ({ row }) => (
          <span>{Math.max(1, Math.round(row.original.byte_size / 1024))} KB</span>
        ),
      },
      {
        accessorKey: "status",
        header: "Status",
        cell: ({ row }) => (
          <StatusIndicator
            tone={row.original.status === "valid" ? "success" : "destructive"}
            label={row.original.status === "valid" ? "Valid" : "Rusak"}
          />
        ),
      },
      {
        id: "actions",
        header: "Aksi",
        cell: ({ row }) => (
          <div className="uc-actions">
            <IconButton
              label="Verifikasi checksum dan integritas"
              icon={<ShieldCheck size={16} aria-hidden="true" />}
              onClick={() => void handleVerify(row.original.id)}
            />
            <IconButton
              label="Pulihkan dari backup ini"
              icon={<ArchiveRestore size={16} aria-hidden="true" />}
              onClick={() => void handlePreviewRestore(row.original.file_path)}
            />
          </div>
        ),
      },
    ],
    [handlePreviewRestore, handleVerify],
  );

  return (
    <>
      {tab === "backups" && (
        <PageActions>
          <Button variant="primary" onClick={() => void handleCreateBackup()}>
            <DatabaseBackup size={16} aria-hidden="true" />
            Buat backup sekarang
          </Button>
        </PageActions>
      )}

      <div className="uc-toolbar-row">
        <div className="uc-tabs" role="tablist" aria-label="Bagian backup">
          <TabButton selected={tab === "backups"} onClick={() => setTab("backups")}>
            Backup &amp; pemulihan
          </TabButton>
          <TabButton selected={tab === "schedule"} onClick={() => setTab("schedule")}>
            Jadwal &amp; retensi
          </TabButton>
          <TabButton selected={tab === "recovery"} onClick={() => setTab("recovery")}>
            Diagnostik
          </TabButton>
        </div>
        {loading && <StatusIndicator tone="neutral" label="Memuat..." />}
      </div>

      {tab === "backups" && (
        <>
          <section className="uc-panel">
            <div className="uc-panel-head">
              <h2>Daftar backup</h2>
            </div>
            <DataTable
              data={backups}
              columns={columns}
              searchPlaceholder="Cari berkas atau jenis backup..."
              emptyTitle="Belum ada backup"
              emptyDescription="Buat backup pertama sebelum mengubah data penting."
              getCellAlign={(id) =>
                id === "byte_size"
                  ? "num"
                  : id === "status"
                    ? "center"
                    : id === "actions"
                      ? "actions"
                      : "left"
              }
            />
          </section>

          <section className="uc-panel">
            <div className="uc-panel-head">
              <h2>Pulihkan dari berkas lain</h2>
            </div>
            <div className="uc-panel-body">
              <form
                className="uc-filters"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (manualPath.trim()) void handlePreviewRestore(manualPath.trim());
                }}
              >
                <TextField
                  label="Path ZIP di dalam folder workspace"
                  hint="Salin berkas backup ke folder backups/ lalu tulis path-nya, misalnya backups/nama.zip."
                  value={manualPath}
                  onChange={(e) => setManualPath(e.target.value)}
                />
                <Button type="submit" disabled={!manualPath.trim()}>
                  <ArchiveRestore size={16} aria-hidden="true" />
                  Periksa backup
                </Button>
              </form>
            </div>
          </section>
        </>
      )}

      {tab === "schedule" && (
        <section className="uc-panel">
          <div className="uc-panel-head">
            <h2>Backup otomatis</h2>
            <div className="uc-actions">
              <Button size="sm" onClick={() => void handleRunScheduled()}>
                <RefreshCw size={14} aria-hidden="true" />
                Jalankan sekarang
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => void handleSaveSchedule()}
              >
                Simpan jadwal
              </Button>
            </div>
          </div>
          <div className="uc-panel-body uc-stack">
            <div className="uc-stack is-tight">
              <CheckboxField
                label="Backup otomatis saat aplikasi dibuka"
                checked={autoStartup}
                onChange={(e) => setAutoStartup(e.target.checked)}
              />
              <CheckboxField
                label="Backup otomatis saat aplikasi ditutup"
                checked={autoClose}
                onChange={(e) => setAutoClose(e.target.checked)}
              />
            </div>
            <div className="uc-field-grid">
              <TextField
                label="Jumlah backup otomatis yang disimpan"
                hint="Backup manual dan backup pengaman tidak ikut dihapus."
                type="number"
                min={1}
                max={365}
                value={retentionCount}
                onChange={(e) =>
                  setRetentionCount(Math.max(1, Number(e.target.value) || 1))
                }
              />
            </div>
            {schedule?.last_status === "failed" && (
              <div className="uc-alert is-danger" role="alert">
                <strong>Backup otomatis terakhir gagal</strong>
                <span>{schedule.last_error}</span>
              </div>
            )}
          </div>
        </section>
      )}

      {tab === "recovery" && diag && (
        <section className="uc-panel">
          <div className="uc-panel-head">
            <StatusIndicator
              tone={diag.healthy ? "success" : "warning"}
              label={diag.healthy ? "Workspace sehat" : "Perlu pembersihan"}
            />
            <Button variant="primary" size="sm" onClick={() => void handleRepair()}>
              <Wrench size={14} aria-hidden="true" />
              Bersihkan pekerjaan terhenti &amp; berkas sementara
            </Button>
          </div>
          <div className="uc-panel-body uc-stack">
            <dl className="uc-kv is-flush">
              <dt>Integritas database</dt>
              <dd>{diag.integrity_ok ? "Baik" : "Gagal"}</dd>
              <dt>Relasi data (foreign key)</dt>
              <dd>{diag.foreign_keys_ok ? "Baik" : "Gagal"}</dd>
              <dt>Pekerjaan terhenti</dt>
              <dd>{diag.interrupted_jobs.length}</dd>
              <dt>Berkas sementara</dt>
              <dd>{diag.temp_files.length}</dd>
            </dl>
            {diag.guidance.length > 0 && (
              <div className="uc-alert">
                <strong>Panduan pemulihan</strong>
                <ul>
                  {diag.guidance.map((g, idx) => (
                    <li key={idx}>{g}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </section>
      )}

      <CRUDModal
        open={restorePreview !== null && !restoreConfirmOpen}
        title="Pratinjau restore"
        onClose={() => setRestorePreview(null)}
        onSubmit={
          restorePreview?.can_restore ? () => setRestoreConfirmOpen(true) : undefined
        }
        submitLabel="Lanjutkan restore"
      >
        {restorePreview && (
          <div className="uc-stack">
            <dl className="uc-kv is-flush">
              <dt>Berkas</dt>
              <dd>{restorePreview.file_path}</dd>
              <dt>Lembaga</dt>
              <dd>{restorePreview.counts.institutions ?? 0}</dd>
              <dt>Siswa</dt>
              <dd>{restorePreview.counts.students ?? 0}</dd>
              <dt>Guru &amp; staf</dt>
              <dd>{restorePreview.counts.staff ?? 0}</dd>
              <dt>Kegiatan</dt>
              <dd>{restorePreview.counts.exams ?? 0}</dd>
            </dl>
            {restorePreview.can_restore ? (
              <StatusIndicator
                tone="success"
                label="Checksum, path, dan integritas database lulus"
              />
            ) : (
              <div className="uc-alert is-danger" role="alert">
                <strong>Backup tidak dapat dipulihkan</strong>
                <ul>
                  {restorePreview.errors.map((e) => (
                    <li key={e}>{e}</li>
                  ))}
                </ul>
              </div>
            )}
            {restorePreview.can_restore && restorePreview.needs_migration && (
              <div className="uc-alert is-warning" role="status">
                <strong>Backup dari versi aplikasi lama</strong>
                <span>
                  Struktur datanya akan diperbarui otomatis ke versi aplikasi ini saat
                  dipulihkan.
                </span>
              </div>
            )}
          </div>
        )}
      </CRUDModal>

      <ConfirmDialog
        open={restoreConfirmOpen}
        title="Pulihkan data dari backup?"
        impactMessage="Seluruh data di workspace ini (semua lembaga) akan diganti dengan isi backup. Backup pengaman dari kondisi saat ini dibuat otomatis lebih dulu, dan bila pemulihan gagal data dikembalikan seperti semula."
        confirmLabel="Ganti data & pulihkan"
        loading={restoring}
        onConfirm={() => void handleApplyRestore()}
        onCancel={() => setRestoreConfirmOpen(false)}
      />
    </>
  );
}
