import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

export const PAGE_ACTIONS_ID = "uc-page-actions";

/** Renders primary page actions into the shell page header (right side). */
export function PageActions({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<HTMLElement | null>(null);
  useEffect(() => {
    setTarget(document.getElementById(PAGE_ACTIONS_ID));
  }, []);
  // Outside the shell (tests, standalone pages) render inline.
  if (!target) return <div className="uc-actions">{children}</div>;
  return createPortal(children, target);
}
