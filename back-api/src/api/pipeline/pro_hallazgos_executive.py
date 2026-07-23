"""2 · Ejecutivo — narrativa Governex tipo TR Hallazgos (para sponsor).

Doble registro: sin jerga doctrinal (Husserl, Luhmann, etc.).
Fuente: fenómeno P01–P07 + fusión g12/g13 + intake.
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any

_PLACEHOLDER = re.compile(
    r"\b(todo|mock|placeholder|lorem ipsum|pendiente de completar)\b",
    flags=re.IGNORECASE,
)


def _clean(val: Any, fallback: str = "") -> str:
    if val is None:
        return fallback
    text = _PLACEHOLDER.sub("", str(val)).strip()
    text = re.sub(r"\s+", " ", text)
    return text or fallback


def _analysis(case: Any) -> dict[str, Any]:
    payload = getattr(case, "input_payload", None) or {}
    analysis = payload.get("phenomenon_analysis") or {}
    return analysis if isinstance(analysis, dict) else {}


def phenomenon_ready_for_hallazgos(case: Any) -> bool:
    analysis = _analysis(case)
    if analysis.get("status") not in ("completed", "completed_with_warnings"):
        return False
    summary = analysis.get("summary") or {}
    named = summary.get("phenomenon_named") or (analysis.get("p03_convergence") or {}).get("phenomenon_named")
    return bool(_clean(named))


def _pipeline_outputs(case: Any) -> dict[str, Any]:
    fusion = getattr(case, "fusion_result", None) or {}
    outs = fusion.get("pipeline_outputs") if isinstance(fusion, dict) else {}
    return outs if isinstance(outs, dict) else {}


def _listish(val: Any) -> list[str]:
    if not val:
        return []
    if isinstance(val, str):
        return [_clean(val)] if _clean(val) else []
    if isinstance(val, list):
        out: list[str] = []
        for item in val:
            if isinstance(item, dict):
                text = (
                    item.get("finding")
                    or item.get("signal")
                    or item.get("statement")
                    or item.get("title")
                    or item.get("bottleneck")
                    or item.get("description")
                    or item.get("text")
                )
                if text:
                    out.append(_clean(text))
            else:
                t = _clean(item)
                if t:
                    out.append(t)
        return out
    return []


def build_hallazgos_pages(case: Any) -> dict[str, Any]:
    """Estructura de páginas del TR Hallazgos (datos + prosa)."""
    analysis = _analysis(case)
    payload = getattr(case, "input_payload", None) or {}
    fusion = getattr(case, "fusion_result", None) or {}
    outs = _pipeline_outputs(case)
    g12 = outs.get("g12_hallazgos") if isinstance(outs.get("g12_hallazgos"), dict) else {}
    g13 = outs.get("g13_redactor") if isinstance(outs.get("g13_redactor"), dict) else {}
    research = payload.get("research_design") if isinstance(payload.get("research_design"), dict) else {}

    p01 = analysis.get("p01_reception") or {}
    p02 = analysis.get("p02_epoche") or {}
    p03 = analysis.get("p03_convergence") or {}
    p04 = analysis.get("p04_contradiction") or {}
    p05 = analysis.get("p05_localization") or {}
    p06 = analysis.get("p06_kill_critic") or {}
    p07 = analysis.get("p07_derivation") or {}
    summary = analysis.get("summary") or {}

    client = _clean(p01.get("client_name") or getattr(case, "client_name", None), "Cliente")
    domain = _clean(p01.get("domain") or getattr(case, "domain", None), "Operaciones")
    sector = _clean(p01.get("sector") or payload.get("sector"), "su industria")
    extra = payload.get("extra") if isinstance(payload.get("extra"), dict) else {}
    contact = _clean(
        payload.get("contact_name")
        or payload.get("sponsor_name")
        or extra.get("contact_name")
        or extra.get("sponsor_name"),
        "",
    )
    city = _clean(payload.get("city") or payload.get("location") or "", "")
    phenomenon = _clean(
        summary.get("phenomenon_named") or p03.get("phenomenon_named"),
        "el saber operativo que no se deposita",
    )
    motor = _clean(
        summary.get("resolution_motor") or p04.get("motor_name") or (p04.get("resolution_motor") or {}).get("name"),
        "separar lo repetible (sistema) de lo excepcional (juicio)",
    )
    rule = _clean(
        summary.get("resolution_rule") or p04.get("motor_rule") or (p04.get("resolution_motor") or {}).get("rule"),
        "",
    )
    thesis = _clean(
        fusion.get("executive_thesis")
        or g13.get("executive_summary")
        or g12.get("executive_summary_findings")
        or p03.get("convergence_summary"),
        f"En {client}, el trabajo se traba donde el saber vive en pocas cabezas y no en el sistema.",
    )
    symptom = _clean(p01.get("symptom") or payload.get("symptom"), "")
    next_step = _clean(
        fusion.get("recommended_next_step")
        or summary.get("next_operational_step")
        or p07.get("next_operational_step")
        or (g13.get("next_steps")[0] if isinstance(g13.get("next_steps"), list) and g13.get("next_steps") else "")
        or "Diseñar y poner en marcha la Fase 1: ordenar el conocimiento repetible y conectar los procesos friccionados.",
    )

    # ── Observaciones (4 puntos) ──────────────────────────────────────────
    observations = _listish(g12.get("findings_matrix") or g12.get("findings") or fusion.get("risk_signals"))
    if len(observations) < 2:
        for proc in p01.get("core_processes") or []:
            observations.append(_clean(proc))
    if len(observations) < 2:
        for sub in p05.get("core_subsystems") or []:
            if isinstance(sub, dict):
                name = _clean(sub.get("name") or sub.get("id"))
                friction = _clean(sub.get("friction") or sub.get("break") or sub.get("function"))
                if name and friction:
                    observations.append(f"{name}: {friction}")
                elif name:
                    observations.append(name)
    if symptom and len(observations) < 4:
        # partir síntoma por comas / puntos
        parts = re.split(r"[;•\n]|,\s+(?=[A-ZÁÉÍÓÚ])", symptom)
        for p in parts:
            t = _clean(p)
            if len(t) > 20:
                observations.append(t)
    observations = [o for o in observations if o][:4]
    while len(observations) < 2:
        observations.append(
            "El trabajo crítico depende de memoria personal y no de un registro compartido."
        )

    # ── Hallazgo central ──────────────────────────────────────────────────
    suspended = _clean(p02.get("suspended_view") or "")
    phys = p04.get("physical_contradiction") or {}
    tech = p04.get("technical_contradiction") or {}
    phys_txt = _clean(phys.get("statement") if isinstance(phys, dict) else phys)
    tech_txt = _clean(tech.get("statement") if isinstance(tech, dict) else tech)
    central = _clean(p03.get("convergence_summary") or thesis)
    if not central or len(central) < 40:
        central = (
            f"En {client}, el punto más estrecho no es una máquina ni la falta de gente: "
            f"es «{phenomenon}». El saber que hace competente a la empresa vive en pocas personas; "
            f"por eso cada ciclo vuelve a empezar y todo termina esperando a las mismas manos."
        )

    # ── Costo (industria / narrativa, sin inventar cifras del cliente) ────
    g04 = research.get("g04_cartografo") if isinstance(research.get("g04_cartografo"), dict) else {}
    cost_bits = _listish(g04.get("benchmarks") or g04.get("productivity_gaps") or g04.get("key_findings"))
    cost_intro = (
        f"El costo de este cuello de botella rara vez aparece en la factura. Se esconde en la productividad. "
        f"Las cifras siguientes son referencias de {sector} "
        f"(espejo de industria), no un extracto contable de {client}."
    )
    if not cost_bits:
        cost_bits = [
            "En operaciones donde el saber no se deposita, una parte grande del tiempo se va en buscar, "
            "perseguir y rehacer — capacidad que no se usa para crecer.",
            "El reproceso y la coordinación informal suelen concentrar el dolor invisible: "
            "cada hora en WhatsApp o en rearmar lo ya sabido es margen que no se ve.",
        ]
    implications = _listish(g13.get("implications") or g12.get("strategic_recommendations"))

    # ── Por qué / buena noticia / se libera ───────────────────────────────
    why = suspended or (
        f"La competencia de {client} es real. El problema es dónde está guardada: "
        f"en la memoria de las personas, no en el sistema. Por eso no se puede delegar sin riesgo, "
        f"se va con quien se va, y no escala más rápido que esa memoria."
    )
    good_news = (
        f"No hace falta reinventar la empresa ni comprar tecnología cara y complicada. "
        f"El motor «{motor}» ordena el criterio propio: lo repetible baja al sistema; "
        f"el juicio excepcional se queda en la persona. Se orquesta lo maduro; "
        f"se ordena a la medida lo único irrepetible — el saber de {client}."
    )
    if rule:
        good_news += f" Regla operativa: {rule}"

    liberates = _listish(p07.get("capabilities_unlocked") or p07.get("what_unlocks") or g13.get("strategic_recommendations"))
    if len(liberates) < 2:
        liberates = [
            "Dejar de depender de una sola persona para lo que ya se hizo muchas veces.",
            "Que lo aprobado fluya al siguiente paso sin perseguir.",
            "Retener el saber de cada ciclo (obra, ticket, cierre) para el siguiente.",
            "Ver el estado del trabajo sin tener que preguntar.",
        ]
    liberates = liberates[:5]

    # ── Cómo se ve / síntesis / siguiente paso ────────────────────────────
    resolved_view = _clean(p07.get("to_be_narrative") or g13.get("full_narrative") or "", "")
    if len(resolved_view) > 900:
        resolved_view = resolved_view[:900].rsplit(" ", 1)[0] + "…"
    if not resolved_view:
        resolved_view = (
            f"Con el conocimiento ordenado, lo típico lo propone el sistema y la persona solo ajusta "
            f"lo excepcional. Los procesos dejan de acoplarse por WhatsApp y por una sola cabeza; "
            f"el avance se ve, y cada cierre enseña al siguiente ciclo."
        )

    synthesis_rows = [
        {
            "hallazgo": f"«{phenomenon}»",
            "significa": "El saber que hace buena a la empresa vive en pocas cabezas, no en el sistema.",
            "libera": "Al ordenarlo, deja de depender de una sola persona para lo repetible.",
        },
        {
            "hallazgo": "Los mismos puntos se traban en cada ciclo",
            "significa": "El sistema se apoya en la memoria, no en la estructura.",
            "libera": "Cada proceso se vuelve más rápido y consistente.",
        },
        {
            "hallazgo": "El costo está oculto en la productividad",
            "significa": "Tiempo en buscar, perseguir y rehacer.",
            "libera": "Se recupera capacidad para crecer sin crecer en caos.",
        },
        {
            "hallazgo": f"Motor: «{motor}»",
            "significa": "No se reemplaza el criterio: se reubica (repetible → sistema; juicio → persona).",
            "libera": "Se invierte donde está el valor: ordenar el criterio propio.",
        },
    ]

    letter_name = contact or "equipo"
    date_str = datetime.now().strftime("%d de %B de %Y")
    # Spanish month names roughly
    months = {
        "January": "enero", "February": "febrero", "March": "marzo", "April": "abril",
        "May": "mayo", "June": "junio", "July": "julio", "August": "agosto",
        "September": "septiembre", "October": "octubre", "November": "noviembre", "December": "diciembre",
    }
    for en, es in months.items():
        date_str = date_str.replace(en, es)

    location_line = " · ".join(x for x in [city, date_str] if x)

    return {
        "client": client,
        "domain": domain,
        "sector": sector,
        "contact": contact,
        "letter_name": letter_name,
        "location_line": location_line,
        "phenomenon": phenomenon,
        "motor": motor,
        "rule": rule,
        "thesis": thesis,
        "symptom": symptom,
        "observations": observations,
        "central": central,
        "tech_txt": tech_txt,
        "phys_txt": phys_txt,
        "cost_intro": cost_intro,
        "cost_bits": cost_bits[:4],
        "implications": implications[:3],
        "why": why,
        "good_news": good_news,
        "liberates": liberates,
        "resolved_view": resolved_view,
        "synthesis_rows": synthesis_rows,
        "next_step": next_step,
        "code": f"TR-DX-HALLAZGOS · {client}",
    }


def build_hallazgos_executive_markdown(case: Any) -> str:
    d = build_hallazgos_pages(case)
    lines: list[str] = [
        f"# GOVERNEX THINKING — Lo que encontramos",
        "",
        f"**{d['client']}** · Una mirada a lo que ralentiza la productividad y una alternativa de solución",
        "",
        f"*Preparados para {d['letter_name']} · {d['client']}*"
        + (f" · {d['location_line']}" if d["location_line"] else ""),
        "",
        "Sinergia Consulting Group S.A.S. · Consultoría de precisión · Gobernanza ejecutable",
        "",
        f"Documento confidencial — {d['code']}",
        "",
        "---",
        "",
        "## Cómo leer esto",
        "",
        f"{d['letter_name']}: este documento no es un informe técnico. Es un espejo.",
        "",
        f"Antes de proponerte nada, dedicamos tiempo a entender cómo funciona {d['client']} de verdad "
        f"en {d['domain'].lower()}. Escuchamos el trabajo real, no solo el de los manuales.",
        "",
        "Lo que encontramos es, sobre todo, una buena noticia: aquello que hoy frena el crecimiento "
        "tiene nombre, es común en la industria y —esto es lo importante— se puede resolver. "
        "No hace falta reinventar la empresa ni comprar tecnología cara y complicada.",
        "",
        "Lea estas páginas como una historia: una tras otra. Cada bloque deja una idea. "
        "Al final hay una síntesis de una página y el siguiente paso.",
        "",
        "— Equipo Sinergia · Governex Thinking",
        "",
        "---",
        "",
        "## Lo que observamos",
        "",
        "El problema no son las personas. Son unos pocos puntos donde el sistema se apoya en la memoria, "
        "y no en la estructura.",
        "",
    ]
    for obs in d["observations"]:
        lines.append(f"- {obs}")
    lines += [
        "",
        "Los mismos puntos, una y otra vez, en cada ciclo. No son fallas de gestión: "
        "son señales de que la empresa creció más rápido que su forma de organizar lo que sabe.",
        "",
        "---",
        "",
        "## El hallazgo central",
        "",
        "Todo sistema avanza al ritmo de su punto más estrecho.",
        "",
        d["central"],
        "",
        f"**Fenómeno nombrado (en lenguaje de negocio):** {d['phenomenon']}",
        "",
    ]
    if d["tech_txt"]:
        lines += [f"*En registro técnico:* {d['tech_txt']}", ""]
    if d["phys_txt"]:
        lines += [f"*En la raíz:* {d['phys_txt']}", ""]
    lines += [
        "---",
        "",
        "## Cuánto cuesta",
        "",
        d["cost_intro"],
        "",
    ]
    for bit in d["cost_bits"]:
        lines.append(f"- {bit}")
    lines += [
        "",
        "Léalo así: cada hora que el equipo pasa buscando, persiguiendo o rehaciendo "
        "es capacidad que no se está usando para crecer.",
        "",
        "---",
        "",
        "## Por qué ocurre",
        "",
        d["why"],
        "",
        "El objetivo no es reemplazar el criterio de nadie. Es sacarlo de la cabeza "
        "y ponerlo donde la empresa entera pueda usarlo.",
        "",
        "---",
        "",
        "## La buena noticia",
        "",
        d["good_news"],
        "",
        "---",
        "",
        "## Qué se libera",
        "",
        "Resuelto el cuello de botella, la empresa deja de avanzar solo al ritmo de pocas manos.",
        "",
    ]
    for item in d["liberates"]:
        lines.append(f"- {item}")
    lines += [
        "",
        "---",
        "",
        "## Cómo se ve resuelto",
        "",
        d["resolved_view"],
        "",
        f"**Motor de resolución:** {d['motor']}",
        "",
        "---",
        "",
        "## La solución operando",
        "",
        "En el centro: el conocimiento de la empresa, ordenado y vivo. "
        "A su alrededor, los procesos del día a día toman de ese centro lo que necesitan "
        "y, al cerrar cada ciclo, lo enriquecen. Lo repetible lo resuelve el sistema; "
        "lo excepcional —lo que pide criterio— sigue en manos de su gente.",
        "",
        f"Eso es materializar el motor «{d['motor']}» sin reemplazar el juicio: reubicándolo.",
        "",
        "---",
        "",
        "## Síntesis — una página",
        "",
        "| El hallazgo | Qué significa | Qué se libera |",
        "|---|---|---|",
    ]
    for row in d["synthesis_rows"]:
        lines.append(f"| {row['hallazgo']} | {row['significa']} | {row['libera']} |")
    lines += [
        "",
        "---",
        "",
        "## El siguiente paso",
        "",
        "El diagnóstico está hecho. Lo que sigue es decidir dar el primer paso.",
        "",
        "### Fase 1 (borrador de alcance)",
        "",
        "- Ordenar el conocimiento repetible (biblioteca de criterio) anclada al motor.",
        "- Conectar los procesos friccionados por sucesos (sin perseguir a mano).",
        "- Sembrar memoria / traza para que cada ciclo enseñe al siguiente.",
        "- Acompañar y capacitar al equipo mientras entra en uso — no entregar «en una caja».",
        "",
        d["next_step"],
        "",
        "*Precio, cronograma cerrado y sprints detallados se fijan en la propuesta comercial "
        "y en el 3 · Técnico / plan de ejecución — no se inventan en este espejo.*",
        "",
        "Cuando quiera, revisamos juntos el alcance de la Fase 1.",
        "",
        "— Governex Thinking · Sinergia Consulting Group S.A.S.",
        "",
    ]
    return "\n".join(lines)


def build_hallazgos_executive_pdf(case: Any) -> bytes:
    """PDF ejecutivo estilo Hallazgos (reportlab)."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            HRFlowable,
            PageBreak,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError as exc:
        raise RuntimeError("reportlab no está instalado") from exc

    d = build_hallazgos_pages(case)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
    )
    ink = colors.HexColor("#171717")
    gray = colors.HexColor("#5c5a55")
    navy = colors.HexColor("#243c4f")
    paper = colors.HexColor("#faf7f2")

    base = getSampleStyleSheet()
    bronze = colors.HexColor("#9d8564")
    styles = {
        "kicker": ParagraphStyle(
            "hk", parent=base["Normal"], fontName="Helvetica", fontSize=8,
            textColor=navy, spaceAfter=4, spaceBefore=0,
        ),
        "title": ParagraphStyle(
            "ht", parent=base["Normal"], fontName="Times-Bold", fontSize=22,
            textColor=ink, leading=26, spaceAfter=10,
        ),
        "sub": ParagraphStyle(
            "hs", parent=base["Normal"], fontName="Helvetica", fontSize=11,
            textColor=gray, leading=15, spaceAfter=10,
        ),
        "h1": ParagraphStyle(
            "hh1", parent=base["Normal"], fontName="Times-Bold", fontSize=14,
            textColor=navy, spaceBefore=2, spaceAfter=6, leading=18,
        ),
        "body": ParagraphStyle(
            "hb", parent=base["Normal"], fontName="Helvetica", fontSize=10.5,
            textColor=ink, leading=15, alignment=TA_JUSTIFY, spaceAfter=9,
        ),
        "bullet": ParagraphStyle(
            "hbul", parent=base["Normal"], fontName="Helvetica", fontSize=10.5,
            textColor=ink, leading=14.5, leftIndent=14, spaceAfter=5, bulletIndent=0,
        ),
        "small": ParagraphStyle(
            "hsm", parent=base["Normal"], fontName="Helvetica", fontSize=8.5,
            textColor=gray, leading=11.5, spaceAfter=5,
        ),
        "center": ParagraphStyle(
            "hc", parent=base["Normal"], fontName="Helvetica", fontSize=8.5,
            textColor=gray, alignment=TA_CENTER, spaceAfter=6,
        ),
    }

    def P(text: str, style: str = "body"):
        safe = (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        return Paragraph(safe, styles[style])

    def section(num: str, title: str, *, page_break: bool = False) -> None:
        if page_break:
            story.append(PageBreak())
        story.append(P(f"SECCIÓN {num}", "kicker"))
        story.append(P(title, "h1"))
        story.append(HRFlowable(width="100%", thickness=0.8, color=bronze, spaceBefore=0, spaceAfter=12))

    story: list[Any] = []

    # Cover
    story.append(P("GOVERNEX THINKING", "kicker"))
    story.append(Spacer(1, 0.15 * cm))
    story.append(P("Lo que encontramos", "title"))
    story.append(P(
        f"{d['client']} — una mirada a lo que ralentiza la productividad y una alternativa de solución",
        "sub",
    ))
    story.append(HRFlowable(width="40%", thickness=1.2, color=navy, spaceBefore=4, spaceAfter=14))
    story.append(P(
        f"Preparado para {d['letter_name']} · {d['client']}"
        + (f" · {d['location_line']}" if d["location_line"] else ""),
        "small",
    ))
    story.append(P("Sinergia Consulting Group S.A.S. · Documento confidencial", "small"))
    story.append(Spacer(1, 0.6 * cm))

    section("01", "Cómo leer esto")
    story.append(P(
        f"{d['letter_name']}: este documento no es un informe técnico. Es un espejo. "
        f"Antes de proponerte nada, dedicamos tiempo a entender cómo funciona {d['client']} de verdad. "
        "Lo que frena el crecimiento tiene nombre y se puede resolver — sin reinventar la empresa.",
    ))
    story.append(P("— Equipo Sinergia · Governex Thinking", "small"))

    section("02", "Lo que observamos", page_break=True)
    story.append(P(
        "El problema no son las personas. Son unos pocos puntos donde el sistema se apoya "
        "en la memoria, y no en la estructura."
    ))
    for obs in d["observations"]:
        story.append(P(f"• {obs}", "bullet"))

    section("03", "El hallazgo central", page_break=True)
    story.append(P("Todo sistema avanza al ritmo de su punto más estrecho."))
    story.append(P(d["central"]))
    story.append(P(f"Fenómeno (lenguaje de negocio): {d['phenomenon']}", "small"))

    section("04", "Cuánto cuesta", page_break=True)
    story.append(P(d["cost_intro"]))
    for bit in d["cost_bits"]:
        story.append(P(f"• {bit}", "bullet"))

    section("05", "Por qué ocurre", page_break=True)
    story.append(P(d["why"]))
    story.append(P(
        "El objetivo no es reemplazar el criterio de nadie. Es sacarlo de la cabeza "
        "y ponerlo donde la empresa entera pueda usarlo."
    ))

    section("06", "La buena noticia", page_break=True)
    story.append(P(d["good_news"]))

    section("07", "Qué se libera", page_break=True)
    story.append(P(
        "Resuelto el cuello de botella, la empresa deja de avanzar solo al ritmo de pocas manos."
    ))
    for item in d["liberates"]:
        story.append(P(f"• {item}", "bullet"))

    section("08", "Cómo se ve resuelto", page_break=True)
    story.append(P(d["resolved_view"]))
    story.append(P(f"Motor: {d['motor']}", "small"))

    section("09", "Síntesis — una página", page_break=True)
    table_data = [
        [
            P("El hallazgo", "small"),
            P("Qué significa", "small"),
            P("Qué se libera", "small"),
        ]
    ]
    for row in d["synthesis_rows"]:
        table_data.append([
            P(row["hallazgo"], "small"),
            P(row["significa"], "small"),
            P(row["libera"], "small"),
        ])
    tbl = Table(table_data, colWidths=[5.2 * cm, 6.0 * cm, 5.2 * cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 1), (-1, -1), paper),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#e0d9ce")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(tbl)

    section("10", "El siguiente paso", page_break=True)
    story.append(P("El diagnóstico está hecho. Lo que sigue es decidir dar el primer paso."))
    story.append(P(d["next_step"]))
    story.append(Spacer(1, 0.35 * cm))
    story.append(P("Cuando quiera, revisamos juntos el alcance de la Fase 1.", "body"))
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="30%", thickness=0.6, color=bronze, spaceBefore=4, spaceAfter=10))
    story.append(P("— Governex Thinking · Sinergia Consulting Group S.A.S.", "small"))
    story.append(Spacer(1, 0.5 * cm))
    story.append(P(d["code"], "center"))

    def _page(canvas, _doc):
        canvas.saveState()
        canvas.setFillColor(paper)
        canvas.rect(0, 0, LETTER[0], LETTER[1], fill=1, stroke=0)
        canvas.setStrokeColor(colors.HexColor("#e0d9ce"))
        canvas.setLineWidth(0.4)
        canvas.line(2.2 * cm, 1.6 * cm, LETTER[0] - 2.2 * cm, 1.6 * cm)
        canvas.setFillColor(gray)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(2.2 * cm, 1.1 * cm, d["code"])
        canvas.drawRightString(LETTER[0] - 2.2 * cm, 1.1 * cm, f"Pág. {_doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_page, onLaterPages=_page)
    return buf.getvalue()
