"""MEP + sprints de ejecución — generados desde fenómeno/motor (obra post-decisión)."""
from __future__ import annotations

from datetime import datetime
from typing import Any


def _analysis(case: Any) -> dict[str, Any]:
    payload = getattr(case, "input_payload", None) or {}
    analysis = payload.get("phenomenon_analysis") or {}
    return analysis if isinstance(analysis, dict) else {}


def _clean(val: Any, fallback: str = "") -> str:
    if val is None:
        return fallback
    text = str(val).strip()
    return text or fallback


def _process_list(analysis: dict[str, Any]) -> list[str]:
    p01 = analysis.get("p01_reception") or {}
    p05 = analysis.get("p05_localization") or {}
    ordered = p05.get("priority_order") or []
    names: list[str] = []
    if isinstance(ordered, list) and ordered:
        for item in ordered:
            if isinstance(item, dict):
                n = item.get("name") or item.get("id")
                if n:
                    names.append(str(n))
            elif item:
                names.append(str(item))
    if not names:
        for p in p01.get("core_processes") or []:
            names.append(str(p))
    if not names:
        for sub in p05.get("core_subsystems") or []:
            if isinstance(sub, dict) and sub.get("name"):
                names.append(str(sub["name"]))
    # Preferir acoplamiento/compras como SP1 si aparece (win rápido tipo Ray)
    prefer = ("requisi", "compra", "purchase", "material")
    for i, n in enumerate(list(names)):
        if any(k in n.lower() for k in prefer) and i > 0:
            names.insert(0, names.pop(i))
            break
    return names[:4] or [
        "Acoplamiento / requisición",
        "Criterio / cotización",
        "Memoria / mantenimiento",
        "Visibilidad / control",
    ]


def _sprint_blueprint(name: str, idx: int, *, motor: str, hinge: str, client: str) -> dict[str, Any]:
    low = name.lower()
    if any(k in low for k in ("requisi", "compra", "purchase", "material")):
        meta = (
            f"Cuando lo aprobado en el proceso aguas arriba está listo, la orden / requisición "
            f"se genera sola — sin que nadie persiga a nadie en {client}."
        )
        dentro = [
            "Stand-up del sistema de operaciones + orquestación por sucesos",
            "Catálogo de lo recurrente (80%) y proveedores/precios vivos",
            "Flujo «aprobado → solicitud/OC» con compuerta deóntica",
            "Alerta si la requisición sale tarde respecto al lead time",
        ]
        fuera = [
            "Ingesta fina / motor de tipicidad completo (sprint de criterio)",
            "Mantenimiento predictivo y visibilidad total de obra",
        ]
        hecho = (
            "Con una obra/caso real, un documento aprobado produce automáticamente "
            "las órdenes agrupadas por proveedor, ruteadas por la compuerta 80/20, "
            "y una alerta si sale tarde — sin puente humano entre aprobación y OC."
        )
    elif any(k in low for k in ("cotiz", "presupuesto", "apu", "kit", "criterio")):
        meta = (
            f"Clasificar tipicidad y precargar lo repetible del criterio de {client}; "
            "el humano solo ajusta el 20% atípico."
        )
        dentro = [
            "Biblioteca de criterio versionada (kits/reglas)",
            "Clasificador de tipicidad + generador de borrador",
            "Marcado explícito del 20% para ajuste humano",
            "Override_log de cada corrección",
        ]
        fuera = ["Compras end-to-end (si aún no está)", "CMMS completo"]
        hecho = (
            "Un caso típico sale precargado al ~80% desde la biblioteca; "
            "el experto ajusta excepciones y queda traza del override."
        )
    elif any(k in low for k in ("manten", "activo", "equipo", "ticket", "cmms")):
        meta = "Sembrar hoja de vida / identidad de activo para no empezar de cero en cada ticket."
        dentro = [
            "Identidad de equipo (QR / código)",
            "Registro de falla y ubicación",
            "Apertura de trabajo desde ticket",
            "Escala si criticidad alta o sin historial",
        ]
        fuera = ["Predicción avanzada", "SLA comercial recurrente (negocio aparte)"]
        hecho = (
            "Un ticket resuelve el activo por identidad, muestra historial básico "
            "y abre trabajo sin repreguntar desde cero."
        )
    else:
        meta = f"Hacer visible el estado del trabajo en {name} sin tener que preguntar."
        dentro = [
            "Tablero de estado por unidad de trabajo",
            "Semáforo de riesgo / atraso",
            "Alimentación desde campo o cierres",
            "Lectura gerencial en una pantalla",
        ]
        fuera = ["Visión por computador / analítica avanzada (horizonte)"]
        hecho = (
            "El avance de las unidades en curso se ve en un tablero con semáforo, "
            "sin depender de WhatsApp como sistema de registro."
        )

    return {
        "n": idx,
        "name": name,
        "code": f"TR-DX-SP{idx}",
        "meta": meta,
        "duration": "≈ 2–3 semanas laborables (calibrar en kickoff)",
        "dentro": dentro,
        "fuera": fuera,
        "hecho": hecho,
        "motor": motor,
        "hinge": hinge,
        "tareas": [
            f"Día 1–2: ambiente + accesos; anclar motor «{motor}»",
            "Día 3–5: modelo de datos del sprint (tablas / documentos del dominio)",
            "Día 6–8: flujo por suceso + compuerta (herramienta que elija implementación)",
            "Día 9–10: prueba con caso real; log de overrides; criterios de aceptación",
            "Cierre: demo con sponsor técnico + lista de calibraciones",
        ],
    }


def build_mep_and_sprints_markdown(case: Any) -> str:
    """Plan de ejecución maestro + especificaciones SP1…N."""
    analysis = _analysis(case)
    payload = getattr(case, "input_payload", None) or {}
    summary = analysis.get("summary") or {}
    p01 = analysis.get("p01_reception") or {}
    p04 = analysis.get("p04_contradiction") or {}
    p05 = analysis.get("p05_localization") or {}
    p06 = analysis.get("p06_kill_critic") or {}
    p07 = analysis.get("p07_derivation") or {}

    client = _clean(p01.get("client_name") or getattr(case, "client_name", None), "Cliente")
    phenomenon = _clean(
        summary.get("phenomenon_named") or (analysis.get("p03_convergence") or {}).get("phenomenon_named"),
        "fenómeno operativo",
    )
    motor = _clean(summary.get("resolution_motor") or p04.get("motor_name"), "separación por condición 80/20")
    rule = _clean(summary.get("resolution_rule") or p04.get("motor_rule"), "")
    hinge = _clean(summary.get("hinge_question") or p05.get("hinge_question"), "")
    next_step = _clean(summary.get("next_operational_step") or p07.get("next_operational_step"), "")
    gates = bool(
        summary.get("gates_passed")
        if summary.get("gates_passed") is not None
        else p06.get("gates_passed")
    )
    now = datetime.now().strftime("%d/%m/%Y")
    processes = _process_list(analysis)
    sprints = [
        _sprint_blueprint(name, i, motor=motor, hinge=hinge, client=client)
        for i, name in enumerate(processes, 1)
    ]

    lines: list[str] = [
        f"# Plan de Ejecución Maestro — {client}",
        "",
        "*TR-DX-MEP · Governex · interno · consolidación ARCH + sprints*",
        "",
        "| Campo | Valor |",
        "|---|---|",
        f"| Cliente | {client} |",
        f"| Fecha | {now} |",
        f"| Fenómeno | {phenomenon} |",
        f"| Motor | {motor} |",
        f"| Kill critic | {'OK' if gates else 'REVISAR'} |",
        f"| Capacidades | {', '.join(processes)} |",
        "",
        "---",
        "",
        "## 00 · Marco y método",
        "",
        "Este plan consolida la arquitectura de solución y la hoja de ruta de sprints. "
        "No reemplaza el 1 · DX (fenómeno) ni el 2 · Ejecutivo (decisión): los supone hechos.",
        "",
        "**Principio rector:** la arquitectura no nace de un catálogo de herramientas sino del fenómeno "
        f"«{phenomenon}». Todo lo que sigue materializa el motor «{motor}».",
        "",
    ]
    if rule:
        lines += [f"**Regla deóntica:** {rule}", ""]
    if hinge:
        lines += [f"**Pregunta bisagra a verificar en SP1:** {hinge}", ""]

    lines += [
        "### Recorrido",
        "",
        "1. Visión / negocio — capacidades que liberan el criterio",
        "2. Sistemas de información — datos (biblioteca) + aplicaciones (ERP, orquestador, motor L2)",
        "3. Tecnología — VPS Compose, red interna, backups",
        "4. Oportunidades y migración — sprints ordenados por win / acoplamiento",
        "5. Gobernanza — umbrales 80/20 + trazas",
        "6. Cambio — acompañamiento; no entregar «en una caja»",
        "",
        "---",
        "",
        "## 01 · Visión de la solución",
        "",
        f"Liberar el criterio cautivo de {client}: lo repetible baja al sistema; "
        "lo excepcional permanece en la persona. Los subsistemas se acoplan por sucesos, no por WhatsApp.",
        "",
        "---",
        "",
        "## 02 · Mapa de capacidades y sprints",
        "",
        "| Sprint | Capacidad | Meta en una frase |",
        "|---|---|---|",
    ]
    for sp in sprints:
        lines.append(f"| SP{sp['n']} | {sp['name']} | {sp['meta'][:120]}… |" if len(sp["meta"]) > 120 else f"| SP{sp['n']} | {sp['name']} | {sp['meta']} |")

    lines += [
        "",
        f"**Siguiente ladrillo inmediato:** {next_step or 'Kickoff SP1 con caso real y criterios de aceptación.'}",
        "",
        "---",
        "",
        "## 03 · Tecnología (recordatorio)",
        "",
        "Capacidades: operaciones, orquestación por sucesos, motor de criterio, biblioteca versionada, "
        "activos (opcional), entrada segura y backups. El stack concreto no está fijado aquí — "
        "ver 3 · Técnico (capacidades + ejemplos). Detalle de marcas solo si implementación lo decide.",
        "",
        "---",
        "",
        "## 04 · Gobernanza de implementación",
        "",
        "- Cada sprint termina con demo + lista de calibraciones (umbrales, % tipicidad).",
        "- Override_log obligatorio en toda corrección humana.",
        "- Si kill critic está en REVISAR, SP1 es piloto controlado — no venta a ciegas.",
        "",
        "---",
        "",
        "# Especificaciones de sprint",
        "",
    ]

    for sp in sprints:
        lines += [
            f"## SP{sp['n']} · {sp['name']} ({sp['code']})",
            "",
            f"**Meta:** {sp['meta']}",
            "",
            f"**Duración orientativa:** {sp['duration']}",
            "",
            "### Dentro de alcance",
            "",
        ]
        for d in sp["dentro"]:
            lines.append(f"- {d}")
        lines += ["", "### Fuera de alcance", ""]
        for d in sp["fuera"]:
            lines.append(f"- {d}")
        lines += [
            "",
            "### Hecho (Definition of Done)",
            "",
            sp["hecho"],
            "",
            "### Secuencia sugerida",
            "",
        ]
        for t in sp["tareas"]:
            lines.append(f"- {t}")
        if hinge and sp["n"] == 1:
            lines += ["", f"**Verificación bisagra en este sprint:** {hinge}", ""]
        lines += ["", "---", ""]

    lines += [
        "## Cierre del MEP",
        "",
        "Filtro Salamatov: este plan es interno. Al cliente van el espejo (2 · Ejecutivo) y, "
        "si aplica, un resumen de Fase 1 — no el detalle TOGAF/ADM.",
        "",
        "*Generado por ARHIAX Dx Pro a partir del fenómeno y el motor.*",
        "",
    ]
    return "\n".join(lines)
