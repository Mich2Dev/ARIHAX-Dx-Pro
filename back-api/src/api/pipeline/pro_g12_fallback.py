"""Hallazgos determinísticos cuando G12 (LLM) se desvía del caso."""
from __future__ import annotations

from typing import Any

from api.pipeline.pro_g13_fallback import coerce_tool_dict


def build_g12_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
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

    g07 = coerce_tool_dict(context.get("g07_cuellos"))
    g10 = coerce_tool_dict(context.get("g10a_scoring"))
    bottlenecks = g07.get("bottlenecks") or g07.get("cuellos") or []
    overall = (
        (g10.get("scoring_summary") or {}).get("overall_score")
        if isinstance(g10.get("scoring_summary"), dict)
        else g10.get("overall_score")
    )

    findings: list[dict[str, Any]] = []
    base = symptom[:220] if symptom else f"Fricción operativa en {subprocess}"
    findings.append({
        "id": "F01",
        "finding": (
            f"{org} presenta demoras y retrabajo en «{subprocess}»"
            + (f" asociadas a «{phenomenon}»" if phenomenon else "")
            + f": {base}"
        ),
        "evidence": [
            f"Síntoma de intake: {base}",
            f"Subproceso: {subprocess}" + (f" · sector {sector}" if sector else ""),
            f"Índice de madurez observado: {overall}/100" if overall is not None else "Evidencia de campo capturada",
        ],
        "impact_score": 9,
        "bayesian_confidence": 0.82,
        "priority": "CRITICA",
        "dimension": "process",
        "delta_sigma": 1.8,
        "requires_escalation": True,
        "linked_bottleneck": "CB-01",
    })

    # Solo nombres genéricos anclados al subproceso — no reutilizar texto LLM
    # upstream (puede traer temas ajenos como crédito).
    for i, label in enumerate(
        [
            f"Validación y traspaso entre áreas en {subprocess}",
            f"Criterios no compartidos al cerrar ciclos de {subprocess}",
        ],
        start=2,
    ):
        findings.append({
            "id": f"F{i:02d}",
            "finding": f"Cuello de botella en {subprocess}: {label}",
            "evidence": [
                f"Identificado sobre el subproceso {subprocess}",
                f"Síntoma: {base}",
            ],
            "impact_score": 8 - i,
            "bayesian_confidence": 0.75,
            "priority": "ALTA",
            "dimension": "process" if i == 2 else "governance",
            "delta_sigma": 1.2,
            "requires_escalation": False,
            "linked_bottleneck": f"CB-{i:02d}",
        })

    # Evita ruido: no volcar hipótesis G11 crudas al fallback.
    _ = bottlenecks

    return {
        "findings_matrix": findings,
        "executive_summary_findings": (
            f"En {org}, el diagnóstico de «{subprocess}» confirma fricción operativa"
            + (f" bajo el fenómeno «{phenomenon}»" if phenomenon else "")
            + ". Prioridad: alinear criterios entre áreas y reducir retrabajo."
        ),
        "strategic_recommendations": [
            {
                "priority": 1,
                "recommendation": f"Definir criterios únicos de {subprocess} entre áreas involucradas",
                "rationale": "Elimina devoluciones por interpretaciones distintas",
                "expected_impact": "Menor tiempo de ciclo",
            },
            {
                "priority": 2,
                "recommendation": f"Instrumentar tablero de avance de {subprocess}",
                "rationale": "Visibilidad compartida del estado real",
                "expected_impact": "Menos escalamientos ad hoc",
            },
        ],
        "priority_ranking": [f["id"] for f in findings],
        "_fallback_from_case_anchors": True,
        "_fallback_validation": "required",
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }
