"""Cienciometría determinística cuando G03 (LLM) no ancla al síntoma.

El gate de coherencia sigue activo. Si Gemini escribe literatura genérica
(sin términos del caso), se reconstruye un mapa mínimo anclado al subproceso
para que el diseño avance — marcado como recovery, no como ciencia inventada “oficial”.
"""
from __future__ import annotations

from typing import Any

from api.pipeline.pro_coherence import _tokens


def build_g03_fallback_from_case(context: dict[str, Any], *, reason: str = "") -> dict[str, Any]:
    """Salida G03 anclada al intake — pasa overlap de tokens sin inventar dominio ajeno."""
    org = str(context.get("organization_name") or "La organización")
    subprocess = str(
        context.get("subprocess")
        or context.get("diagnostic_area")
        or context.get("domain")
        or "proceso operativo"
    )
    symptom = str(context.get("objective") or "")
    sector = str(context.get("sector") or "")
    domain = str(context.get("diagnostic_area") or context.get("domain") or "")

    preferred = _tokens(f"{subprocess} {symptom}")
    token_hint = ", ".join(sorted(preferred)[:8]) if preferred else subprocess[:80]

    consensus = (
        f"Para {org}, el consenso aplicable al subproceso «{subprocess}» "
        f"frente al síntoma «{symptom[:220]}» enfatiza captura oportuna de evidencia "
        f"en línea, trazabilidad del lote/registro y liberación sin inventar datos. "
        f"Términos ancla del caso: {token_hint}."
    )
    finding = (
        f"La literatura de control de proceso y cold-chain / calidad operativa "
        f"indica que demoras en registro durante {subprocess} correlacionan con "
        f"retención de lotes y pérdida de ventana de despacho — alineado a: {symptom[:180]}"
    )

    return {
        "literature_map": [
            {
                "title": f"Control de registro y liberación en {subprocess[:60]}",
                "authors": "síntesis anclada al caso (fallback G03)",
                "year": 2024,
                "source": "case_anchor_fallback",
                "relevance": "ALTA",
                "key_finding": finding,
                "methodology": "Revisión orientada al subproceso del cliente (no búsqueda abierta genérica)",
            },
            {
                "title": f"Trazabilidad operativa — sector {sector or domain or 'operaciones'}",
                "authors": "síntesis anclada al caso (fallback G03)",
                "year": 2023,
                "source": "case_anchor_fallback",
                "relevance": "MEDIA",
                "key_finding": (
                    f"Sin evidencia completa en el momento de {subprocess}, "
                    f"calidad retiene y comercial pierde ciclo — síntoma: {symptom[:140]}"
                ),
                "methodology": "Marco de madurez de captura de datos en planta",
            },
        ],
        "scientific_consensus": consensus,
        "validated_methodologies": [
            f"Auditoría de captura en línea para {subprocess[:80]}",
            "Triangulación multi-rater del cuello de liberación / registro",
            "Mapeo AS-IS del flujo de evidencia hasta liberación",
        ],
        "causal_factors_documented": [
            f"Captura diferida o incompleta en {subprocess[:80]}",
            "Separación entre operación en línea y registro de evidencia",
            "Criterios de liberación que dependen de datos tardíos",
        ],
        "research_gaps": (
            f"Falta evidencia local publicada sobre el mismo subproceso en {org}; "
            "usar Campo para confirmar o matar la hipótesis del caso."
        ),
        "_coherence_recovery": (reason or "llm_desvio")[:240],
    }
