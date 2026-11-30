"""Structured document content for built-in templates (DCT).

A builder turns exam data into a ``DocContent``; renderers turn the same
content into PDF, DOCX or XLSX so every output shows identical data.
Missing critical data is reported in ``missing`` instead of being guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

Align = Literal["left", "center", "right"]
Orientation = Literal["portrait", "landscape"]

_MONTHS = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]
_DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def _parse_date(iso: str) -> date | None:
    try:
        return date.fromisoformat(iso[:10])
    except (TypeError, ValueError):
        return None


def fmt_date(iso: str) -> str:
    """``2026-12-01`` -> ``1 Des 2026`` (rule 07 short form)."""
    d = _parse_date(iso)
    if d is None:
        return iso or "—"
    return f"{d.day} {_MONTHS[d.month - 1][:3]} {d.year}"


def fmt_date_long(iso: str) -> str:
    """``2026-12-01`` -> ``Selasa, 1 Desember 2026``."""
    d = _parse_date(iso)
    if d is None:
        return iso or "—"
    return f"{_DAYS[d.weekday()]}, {d.day} {_MONTHS[d.month - 1]} {d.year}"


def fmt_date_full(iso: str) -> str:
    """``2026-12-01`` -> ``1 Desember 2026`` (letter dates)."""
    d = _parse_date(iso)
    if d is None:
        return iso or "—"
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}"


def fmt_time(hhmm: str) -> str:
    """``07:30`` -> ``07.30``."""
    return hhmm.replace(":", ".") if hhmm else "—"


def fmt_idr(amount: int) -> str:
    sign = "-" if amount < 0 else ""
    return f"{sign}Rp {abs(amount):,}".replace(",", ".")


@dataclass(frozen=True)
class Signer:
    role_label: str
    name: str
    title: str = ""
    nip: str = ""


@dataclass(frozen=True)
class Heading:
    text: str


@dataclass(frozen=True)
class Para:
    text: str
    align: Align = "left"


@dataclass(frozen=True)
class KeyValues:
    items: list[tuple[str, str]]


@dataclass(frozen=True)
class TableBlock:
    headers: list[str]
    rows: list[list[str]]
    align: list[Align] = field(default_factory=list)
    widths: list[float] = field(default_factory=list)  # relative weights
    empty_text: str = "Tidak ada data."


@dataclass(frozen=True)
class Card:
    lines: list[str]  # first line is printed large
    caption: str = ""


@dataclass(frozen=True)
class CardGrid:
    cards: list[Card]
    columns: int = 2
    large: bool = False
    headline_pt: int = 0  # 0 = default for large/normal


@dataclass(frozen=True)
class Signatures:
    signers: list[Signer]
    place_date: str = ""


@dataclass(frozen=True)
class PageBreak:
    pass


Block = Heading | Para | KeyValues | TableBlock | CardGrid | Signatures | PageBreak


@dataclass
class Letterhead:
    name: str
    address: str = ""
    identity: str = ""  # NPSN / NSM line
    logo_path: str | None = None


@dataclass
class DocContent:
    title: str
    letterhead: Letterhead
    subtitle: str = ""
    number: str = ""
    blocks: list[Block] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    orientation: Orientation = "portrait"

    def first_table(self) -> TableBlock | None:
        for b in self.blocks:
            if isinstance(b, TableBlock):
                return b
        return None

    def tables(self) -> list[tuple[str, TableBlock]]:
        """Tables with the nearest preceding heading, for XLSX sheets."""
        out: list[tuple[str, TableBlock]] = []
        label = self.title
        for b in self.blocks:
            if isinstance(b, Heading):
                label = b.text
            elif isinstance(b, TableBlock):
                out.append((label, b))
        return out
