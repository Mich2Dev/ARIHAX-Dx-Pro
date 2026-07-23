"""Hallazgos ejecutivo Governex — smoke tests."""
from __future__ import annotations

from types import SimpleNamespace

from api.pipeline.pro_hallazgos_executive import (
    build_hallazgos_executive_markdown,
    build_hallazgos_executive_pdf,
    phenomenon_ready_for_hallazgos,
)


def _case() -> SimpleNamespace:
    return SimpleNamespace(
        client_name="CD Global",
        domain="Operaciones y producción",
        fusion_result={
            "executive_thesis": "El saber operativo vive en pocas cabezas y frena la cotización.",
            "recommended_next_step": "Fase 1: ordenar kits y acoplar APU a compras.",
            "pipeline_outputs": {
                "g12_hallazgos": {
                    "findings": [
                        "Cotizar toma días y depende de pocas manos.",
                        "Las compras hay que perseguirlas.",
                        "Los equipos no tienen historia.",
                        "La obra es invisible sin preguntar.",
                    ]
                },
                "g13_redactor": {
                    "executive_summary": "Cuello de botella = criterio cautivo.",
                },
            },
        },
        input_payload={
            "sector": "Construcción / climatización",
            "city": "Barranquilla",
            "contact_name": "Ivania Rua",
            "phenomenon_analysis": {
                "status": "completed",
                "summary": {
                    "phenomenon_named": "Saber Operativo Cautivo y No Sedimentado",
                    "resolution_motor": "Separación por condición de tipicidad y variabilidad",
                    "next_operational_step": "Instrumentar memoria y 80/20 en cotización.",
                },
                "p01_reception": {
                    "client_name": "CD Global",
                    "domain": "Operaciones y producción",
                    "sector": "Construcción",
                    "symptom": "Lentitud en cotización, requisición, liquidación y mantenimiento",
                    "core_processes": ["Cotización", "Compras", "Ejecución", "Mantenimiento"],
                },
                "p02_epoche": {
                    "suspended_view": "No es falta de personal: es saber que no se deposita.",
                },
                "p03_convergence": {
                    "phenomenon_named": "Saber Operativo Cautivo y No Sedimentado",
                    "convergence_summary": "El criterio está preso en personas y se re-origina en cada ciclo.",
                },
                "p04_contradiction": {
                    "motor_name": "Separación por condición de tipicidad y variabilidad",
                    "physical_contradiction": {
                        "statement": "El criterio debe estar en la persona y en el sistema a la vez."
                    },
                },
                "p07_derivation": {
                    "next_operational_step": "Fase 1 sobre cotización y requisición.",
                },
            },
        },
    )


def test_phenomenon_ready():
    assert phenomenon_ready_for_hallazgos(_case()) is True


def test_markdown_has_hallazgos_spine():
    md = build_hallazgos_executive_markdown(_case())
    assert "Lo que encontramos" in md
    assert "El hallazgo central" in md
    assert "El siguiente paso" in md
    assert "Saber Operativo Cautivo" in md
    assert "Husserl" not in md  # doble registro: sin jerga doctrinal


def test_pdf_bytes():
    pdf = build_hallazgos_executive_pdf(_case())
    assert pdf[:4] == b"%PDF"
    assert len(pdf) > 1000
