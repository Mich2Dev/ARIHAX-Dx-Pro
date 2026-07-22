"""Mandato G01 determinístico cuando Gemini devuelve JSON inválido."""
from __future__ import annotations

import re
from typing import Any


def build_g01_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    """MandateContext anclado al intake — permite continuar G02+ sin tumbar el diseño."""
    org = str(context.get("organization_name") or "Organización")
    sector = str(context.get("sector") or context.get("domain") or "")
    domain = str(context.get("diagnostic_area") or context.get("domain") or sector)
    subprocess = str(
        context.get("subprocess")
        or context.get("diagnostic_area")
        or domain
        or "proceso operativo"
    )
    symptom = str(context.get("objective") or "")
    size = str(context.get("size_org") or "")

    words = re.findall(r"[a-záéíóúñ]{3,}", symptom.lower())
    confirmed = len(words) >= 5 and len(symptom.strip()) >= 20

    safe_org = re.sub(r"[^\w\-]+", "-", org, flags=re.UNICODE).strip("-")[:40] or "CASO"
    modules = [
        "g02_configurador",
        "g03_cienciometro",
        "g04_cartografo",
        "g05_brechas",
        "g06_bpmn_architect",
        "g07_cuellos",
        "g08_optimizador",
        "g09a_preguntas",
        "g09b_ramificacion",
        "g09c_validacion",
        "g10a_scoring",
        "g10b_psicometria",
        "g11a_bayesiano",
        "g11b_nlp",
        "irr_calculator",
        "g12_hallazgos",
        "g13_redactor",
        "g14_qa_control",
    ]

    if not confirmed:
        return {
            "session_id": "DX-REJECTED",
            "mandate_confirmed": False,
            "rejection_reason": (
                "Síntoma insuficiente en intake; G01 fallback no confirma mandato. "
                f"Detalle LLM: {(reason or 'json_invalido')[:160]}"
            ),
            "organization": org,
            "sector": domain or sector,
            "subprocess": subprocess,
            "size_org": size,
            "diagnostic_type": None,
            "urgency": None,
            "urgency_reason": None,
            "primary_symptom": symptom,
            "additional_context_from_docs": None,
            "activated_modules": [],
            "datos_faltantes": ["síntoma coherente", "subproceso válido"],
            "context_notes": "Mandato no confirmado — fallback G01 tras JSON inválido de Gemini",
            "_coherence_recovery": (reason or "json_invalido")[:240],
        }

    urgency = "MEDIA"
    low = symptom.lower()
    if any(k in low for k in ("multa", "cliente", "despacho", "retención", "retenido", "pérdida", "perdida")):
        urgency = "ALTA"

    return {
        "session_id": f"DX-{safe_org}-001",
        "mandate_confirmed": True,
        "rejection_reason": None,
        "organization": org,
        "sector": domain or sector,
        "subprocess": subprocess,
        "size_org": size,
        "diagnostic_type": "proceso",
        "urgency": urgency,
        "urgency_reason": f"Derivado del síntoma reportado ({urgency})",
        "primary_symptom": symptom,
        "additional_context_from_docs": None,
        "activated_modules": modules,
        "datos_faltantes": [],
        "context_notes": (
            "G01 recuperado con mandato anclado al intake tras JSON inválido de Gemini. "
            f"Motivo original: {(reason or 'json_invalido')[:160]}"
        ),
        "_coherence_recovery": (reason or "json_invalido")[:240],
    }
