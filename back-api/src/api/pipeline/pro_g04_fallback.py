"""Cartografía sectorial determinística cuando G04 (LLM) no ancla al síntoma.

El gate de coherencia sigue activo. Si Gemini escribe praxis genérica sin
términos del caso, se reconstruye un mapa mínimo anclado al subproceso/
síntoma para que el diseño avance — marcado como recovery.
"""
from __future__ import annotations

from typing import Any

from api.pipeline.pro_coherence import _tokens


def build_g04_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    """Salida G04 anclada al intake — pasa overlap de tokens sin inventar dominio ajeno."""
    org = str(context.get("organization_name") or "La organización")
    subprocess = str(
        context.get("subprocess")
        or context.get("diagnostic_area")
        or context.get("domain")
        or "proceso operativo"
    )
    symptom = str(context.get("objective") or "")
    sector = str(context.get("sector") or context.get("domain") or "operaciones")
    preferred = _tokens(f"{subprocess} {symptom}")
    token_hint = ", ".join(sorted(preferred)[:10]) if preferred else subprocess[:80]

    problem = (
        f"En {org}, el subproceso «{subprocess}» se degrada porque "
        f"{symptom[:280] or 'el conocimiento operativo no sedimenta en sistema'}."
    )
    solution = (
        f"Cartografiar tipologías y praxis del sector {sector} ancladas a "
        f"«{subprocess}», capturar el saber en APU/plantillas reutilizables y "
        f"cerrar el ciclo de requisición/seguimiento sin depender de personas."
    )

    return {
        "industry_cases": [
            {
                "company_type": f"Operador comparable en {sector}",
                "problem": problem,
                "solution": solution,
                "result": (
                    f"Menor dependencia de individuos y cotizaciones/requisiciones "
                    f"más rápidas en «{subprocess}». Anclas: {token_hint}."
                ),
            }
        ],
        "sector_standard_process": {
            "name": f"Ciclo estándar de {subprocess[:80]}",
            "description": (
                f"Para {org} en {sector}: capturar tipología → armar APU/base → "
                f"cotizar → aprobar → generar lista de materiales → requisar → "
                f"seguir obra. Debe conservar términos del síntoma: {symptom[:200]}."
            ),
        },
        "best_practices": [
            f"Biblioteca de tipologías reutilizables para {subprocess[:60]}",
            "APU y listas de materiales derivadas del diseño aprobado",
            "Trazabilidad fuera de canales informales (WhatsApp) hacia sistema",
        ],
        "typical_technologies": [
            "ERP / n8n u orquestación de flujo (referencia, no marca fija)",
            "Repositorio de APU y plantillas por tipología",
        ],
        "benchmarks": [
            {
                "metric": f"Tiempo de ciclo en {subprocess[:50]}",
                "note": f"Reducir reinicio desde cero; anclas: {token_hint}",
            }
        ],
        "patent_landscape": (
            f"No inventar patentes. Priorizar sedimentación del saber en {subprocess}."
        ),
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }
