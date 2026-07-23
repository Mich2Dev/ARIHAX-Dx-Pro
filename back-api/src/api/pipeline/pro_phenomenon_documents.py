"""Genera documentos derivados del análisis de fenómeno (estilo Governex)."""
from __future__ import annotations

from datetime import datetime
from typing import Any


def _get_analysis(case: Any) -> dict[str, Any]:
    payload = getattr(case, "input_payload", None) or {}
    analysis = payload.get("phenomenon_analysis") or {}
    if not isinstance(analysis, dict):
        return {}
    return analysis


def _status_ok(analysis: dict) -> bool:
    return analysis.get("status") in ("completed", "completed_with_warnings")


def _line(title: str, body: str | None) -> list[str]:
    if not body:
        return []
    return [f"### {title}", "", str(body).strip(), ""]


def build_internal_phenomenon_markdown(case: Any) -> str:
    """Análisis interno tipo «Siete Puntas» a partir de P01–P07."""
    analysis = _get_analysis(case)
    if not _status_ok(analysis):
        raise ValueError("El análisis de fenómeno no está completo.")

    p01 = analysis.get("p01_reception") or {}
    p02 = analysis.get("p02_epoche") or {}
    p03 = analysis.get("p03_convergence") or {}
    p04 = analysis.get("p04_contradiction") or {}
    p05 = analysis.get("p05_localization") or {}
    p06 = analysis.get("p06_kill_critic") or {}
    p07 = analysis.get("p07_derivation") or {}
    summary = analysis.get("summary") or {}

    client = p01.get("client_name") or getattr(case, "client_name", "Cliente")
    domain = p01.get("domain") or getattr(case, "domain", "")
    now = datetime.now().strftime("%d/%m/%Y")

    lines: list[str] = [
        f"# Análisis fenomenológico — {client}",
        "",
        "*Documento interno · Governex Thinking · Uso restringido*",
        "",
        f"| Campo | Valor |",
        f"|---|---|",
        f"| Cliente | {client} |",
        f"| Área | {domain} |",
        f"| Sector | {p01.get('sector') or '—'} |",
        f"| Fecha | {now} |",
        f"| Fenómeno | {summary.get('phenomenon_named') or p03.get('phenomenon_named') or '—'} |",
        f"| Gates | {'OK' if summary.get('gates_passed') else 'REVISAR'} |",
        "",
        "---",
        "",
        "## 00 · Material en bruto",
        "",
        f"**Síntoma:** {p01.get('symptom') or '—'}",
        "",
        f"**Resultado esperado:** {p01.get('expected_outcome') or '—'}",
        "",
        f"**Intentos previos:** {p01.get('previous_attempts') or '—'}",
        "",
    ]

    if p01.get("core_processes"):
        lines.append("**Procesos núcleo:** " + ", ".join(p01["core_processes"]))
        lines.append("")

    if p01.get("incidents"):
        lines.append("**Incidentes DDF:**")
        for inc in p01["incidents"]:
            lines.append(f"- {inc}")
        lines.append("")

        lines += ["---", "", "## 01 · Epojé — suspensión del nombre falso", ""]

    for naive in p02.get("naive_diagnoses") or []:
        if isinstance(naive, dict):
            lines.append(f"### {naive.get('label', 'Diagnóstico ingenuo')}")
            lines.append("")
            if naive.get("why_prescribes_solution"):
                lines.append(f"*Por qué prescribe solución:* {naive['why_prescribes_solution']}")
                lines.append("")
            if naive.get("what_it_hides"):
                lines.append(f"*Qué oculta:* {naive['what_it_hides']}")
                lines.append("")

    lines += _line("Vista suspendida", p02.get("suspended_view"))

    lines += ["---", "", "## 02 · Convergencia — las siete puntas", ""]

    _PUNTA_LABELS = [
        ("1", "VER"),
        ("2", "INTERPRETAR"),
        ("3", "AMPLIAR"),
        ("4", "LOCALIZAR"),
        ("5", "PROTEGER"),
        ("6", "RESOLVER"),
        ("7", "TRANSFORMAR"),
    ]
    for i, lens in enumerate(p03.get("lenses_used") or []):
        if not isinstance(lens, dict):
            continue
        tradition = lens.get("tradition") or lens.get("id") or "Lente"
        if i < len(_PUNTA_LABELS):
            num, verb = _PUNTA_LABELS[i]
            lines.append(f"### Punta {num} · {verb} — {tradition}")
        else:
            lines.append(f"### {tradition}")
        if lens.get("question"):
            lines.append(f"*Pregunta operativa:* {lens['question']}")
        if lens.get("finding"):
            lines.append(f"**Hallazgo:** {lens['finding']}")
        lines.append("")

    lines += _line("Fenómeno nombrado (convergencia)", p03.get("phenomenon_named"))
    lines += _line("Síntesis de las siete", p03.get("convergence_summary"))

    lines += [
        "",
        "*Las siete lentes no describen siete problemas: describen uno, desde siete ángulos.*",
        "",
    ]

    lines += ["---", "", "## 03 · Contradicción maestra", ""]

    tech = p04.get("technical_contradiction") or {}
    phys = p04.get("physical_contradiction") or {}
    motor = p04.get("resolution_motor") or {}

    if tech.get("statement"):
        lines += _line("Contradicción técnica", tech["statement"])
    if phys.get("statement"):
        lines += _line("Contradicción física", phys["statement"])
    if motor.get("name"):
        lines.append(f"### Motor de resolución: {motor['name']}")
        lines.append("")
    if motor.get("rule"):
        lines += _line("Regla", motor["rule"])
    if motor.get("ideal_direction"):
        lines += _line("Dirección ideal", motor["ideal_direction"])

    lines += ["---", "", "## 04 · Localización — subsistemas y acoplamientos", ""]

    for sub in p05.get("core_subsystems") or []:
        if isinstance(sub, dict):
            lines.append(f"- **{sub.get('name', sub.get('id'))}:** {sub.get('pain_signal') or sub.get('function') or ''}")
    lines.append("")

    for coup in p05.get("broken_couplings") or []:
        if isinstance(coup, dict):
            lines.append(
                f"- Acoplamiento roto *{coup.get('from')} → {coup.get('to')}*: "
                f"{coup.get('symptom')} (medio: {coup.get('human_medium') or '—'})"
            )
    lines.append("")

    lines += _line("Pregunta bisagra", p05.get("hinge_question"))

    if p05.get("priority_order"):
        lines.append("**Orden de ataque:** " + " → ".join(str(x) for x in p05["priority_order"]))
        lines.append("")

    lines += ["---", "", "## 05 · Kill Critic", ""]

    for risk in p06.get("risks") or []:
        if isinstance(risk, dict):
            sev = risk.get("severity", "warn")
            passed = "✓" if risk.get("passed") else "✗"
            lines.append(f"- [{sev}] {passed} **{risk.get('id')}:** {risk.get('description')}")
            if risk.get("test"):
                lines.append(f"  - *Prueba:* {risk['test']}")
            if risk.get("mitigation"):
                lines.append(f"  - *Mitigación:* {risk['mitigation']}")
    lines.append("")

    gates = "PASAN" if p06.get("gates_passed") else "BLOQUEADOS / REVISAR"
    lines.append(f"**Gates:** {gates}")
    lines.append("")

    if p06.get("calibration_needs"):
        lines.append("**Calibración pendiente:**")
        for c in p06["calibration_needs"]:
            lines.append(f"- {c}")
        lines.append("")

    lines += ["---", "", "## 06 · Derivación — paquete recomendado", ""]

    lines += _line("Modo de engagement", p07.get("engagement_mode"))
    lines += _line("Siguiente paso operativo", p07.get("next_operational_step"))

    docs = p07.get("recommended_documents") or []
    if docs:
        lines.append("### Documentos recomendados")
        lines.append("")
        for d in sorted(docs, key=lambda x: (x.get("priority") or 99) if isinstance(x, dict) else 99):
            if isinstance(d, dict):
                lines.append(
                    f"- **{d.get('type')}** (prioridad {d.get('priority', '—')}): "
                    f"{d.get('purpose') or d.get('audience') or ''}"
                )
        lines.append("")

    lines += [
        "---",
        "",
        "*Generado por ARHIAX Dx Pro · Motor de Fenómeno P01–P07*",
        "",
    ]
    return "\n".join(lines)


def build_discovery_form_markdown(case: Any) -> str:
    """Formulario de descubrimiento derivado del fenómeno (preguntas situacionales)."""
    analysis = _get_analysis(case)
    if not _status_ok(analysis):
        raise ValueError("El análisis de fenómeno no está completo.")

    p01 = analysis.get("p01_reception") or {}
    p03 = analysis.get("p03_convergence") or {}
    p05 = analysis.get("p05_localization") or {}
    p06 = analysis.get("p06_kill_critic") or {}

    client = p01.get("client_name") or getattr(case, "client_name", "Cliente")
    phenomenon = p03.get("phenomenon_named") or "el fenómeno operativo"
    hinge = p05.get("hinge_question") or ""

    lines: list[str] = [
        f"# Formulario de descubrimiento — {client}",
        "",
        "*Para qué es este formulario:* capturar el conocimiento que vive en el equipo y calibrar "
        f"la frontera entre lo repetible (sistema) y lo que exige juicio (persona). Fenómeno: **{phenomenon}**.",
        "",
        "**Cómo responder:** use ejemplos concretos. Un caso real vale más que una descripción perfecta. "
        "Si no hay dato exacto, un estimado sincero sirve.",
        "",
        "---",
        "",
    ]

    qnum = 1
    processes = p05.get("core_subsystems") or []
    if not processes and p01.get("core_processes"):
        processes = [{"name": p, "function": p} for p in p01["core_processes"]]

    for proc in processes:
        if not isinstance(proc, dict):
            continue
        pname = proc.get("name") or proc.get("id") or "Proceso"
        lines += [
            f"## Bloque: {pname}",
            "",
            f"**Q{qnum}.** En *{pname}*, ¿qué es lo primero que suele corregirse o rehacerse en cada ciclo? "
            "¿Qué señal usa el equipo para saber que algo está mal sin que nadie se lo diga?",
            "",
        ]
        qnum += 1
        lines += [
            f"**Q{qnum}.** Cuéntenos un episodio reciente en *{pname}* donde el resultado fue peor de lo esperado. "
            "¿Qué no se vio a tiempo?",
            "",
        ]
        qnum += 1

    if hinge:
        lines += [
            "## Pregunta bisagra",
            "",
            f"**Q{qnum}.** {hinge}",
            "",
        ]
        qnum += 1

    lines += [
        "## Cierre",
        "",
        f"**Q{qnum}.** De las decisiones que hoy pasan por una sola persona, "
        "¿cuáles son de verdad juicio irreemplazable y cuáles ocurren solo porque no están sistematizadas?",
        "",
    ]
    qnum += 1

    cal = p06.get("calibration_needs") or []
    for need in cal[:3]:
        lines += [f"**Q{qnum}.** {need}", ""]
        qnum += 1

    lines += [
        "---",
        "",
        "*Generado por ARHIAX Dx Pro a partir del análisis de fenómeno.*",
        "",
    ]
    return "\n".join(lines)


def build_technical_solution_markdown(case: Any) -> str:
    """
    3 · Técnico — diseño ejecutable anclado al motor (estilo ARCH).

    No rellena con G06/G07 contaminados: si el research_design no ancla al caso,
    se omite y se construye desde fenómeno + motor + subsistemas.
    """
    from api.pipeline.pro_coherence import build_case_anchors, coherence_issues

    analysis = _get_analysis(case)
    if not _status_ok(analysis):
        raise ValueError("Sin fenómeno completo no hay solución técnica sellable.")

    payload = getattr(case, "input_payload", None) or {}
    research = payload.get("research_design") or {}
    if not isinstance(research, dict):
        research = {}
    summary = analysis.get("summary") or {}
    p01 = analysis.get("p01_reception") or {}
    p04 = analysis.get("p04_contradiction") or {}
    p05 = analysis.get("p05_localization") or {}
    p06 = analysis.get("p06_kill_critic") or {}
    p07 = analysis.get("p07_derivation") or {}

    client = p01.get("client_name") or getattr(case, "client_name", "Cliente")
    phenomenon = summary.get("phenomenon_named") or p03_name(analysis) or "—"
    motor = summary.get("resolution_motor") or p04.get("motor_name") or "—"
    rule = summary.get("resolution_rule") or p04.get("motor_rule") or ""
    if isinstance(rule, dict):
        rule = rule.get("statement") or rule.get("rule") or str(rule)
    next_step = summary.get("next_operational_step") or p07.get("next_operational_step") or "—"
    hinge = summary.get("hinge_question") or p05.get("hinge_question") or ""
    gates = bool(
        summary.get("gates_passed")
        if summary.get("gates_passed") is not None
        else p06.get("gates_passed")
    )
    now = datetime.now().strftime("%d/%m/%Y")

    def _as_dict(v: Any) -> dict:
        return v if isinstance(v, dict) else {}

    # Anclas del caso para filtrar basura de G06/G07
    ctx = {
        "objective": p01.get("symptom") or payload.get("symptom") or "",
        "domain": p01.get("domain") or getattr(case, "domain", ""),
        "sector": p01.get("sector") or payload.get("sector") or "",
        "subprocess": p01.get("subprocess") or "",
        "expected_outcome": p01.get("expected_outcome") or payload.get("expected_outcome") or "",
        "phenomenon_named": phenomenon,
        "phenomenon_motor": motor,
        "paquete_hipotesis": payload.get("paquete_hipotesis") or [],
        "corpus_incidentes": p01.get("incidents") or [],
    }
    try:
        ctx["case_anchors"] = build_case_anchors(ctx)
    except Exception:
        ctx["case_anchors"] = {}

    def _research_ok(tool: str, blob: dict) -> bool:
        if not blob:
            return False
        issues = coherence_issues(tool, blob, ctx)
        blob_txt = str(blob).lower()
        alien = (
            "telecomunic",
            "facturaci",
            "reclamaciones por discrepancia",
            "solicitud de cr",
            "solicitudes de cr",
            "aprobación de solicitudes de cr",
            "aprobacion de solicitudes de cr",
            "crédito",
            "credito",
            "área legal",
            "area legal",
            "atención al cliente",
            "atencion al cliente",
            "quejas y reclamos",
        )
        anchor_l = (ctx.get("objective", "") + " " + ctx.get("domain", "")).lower()
        allow_credit = any(a in anchor_l for a in ("telecomunic", "factur", "crédit", "credito", "queja"))
        if any(a in blob_txt for a in alien) and not allow_credit:
            return False
        return not issues

    g06 = _as_dict(research.get("g06_bpmn_architect") or payload.get("g06_bpmn_architect"))
    g07 = _as_dict(research.get("g07_cuellos") or payload.get("g07_cuellos"))
    g08 = _as_dict(research.get("g08_optimizador") or payload.get("g08_optimizador"))
    use_g06 = _research_ok("g06_bpmn_architect", g06)
    use_g07 = _research_ok("g07_cuellos", g07)
    use_g08 = False
    if g08 and _research_ok("g08_optimizador", g08):
        rec = str(g08.get("recommendation") or g08.get("recommended_option") or "").strip()
        # Evitar stubs inútiles tipo "OPT-B"
        use_g08 = len(rec) >= 24 and not rec.upper().startswith("OPT-")

    tech = p04.get("technical_contradiction") or p04.get("technical") or ""
    if isinstance(tech, dict):
        tech = tech.get("statement") or tech.get("description") or ""
    phys = p04.get("physical_contradiction") or p04.get("physical") or ""
    if isinstance(phys, dict):
        phys = phys.get("statement") or phys.get("description") or ""

    processes = list(p01.get("core_processes") or [])
    subsystems = p05.get("core_subsystems") or []
    if not processes and subsystems:
        for sub in subsystems:
            if isinstance(sub, dict) and sub.get("name"):
                processes.append(sub["name"])

    # Sprint order: first process with hinge wins as SP1
    sprint_seed = processes[:4] or ["Proceso núcleo", "Acoplamiento siguiente", "Memoria / traza", "Visibilidad"]

    lines: list[str] = [
        f"# Arquitectura de solución — {client}",
        "",
        "*3 · Técnico · para quien implementa · anclado al motor*",
        "",
        "| Campo | Valor |",
        "|---|---|",
        f"| Cliente | {client} |",
        f"| Fecha | {now} |",
        f"| Código | TR-DX-ARCH · {client} |",
        f"| Fenómeno | {phenomenon} |",
        f"| Motor | {motor} |",
        f"| Kill critic | {'OK' if gates else 'REVISAR — no vender implementación a ciegas'} |",
        f"| Precede | 1 · DX (método) · 2 · Ejecutivo (decisión) |",
        "",
        "---",
        "",
        "## La solución, en claro",
        "",
        f"**Qué se implementa:** un sistema operativo que materializa el motor «{motor}» "
        f"frente al fenómeno «{phenomenon}».",
        "",
        "No es “más gente” ni un tablero suelto. Es una plataforma donde:",
        "",
        "1. **Lo repetible** (tipicidad) lo propone el sistema.",
        "2. **Lo excepcional** lo decide la persona, con traza.",
        "3. **Los procesos se acoplan por sucesos** (cambio de estado), no por WhatsApp ni por una sola cabeza.",
        "4. **Cada cierre enseña al siguiente** (memoria / delta → nueva versión del criterio).",
        "",
        "**Cómo se hace (capa de obra):** se instrumentan capacidades "
        "(operaciones, orquestación por sucesos, biblioteca de criterio, umbrales deónticos) "
        "y se entregan por sprints. Las marcas de software son **referencia**, no obligación — "
        "implementación elige el stack; lo fijo es el motor y los acoplamientos.",
        "",
        "---",
        "",
        "## 01 · Alcance y principios",
        "",
        "Este documento baja el motor a un diseño ejecutable. No repite el porqué "
        "(está en 1 · DX); especifica el cómo al nivel en que un implementador puede empezar.",
        "",
        f"**Motor que se materializa:** {motor}",
        "",
    ]
    if rule:
        lines += [f"**Regla 80/20 (deóntica):** {rule}", ""]
    if tech:
        lines += [f"**Contradicción técnica:** {tech}", ""]
    if phys:
        lines += [f"**Contradicción física:** {phys}", ""]
    if hinge:
        lines += [f"**Pregunta bisagra (verificación de acoplamiento):** {hinge}", ""]

    lines += [
        "### Cinco principios",
        "",
        "1. **Preferir software libre** — salvo la capa de criterio (biblioteca del saber), que es el activo del cliente.",
        "2. **Dirigido por sucesos** — reaccionar a cambios de estado; no empujar procesos a mano.",
        "3. **Humano en lo excepcional** — la frontera tipicidad / atípico es regla explícita.",
        "4. **Auditable por defecto** — toda decisión (automática o humana) deja traza.",
        "5. **Autohospedado y reversible** — datos propios; se puede migrar o apagar sin lock-in.",
        "",
        "---",
        "",
        "## 02 · Capacidades técnicas (referencia, no lock-in)",
        "",
        "Lo obligatorio es la **función**, no la marca. La tabla sugiere roles; el stack concreto "
        "lo elige implementación según restricciones del cliente.",
        "",
        "| Capacidad | Para qué sirve | Ejemplos posibles (no exclusivos) |",
        "|---|---|---|",
        "| Operaciones / ERP ligero | Compras, requisición, audit, workflows | ERPNext, Odoo, otro ERP ya instalado |",
        "| Orquestación por sucesos | Disparar flujos ante cambios de estado | n8n, Temporal, colas + workers, iPaaS |",
        "| Motor de criterio (L2) | Clasificar tipicidad y precargar lo repetible | Servicio propio (Python/Node) |",
        "| Biblioteca de criterio | Versionar el saber liberado | Postgres u otro store versionado |",
        "| Activos / mantenimiento | Hoja de vida / tickets | CMMS OSS o módulo del ERP |",
        "| Entrada / TLS / backups | Exposición segura y recuperación | Reverse proxy + backups diarios |",
        "",
        f"*El diferencial de {client} no es la herramienta: es la biblioteca de criterio anclada al motor «{motor}».*",
        "",
        "---",
        "",
        "## 03 · Procesos / subsistemas en alcance",
        "",
    ]
    if processes:
        for i, proc in enumerate(processes, 1):
            lines.append(f"{i}. {proc}")
        lines.append("")
    else:
        lines += ["*(Sin procesos núcleo en fenómeno — completar P01/P05.)*", ""]

    if subsystems:
        lines.append("**Lectura de acoplamiento (P05):**")
        for sub in subsystems[:8]:
            if isinstance(sub, dict):
                name = sub.get("name") or sub.get("id") or "Subsistema"
                fr = sub.get("friction") or sub.get("break") or sub.get("function") or ""
                lines.append(f"- **{name}** — {fr}" if fr else f"- **{name}**")
            else:
                lines.append(f"- {sub}")
        lines.append("")

    lines += [
        "---",
        "",
        "## 04 · Del motor a agentes (por suceso)",
        "",
        "El motor no es un tablero: son agentes/flujos que se disparan por cambio de estado.",
        "",
    ]
    # Map first processes to agent sketches
    agent_hints = [
        ("Suceso de entrada al proceso núcleo", "Clasificar tipicidad → precargar lo repetible → marcar 20% para ajuste humano"),
        ("Suceso de aprobación / cierre de etapa", "Autogenerar el acoplamiento al siguiente subsistema (sin rearmar a mano)"),
        ("Suceso de cierre / delta real", "Registrar traza → nueva versión de la biblioteca de criterio"),
        ("Suceso de incidencia / ticket", "Resolver activo por identidad → abrir trabajo; escalar si sale de umbral"),
    ]
    for idx, proc in enumerate(sprint_seed):
        hint = agent_hints[idx] if idx < len(agent_hints) else agent_hints[-1]
        lines += [
            f"### Agente / flujo · {proc}",
            "",
            f"- **Disparador (ejemplo):** {hint[0]}",
            f"- **Comportamiento:** {hint[1]}",
            f"- **Humano (20%):** solo lo atípico o fuera de umbral.",
            "",
        ]

    lines += [
        "---",
        "",
        "## 05 · Compuerta deóntica (umbrales semilla)",
        "",
        "Calibrar en obra. Valores iniciales:",
        "",
        "| Proceso | Autodecide si… | Escala a humano si… |",
        "|---|---|---|",
        "| Tipicidad / precarga | kit/regla conocida y confianza alta | confianza baja o Δ fuera de banda |",
        "| Acoplamiento / compras | material estándar y monto en rango | material nuevo o monto alto |",
        "| Cierre / faltantes | dentro de contingencia | sobrecosto sobre umbral |",
        "| Mantenimiento | rutinario con stock | sin historial o criticidad alta |",
        "",
        "Trazas mínimas: audit del ERP + logs del orquestador + **override_log** "
        "(valor sistema / valor humano / usuario / motivo) + **cierre_delta** (alimenta nueva versión).",
        "",
        "---",
        "",
        "## 06 · Plan de sprints (borrador)",
        "",
        "Orden sugerido: romper primero el acoplamiento más caro (pregunta bisagra), "
        "luego sedimentar criterio, luego memoria, luego visibilidad.",
        "",
    ]
    for i, proc in enumerate(sprint_seed, 1):
        lines.append(f"- **Sprint {i} — {proc}:** stand-up del flujo por sucesos + compuerta deóntica + traza.")
    lines += [
        "",
        f"**Siguiente ladrillo inmediato:** {next_step}",
        "",
    ]

    # Research anclado (solo si limpio)
    if use_g06 or use_g07 or use_g08:
        lines += ["---", "", "## 07 · Evidencia de arquitectura (G06–G08 anclada)", ""]
        if use_g06 and g06.get("process_name"):
            lines += [f"**AS-IS (G06):** {g06.get('process_name')}", ""]
        if use_g07:
            bottlenecks = g07.get("bottlenecks") or g07.get("cuellos") or g07.get("prioritized_bottlenecks") or []
            if isinstance(bottlenecks, list) and bottlenecks:
                lines.append("**Cuellos (G07):**")
                for b in bottlenecks[:6]:
                    if isinstance(b, dict):
                        lines.append(f"- {b.get('name') or b.get('bottleneck') or b.get('title') or b}")
                    else:
                        lines.append(f"- {b}")
                lines.append("")
        if use_g08:
            rec = g08.get("recommendation") or g08.get("recommended_option") or ""
            if rec:
                lines += [f"**TO-BE (G08):** {rec}", ""]
    else:
        lines += [
            "---",
            "",
            "## 07 · Nota sobre G06–G08",
            "",
            "No se incorporó AS-IS/cuellos/TO-BE del pipeline de diseño: "
            "el material persistido no ancla al síntoma del caso (o está ausente). "
            "El diseño de esta pieza se sostiene en fenómeno + motor. "
            "Re-correr arquitectura limpia si se requiere BPMN detallado.",
            "",
        ]

    blockers = summary.get("blocking_reasons") or p06.get("blocking_reasons") or []
    if isinstance(blockers, list) and blockers:
        lines += ["## 08 · Kill critic — bloqueos", ""]
        for b in blockers:
            lines.append(f"- {b}")
        lines.append("")

    # MEP + sprints (obra) — generado, no editado a mano
    try:
        from api.pipeline.pro_mep_sprints import build_mep_and_sprints_markdown
        mep = build_mep_and_sprints_markdown(case)
        # Quitar el título H1 duplicado del MEP al incrustar
        mep_body = mep.split("\n", 2)[-1] if mep.startswith("# ") else mep
        lines += [
            "---",
            "",
            "## 09 · Plan de ejecución (MEP + sprints)",
            "",
            "*Lo que sigue es la hoja de ruta de obra. También disponible como descarga «MEP».*",
            "",
            mep_body,
        ]
    except Exception:
        lines += [
            "---",
            "",
            "## 09 · Plan de ejecución",
            "",
            "*(No se pudo generar MEP/sprints — revisar fenómeno.)*",
            "",
        ]

    lines += [
        "---",
        "",
        "## Cierre",
        "",
        "Filtro Salamatov: se publica el qué/cómo de diseño; credenciales, prompts finos y código "
        "viven en el repositorio, no en el PDF de cliente.",
        "",
        "*Doble registro: este vocabulario no va al 2 · Ejecutivo.*",
        "",
        "*Si el kill critic no pasó, es borrador — no orden de compra.*",
        "",
        "*Generado por ARHIAX Dx Pro.*",
        "",
    ]
    return "\n".join(lines)


def p03_name(analysis: dict[str, Any]) -> str | None:
    p03 = analysis.get("p03_convergence") or {}
    return p03.get("phenomenon_named") if isinstance(p03, dict) else None
