/** Indonesian labels for backend state codes (UI copy only). */
const PLAN_STATE: Record<string, string> = {
  draft: "draf",
  validated: "tervalidasi",
  published: "terbit",
  superseded: "diganti",
};

export function planStateLabel(state: string): string {
  return PLAN_STATE[state] ?? state;
}

const EXAM_STATE: Record<string, string> = {
  DRAFT: "Draf",
  PREPARATION: "Persiapan",
  READY: "Siap",
  RUNNING: "Berlangsung",
  COMPLETED: "Selesai",
  ARCHIVED: "Diarsipkan",
};

export function examStateLabel(state: string): string {
  return EXAM_STATE[state] ?? state;
}

const BACKUP_KIND: Record<string, string> = {
  manual: "Manual",
  scheduled_startup: "Otomatis · saat dibuka",
  scheduled_close: "Otomatis · saat ditutup",
  pre_restore: "Pengaman sebelum restore",
};

export function backupKindLabel(kind: string): string {
  return BACKUP_KIND[kind] ?? kind;
}
