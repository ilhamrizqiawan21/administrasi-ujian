import type { CSSProperties, ReactNode } from "react";

export interface TimeBlock {
  id: string;
  lane: number;
  start: string; // "07:30"
  end: string;
  title: string;
  sub?: string;
  /** chart token index 1..6 for category colour; omit for neutral */
  category?: number;
  /** Use the primary colour (e.g. a card spanning several categories). */
  accent?: boolean;
  locked?: boolean;
  conflict?: boolean;
  onClick?: () => void;
}

export interface TimeAxisProps {
  lanes: ReactNode[];
  blocks: TimeBlock[];
  /** pixels per minute */
  ppm?: number;
  ariaLabel: string;
  /** Shared [start,end] minutes so several axes line up. */
  window?: [number, number];
  showAxis?: boolean;
}

export function toMinutes(hhmm: string): number {
  const [h, m] = hhmm.replace(".", ":").split(":").map(Number);
  return h * 60 + (m || 0);
}

export function fmtClock(hhmm: string): string {
  return hhmm.slice(0, 5).replace(":", ".");
}

/** Window rounded to whole hours around all blocks. */
export function axisWindow(blocks: Pick<TimeBlock, "start" | "end">[]): [number, number] {
  if (blocks.length === 0) return [7 * 60, 12 * 60];
  const s = Math.min(...blocks.map((b) => toMinutes(b.start)));
  const e = Math.max(...blocks.map((b) => toMinutes(b.end)));
  return [Math.floor(s / 60) * 60, Math.ceil(e / 60) * 60];
}

export function TimeAxis({
  lanes,
  blocks,
  ppm = 1.25,
  ariaLabel,
  window: win,
  showAxis = true,
}: TimeAxisProps) {
  const [s, e] = win ?? axisWindow(blocks);
  const height = (e - s) * ppm;
  const marks: number[] = [];
  for (let m = s; m <= e; m += 30) marks.push(m);
  const n = Math.max(1, lanes.length);
  const laneStyle: CSSProperties = { gridTemplateColumns: `repeat(${n}, 1fr)` };
  const hasLaneLabels = lanes.some((l) => l !== null && l !== undefined && l !== false);

  return (
    <div className="uc-tl-wrap" role="group" aria-label={ariaLabel}>
      {hasLaneLabels && (
        <div className={`uc-lanehd${showAxis ? "" : " no-axis"}`} style={laneStyle}>
          {lanes.map((l, i) => (
            <span key={i}>{l}</span>
          ))}
        </div>
      )}
      <div className={`uc-tl${showAxis ? "" : " no-axis"}`}>
        {showAxis && (
        <div className="uc-tl-axis" style={{ height }}>
          {marks
            .filter((m) => m % 60 === 0)
            .map((m) => (
              <span key={m} style={{ top: (m - s) * ppm }}>
                {String(Math.floor(m / 60)).padStart(2, "0")}.00
              </span>
            ))}
        </div>
        )}
        <div className="uc-tl-body" style={{ height }}>
          {marks.map((m) => (
            <div
              key={m}
              className={`uc-tl-line${m % 60 ? " is-half" : ""}`}
              style={{ top: (m - s) * ppm }}
            />
          ))}
          <div className="uc-tl-lanes" style={laneStyle}>
            {lanes.map((_, i) => (
              <div key={i} />
            ))}
          </div>
          {blocks.map((b) => {
            const top = (toMinutes(b.start) - s) * ppm;
            const h = (toMinutes(b.end) - toMinutes(b.start)) * ppm;
            const style: CSSProperties = {
              top: top + 1,
              height: h - 2,
              left: `calc(${(b.lane / n) * 100}% + 3px)`,
              width: `calc(${100 / n}% - 6px)`,
              ...(b.category
                ? { ["--cat" as string]: `var(--chart-${b.category})` }
                : b.accent
                  ? { ["--cat" as string]: "var(--primary)" }
                  : {}),
            };
            const cls = `uc-ev${b.locked ? " is-lock" : ""}${b.conflict ? " is-conf" : ""}`;
            const label = `${b.conflict ? "Konflik: " : ""}${b.title}, ${fmtClock(b.start)}–${fmtClock(b.end)}${b.sub ? `, ${b.sub}` : ""}`;
            const body = (
              <>
                <b>{b.title}</b>
                {h > 34 && (
                  <small>
                    {fmtClock(b.start)}–{fmtClock(b.end)}
                    {b.sub && h <= 52 ? ` · ${b.sub}` : ""}
                  </small>
                )}
                {b.sub && h > 52 && <small>{b.sub}</small>}
              </>
            );
            return b.onClick ? (
              <button
                key={b.id}
                type="button"
                className={cls}
                style={style}
                aria-label={label}
                onClick={b.onClick}
              >
                {body}
              </button>
            ) : (
              <div key={b.id} className={cls} style={style} aria-label={label}>
                {body}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
