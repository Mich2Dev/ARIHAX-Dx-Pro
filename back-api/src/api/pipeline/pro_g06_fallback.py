"""AS-IS determinístico cuando G06 (LLM) se desvía del caso.

El gate de coherencia sigue activo: si Gemini inventa vacaciones/onboarding/crédito,
no se acepta esa salida. En su lugar se reconstruye el proceso desde las anclas
ya capturadas (síntoma, subproceso, brechas) para que el caso avance mejorado,
no tumbe al usuario con un error de etapa.
"""
from __future__ import annotations

import re
from typing import Any


def _split_process_chunks(text: str, *, limit: int = 8) -> list[str]:
    raw = (text or "").strip()
    if not raw:
        return []
    parts = re.split(r"[,;/]|\by\b", raw, flags=re.IGNORECASE)
    chunks: list[str] = []
    for p in parts:
        p = re.sub(r"\s+", " ", p).strip(" .,-")
        if len(p) < 4:
            continue
        # quita conectores tipicos del sintoma
        p = re.sub(
            r"^(lentitud|demora|retraso|ineficiencia|problema|dificultad)\s+(en\s+)?",
            "",
            p,
            flags=re.IGNORECASE,
        ).strip()
        if len(p) >= 4:
            chunks.append(p[:90])
        if len(chunks) >= limit:
            break
    return chunks


def build_g06_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    """BPMN AS-IS anclado al intake — usable por G07/G08/PDF sin inventar dominio ajeno."""
    org = str(context.get("organization_name") or "La organización")
    subprocess = str(
        context.get("subprocess")
        or context.get("diagnostic_area")
        or context.get("domain")
        or "proceso operativo"
    )
    symptom = str(context.get("objective") or "")
    phenomenon = str(context.get("phenomenon_named") or "")
    sector = str(context.get("sector") or "")

    chunks = _split_process_chunks(subprocess) or _split_process_chunks(symptom)
    if not chunks:
        chunks = [subprocess[:80] or "operación principal"]

    # Amplía a 15–18 pasos con marco AS-IS estándar alrededor de los chunks del caso.
    frame_before = [
        f"Recibir solicitud relacionada con {chunks[0]}",
        f"Clasificar y priorizar demanda de {chunks[0]}",
        "Asignar responsable operativo",
        "Revisar información histórica disponible",
    ]
    core: list[str] = []
    for i, c in enumerate(chunks):
        core.append(f"Ejecutar {c}")
        core.append(f"Validar calidad / completitud de {c}")
        if i < len(chunks) - 1:
            core.append(f"Transferir resultado de {c} al siguiente paso")
    frame_after = [
        "Consolidar evidencias del ciclo",
        "Aprobar salida con criterio del área",
        "Registrar cierre y lecciones del ciclo",
        "Entregar resultado al solicitante / cliente interno",
        "Medir tiempo de ciclo y retrabajo",
    ]
    names = (frame_before + core + frame_after)[:18]
    while len(names) < 15:
        names.append(f"Control de avance en {subprocess[:60]}")

    activities: list[dict[str, Any]] = []
    for i, name in enumerate(names, start=1):
        aid = f"A{i:02d}"
        is_bottleneck = i in (5, 8, 12) or any(
            k in name.lower() for k in ("validar", "aprobar", "liquid", "cotiz", "requis")
        )
        activities.append({
            "id": aid,
            "name": name[:120],
            "lane": "Operaciones" if i % 3 else "Supervisión",
            "type": "gateway" if "Validar" in name or "Aprobar" in name else "task",
            "is_bottleneck": bool(is_bottleneck),
            "is_critical": bool(is_bottleneck or i <= 3),
            "estimated_duration_hours": 4 if is_bottleneck else 2,
            "pain_points": (
                [f"Fricción observada en {subprocess[:80]}"]
                if is_bottleneck
                else []
            ),
        })

    bottlenecks = [a["id"] for a in activities if a.get("is_bottleneck")][:4]
    critical = [a["id"] for a in activities if a.get("is_critical")][:6]
    sequence = [
        {"from": activities[i]["id"], "to": activities[i + 1]["id"], "condition": ""}
        for i in range(len(activities) - 1)
    ]

    process_name = f"Proceso AS-IS de {subprocess[:100]}"
    notes = (
        f"Reconstruido desde anclas del caso ({org}"
        + (f", sector {sector}" if sector else "")
        + "). "
        f"Síntoma: {symptom[:180]}. "
    )
    if phenomenon:
        notes += f"Fenómeno: {phenomenon[:120]}. "
    if reason:
        notes += f"Motivo de recuperación: {reason[:160]}."

    g05 = context.get("g05_brechas")
    if isinstance(g05, dict):
        hyps = g05.get("hypotheses") or g05.get("brechas") or []
        if isinstance(hyps, list) and hyps:
            first = hyps[0]
            label = first.get("enunciado") if isinstance(first, dict) else str(first)
            if label:
                notes += f" Brecha guía: {str(label)[:120]}."

    return {
        "process_name": process_name,
        "pools": [
            {
                "name": org[:80],
                "lanes": ["Operaciones", "Supervisión", "Soporte"],
            }
        ],
        "activities": activities,
        "sequence_flow": sequence,
        "identified_bottlenecks": bottlenecks,
        "critical_path": critical or [a["id"] for a in activities[:5]],
        "process_notes": notes.strip(),
        "_fallback_from_case_anchors": True,
        "_fallback_validation": "required",
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }
