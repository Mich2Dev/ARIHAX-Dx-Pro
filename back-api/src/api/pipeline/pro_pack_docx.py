"""DOCX del paquete DX / Técnico a partir del markdown canónico."""
from __future__ import annotations

import io
import re
from typing import Any

try:
    from docx import Document
    from docx.shared import Pt, RGBColor, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

INK = RGBColor(0x17, 0x17, 0x17)
GRAY = RGBColor(0x70, 0x6F, 0x69)
NAVY = RGBColor(0x24, 0x3C, 0x4F)

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<!\*)\*([^*]+?)\*(?!\*)")


def _add_runs(paragraph: Any, text: str) -> None:
    """Inserta texto con **negrita** y *cursiva* simples."""
    pos = 0
    for m in re.finditer(r"\*\*(.+?)\*\*|\*(.+?)\*", text):
        if m.start() > pos:
            run = paragraph.add_run(text[pos : m.start()])
            run.font.size = Pt(10)
            run.font.color.rgb = INK
        if m.group(1) is not None:
            run = paragraph.add_run(m.group(1))
            run.bold = True
        else:
            run = paragraph.add_run(m.group(2) or "")
            run.italic = True
        run.font.size = Pt(10)
        run.font.color.rgb = INK
        pos = m.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        run.font.size = Pt(10)
        run.font.color.rgb = INK


def markdown_to_pack_docx(md: str) -> bytes:
    """Convierte el MD del paquete (DX / técnico) a Word editable."""
    if not DOCX_AVAILABLE:
        raise RuntimeError("python-docx no está instalado")

    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)

    lines = (md or "").splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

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
                        cell.text = row[c_idx] if c_idx < len(row) else ""
                        for p in cell.paragraphs:
                            for run in p.runs:
                                run.font.size = Pt(9)
                                if r_idx == 0:
                                    run.bold = True
                doc.add_paragraph()
            continue

        if stripped.startswith("# "):
            h = doc.add_heading(stripped[2:].strip(), level=1)
            for run in h.runs:
                run.font.color.rgb = NAVY
            i += 1
            continue
        if stripped.startswith("## "):
            h = doc.add_heading(stripped[3:].strip(), level=2)
            for run in h.runs:
                run.font.color.rgb = NAVY
            i += 1
            continue
        if stripped.startswith("### "):
            h = doc.add_heading(stripped[4:].strip(), level=3)
            for run in h.runs:
                run.font.color.rgb = INK
            i += 1
            continue

        if stripped.startswith("- ") or stripped.startswith("* "):
            p = doc.add_paragraph(style="List Bullet")
            _add_runs(p, stripped[2:].strip())
            i += 1
            continue

        if stripped.startswith("*") and stripped.endswith("*") and not stripped.startswith("**"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(stripped.strip("*").strip())
            run.italic = True
            run.font.size = Pt(9)
            run.font.color.rgb = GRAY
            i += 1
            continue

        p = doc.add_paragraph()
        _add_runs(p, stripped)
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
