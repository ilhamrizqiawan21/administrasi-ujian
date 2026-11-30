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
