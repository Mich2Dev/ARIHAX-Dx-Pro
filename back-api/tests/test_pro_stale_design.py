"""Orphan design_recovering / designing → design_failed recuperable."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from api.routers.pro import _reconcile_stale_design_orphan


def _case(*, status: str, started_at: str, tool: str = "g05_brechas") -> SimpleNamespace:
    return SimpleNamespace(
        case_status=status,
        approval_status="draft",
        updated_at=datetime.now(timezone.utc),
        input_payload={"recovery": {"started_at": started_at, "attempt": 1}},
        pipeline_stages=[
            {"tool_name": "g04_cartografo", "status": "completed"},
            {"tool_name": tool, "status": "running"},
        ],
        fusion_result={},
        survey_sessions=[SimpleNamespace(status="designing")],
        pmel_outcome="PENDING",
    )


def test_stale_design_orphan_unblocks_recover_cta():
    started = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    case = _case(status="design_recovering", started_at=started)
    assert _reconcile_stale_design_orphan(case) is True
    assert case.case_status == "design_failed"
    assert case.fusion_result["failure"]["recoverable"] is True
    assert case.fusion_result["failure"]["tool"] == "g05_brechas"
    assert case.pipeline_stages[1]["status"] == "failed"
    assert case.survey_sessions[0].status == "error"


def test_fresh_design_recovering_not_touched():
    started = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    case = _case(status="design_recovering", started_at=started)
    assert _reconcile_stale_design_orphan(case) is False
    assert case.case_status == "design_recovering"
    assert case.pipeline_stages[1]["status"] == "running"
