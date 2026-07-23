"""MEP + sprints generation smoke test."""
from __future__ import annotations

from types import SimpleNamespace

from api.pipeline.pro_mep_sprints import build_mep_and_sprints_markdown


def test_mep_has_sprints_for_cd_like_case():
    case = SimpleNamespace(
        client_name="CD Global",
        domain="Operaciones",
        input_payload={
            "phenomenon_analysis": {
                "status": "completed",
                "summary": {
                    "phenomenon_named": "Saber Operativo Cautivo",
                    "resolution_motor": "Separación 80/20",
                    "next_operational_step": "SP1 requisición",
                },
                "p01_reception": {
                    "client_name": "CD Global",
                    "core_processes": ["Cotización", "Requisición y compras", "Mantenimiento"],
                },
                "p04_contradiction": {"motor_name": "Separación 80/20"},
                "p05_localization": {
                    "hinge_question": "¿La lista sale del APU o se rearma?",
                    "priority_order": ["Requisición y compras", "Cotización", "Mantenimiento"],
                },
                "p06_kill_critic": {"gates_passed": True},
            }
        },
    )
    md = build_mep_and_sprints_markdown(case)
    assert "Plan de Ejecución Maestro" in md
    assert "SP1" in md
    assert "Definition of Done" in md or "Hecho" in md
    assert "Requisición" in md
    assert "Husserl" not in md
