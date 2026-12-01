import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  CalendarClock,
  ClipboardCheck,
  Files,
  FileChartColumn,
  LayoutGrid,
  Menu,
  Activity,
  Settings,
  Check,
} from "lucide-react";
import { ThemeSwitcher } from "../../lib/theme";
import {
  STAGES,
  firstPageOf,
  resolvePage,
  type StageDef,
  type StageId,
} from "../../lib/navigation";
import appLogo from "../../assets/logo.svg";
import { ConfirmDialog } from "../ui/Modal";
import { Breadcrumb } from "./Breadcrumb";
import { PAGE_ACTIONS_ID } from "./PageActions";

export interface EventOption {
  id: string;
  label: string;
}

export interface StageStatus {
  /** Count of pending items needing action (drives the warning pip). */
  warn: number;
  /** Optional readiness checks: true = done, false = open. */
  checks?: boolean[];
}

export interface AppShellProps {
  currentRoute: string;
  onNavigate: (route: string) => void;
  events: EventOption[];
  activeEventId: string;
  onChangeEvent: (eventId: string) => void;
  institutionName: string;
  appVersion: string;
  stageStatus?: Partial<Record<StageId, StageStatus>>;
  /** Live meta shown right of a pane item, keyed by route. */
  pageMeta?: Record<string, string | number>;
  /** Routes whose pane item shows a warning pill instead of meta. */
  pageWarn?: Record<string, number>;
  strip?: ReactNode;
  /** Overrides the page title from navigation (e.g. today's date). */
  pageTitle?: string;
  pageDescription?: ReactNode;
  pageActions?: ReactNode;
  hasUnsavedChanges?: boolean;
  children: ReactNode;
}

const PANE_STORAGE_KEY = "ujian-cerdas:pane-hidden";

const STAGE_ICONS: Record<StageId, ReactNode> = {
  ringkasan: <LayoutGrid size={20} strokeWidth={1.75} aria-hidden="true" />,
  persiapan: <ClipboardCheck size={20} strokeWidth={1.75} aria-hidden="true" />,
  jadwal: <CalendarClock size={20} strokeWidth={1.75} aria-hidden="true" />,
  harih: <Activity size={20} strokeWidth={1.75} aria-hidden="true" />,
  dokumen: <Files size={20} strokeWidth={1.75} aria-hidden="true" />,
  laporan: <FileChartColumn size={20} strokeWidth={1.75} aria-hidden="true" />,
  sistem: <Settings size={20} strokeWidth={1.75} aria-hidden="true" />,
};

function readPaneHidden(): boolean {
  if (typeof window !== "undefined" && window.innerWidth <= 1024) return true;
  try {
    return window.localStorage.getItem(PANE_STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

export function AppShell({
  currentRoute,
  onNavigate,
  events,
  activeEventId,
  onChangeEvent,
  institutionName,
  appVersion,
  stageStatus = {},
  pageMeta = {},
  pageWarn = {},
  strip,
  pageTitle,
  pageDescription,
  pageActions,
  hasUnsavedChanges = false,
  children,
}: AppShellProps) {
  const [paneHidden, setPaneHidden] = useState<boolean>(readPaneHidden);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const hamburgerRef = useRef<HTMLButtonElement>(null);
  const { stage, page, section } = resolvePage(currentRoute);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && drawerOpen) {
        e.preventDefault();
        setDrawerOpen(false);
        hamburgerRef.current?.focus();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen]);

  function toggleNav() {
    if (window.innerWidth <= 800) {
      setDrawerOpen((v) => !v);
      return;
    }
    setPaneHidden((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(PANE_STORAGE_KEY, next ? "1" : "0");
      } catch {
        // Ignore storage write errors.
      }
      return next;
    });
  }

  const [pendingLeave, setPendingLeave] = useState<
    { kind: "route" | "event"; target: string } | null
  >(null);

  function navigateNow(route: string) {
    setDrawerOpen(false);
    onNavigate(route);
  }

  function safeNavigate(route: string) {
    if (hasUnsavedChanges) {
      setPendingLeave({ kind: "route", target: route });
      return;
    }
    navigateNow(route);
  }

  function handleEventChange(nextId: string) {
    if (hasUnsavedChanges) {
      setPendingLeave({ kind: "event", target: nextId });
      return;
    }
    onChangeEvent(nextId);
  }

  function confirmLeave() {
    const pending = pendingLeave;
    setPendingLeave(null);
    if (!pending) return;
    if (pending.kind === "route") navigateNow(pending.target);
    else onChangeEvent(pending.target);
  }

  const mainStages = STAGES.filter((s) => s.id !== "sistem");
  const systemStage = STAGES.find((s) => s.id === "sistem") as StageDef;

  function renderStage(s: StageDef) {
    const active = s.id === stage.id;
    const warn = stageStatus[s.id]?.warn ?? 0;
    return (
      <button
        key={s.id}
        type="button"
        className="uc-stage"
        aria-current={active ? "true" : undefined}
        aria-label={`${s.number ? `Tahap ${s.number}: ` : ""}${s.label}${warn ? `, ${warn} perlu tindakan` : ""}`}
        onClick={() => safeNavigate(firstPageOf(s))}
      >
        {s.number && <span className="uc-stage-n">{s.number}</span>}
        <span className="uc-stage-ring">
          {STAGE_ICONS[s.id]}
          {warn > 0 && <span className="uc-stage-pip" aria-hidden="true" />}
        </span>
        <span className="uc-stage-t">{s.label}</span>
      </button>
    );
  }

  const status = stageStatus[stage.id];
  const checks = status?.checks ?? [];
  const doneCount = checks.filter(Boolean).length;
  const activeEvent = events.find((e) => e.id === activeEventId);

  const crumbs = [
    { label: "Ujian Cerdas", route: "/" },
    { label: stage.label, route: firstPageOf(stage) },
    ...(section ? [{ label: section }] : []),
    { label: page.label },
  ];

  const shellClass = [
    "uc-app",
    paneHidden ? "is-mini" : "",
    drawerOpen ? "is-drawer" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={shellClass}>
      <div
        className="uc-scrim"
        aria-hidden="true"
        onClick={() => {
          setDrawerOpen(false);
          hamburgerRef.current?.focus();
        }}
      />
      <aside className="uc-sb" aria-label="Navigasi utama">
        <nav className="uc-rail" aria-label="Tahap kegiatan">
          <div className="uc-rail-logo">
            <img src={appLogo} alt="Ujian Cerdas" width={40} height={40} />
          </div>
          {mainStages.map(renderStage)}
          <div className="uc-rail-sp" />
          {renderStage(systemStage)}
        </nav>
        <div className="uc-pane">
          <div className="uc-pane-h">
            {stage.number && <span className="uc-pane-n">Tahap {stage.number}</span>}
            <b>{stage.label}</b>
            {checks.length > 0 && (
              <>
                <div
                  className="uc-pane-prog"
                  role="img"
                  aria-label={`${doneCount} dari ${checks.length} siap`}
                >
                  {checks.map((ok, i) => (
                    <i key={i} className={ok ? "is-ok" : "is-warn"} />
                  ))}
                </div>
                <small>
                  {doneCount} dari {checks.length} siap
                </small>
              </>
            )}
          </div>
          <nav className="uc-pane-nav" aria-label={`Halaman ${stage.label}`}>
            {stage.sections.map((sec, si) => (
              <div key={sec.label ?? si}>
                {sec.label && <div className="uc-pane-sec">{sec.label}</div>}
                {sec.pages.map((p) => {
                  const current = p.route === page.route;
                  const warn = pageWarn[p.route] ?? 0;
                  const meta = pageMeta[p.route];
                  return (
                    <button
                      key={p.route}
                      type="button"
                      className="uc-pi"
                      aria-current={current ? "page" : undefined}
                      onClick={() => safeNavigate(p.route)}
                    >
                      <span className="uc-pi-l">{p.label}</span>
                      {warn > 0 ? (
                        <span className="uc-pi-m">
                          <span className="uc-pi-warn">{warn}</span>
                        </span>
                      ) : meta === "done" ? (
                        <span className="uc-pi-m" aria-label="selesai">
                          <Check size={14} aria-hidden="true" />
                        </span>
                      ) : meta !== undefined ? (
                        <span className="uc-pi-m">{meta}</span>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            ))}
          </nav>
          <div className="uc-pane-f">
            <b>{institutionName}</b>
            Ujian Cerdas {appVersion} · freeware
          </div>
        </div>
      </aside>

      <div className="uc-main">
        <header className="uc-topbar">
          <button
            ref={hamburgerRef}
            type="button"
            className="uc-ib"
            aria-label="Tampilkan atau sembunyikan panel navigasi"
            aria-expanded={drawerOpen || !paneHidden}
            onClick={toggleNav}
          >
            <Menu size={18} aria-hidden="true" />
          </button>
          <Breadcrumb items={crumbs} onNavigate={safeNavigate} />
          <div className="uc-topbar-r">
            <label className="uc-evsel" title={activeEvent?.label}>
              <span className="uc-evsel-dot" aria-hidden="true" />
              <span className="uc-visually-hidden">Kegiatan aktif</span>
              <select
                value={activeEventId}
                onChange={(e) => handleEventChange(e.target.value)}
              >
                {events.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {ev.label}
                  </option>
                ))}
              </select>
            </label>
            <ThemeSwitcher />
          </div>
        </header>
        {strip}
        <main className="uc-content">
          <div className="uc-wrap">
            <div className="uc-page-h">
              <div>
                <div className="uc-eyebrow">
                  {stage.number && <span className="uc-eyebrow-n">{stage.number}</span>}
                  {stage.label}
                  {section ? ` · ${section}` : ""}
                </div>
                <h1>{pageTitle ?? page.title}</h1>
                {pageDescription && <p>{pageDescription}</p>}
              </div>
              <div className="uc-actions" id={PAGE_ACTIONS_ID}>
                {pageActions}
              </div>
            </div>
            <div className="uc-page-b">{children}</div>
          </div>
        </main>
      </div>
      <ConfirmDialog
        open={pendingLeave !== null}
        title="Buang perubahan yang belum disimpan?"
        impactMessage={
          pendingLeave?.kind === "event"
            ? "Perubahan di halaman ini belum disimpan dan akan hilang jika Anda berganti kegiatan."
            : "Perubahan di halaman ini belum disimpan dan akan hilang jika Anda pindah halaman."
        }
        confirmLabel="Buang perubahan"
        cancelLabel="Tetap di sini"
        onConfirm={confirmLeave}
        onCancel={() => setPendingLeave(null)}
      />
    </div>
  );
}
