import { useCallback, useEffect, useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { AppShell, type StageStatus } from "./components/shared/AppShell";
import {
  EventStrip,
  dateRange,
  examPhaseText,
  localToday,
} from "./components/shared/EventStrip";
import { longDate } from "./features/evt/DashboardPage";
import { DataTable } from "./components/shared/DataTable";
import { RowActions } from "./components/shared/RowActions";
import { ExportActionGroup } from "./components/ui/Button";
import { StatusIndicator, useToast } from "./components/ui/Feedback";
import { ConfirmDialog } from "./components/ui/Modal";
import { FirstRunWizard } from "./features/cfg/FirstRunWizard";
import { SettingsPage } from "./features/cfg/SettingsPage";
import type { OnboardingStatus } from "./features/cfg/types";
import { DashboardPage } from "./features/evt/DashboardPage";
import { EventsPage } from "./features/evt/EventsPage";
import { FinancePage, type FinanceTab } from "./features/fin/FinancePage";
import { LpjPage } from "./features/lpj/LpjPage";
import { ArchivePage } from "./features/arc/ArchivePage";
import { BackupPage } from "./features/bak/BackupPage";
import { AboutPage } from "./features/lic/AboutPage";
import type { ExamDashboardData, ExamItem } from "./features/evt/types";
import { MasterDataPage, type MasterTab } from "./features/mst/MasterDataPage";
import { ExecutionPage, type ExecutionTab } from "./features/ops/ExecutionPage";
import { CommitteePage, type CommitteeTab } from "./features/com/CommitteePage";
import { DocumentCenterPage } from "./features/doc/DocumentCenterPage";
import { ExpeditionPage } from "./features/exp/ExpeditionPage";
import { SeatingPage } from "./features/rom/SeatingPage";
import { InvigilationPage } from "./features/sch/InvigilationPage";
import { TimetablePage } from "./features/ses/TimetablePage";
import { TemplatesPage } from "./features/tpl/TemplatesPage";
import { TasksPage } from "./features/tsk/TasksPage";
import { invokeBridge } from "./lib/bridge";
import { normalizeRoute, type StageId } from "./lib/navigation";
import { useHashRoute } from "./lib/router";

interface AppInfo {
  app_version: string;
  bridge_version: string;
  python_version: string;
  platform: string;
  packages: Record<string, string>;
}

interface DiagnosticRow {
  id: string;
  name: string;
  version: string;
  status: string;
}

const EXEC_TABS: Record<string, ExecutionTab> = {
  "/execution": "monitor",
  "/execution/presensi": "students",
  "/execution/petugas": "staff",
  "/execution/insiden": "incidents",
};
const FIN_TABS: Record<string, FinanceTab> = {
  "/finance": "rab",
  "/finance/kas": "cashbook",
  "/finance/honor": "honor",
};
const COM_TABS: Record<string, CommitteeTab> = {
  "/committee": "roles",
  "/committee/program": "program",
  "/committee/rapat": "meetings",
  "/committee/ttd": "signatories",
};

const MASTER_TABS: Record<string, MasterTab> = {
  "/master/siswa": "students",
  "/master/guru": "staff",
  "/master/kelas": "classes",
  "/master/mapel": "subjects",
  "/master/ruang": "rooms",
  "/master/kualitas": "quality",
};

export function App() {
  const [rawRoute, navigate] = useHashRoute();
  const route = normalizeRoute(rawRoute);
  const { pushToast } = useToast();
  const [onboarding, setOnboarding] = useState<OnboardingStatus | null>(null);
  const [activeInstitutionId, setActiveInstitutionId] = useState<string>("");
  const [showAddInstitution, setShowAddInstitution] = useState(false);
  const [exams, setExams] = useState<ExamItem[]>([]);
  const [activeExamId, setActiveExamId] = useState<string>("");

  const [info, setInfo] = useState<AppInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmTarget, setConfirmTarget] = useState<string | null>(null);
  const [dashboard, setDashboard] = useState<ExamDashboardData | null>(null);

  const refreshBootstrap = useCallback(async () => {
    const [appInfo, onboard] = await Promise.all([
      invokeBridge<AppInfo>("app.info"),
      invokeBridge<OnboardingStatus>("cfg.onboarding.status"),
    ]);
    setInfo(appInfo);
    setOnboarding(onboard);
    if (onboard.institutions.length > 0) {
      setActiveInstitutionId((prev) =>
        onboard.institutions.some((i) => i.id === prev)
          ? prev
          : onboard.institutions[0].id
      );
    }
  }, []);

  const refreshExams = useCallback(async (institutionId: string) => {
    if (!institutionId) return;
    const res = await invokeBridge<{ items: ExamItem[] }>("evt.exams.list", {
      institution_id: institutionId,
    });
    setExams(res.items);
    setActiveExamId((prev) =>
      res.items.some((e) => e.id === prev) ? prev : (res.items[0]?.id ?? "")
    );
  }, []);

  useEffect(() => {
    let active = true;
    refreshBootstrap().catch((err: unknown) => {
      if (!active) return;
      setError(err instanceof Error ? err.message : "Gagal memuat data.");
    });
    return () => {
      active = false;
    };
  }, [refreshBootstrap]);

  useEffect(() => {
    if (!activeInstitutionId) return;
    void refreshExams(activeInstitutionId);
  }, [activeInstitutionId, refreshExams]);

  const activeInstitution = useMemo(
    () =>
      onboarding?.institutions.find((i) => i.id === activeInstitutionId) ??
      onboarding?.institutions[0] ??
      null,
    [onboarding, activeInstitutionId]
  );

  const activeExam = useMemo(
    () => exams.find((e) => e.id === activeExamId) ?? exams[0] ?? null,
    [exams, activeExamId]
  );

  useEffect(() => {
    if (!activeInstitutionId || !activeExam) {
      setDashboard(null);
      return;
    }
    let active = true;
    invokeBridge<ExamDashboardData>("evt.exams.dashboard", {
      institution_id: activeInstitutionId,
      exam_id: activeExam.id,
    })
      .then((res) => {
        if (active) setDashboard(res);
      })
      .catch(() => {
        if (active) setDashboard(null);
      });
    return () => {
      active = false;
    };
  }, [activeInstitutionId, activeExam, route]);

  const stageStatus = useMemo<Partial<Record<StageId, StageStatus>>>(() => {
    if (!dashboard) return {};
    const checks = dashboard.checklist.map((c) => c.done);
    return {
      persiapan: { warn: checks.filter((ok) => !ok).length, checks },
    };
  }, [dashboard]);

  const packageRows = useMemo<DiagnosticRow[]>(() => {
    if (!info) return [];
    return Object.entries(info.packages).map(([name, version]) => ({
      id: name,
      name,
      version,
      status: "Terpasang",
    }));
  }, [info]);

  const columns = useMemo<ColumnDef<DiagnosticRow, unknown>[]>(
    () => [
      { accessorKey: "name", header: "Komponen" },
      { accessorKey: "version", header: "Versi" },
      {
        accessorKey: "status",
        header: "Status",
        cell: ({ row }) => (
          <StatusIndicator label={row.original.status} tone="success" />
        ),
      },
      {
        id: "actions",
        header: "Aksi",
        enableSorting: false,
        cell: ({ row }) => (
          <RowActions
            itemLabel={row.original.name}
            onView={() =>
              pushToast(
                `${row.original.name} v${row.original.version}`,
                "info"
              )
            }
            onDelete={() => setConfirmTarget(row.original.name)}
          />
        ),
      },
    ],
    [pushToast]
  );

  if (onboarding?.needs_onboarding || showAddInstitution) {
    return (
      <main style={{ padding: 20 }}>
        <FirstRunWizard
          workspaceRoot={onboarding?.workspace_root ?? ""}
          levelPresets={onboarding?.level_presets ?? {}}
          allowCancel={showAddInstitution}
          onCancel={() => setShowAddInstitution(false)}
          onCompleted={(created) => {
            setShowAddInstitution(false);
            setActiveInstitutionId(created.id);
            void refreshBootstrap();
          }}
        />
      </main>
    );
  }

  const contextOptions =
    exams.length > 0
      ? exams.map((e) => ({ id: e.id, label: e.title }))
      : [{ id: "", label: "Belum ada kegiatan" }];

  return (
    <AppShell
      currentRoute={route}
      onNavigate={navigate}
      events={contextOptions}
      activeEventId={activeExam?.id ?? ""}
      onChangeEvent={setActiveExamId}
      institutionName={activeInstitution?.name ?? "Ujian Cerdas"}
      appVersion={info?.app_version ?? ""}
      stageStatus={stageStatus}
      pageMeta={{ "/events": exams.length }}
      strip={
        <EventStrip
          institutionId={activeInstitution?.id ?? ""}
          exam={activeExam}
        />
      }
      pageTitle={route === "/" ? longDate(localToday()) : undefined}
      pageDescription={
        activeExam && route === "/"
          ? examPhaseText(activeExam, localToday())
          : activeExam
          ? `${activeExam.title} · ${dateRange(activeExam.starts_on, activeExam.ends_on)}`
          : "Belum ada kegiatan ujian. Buat kegiatan di Ringkasan › Kegiatan ujian."
      }
    >
      {error && (
        <section className="uc-panel" role="alert">
          <div className="uc-panel-body uc-field-error">
            <strong>Status Bridge:</strong> {error}
          </div>
        </section>
      )}

      {route === "/events" && activeInstitution ? (
        <EventsPage
          institutionId={activeInstitution.id}
          exams={exams}
          activeExam={activeExam}
          onSelectExam={setActiveExamId}
          onExamsChanged={() => void refreshExams(activeInstitution.id)}
        />
      ) : route === "/timetable" && activeInstitution ? (
        <TimetablePage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
        />
      ) : route === "/seating" && activeInstitution ? (
        <SeatingPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
        />
      ) : route === "/invigilation" && activeInstitution ? (
        <InvigilationPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
        />
      ) : route in COM_TABS && activeInstitution ? (
        <CommitteePage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
          tab={COM_TABS[route]}
        />
      ) : route === "/tasks" && activeInstitution ? (
        <TasksPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
        />
      ) : route === "/expedition" && activeInstitution ? (
        <ExpeditionPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
        />
      ) : route in EXEC_TABS && activeInstitution ? (
        <ExecutionPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
          tab={EXEC_TABS[route]}
        />
      ) : route === "/documents" && activeInstitution ? (
        <DocumentCenterPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
        />
      ) : route in FIN_TABS && activeInstitution ? (
        <FinancePage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
          tab={FIN_TABS[route]}
        />
      ) : route === "/lpj" && activeInstitution ? (
        <LpjPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
        />
      ) : route === "/archive" && activeInstitution ? (
        <ArchivePage
          institutionId={activeInstitution.id}
          onEventsChanged={() => void refreshBootstrap()}
        />
      ) : route in MASTER_TABS && activeInstitution ? (
        <MasterDataPage
          institutionId={activeInstitution.id}
          tab={MASTER_TABS[route]}
          activeExam={activeExam}
        />
      ) : route === "/pengaturan" && activeInstitution ? (
        <SettingsPage
          institution={activeInstitution}
          levelPresets={onboarding?.level_presets ?? {}}
          onInstitutionUpdated={() => void refreshBootstrap()}
          onAddInstitution={() => setShowAddInstitution(true)}
        />
      ) : route === "/templates" && activeInstitution ? (
        <TemplatesPage institutionId={activeInstitution.id} />
      ) : route === "/backup" && activeInstitution ? (
        <BackupPage
          institutionId={activeInstitution.id}
          onRestored={() => void refreshBootstrap()}
        />
      ) : route === "/tentang" ? (
        <AboutPage info={info} />
      ) : route === "/diagnostik" ? (
        <DataTable
          data={packageRows}
          columns={columns}
          searchPlaceholder="Cari komponen..."
          enableSelection
          toolbarExtra={
            <ExportActionGroup
              onExportPdf={() => pushToast("Ekspor PDF siap di modul DOC", "info")}
              onExportExcel={() => pushToast("Ekspor Excel siap di modul DOC", "info")}
            />
          }
          getCellAlign={(id) => (id === "status" ? "center" : "left")}
        />
      ) : activeInstitution ? (
        <DashboardPage
          institutionId={activeInstitution.id}
          activeExam={activeExam}
          onNavigate={navigate}
        />
      ) : null}

      <ConfirmDialog
        open={confirmTarget !== null}
        title={`Tutup detail ${confirmTarget ?? ""}?`}
        impactMessage="Ini hanya simulasi dialog konfirmasi pada komponen diagnostik; tidak ada paket yang dihapus."
        confirmLabel="Konfirmasi"
        onCancel={() => setConfirmTarget(null)}
        onConfirm={() => {
          pushToast(`Konfirmasi dicatat untuk ${confirmTarget}`, "info");
          setConfirmTarget(null);
        }}
      />
    </AppShell>
  );
}
