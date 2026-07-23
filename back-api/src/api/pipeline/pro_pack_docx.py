"""DOCX del paquete DX / Técnico / MEP — tipografía y secciones claras."""
from __future__ import annotations

import io
import re
from typing import Any

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

INK = RGBColor(0x17, 0x17, 0x17)
GRAY = RGBColor(0x5C, 0x5A, 0x55)
NAVY = RGBColor(0x24, 0x3C, 0x4F)
BRONZE = RGBColor(0x9D, 0x85, 0x64)
PAPER = "FAF7F2"
RULE = "E0D9CE"


def _set_run_font(run: Any, *, size: float, bold: bool = False, italic: bool = False, color: RGBColor = INK, name: str = "Calibri") -> None:
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color


def _add_runs(paragraph: Any, text: str, *, size: float = 10.5) -> None:
    pos = 0
    for m in re.finditer(r"\*\*(.+?)\*\*|\*(.+?)\*", text):
        if m.start() > pos:
            run = paragraph.add_run(text[pos : m.start()])
            _set_run_font(run, size=size)
        if m.group(1) is not None:
            run = paragraph.add_run(m.group(1))
            _set_run_font(run, size=size, bold=True)
        else:
            run = paragraph.add_run(m.group(2) or "")
            _set_run_font(run, size=size, italic=True, color=GRAY)
        pos = m.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        _set_run_font(run, size=size)


def _shade_cell(cell: Any, hex_fill: str) -> None:
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def _add_horizontal_rule(doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(14)
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "12")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "243C4F")
    pBdr.append(bottom)
    pPr.append(pBdr)


def _style_paragraph(p: Any, *, after: float = 8, before: float = 0, line: float = 1.35) -> None:
    pf = p.paragraph_format
    pf.space_after = Pt(after)
    pf.space_before = Pt(before)
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = line


def markdown_to_pack_docx(md: str) -> bytes:
    """Convierte MD del paquete a Word con jerarquía visual clara."""
    if not DOCX_AVAILABLE:
        raise RuntimeError("python-docx no está instalado")

    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.4)
        section.right_margin = Cm(2.4)

    lines = (md or "").splitlines()
    i = 0
    h2_count = 0
    first_h1_done = False

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if not stripped:
            i += 1
            continue

        if stripped == "---":
            _add_horizontal_rule(doc)
            i += 1
            continue

        # Tablas
        if stripped.startswith("|") and "|" in stripped[1:]:
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if cells and not all(re.fullmatch(r":?-{3,}:?", c or "") for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                cols = max(len(r) for r in rows)
                tbl = doc.add_table(rows=len(rows), cols=cols)
                tbl.style = "Table Grid"
                for r_idx, row in enumerate(rows):
                    for c_idx in range(cols):
                        cell = tbl.rows[r_idx].cells[c_idx]
                        cell.text = ""
                        p = cell.paragraphs[0]
                        _add_runs(p, row[c_idx] if c_idx < len(row) else "", size=9)
                        _style_paragraph(p, after=2, before=2, line=1.2)
                        if r_idx == 0:
                            _shade_cell(cell, "243C4F")
                            for run in p.runs:
                                run.bold = True
                                run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        elif r_idx % 2 == 0:
                            _shade_cell(cell, PAPER)
                spacer = doc.add_paragraph()
                _style_paragraph(spacer, after=12, before=4)
            continue

        # Título documento
        if stripped.startswith("# "):
            if first_h1_done:
                doc.add_page_break()
            first_h1_done = True
            h2_count = 0
            title = stripped[2:].strip()
            h = doc.add_heading(title, level=1)
            _style_paragraph(h, after=6, before=0, line=1.15)
            for run in h.runs:
                _set_run_font(run, size=22, bold=True, color=NAVY, name="Georgia")
            i += 1
            continue

        # Sección mayor — salto de página a partir de la 2ª (salvo síntesis densas cortas)
        if stripped.startswith("## "):
            title = stripped[3:].strip()
            h2_count += 1
            # Page break entre bloques grandes (no en la primera sección tras el H1)
            if h2_count > 1 and not title.lower().startswith("cierre"):
                # Solo page-break si la sección parece “capítulo” (numerada o SP)
                if re.match(r"^(\d+|0\d|SP\d|La |El |Cómo |Qué |Por |Síntesis|Plan |Especific)", title, re.I):
                    doc.add_page_break()
            h = doc.add_heading(title, level=2)
            _style_paragraph(h, after=10, before=4, line=1.2)
            for run in h.runs:
                _set_run_font(run, size=14, bold=True, color=NAVY, name="Georgia")
            # Línea sutil bajo el H2
            rule = doc.add_paragraph()
            _style_paragraph(rule, after=10, before=0)
            pPr = rule._p.get_or_add_pPr()
            pBdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:space"), "1")
            bottom.set(qn("w:color"), "9D8564")
            pBdr.append(bottom)
            pPr.append(pBdr)
            i += 1
            continue

        if stripped.startswith("### "):
            title = stripped[4:].strip()
            h = doc.add_heading(title, level=3)
            _style_paragraph(h, after=6, before=12, line=1.2)
            for run in h.runs:
                _set_run_font(run, size=11.5, bold=True, color=INK, name="Calibri")
            i += 1
            continue

        # Listas numeradas "1. "
        if re.match(r"^\d+\.\s+", stripped):
            text = re.sub(r"^\d+\.\s+", "", stripped)
            p = doc.add_paragraph(style="List Number")
            _style_paragraph(p, after=4, before=0, line=1.35)
            _add_runs(p, text, size=10.5)
            i += 1
            continue

        if stripped.startswith("- ") or stripped.startswith("* "):
            p = doc.add_paragraph(style="List Bullet")
            _style_paragraph(p, after=3, before=0, line=1.35)
            _add_runs(p, stripped[2:].strip(), size=10.5)
            i += 1
            continue

        # Meta / eybrows en cursiva completa
        if stripped.startswith("*") and stripped.endswith("*") and stripped.count("*") <= 2:
            p = doc.add_paragraph()
            _style_paragraph(p, after=8, before=0, line=1.3)
            run = p.add_run(stripped.strip("*").strip())
            _set_run_font(run, size=9.5, italic=True, color=GRAY)
            i += 1
            continue

        p = doc.add_paragraph()
        _style_paragraph(p, after=8, before=0, line=1.4)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        _add_runs(p, stripped, size=10.5)
        i += 1

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


def build_internal_phenomenon_docx(case: Any) -> bytes:
    from api.pipeline.pro_phenomenon_documents import build_internal_phenomenon_markdown

    return markdown_to_pack_docx(build_internal_phenomenon_markdown(case))


def build_technical_solution_docx(case: Any) -> bytes:
    from api.pipeline.pro_phenomenon_documents import build_technical_solution_markdown

    return markdown_to_pack_docx(build_technical_solution_markdown(case))


def build_mep_docx(case: Any) -> bytes:
    from api.pipeline.pro_mep_sprints import build_mep_and_sprints_markdown

    return markdown_to_pack_docx(build_mep_and_sprints_markdown(case))
