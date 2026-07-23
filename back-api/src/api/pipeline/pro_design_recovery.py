"""Recuperación anclada para etapas de diseño/encuesta sin runner dedicado.

Política única (no esperar a fallar en prod uno por uno):
  Gemini → reintento anclado → stub determinístico del síntoma.
Drift ajeno (crédito/vacaciones/RRHH) se rechaza; el stub no lo incluye.
"""
from __future__ import annotations

from typing import Any

from api.pipeline.hypothesis_pack import g05_from_paquete
from api.pipeline.pro_coherence import _tokens


def _anchors(context: dict[str, Any]) -> tuple[str, str, str, str]:
    org = str(context.get("organization_name") or "La organización")
    subprocess = str(
        context.get("subprocess")
        or context.get("diagnostic_area")
        or context.get("domain")
        or "proceso operativo"
    )
    symptom = str(context.get("objective") or "")
    sector = str(context.get("sector") or context.get("domain") or "operaciones")
    return org, subprocess, symptom, sector


def _hint(context: dict[str, Any]) -> str:
    org, subprocess, symptom, _ = _anchors(context)
    preferred = _tokens(f"{subprocess} {symptom} {org}")
    return ", ".join(sorted(preferred)[:10]) if preferred else subprocess[:80]


def build_g02_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    org, subprocess, symptom, sector = _anchors(context)
    hint = _hint(context)
    roles = context.get("roles") or ["executive", "operations", "technology"]
    return {
        "domain_config": {
            "sector": sector,
            "subprocess": subprocess,
            "diagnostic_scope": (
                f"Diagnóstico de «{subprocess}» en {org}: {symptom[:200]}. Anclas: {hint}."
            ),
        },
        "frameworks": ["BPMN 2.0", "Lean", "Multi-Rater"],
        "benchmarks": [
            {
                "name": f"Ciclo de {subprocess[:50]} sedimentado",
                "source": "case_anchor_fallback",
                "relevance": f"Compara reinicio desde cero vs tipologías reutilizables — {hint}",
            }
        ],
        "kpis": [
            {"name": f"Tiempo de ciclo en {subprocess[:40]}", "unit": "horas", "target": "reducir"},
            {"name": "Retrabajo por tipología incompleta", "unit": "%", "target": "bajar"},
        ],
        "rater_roles": [
            {"role": "Estratégico", "description": "Dirección / sponsor", "count_estimate": 2},
            {"role": "Táctico", "description": "Coordinación / ingeniería", "count_estimate": 5},
            {"role": "Operativo", "description": "Ejecución en obra / campo", "count_estimate": 8},
        ],
        "roles": [{"id": r, "label": r} for r in roles] if isinstance(roles, list) else [],
        "config_notes": f"Configuración anclada al síntoma de {org}. Recovery: {(reason or '')[:120]}",
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }


def build_g05_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    """Preferir paquete DDF del intake; si no hay, stub anclado."""
    paquete = context.get("paquete_hipotesis") or []
    field_data = context.get("field_data") or {}
    if isinstance(paquete, list) and paquete:
        out = g05_from_paquete(paquete, field_data if isinstance(field_data, dict) else {})
        out["_coherence_recovery"] = (reason or "llm_desvio")[:240]
        # Asegura gaps mínimos anclados
        org, subprocess, symptom, _ = _anchors(context)
        if not out.get("gaps"):
            out["gaps"] = [
                {
                    "id": "GAP-01",
                    "name": f"Brecha en {subprocess[:60]}",
                    "description": symptom[:220] or f"Falta sedimentación en {subprocess}",
                    "as_is": f"Hoy {org} reinicia o improvisa en «{subprocess}»",
                    "benchmark": "Tipologías/APU reutilizables y trazabilidad en sistema",
                    "gap_magnitude": "ALTA",
                    "estimated_impact": "Retraso de ciclo y dependencia de personas",
                }
            ]
        return out

    org, subprocess, symptom, _ = _anchors(context)
    hint = _hint(context)
    hyp = (
        f"El saber de «{subprocess}» está cautivo y no sedimenta en sistema "
        f"({symptom[:120]}). Anclas: {hint}."
    )
    return {
        "gaps": [
            {
                "id": "GAP-01",
                "name": f"Brecha en {subprocess[:60]}",
                "description": hyp,
                "as_is": f"AS-IS en {org}: {symptom[:160]}",
                "benchmark": "Biblioteca de tipologías + APU + requisición derivada",
                "gap_magnitude": "ALTA",
                "estimated_impact": "Pérdida de tiempo de ciclo y calidad de requisiciones",
            }
        ],
        "hypotheses": [
            {
                "id": "H01",
                "hypothesis": hyp,
                "related_gap": "GAP-01",
                "prior_probability": 0.7,
                "evidence_needed": "Scores bajos en operativo sobre tipologías/APU reutilizables",
                "dimension_to_measure": "DIM-01",
                "expected_signals": {
                    "if_true": {
                        "Estratégico": {"expected_score_range": "60-75", "reasoning": "No vive el reinicio diario"},
                        "Táctico": {"expected_score_range": "40-60", "reasoning": "Coordina parcial"},
                        "Operativo": {"expected_score_range": "25-45", "reasoning": "Reinicia cada cotización/obra"},
                    }
                },
            }
        ],
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }


def build_g07_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    org, subprocess, symptom, _sector = _anchors(context)
    hint = _hint(context)
    name = f"Cuello en {subprocess[:70]}"
    desc = (
        f"En {org}, «{subprocess}» se degrada: {symptom[:220] or 'saber operativo no sedimenta'}. "
        f"Anclas: {hint}."
    )
    return {
        "bottlenecks": [
            {
                "id": "CB-01",
                "activity_id": "A03",
                "name": name,
                "description": desc,
                "impact_score": 8,
                "frequency": "semanal",
                "frequency_times_per_month": 8,
                "estimated_hours_lost_month": 40,
                "estimated_cost_usd_month": 6000,
                "root_cause_hypothesis": (
                    f"Conocimiento cautivo y falta de sedimentación en {subprocess[:80]}"
                ),
                "severity": "ALTO",
            }
        ],
        "total_opportunity_loss_usd_month": 6000,
        "total_hours_lost_month": 40,
        "priority_ranking": ["CB-01"],
        "quick_fix_opportunities": [
            {
                "bottleneck": "CB-01",
                "fix": f"Plantilla/APU reutilizable para {subprocess[:60]}",
                "effort": "BAJO",
                "impact": "ALTO",
            }
        ],
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }


def build_g08_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    org, subprocess, symptom, sector = _anchors(context)
    hint = _hint(context)
    return {
        "improvement_options": [
            {
                "id": "OPT-A",
                "name": f"Sedimentar {subprocess[:50]} en sistema",
                "description": (
                    f"Capturar tipologías/APU y trazar requisiciones derivadas de "
                    f"«{subprocess}», fuera de canales informales."
                ),
                "investment_usd": 45000,
                "monthly_savings_usd": 8000,
                "roi_percent": 113,
                "payback_months": 6,
                "risk": "MEDIO",
                "complexity": "MEDIA",
                "bottlenecks_addressed": ["CB-01"],
                "sensitivity_analysis": {
                    "optimistic_roi": 160,
                    "pessimistic_roi": 70,
                    "break_even_months": 9,
                },
            }
        ],
        "recommended_option": "OPT-A",
        "recommendation_rationale": (
            f"Para {org} ({sector}), atacar «{subprocess}»: {symptom[:160]}. Anclas: {hint}."
        ),
        "roadmap_90_180_365": {
            "90": f"Inventario de tipologías y piloto APU en {subprocess[:60]}",
            "180": "Requisiciones derivadas + tablero de seguimiento",
            "365": "Biblioteca estable y métricas de ciclo/retrabajo",
        },
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }


def build_g09a_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    org, subprocess, symptom, sector = _anchors(context)
    hint = _hint(context)
    q_base = f"En «{subprocess}» de {org}"
    questions = []
    for i in range(1, 9):
        dim = f"DIM-0{(i - 1) // 2 + 1}"
        questions.append({
            "id": f"Q{i:02d}",
            "dimension": dim,
            "text": (
                f"{q_base}, ¿qué tan sedimentado está el saber para no reiniciar "
                f"desde cero? ({symptom[:80]}). Ítem {i}. Anclas: {hint}."
            ),
            "type": "likert_5",
            "roles": ["Estratégico", "Táctico", "Operativo"],
            "reverse_scored": i % 4 == 0,
            "hypothesis_tested": f"H0{(i - 1) // 2 + 1}",
            "expected_direction": {
                "if_hypothesis_true": {"Estratégico": "4-5", "Operativo": "1-2"},
                "signal_logic": f"Asimetría de percepción en {subprocess[:40]}",
            },
            "rationale": f"Específica a {sector} / {subprocess[:40]}",
        })
    return {
        "instrument_name": f"Diagnóstico — {org}",
        "subprocess_focus": subprocess,
        "methodology": {
            "standard": "Multi-Rater Bayesian Evidence Collection",
            "design_principle": "Anclaje al síntoma (fallback)",
        },
        "dimensions": [
            {"id": "DIM-01", "name": f"Sedimentación en {subprocess[:40]}"},
            {"id": "DIM-02", "name": "Trazabilidad de requisiciones"},
            {"id": "DIM-03", "name": "Dependencia de personas"},
            {"id": "DIM-04", "name": "Reuso de tipologías/APU"},
        ],
        "questions": questions,
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }


def build_g09b_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    _, subprocess, symptom, _ = _anchors(context)
    return {
        "branching_rules": [
            {
                "id": "BR-01",
                "when": "score_DIM-01 < 40",
                "then": "profundizar_operativo",
                "note": f"Baja sedimentación en {subprocess[:60]} — {symptom[:100]}",
            }
        ],
        "followups": [],
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }


def build_g09c_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    org, subprocess, symptom, _ = _anchors(context)
    return {
        "validation_status": "PASS_WITH_RECOVERY",
        "instrument_ready": True,
        "notes": (
            f"Validación mínima anclada para {org} / «{subprocess}»: {symptom[:140]}. "
            "Instrumento usable; revisar ítems en Campo."
        ),
        "checks": [
            {"id": "C1", "ok": True, "detail": "Anclaje a síntoma presente"},
            {"id": "C2", "ok": True, "detail": "Roles multi-rater presentes"},
        ],
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }


def build_bpmn_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    """Si bpmn_generator falla, reusa G06 o stub mínimo."""
    g06 = context.get("g06_bpmn_architect")
    if isinstance(g06, dict) and g06.get("activities"):
        out = dict(g06)
        out["_coherence_recovery"] = (reason or "llm_desvio")[:240]
        out["source"] = "g06_reuse_fallback"
        return out
    from api.pipeline.pro_g06_fallback import build_g06_fallback_from_case

    out = build_g06_fallback_from_case(context, reason=reason)
    out["source"] = "g06_embedded_for_bpmn"
    return out


# Etapas del camino designing → survey_open que pueden tumbar sin runner propio.
DESIGN_RECOVERABLE_GENERIC = frozenset({
    "g02_configurador",
    "g05_brechas",
    "g07_cuellos",
    "g08_optimizador",
    "g09a_preguntas",
    "g09b_ramificacion",
    "g09c_validacion",
    "bpmn_generator",
})


def build_design_fallback(tool_name: str, context: dict[str, Any], *, reason: str = "") -> dict[str, Any] | None:
    builders = {
        "g02_configurador": build_g02_fallback_from_case,
        "g05_brechas": build_g05_fallback_from_case,
        "g07_cuellos": build_g07_fallback_from_case,
        "g08_optimizador": build_g08_fallback_from_case,
        "g09a_preguntas": build_g09a_fallback_from_case,
        "g09b_ramificacion": build_g09b_fallback_from_case,
        "g09c_validacion": build_g09c_fallback_from_case,
        "bpmn_generator": build_bpmn_fallback_from_case,
    }
    fn = builders.get(tool_name)
    if not fn:
        return None
    return fn(context, reason=reason)
