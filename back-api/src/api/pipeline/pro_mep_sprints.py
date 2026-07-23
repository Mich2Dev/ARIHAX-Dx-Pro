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


def _symptom_snip(symptom: str, max_len: int = 72) -> str:
    s = " ".join(_clean(symptom).split())
    if not s:
        return ""
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def _sprint_blueprint(
    name: str,
    idx: int,
    *,
    motor: str,
    hinge: str,
    client: str,
    symptom: str = "",
) -> dict[str, Any]:
    low = name.lower()
    snip = _symptom_snip(symptom)
    ancla = f" (ancla: «{snip}»)" if snip else ""

    if any(k in low for k in ("requisi", "compra", "purchase", "material")):
        meta = (
            f"Cuando lo aprobado en el proceso aguas arriba está listo, la orden / requisición "
            f"se genera sola — sin que nadie persiga a nadie en {client}."
        )
        dentro = [
            f"Stand-up de operaciones + orquestación por sucesos para «{name}»",
            f"Catálogo de lo recurrente (80%) y proveedores/precios vivos en {client}",
            f"Flujo «aprobado → solicitud/OC» en «{name}» con compuerta deóntica",
            f"Alerta si la requisición de «{name}» sale tarde respecto al lead time",
        ]
        fuera = [
            "Ingesta fina / motor de tipicidad completo (sprint de criterio)",
            "Mantenimiento predictivo y visibilidad total de obra",
        ]
        hecho = (
            f"Con una obra/caso real de {client}, un documento aprobado produce automáticamente "
            "las órdenes agrupadas por proveedor, ruteadas por la compuerta 80/20, "
            "y una alerta si sale tarde — sin puente humano entre aprobación y OC."
        )
        roles = [
            f"Sponsor técnico de {client} (aprueba umbrales de «{name}»)",
            "Implementador (orquestación + modelo de requisición/OC)",
            "Dueño de compras / materiales (valida catálogo y lead times)",
        ]
        datos = [
            f"Estado aprobado aguas arriba → items de requisición en «{name}»",
            "Proveedor sugerido, monto estimado, lead time, estado de OC",
            "override_log si el gate humano interviene",
        ]
        riesgos = [
            f"Catálogo incompleto: lo «estándar» de «{name}» sigue saliendo como excepción.",
            "Lead times desactualizados → alertas falsas o silencio ante atraso real.",
            "Si el suceso de aprobación no es confiable, el acoplamiento se dispara mal.",
        ]
        tareas = [
            f"Ambiente + accesos; anclar motor «{motor}» al flujo de «{name}»{ancla}",
            f"Modelar datos de requisición/OC de «{name}» (items, proveedor, lead time, estado)",
            f"Armar suceso «aprobado → solicitud/OC» + compuerta 80/20 en «{name}»",
            f"Probar con caso real de {client}: agrupa por proveedor, alerta atraso, override_log",
            f"Demo con sponsor: requisición de «{name}» sin puente humano + lista de calibraciones",
        ]
    elif any(k in low for k in ("cotiz", "presupuesto", "apu", "kit", "criterio")):
        meta = (
            f"Clasificar tipicidad y precargar lo repetible del criterio de {client}; "
            "el humano solo ajusta el 20% atípico."
        )
        dentro = [
            f"Biblioteca de criterio versionada (tipologías / APU / kits) para «{name}»",
            f"Clasificador de tipicidad + generador de borrador en «{name}»",
            "Marcado explícito del 20% para ajuste humano",
            "Override_log de cada corrección",
        ]
        fuera = ["Compras end-to-end (si aún no está)", "CMMS completo"]
        hecho = (
            f"Un caso típico de {client} en «{name}» sale precargado al ~80% desde la biblioteca; "
            "el experto ajusta excepciones y queda traza del override."
        )
        roles = [
            f"Experto de criterio / cotización en {client}",
            "Implementador (biblioteca versionada + clasificador)",
            "Sponsor técnico (acepta % tipicidad y umbrales)",
        ]
        datos = [
            f"Tipología / APU / kit versionado que alimenta «{name}»",
            "Borrador precargado, % tipicidad, zona de ajuste humano",
            "override_log (valor sistema / valor humano / motivo)",
        ]
        riesgos = [
            f"Sembrar tipologías flojas hace que «{name}» precargue basura y pierda confianza.",
            "Sin override_log, el 20% atípico no enseña a la siguiente versión.",
            "Confundir marca de software con biblioteca de criterio (el activo es el saber).",
        ]
        tareas = [
            f"Ambiente + accesos; anclar motor «{motor}» a tipicidad de «{name}»{ancla}",
            f"Versionar tipologías/APU/kits del dominio de «{name}» (campos, dueño, vigencia)",
            f"Clasificador + borrador precargado + marcado del 20% atípico en «{name}»",
            f"Caso real de {client}: medir precarga, capturar overrides, no armar desde cero",
            f"Demo: cotización/presupuesto de «{name}» al ~80% + calibraciones pendientes",
        ]
    elif any(k in low for k in ("manten", "activo", "equipo", "ticket", "cmms")):
        meta = "Sembrar hoja de vida / identidad de activo para no empezar de cero en cada ticket."
        dentro = [
            f"Identidad de equipo (QR / código) en el alcance de «{name}»",
            "Registro de falla y ubicación",
            f"Apertura de trabajo desde ticket en «{name}»",
            "Escala si criticidad alta o sin historial",
        ]
        fuera = ["Predicción avanzada", "SLA comercial recurrente (negocio aparte)"]
        hecho = (
            f"Un ticket en «{name}» resuelve el activo por identidad, muestra historial básico "
            "y abre trabajo sin repreguntar desde cero."
        )
        roles = [
            f"Responsable de mantenimiento / activos en {client}",
            "Implementador (identidad + ticket → trabajo)",
            "Operador de campo (valida QR/código y registro de falla)",
        ]
        datos = [
            "Identidad de activo, ubicación, historial básico",
            f"Ticket / trabajo abierto desde «{name}»",
            "Criticidad y motivo de escala a humano",
        ]
        riesgos = [
            "Activos sin identidad única → el ticket vuelve a preguntar desde cero.",
            "Criticidad mal calibrada: o todo escala, o nada escala.",
            f"Historial vacío en el piloto de «{name}» deja la demo sin evidencia.",
        ]
        tareas = [
            f"Ambiente + accesos; anclar motor «{motor}» a tickets de «{name}»{ancla}",
            f"Definir identidad de activo y campos mínimos de hoja de vida para «{name}»",
            f"Flujo ticket → resolve identidad → abrir trabajo (+ escala por criticidad)",
            f"Probar con activo/caso real de {client}; verificar historial y escala",
            f"Demo de «{name}»: ticket sin repreguntar + lista de calibraciones",
        ]
    else:
        meta = f"Hacer visible el estado del trabajo en {name} sin tener que preguntar."
        dentro = [
            f"Tablero de estado por unidad de trabajo en «{name}»",
            "Semáforo de riesgo / atraso",
            f"Alimentación desde campo o cierres hacia «{name}»",
            "Lectura gerencial en una pantalla",
        ]
        fuera = ["Visión por computador / analítica avanzada (horizonte)"]
        hecho = (
            f"El avance de las unidades en «{name}» se ve en un tablero con semáforo, "
            "sin depender de WhatsApp como sistema de registro."
        )
        roles = [
            f"Dueño operativo de «{name}» en {client}",
            "Implementador (tablero + ingestión de estado)",
            "Sponsor (valida que ya no hace falta perseguir por chat)",
        ]
        datos = [
            f"Estado por unidad de trabajo en «{name}»",
            "Semáforo de riesgo / atraso; fuente de última actualización",
            "Señales de campo / cierre que alimentan el tablero",
        ]
        riesgos = [
            f"Si el tablero de «{name}» no se alimenta solo, vuelve el chat como sistema.",
            "Semáforos sin dueño de dato → semáforo decorativo.",
            "Sobrecargar la primera pantalla con KPI comerciales inventados (fuera de alcance).",
        ]
        tareas = [
            f"Ambiente + accesos; anclar motor «{motor}» a visibilidad de «{name}»{ancla}",
            f"Modelo de estado de «{name}» (unidad, semáforo, última señal, dueño)",
            f"Ingestión desde cierres/campo → tablero de «{name}» (sin chat como registro)",
            f"Probar con unidades reales de {client}; verificar semáforo y traza",
            f"Demo: estado de «{name}» visible sin preguntar + calibraciones",
        ]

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
        "roles": roles,
        "datos": datos,
        "riesgos": riesgos,
        "tareas": tareas,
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
    symptom = _clean(p01.get("symptom") or payload.get("symptom"), "")
    gates = bool(
        summary.get("gates_passed")
        if summary.get("gates_passed") is not None
        else p06.get("gates_passed")
    )
    now = datetime.now().strftime("%d/%m/%Y")
    processes = _process_list(analysis)
    sprints = [
        _sprint_blueprint(name, i, motor=motor, hinge=hinge, client=client, symptom=symptom)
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
        "## Dependencias entre sprints",
        "",
    ]
    if len(sprints) >= 1:
        lines.append(
            f"- **SP1 · {sprints[0]['name']}** abre el acoplamiento más caro "
            f"(pregunta bisagra); no depende de tipicidad completa."
        )
    if len(sprints) >= 2:
        lines.append(
            f"- **SP2 · {sprints[1]['name']}** sedimenta criterio/tipicidad; "
            f"se beneficia de señales de estado ya estabilizadas en SP1."
        )
    if len(sprints) >= 3:
        lines.append(
            f"- **SP3 · {sprints[2]['name']}** escribe memoria / delta; "
            f"requiere que SP1–SP2 dejen override_log y cierres utilizables."
        )
    if len(sprints) >= 4:
        lines.append(
            f"- **SP4 · {sprints[3]['name']}** da visibilidad; "
            f"consume estados de los sprints previos — no inventa KPI comerciales."
        )
    lines += [
        "- **Regla:** no adelantar un sprint si el anterior no dejó traza auditable (override_log / estado).",
        "",
        "---",
        "",
        "## Definition of Ready (antes de SP1)",
        "",
        f"- Fenómeno y motor acordados («{phenomenon}» / «{motor}») y kill critic en lectura compartida.",
        "- Caso real de piloto elegido (no dataset sintético) y dueño operativo nominado.",
        "- Accesos a ambiente + fuentes mínimas de dato del proceso SP1.",
        "- Criterios de aceptación de SP1 escritos y firmados por sponsor técnico.",
        "- Lista explícita de lo que queda fuera (no precios comerciales inventados en el plan).",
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
            "### Roles",
            "",
        ]
        for r in sp["roles"]:
            lines.append(f"- {r}")
        lines += ["", "### Datos tocados", ""]
        for d in sp["datos"]:
            lines.append(f"- {d}")
        lines += ["", "### Dentro de alcance", ""]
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
        lines += ["", "### Riesgos del sprint", ""]
        for r in sp["riesgos"]:
            lines.append(f"- {r}")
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
