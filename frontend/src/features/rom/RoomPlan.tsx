import type { CSSProperties } from "react";
import { levelCategory } from "../evt/DashboardPage";
import type { SeatItem } from "./types";

export interface RoomPlanProps {
  rows: number;
  cols: number;
  boardPosition: "top" | "bottom";
  seats: SeatItem[];
  selectedSeatId: string | null;
  onSeat: (seat: SeatItem) => void;
}

/** Real room plan (mockup "denah"): board, invigilator desk, windows, door,
    aisle splitting the desk columns, one button per seat. */
export function RoomPlan({
  rows,
  cols,
  boardPosition,
  seats,
  selectedSeatId,
  onSeat,
}: RoomPlanProps) {
  const aisleAfter = cols >= 4 ? Math.ceil(cols / 2) : 0;
  const levels = [...new Set(seats.map((s) => s.participant?.level_label).filter(Boolean))] as string[];
  levels.sort();
  const gridCols = Array.from({ length: cols }, (_, i) =>
    aisleAfter && i === aisleAfter ? "28px minmax(120px, 1fr)" : "minmax(120px, 1fr)"
  ).join(" ");
  const front = (
    <div className="uc-plan-front">
      <div className="uc-plan-board" role="img" aria-label="Papan tulis">
        <span>Papan tulis</span>
      </div>
      <div className="uc-plan-tdesk" role="img" aria-label="Meja pengawas">
        <span>Pengawas</span>
      </div>
    </div>
  );

  return (
    <div className={`uc-plan${boardPosition === "bottom" ? " is-board-bottom" : ""}`}>
      <div className="uc-plan-wall" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <div className="uc-plan-door" aria-hidden="true">
        <span>Pintu</span>
      </div>
      {boardPosition === "top" && front}
      <div
        className="uc-plan-rows"
        style={{ gridTemplateColumns: gridCols, gridTemplateRows: `repeat(${rows}, auto)` }}
        role="group"
        aria-label="Meja peserta"
      >
        {aisleAfter > 0 && (
          <span
            className="uc-plan-aisle"
            aria-hidden="true"
            style={{ gridColumn: aisleAfter + 1, gridRow: `1 / span ${rows}` }}
          >
            Lorong
          </span>
        )}
        {seats.map((seat) => {
          const p = seat.participant;
          const col = seat.desk_col + (aisleAfter && seat.desk_col > aisleAfter ? 1 : 0);
          const lvl = p?.level_label ?? "";
          const cat = lvl ? levelCategory(`Kelas ${lvl}`, levels.indexOf(lvl)) : 0;
          const disabled = seat.enabled === 0;
          const cls = [
            "uc-desk",
            !p || disabled ? "is-empty" : "",
            seat.locked ? "is-lock" : "",
            selectedSeatId === seat.id ? "is-sel" : "",
          ]
            .filter(Boolean)
            .join(" ");
          const style: CSSProperties = {
            gridColumn: col,
            gridRow: seat.desk_row,
            ...(cat ? { ["--cat" as string]: `var(--chart-${cat})` } : {}),
          };
          const label = `Meja ${seat.seat_code}${seat.accessible ? ", akses khusus" : ""}${
            seat.locked ? ", terkunci" : ""
          }: ${disabled ? "nonaktif" : p ? `${p.display_name}, ${p.participant_number ?? "tanpa nomor"}, kelas ${p.class_label}` : "kosong"}`;
          return (
            <button
              key={seat.id}
              type="button"
              className={cls}
              style={style}
              aria-label={label}
              aria-pressed={selectedSeatId === seat.id}
              disabled={disabled}
              onClick={() => onSeat(seat)}
            >
              <span className="uc-desk-top">
                <span>
                  {seat.seat_code}
                  {seat.accessible ? " · A" : ""}
                </span>
                <span>{seat.locked ? "Kunci" : lvl}</span>
              </span>
              <b>{disabled ? "Nonaktif" : p ? p.display_name : "Kosong"}</b>
              {p && !disabled && <small>{p.participant_number ?? "—"} · {p.class_label}</small>}
            </button>
          );
        })}
      </div>
      {boardPosition === "bottom" && front}
    </div>
  );
}
