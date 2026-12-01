"""Render ``DocContent`` to PDF (ReportLab), DOCX (python-docx) and XLSX."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Mm, Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus import PageBreak as RLPageBreak

from backend.modules.doc.content import (
    Align,
    CardGrid,
    DocContent,
    Heading,
    KeyValues,
    Letterhead,
    PageBreak,
    Para,
    Signatures,
    TableBlock,
)

_PAPER_MM = {"A4": (210.0, 297.0), "F4": (215.0, 330.0)}
_HEADER_BG = colors.HexColor("#EDE6E0")
_GRID = colors.HexColor("#8C7F76")
_RL_ALIGN = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}
_DOCX_ALIGN = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
}


def _pdf_pagesize(paper: str, orientation: str) -> tuple[float, float]:
    w, h = _PAPER_MM.get(paper, _PAPER_MM["A4"])
    size = (w * mm, h * mm) if paper in _PAPER_MM else A4
    return landscape(size) if orientation == "landscape" else size


def _logo_ok(path: str | None) -> bool:
    return bool(path) and Path(path or "").is_file()


def _align_for(block: TableBlock, i: int) -> Align:
    return block.align[i] if i < len(block.align) else "center"


# --------------------------------------------------------------------- PDF


def render_content_pdf(content: DocContent, paper_size: str = "A4") -> bytes:
    buf = io.BytesIO()
    pagesize = _pdf_pagesize(paper_size, content.orientation)
    margin = 15 * mm
    doc = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin + 4 * mm,
        title=content.title,
    )
    width = pagesize[0] - 2 * margin
    base = getSampleStyleSheet()
    st = {
        "body": ParagraphStyle("b", parent=base["Normal"], fontSize=10, leading=13),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontSize=9, leading=11),
        "th": ParagraphStyle(
            "th",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=11,
            alignment=TA_CENTER,
        ),
        "title": ParagraphStyle(
            "t",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            alignment=TA_CENTER,
            spaceAfter=2,
        ),
        "center": ParagraphStyle(
            "ce", parent=base["Normal"], fontSize=10, leading=13, alignment=TA_CENTER
        ),
        "h": ParagraphStyle(
            "h",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            spaceBefore=6,
            spaceAfter=4,
        ),
    }

    story: list[Any] = _pdf_letterhead(content.letterhead, width, st)
    story.append(Paragraph(escape(content.title.upper()), st["title"]))
    if content.number:
        story.append(Paragraph(f"Nomor: {escape(content.number)}", st["center"]))
    if content.subtitle:
        story.append(Paragraph(escape(content.subtitle), st["center"]))
    story.append(Spacer(1, 5 * mm))

    for block in content.blocks:
        if isinstance(block, Heading):
            story.append(Paragraph(escape(block.text), st["h"]))
        elif isinstance(block, Para):
            style = ParagraphStyle(
                "p", parent=st["body"], alignment=_RL_ALIGN[block.align]
            )
            story.append(Paragraph(escape(block.text), style))
            story.append(Spacer(1, 2 * mm))
        elif isinstance(block, KeyValues):
            data = [
                [
                    Paragraph(escape(k), st["body"]),
                    ":",
                    Paragraph(escape(v), st["body"]),
                ]
                for k, v in block.items
            ]
            t = Table(data, colWidths=[width * 0.3, 4 * mm, width * 0.7 - 4 * mm])
            t.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                        ("TOPPADDING", (0, 0), (-1, -1), 1),
                    ]
                )
            )
            story.extend([t, Spacer(1, 3 * mm)])
        elif isinstance(block, TableBlock):
            story.extend([_pdf_table(block, width, st), Spacer(1, 4 * mm)])
        elif isinstance(block, CardGrid):
            story.extend([_pdf_cards(block, width, st), Spacer(1, 4 * mm)])
        elif isinstance(block, Signatures):
            story.append(_pdf_signatures(block, width, st))
        elif isinstance(block, PageBreak):
            story.append(RLPageBreak())

    def _footer(canvas: Canvas, _doc: Any) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#6D6059"))
        canvas.drawRightString(
            pagesize[0] - margin, margin / 2, f"Halaman {canvas.getPageNumber()}"
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def _pdf_letterhead(lh: Letterhead, width: float, st: dict[str, Any]) -> list[Any]:
    lines = [f"<b>{escape(lh.name.upper())}</b>"]
    if lh.address:
        lines.append(escape(lh.address))
    if lh.identity:
        lines.append(escape(lh.identity))
    text = Paragraph(
        "<br/>".join(lines),
        ParagraphStyle("lh", parent=st["center"], fontSize=11, leading=15),
    )
    if _logo_ok(lh.logo_path):
        logo = Image(
            str(lh.logo_path), width=18 * mm, height=18 * mm, kind="proportional"
        )
        row = [[logo, text, ""]]
        widths = [22 * mm, width - 44 * mm, 22 * mm]
    else:
        row = [[text]]
        widths = [width]
    t = Table(row, colWidths=widths)
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 1.6, colors.black),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ]
        )
    )
    return [t, Spacer(1, 5 * mm)]


def _pdf_table(block: TableBlock, width: float, st: dict[str, Any]) -> Table:
    n = len(block.headers)
    weights = block.widths if len(block.widths) == n else [1.0] * n
    total = sum(weights)
    col_w = [width * w / total for w in weights]
    data: list[list[Any]] = [[Paragraph(escape(h), st["th"]) for h in block.headers]]
    if block.rows:
        for r in block.rows:
            data.append(
                [
                    Paragraph(
                        escape(str(c)).replace("\n", "<br/>"),
                        ParagraphStyle(
                            "cx",
                            parent=st["cell"],
                            alignment=_RL_ALIGN[_align_for(block, i)],
                        ),
                    )
                    for i, c in enumerate(r)
                ]
            )
    else:
        data.append([Paragraph(escape(block.empty_text), st["cell"])] + [""] * (n - 1))
    t = Table(data, colWidths=col_w, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), _HEADER_BG),
        ("GRID", (0, 0), (-1, -1), 0.5, _GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if not block.rows:
        style.append(("SPAN", (0, 1), (-1, 1)))
    t.setStyle(TableStyle(style))
    return t


def _pdf_cards(block: CardGrid, width: float, st: dict[str, Any]) -> Table:
    cols = max(1, block.columns)
    cell_w = width / cols
    big = block.headline_pt or (22 if block.large else 12)
    cells: list[Any] = []
    for card in block.cards:
        parts = [
            Paragraph(
                f"<b>{escape(card.lines[0])}</b>" if card.lines else "",
                ParagraphStyle(
                    "k1",
                    parent=st["center"],
                    fontName="Helvetica-Bold",
                    fontSize=big,
                    leading=big + 4,
                ),
            )
        ]
        parts += [Paragraph(escape(x), st["center"]) for x in card.lines[1:]]
        if card.caption:
            parts.append(
                Paragraph(
                    escape(card.caption),
                    ParagraphStyle("cap", parent=st["center"], fontSize=8, leading=10),
                )
            )
        cells.append(parts)
    while len(cells) % cols:
        cells.append("")
    rows = [cells[i : i + cols] for i in range(0, len(cells), cols)] or [[""] * cols]
    t = Table(rows, colWidths=[cell_w] * cols)
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, _GRID),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, _GRID),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 10 if block.large else 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10 if block.large else 6),
            ]
        )
    )
    return t


def _pdf_signatures(block: Signatures, width: float, st: dict[str, Any]) -> Any:
    signers = block.signers
    if not signers:
        return Spacer(1, 1)
    cells = []
    for i, s in enumerate(signers):
        head = (
            f"{escape(block.place_date)}<br/>"
            if block.place_date and i == len(signers) - 1
            else "<br/>"
        )
        nip = f"<br/>NIP {escape(s.nip)}" if s.nip else ""
        cells.append(
            Paragraph(
                f"{head}{escape(s.role_label)}<br/><br/><br/><br/>"
                f"<b><u>{escape(s.name)}</u></b>{nip}",
                st["center"],
            )
        )
    cols = min(len(cells), 3)
    rows = [cells[i : i + cols] for i in range(0, len(cells), cols)]
    for r in rows:
        while len(r) < cols:
            r.insert(0, "")
    t = Table(rows, colWidths=[width / cols] * cols)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return KeepTogether([Spacer(1, 6 * mm), t])


# -------------------------------------------------------------------- DOCX


def render_content_docx(content: DocContent, paper_size: str = "A4") -> bytes:
    doc = Document()
    sec = doc.sections[0]
    w, h = _PAPER_MM.get(paper_size, _PAPER_MM["A4"])
    if content.orientation == "landscape":
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = Mm(h), Mm(w)
    else:
        sec.page_width, sec.page_height = Mm(w), Mm(h)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Mm(15))
    normal = doc.styles["Normal"]
    normal.font.size = Pt(11)

    lh = content.letterhead
    if _logo_ok(lh.logo_path):
        pic = doc.add_paragraph()
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic.add_run().add_picture(str(lh.logo_path), height=Mm(16))
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(lh.name.upper())
    r.bold = True
    r.font.size = Pt(14)
    for extra in (lh.address, lh.identity):
        if extra:
            q = doc.add_paragraph(extra)
            q.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rule = doc.add_paragraph("_" * 90)
    rule.alignment = WD_ALIGN_PARAGRAPH.CENTER

    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = tp.add_run(content.title.upper())
    tr.bold = True
    tr.font.size = Pt(13)
    for line in (
        f"Nomor: {content.number}" if content.number else "",
        content.subtitle,
    ):
        if line:
            lp = doc.add_paragraph(line)
            lp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for block in content.blocks:
        if isinstance(block, Heading):
            hp = doc.add_paragraph()
            hr = hp.add_run(block.text)
            hr.bold = True
        elif isinstance(block, Para):
            pp = doc.add_paragraph(block.text)
            pp.alignment = _DOCX_ALIGN[block.align]
        elif isinstance(block, KeyValues):
            t = doc.add_table(rows=0, cols=3)
            for k, v in block.items:
                cells = t.add_row().cells
                cells[0].text, cells[1].text, cells[2].text = k, ":", v
        elif isinstance(block, TableBlock):
            _docx_table(doc, block)
        elif isinstance(block, CardGrid):
            cols = max(1, block.columns)
            t = doc.add_table(rows=0, cols=cols)
            t.style = "Table Grid"
            for i in range(0, len(block.cards), cols):
                cells = t.add_row().cells
                for j, card in enumerate(block.cards[i : i + cols]):
                    cell = cells[j]
                    cell.text = ""
                    for li, line in enumerate(card.lines):
                        cp = cell.paragraphs[0] if li == 0 else cell.add_paragraph()
                        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        run = cp.add_run(line)
                        if li == 0:
                            run.bold = True
                            run.font.size = Pt(
                                block.headline_pt or (22 if block.large else 13)
                            )
                    if card.caption:
                        cp = cell.add_paragraph(card.caption)
                        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif isinstance(block, Signatures):
            _docx_signatures(doc, block)
        elif isinstance(block, PageBreak):
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def _docx_table(doc: Any, block: TableBlock) -> None:
    n = len(block.headers)
    t = doc.add_table(rows=1, cols=n)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(block.headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    # repeat header row on every page
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    hdr = OxmlElement("w:tblHeader")
    hdr.set(qn("w:val"), "true")
    tr_pr.append(hdr)
    if not block.rows:
        cells = t.add_row().cells
        merged = cells[0].merge(cells[-1]) if n > 1 else cells[0]
        merged.text = block.empty_text
    for r in block.rows:
        cells = t.add_row().cells
        for i, val in enumerate(r):
            cells[i].text = str(val)
            cells[i].paragraphs[0].alignment = _DOCX_ALIGN[_align_for(block, i)]
    doc.add_paragraph("")


def _docx_signatures(doc: Any, block: Signatures) -> None:
    if not block.signers:
        return
    cols = min(len(block.signers), 3)
    t = doc.add_table(rows=0, cols=cols)
    for i in range(0, len(block.signers), cols):
        chunk = block.signers[i : i + cols]
        cells = t.add_row().cells
        offset = cols - len(chunk)
        for j, s in enumerate(chunk):
            cell = cells[offset + j]
            cell.text = ""
            last = i + j == len(block.signers) - 1
            lines = [
                block.place_date if (last and block.place_date) else "",
                s.role_label,
                "",
                "",
                s.name,
            ]
            if s.nip:
                lines.append(f"NIP {s.nip}")
            for k, line in enumerate(lines):
                cp = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = cp.add_run(line)
                if line == s.name:
                    run.bold = True
                    run.underline = True


# -------------------------------------------------------------------- XLSX

_SHEET_BAD = re.compile(r"[\[\]:*?/\\]")


def render_content_xlsx(content: DocContent) -> bytes:
    wb = Workbook()
    first = wb.active
    assert first is not None
    tables = content.tables()
    if not tables:
        first.title = "Dokumen"
        first.append([content.title])
    used: set[str] = set()
    for idx, (label, block) in enumerate(tables):
        ws = first if idx == 0 else wb.create_sheet()
        name = _SHEET_BAD.sub(" ", label).strip()[:28] or "Data"
        base, k = name, 2
        while name in used:
            name = f"{base[:25]} {k}"
            k += 1
        used.add(name)
        ws.title = name
        ws.append([content.title])
        ws["A1"].font = Font(bold=True, size=12)
        ws.append([label] if label != content.title else [content.subtitle])
        ws.append(block.headers)
        hdr_row = ws.max_row
        for cell in ws[hdr_row]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="EDE6E0")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.print_title_rows = f"{hdr_row}:{hdr_row}"
        for r in block.rows:
            ws.append([_xlsx_value(v) for v in r])
            for col, val in enumerate(r, start=1):
                c = ws.cell(row=ws.max_row, column=col)
                if isinstance(c.value, str):
                    c.number_format = "@"
                c.alignment = Alignment(
                    horizontal=_align_for(block, col - 1), wrap_text="\n" in str(val)
                )
        for col_idx, h in enumerate(block.headers, start=1):
            letter = ws.cell(row=hdr_row, column=col_idx).column_letter
            longest = max(
                [
                    len(h),
                    *(
                        max(
                            (len(x) for x in str(r[col_idx - 1]).split("\n")), default=0
                        )
                        for r in block.rows
                    ),
                ],
                default=10,
            )
            ws.column_dimensions[letter].width = min(max(longest + 3, 8), 48)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _xlsx_value(v: str) -> str | int:
    # plain integers become numbers; codes with leading zero stay text
    s = str(v)
    if s.isdigit() and not (len(s) > 1 and s.startswith("0")) and len(s) < 12:
        return int(s)
    return s
