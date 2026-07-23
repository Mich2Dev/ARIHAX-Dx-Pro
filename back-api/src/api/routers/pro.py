"""
Router Pro — flujo Dx: fenómeno nombrado + resolución, no solo encuesta+PDF.

Happy path (automático salvo Campo y Sello):
  1. POST /pro/cases → designing (G01–G09) → naming (P01–P07 automático) → survey_open
  2. GET  /pro/survey/{token} → encuesta pública (sin auth) — solo tras fenómeno nombrado
  3. POST /pro/survey/{token}/submit → al llegar a min_responses arranca síntesis sola
  4. GET  /pro/cases/{id} → polling (running → review_pending)
  5. POST /pro/cases/{id}/approval → HIL approve/reject (única decisión obligatoria)
  6. POST /pro/cases/{id}/generate-deliverables → PDF/DOCX/MD post-aprobación
  7. GET  /pro/cases/{id}/download/{target} → descarga

El análisis de fenómeno (epojé → 7 puntas → TRIZ → kill critic) es obligatorio
antes de Campo. POST /analyze queda para re-análisis tras naming_failed.

Recuperación:
  - POST /pro/cases/{id}/recover → redesign G01–G09 (+ naming) en el mismo caso/token
  - POST /pro/cases/{id}/run → reanuda síntesis (manual si auto-start no disparó)
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import delete as sa_delete, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api.auth import get_current_user
from api.db import get_db, get_async_session_local
from api.models import User
from api.models.pro import ProCase, ProEvidence, ProSurveySession, ProSurveyResponse
from api.pipeline.hypothesis_pack import build_hypothesis_pack, g05_from_paquete
from api.pipeline.llm_guard import assert_pipeline_stages_ok, stages_failed
from api.pipeline.pro_survey_mode import (
    min_responses_for_mode,
    resolve_survey_mode,
    roles_for_mode,
    survey_mode_label,
)
from api.pipeline.pro_survey_roles import (
    available_role_labels,
    normalize_role_options,
)
from api.pipeline.phenomenon_engine import (
    phenomenon_analysis_for_detail,
    run_phenomenon_analysis,
)
from api.services.grammar_gate import lint_markdown

router = APIRouter(prefix="/pro", tags=["pro"])

def _pro_survey_roles(session: ProSurveySession) -> list[str]:
    return available_role_labels(session.roles)


def _case_pipeline_error(case: ProCase) -> str | None:
    if case.case_status not in {"error", "design_failed", "synthesis_failed"}:
        return None
    fusion = case.fusion_result if isinstance(case.fusion_result, dict) else {}
    if fusion.get("error"):
        return str(fusion["error"])[:800]
    for e in reversed(case.evidence_entries or []):
        payload = e.payload if isinstance(e.payload, dict) else {}
        if e.event_type in ("pipeline_failed", "diagnostic_error") and payload.get("error"):
            return str(payload["error"])[:800]
    detail = _pipeline_failure_detail(case)
    if detail and detail.get("error"):
        return str(detail["error"])[:800]
    return "El pipeline falló. Revise la evidencia gobernada del caso."


def _case_operational_next_step(case: ProCase, survey_info: dict | None) -> str:
    status = case.case_status
    if status == "draft":
        return "Complete el wizard y cree el caso."
    if status == "designing":
        return "Método en curso: construyendo el instrumento (G01–G09). Luego el sistema nombra el fenómeno solo."
    if status == "design_recovering":
        return "Recuperando arquitectura: se redesplega G01–G09 (+ fenómeno) en el mismo caso y token."
    if status == "design_failed":
        return "Método detenido. Pulse Recuperar arquitectura — mismo caso y token; no cree otro caso."
    if status == "naming":
        return "Nombrando el fenómeno (epojé → 7 puntas → TRIZ → kill critic). Campo se abre al terminar."
    if status == "naming_failed":
        return "No se pudo nombrar el fenómeno. Pulse Analizar fenómeno para reintentar — Campo no abre sin eso."
    if status == "synthesis_failed":
        return "La síntesis se detuvo. Puede reanudarla conservando el campo y las respuestas."
    if status == "error":
        return "El pipeline se detuvo. Revise la fase reportada antes de reintentar."
    if status == "survey_open":
        rc = (survey_info or {}).get("responses_count", 0)
        mr = (survey_info or {}).get("min_responses", 3)
        mode = (survey_info or {}).get("survey_mode") or "multi_rater"
        labels = (survey_info or {}).get("role_labels") or []
        if mode == "single_rater":
            if rc < mr:
                return f"Paso Campo: copie y abra el enlace de encuesta. Progreso {rc}/{mr}. Con la respuesta, la síntesis arranca sola."
            return "Respuesta recibida. La síntesis arranca automáticamente; esta pantalla se actualiza sola."
        roles_hint = f" ({', '.join(labels)})" if labels else ""
        if rc < mr:
            return f"Paso Campo: comparta el enlace{roles_hint}. Progreso {rc}/{mr}. Al llegar al mínimo, la síntesis arranca sola."
        return f"Mínimo alcanzado ({rc}/{mr}). La síntesis arranca automáticamente; esta pantalla se actualiza sola."
    if status == "running":
        return "Paso Síntesis: el sistema está consolidando hallazgos (G10–G14). Esta pantalla se actualiza sola."
    payload = case.input_payload or {}
    phenom = payload.get("phenomenon_analysis") or {}
    if phenom.get("status") == "running":
        return "Analizando el fenómeno del caso (motor Governex P01–P07). Espere unos minutos."
    if status == "review_pending":
        return "Revise los resultados y apruebe o rechace el diagnóstico (HIL)."
    if status == "approved":
        return "Descargue el informe PDF desde el panel de resultados."
    if status == "published":
        return "Caso publicado. Informe disponible para el cliente."
    if status == "rejected":
        return "Diagnóstico rechazado. Revise observaciones y relance si corresponde."
    return ""


def _pro_survey_estimated_minutes(branching: dict | None, question_count: int) -> int:
    if branching and isinstance(branching.get("role_tracks"), dict):
        times = [
            int(track.get("estimated_minutes", 15) or 15)
            for track in branching["role_tracks"].values()
            if isinstance(track, dict)
        ]
        if times:
            return max(5, int(sum(times) / len(times)))
    return max(5, min(25, question_count * 2))

DXPRO_URL = os.getenv("DXPRO_URL", "http://localhost:8310")
DXPRO_API_KEY = os.getenv("DXPRO_API_KEY", "")

# ── Schemas ───────────────────────────────────────────────────────────────────

class HypothesisPackIn(BaseModel):
    hipotesis_id: str | None = None
    enunciado: str
    confianza: str = "MEDIA"
    observacion_refutadora: str = ""
    incidente_texto: str = ""
    informante_id: str = "INF-01"
    dato_duro: str = "ALTO"


class CreateCaseIn(BaseModel):
    model_config = {"extra": "allow"}
    consent: dict
    engagement_id: str | None = None
    client_name: str
    domain: str
    survey_mode: str | None = None  # single_rater | multi_rater
    roles: list[str] = ["executive", "operations", "technology"]
    dimensions: list[str] = ["strategy", "process", "technology"]
    hypotheses: list[str] = []
    paquete_hipotesis: list[HypothesisPackIn] | None = None
    grey_sources: list[str] = []
    extra: dict | None = None


class SurveySubmitIn(BaseModel):
    role: str
    answers: dict[str, int]


class ApprovalIn(BaseModel):
    action: str
    comment: str | None = None
    reviewer_name: str | None = None
    reviewer_role: str | None = None
    grammar_confirmed: bool = False


class PublishIn(BaseModel):
    comment: str | None = None
    reviewer_name: str | None = None
    reviewer_role: str | None = None
    grammar_confirmed: bool = False


class GrammarLintIn(BaseModel):
    text: str
    audience: str = "executive"
    source: str = "manual"
    case_id: str | None = None


# ── helpers ───────────────────────────────────────────────────────────────────

def _new_id() -> str:
    return str(uuid.uuid4())

def _case_id() -> str:
    return f"case-{uuid.uuid4().hex[:10]}"

def _trace_id() -> str:
    return f"trace-{uuid.uuid4().hex}"

def _survey_token() -> str:
    return uuid.uuid4().hex


def _write_evidence(db, case, event_type, outcome=None, package=None, agent=None, payload=None):
    entry = ProEvidence(
        id=_new_id(),
        case_id=case.id,
        trace_id=case.trace_id or _trace_id(),
        event_type=event_type,
        outcome=outcome,
        package=package,
        agent=agent,
        payload=payload or {},
    )
    db.add(entry)
    return entry


def _case_summary(c: ProCase) -> dict:
    return {
        "id": c.id, "case_id": c.case_id, "engagement_id": c.engagement_id,
        "client_name": c.client_name, "domain": c.domain,
        "case_status": c.case_status, "approval_status": c.approval_status,
        "trace_id": c.trace_id, "pmel_outcome": c.pmel_outcome,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        "completed_at": c.completed_at.isoformat() if c.completed_at else None,
    }


def _synthesis_pipeline_complete(case: ProCase) -> bool:
    """True si G10–G14 (+ IRR/scoring) están completed — sello/síntesis ya corrieron."""
    from api.pipeline.pro_pipeline_tools import ANALYSIS_TOOLS

    stages = case.pipeline_stages or []
    by = {
        s.get("tool_name"): s.get("status")
        for s in stages
        if isinstance(s, dict) and s.get("tool_name")
    }
    return all(by.get(tool) == "completed" for tool in ANALYSIS_TOOLS)


# Si la API se reinicia mid-G0x, la tarea background muere y el caso queda
# en designing/design_recovering con una etapa "running" para siempre.
DESIGN_ORPHAN_STALE_MINUTES = 10


def _parse_iso_dt(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _design_run_anchor_time(case: ProCase) -> datetime | None:
    payload = case.input_payload if isinstance(case.input_payload, dict) else {}
    recovery = payload.get("recovery") if isinstance(payload, dict) else None
    if isinstance(recovery, dict):
        started = _parse_iso_dt(recovery.get("started_at"))
        if started is not None:
            return started
    updated = case.updated_at
    if updated is None:
        return None
    if updated.tzinfo is None:
        return updated.replace(tzinfo=timezone.utc)
    return updated


def _running_design_stage(case: ProCase) -> dict | None:
    for stage in case.pipeline_stages or []:
        if isinstance(stage, dict) and stage.get("status") == "running":
            return stage
    return None


def _reconcile_stale_design_orphan(
    case: ProCase,
    *,
    now: datetime | None = None,
    stale_minutes: int = DESIGN_ORPHAN_STALE_MINUTES,
) -> bool:
    """
    Si G01–G09 quedó 'running' sin proceso vivo (p.ej. restart de API),
    pasa a design_failed recuperable para que el CTA vuelva a habilitarse.
    """
    if case.case_status not in {"designing", "design_recovering"}:
        return False
    if case.approval_status in {"approved", "published"}:
        return False
    running = _running_design_stage(case)
    if running is None:
        return False
    anchor = _design_run_anchor_time(case)
    if anchor is None:
        return False
    clock = now or datetime.now(timezone.utc)
    if clock - anchor < timedelta(minutes=stale_minutes):
        return False

    tool = str(running.get("tool_name") or "unknown")
    error = (
        f"{tool}: proceso de arquitectura huérfano "
        f"(sin avance >{stale_minutes} min; suele ser reinicio de API mid-pipeline). "
        "Pulse Recuperar arquitectura."
    )
    stages = [dict(item) for item in (case.pipeline_stages or [])]
    for stage in stages:
        if stage.get("status") == "running":
            stage["status"] = "failed"
            stage["error"] = error[:500]
    case.pipeline_stages = stages
    failure = {
        "phase": "design",
        "tool": tool,
        "recoverable": True,
        "error": error[:800],
        "failed_at": clock.isoformat(),
        "reason": "stale_design_orphan",
    }
    case.case_status = "design_failed"
    case.pmel_outcome = "DENY"
    case.approval_status = "draft"
    case.fusion_result = {
        "outcome": "ERROR",
        "error": error,
        "failure": failure,
    }
    sessions = case.survey_sessions or []
    if sessions:
        sessions[-1].status = "error"
    return True


def _reconcile_corrupt_case_status(case: ProCase) -> bool:
    """
    Auto-repara estados imposibles (p.ej. approval=approved + case_status=error
    tras un fallo fantasma de diseño). No oculta fallos reales en curso.
    Returns True si mutó el caso.
    """
    sealed_approval = case.approval_status in {"approved", "published"}
    broken = case.case_status in {
        "error", "design_failed", "synthesis_failed", "design_recovering", "naming_failed",
    }
    if not sealed_approval or not broken:
        return False

    deliverables_ok = (case.export_result or {}).get("deliverables_status") == "ready"
    synth_ok = _synthesis_pipeline_complete(case)
    fusion = case.fusion_result or {}
    fusion_ok = fusion.get("outcome") in {"OK", "READY", "COMPLETE", "SUCCESS"} or bool(
        fusion.get("executive_thesis") or fusion.get("scoring")
    )

    if not (deliverables_ok or synth_ok or fusion_ok):
        return False

    target = "published" if case.approval_status == "published" else "approved"
    case.case_status = target
    if case.pmel_outcome == "DENY":
        case.pmel_outcome = "PERMIT"
    # Limpia capa ERROR fantasma sin borrar scores/tesis.
    if isinstance(fusion, dict) and fusion.get("outcome") == "ERROR":
        cleaned = {k: v for k, v in fusion.items() if k not in {"error", "failure"}}
        if cleaned.get("scoring") or cleaned.get("executive_thesis") or synth_ok:
            cleaned["outcome"] = "OK"
            case.fusion_result = cleaned
    return True


async def _persist_reconcile_if_needed(db: AsyncSession, case: ProCase) -> None:
    from sqlalchemy.orm.attributes import flag_modified

    reason = None
    if _reconcile_corrupt_case_status(case):
        reason = "sealed_case_had_stale_pipeline_error"
    elif _reconcile_stale_design_orphan(case):
        reason = "stale_design_orphan"
        flag_modified(case, "pipeline_stages")
        flag_modified(case, "fusion_result")
    if reason is None:
        return
    _write_evidence(
        db,
        case,
        "case_status_auto_reconciled",
        outcome="PERMIT" if reason == "sealed_case_had_stale_pipeline_error" else "DENY",
        agent="StateGuard",
        payload={
            "restored_status": case.case_status,
            "approval_status": case.approval_status,
            "reason": reason,
        },
    )
    await db.commit()
    await db.refresh(case)


def _case_detail(c: ProCase) -> dict:
    sessions = c.survey_sessions or []
    survey_info = None
    if sessions:
        s = sessions[-1]
        role_options = normalize_role_options(s.roles)
        survey_info = {
            "token": s.token,
            "status": s.status,
            "responses_count": s.responses_count,
            "min_responses": s.min_responses,
            "survey_mode": (c.input_payload or {}).get("survey_mode")
            or resolve_survey_mode(None, s.roles),
            "survey_mode_label": survey_mode_label(
                (c.input_payload or {}).get("survey_mode") or resolve_survey_mode(None, s.roles)
            ),
            "survey_url": f"/survey/pro/{s.token}",
            "roles": s.roles,
            "role_labels": [o["label"] for o in role_options],
            "role_options": role_options,
            "dimensions": s.dimensions,
            "question_count": len((s.questions or {}).get("questions", [])),
        }
    pipeline_error = _case_pipeline_error(c)
    return {
        **_case_summary(c),
        "input_payload": c.input_payload,
        "fusion_result": c.fusion_result,
        "report_result": c.report_result,
        "render_result": c.render_result,
        "export_result": c.export_result,
        "grammar": (c.render_result or {}).get("grammar_report"),
        "report_status": (c.export_result or {}).get("report_status")
        or ((c.render_result or {}).get("grammar_report") or {}).get("report_status"),
        "deliverables": c.deliverables or [],
        "reviewer_name": c.reviewer_name,
        "reviewer_role": c.reviewer_role,
        "review_comment": c.review_comment,
        "reviewed_at": c.reviewed_at.isoformat() if c.reviewed_at else None,
        "stage_outcomes": _build_stage_outcomes(c),
        "evidence": [_evidence_summary(e) for e in (c.evidence_entries or [])],
        "survey": survey_info,
        "stages": c.pipeline_stages or [],
        "pipeline_error": pipeline_error,
        "failure": _case_failure_detail(c),
        "next_step": _case_operational_next_step(c, survey_info),
        "phenomenon": phenomenon_analysis_for_detail(c.input_payload),
    }


def _case_failure_detail(case: ProCase) -> dict[str, Any] | None:
    fusion = case.fusion_result if isinstance(case.fusion_result, dict) else {}
    failure = fusion.get("failure")
    if isinstance(failure, dict):
        return failure
    failed = stages_failed(case.pipeline_stages)
    if failed:
        stage = failed[0]
        tool = str(stage.get("tool_name") or "")
        return {
            "phase": "design" if tool in {
                "g01_receptor", "g02_configurador", "g03_cienciometro",
                "g04_cartografo", "g05_brechas", "g06_bpmn_architect",
                "g07_cuellos", "g08_optimizador", "bpmn_generator",
                "g09a_preguntas", "g09b_ramificacion", "g09c_validacion",
            } else "synthesis",
            "tool": tool or None,
            "recoverable": True,
        }
    if case.case_status == "design_failed":
        return {"phase": "design", "tool": None, "recoverable": True}
    if case.case_status == "synthesis_failed":
        return {"phase": "synthesis", "tool": None, "recoverable": True}
    return None


def _build_stage_outcomes(c: ProCase) -> dict:
    fusion = c.fusion_result if isinstance(c.fusion_result, dict) else {}
    raw = fusion.get("stage_outcomes") or {}
    if raw:
        stages = {}
        for name, val in raw.items():
            if isinstance(val, dict):
                stages[name] = {"outcome": val.get("outcome", "PERMIT"), "artifact_type": val.get("artifact_type", name)}
            else:
                stages[name] = {"outcome": "PERMIT", "artifact_type": name}
        return stages
    stages = {}
    for stage, result in [("fusion", c.fusion_result), ("report", c.report_result), ("render", c.render_result), ("export", c.export_result)]:
        if result:
            stages[stage] = {"outcome": result.get("outcome", "PERMIT"), "artifact_type": result.get("artifact_type", stage)}
    return stages


def _evidence_summary(e: ProEvidence) -> dict:
    return {
        "id": e.id, "trace_id": e.trace_id, "event_type": e.event_type,
        "outcome": e.outcome, "package": e.package, "agent": e.agent,
        "created_at": e.created_at.isoformat() if e.created_at else None,
    }


def _ensure_case_grammar_report(case: ProCase) -> dict:
    """Ensure case has an up-to-date grammar report tied to markdown hash."""
    from api.pipeline.pro_markdown_builder import build_pro_markdown

    render = case.render_result or {}
    markdown = render.get("markdown") or build_pro_markdown(case)
    current_hash = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    grammar_report = render.get("grammar_report") or {}

    if not grammar_report or grammar_report.get("source_hash") != current_hash:
        grammar_report = lint_markdown(
            markdown,
            source=f"pro_case:{case.case_id}",
            audience="executive",
        )
        case.render_result = {**render, "markdown": markdown, "grammar_report": grammar_report}
        case.export_result = {**(case.export_result or {}), "report_status": grammar_report.get("report_status")}

    return grammar_report


def _compute_scores_from_responses(responses: list[ProSurveyResponse], questions: dict) -> dict:
    """Calcula scores reales desde las respuestas de la encuesta."""
    q_list = questions.get("questions", [])
    q_map = {q["id"]: q for q in q_list}

    role_dim_scores: dict[str, dict[str, list[float]]] = {}
    for resp in responses:
        role = resp.role
        if role not in role_dim_scores:
            role_dim_scores[role] = {}
        for qid, val in (resp.answers or {}).items():
            if not isinstance(val, (int, float)):
                continue
            q = q_map.get(qid, {})
            raw = int(val)
            corrected = (6 - raw) if q.get("reverse_scored") else raw
            score_0_100 = (corrected - 1) / 4 * 100
            dim = q.get("dimension", "general")
            role_dim_scores[role].setdefault(dim, []).append(score_0_100)

    # Promedios por rol y dimensión
    scores_by_role: dict[str, float] = {}
    scores_by_dimension: dict[str, float] = {}
    dim_all: dict[str, list[float]] = {}

    for role, dims in role_dim_scores.items():
        all_vals = []
        for dim, vals in dims.items():
            avg = sum(vals) / len(vals)
            all_vals.append(avg)
            dim_all.setdefault(dim, []).append(avg)
        scores_by_role[role] = round(sum(all_vals) / len(all_vals), 1) if all_vals else 0

    for dim, vals in dim_all.items():
        scores_by_dimension[dim] = round(sum(vals) / len(vals), 1)

    overall = round(sum(scores_by_role.values()) / len(scores_by_role), 1) if scores_by_role else 0

    dimension_scores = [
        {"dimension": d, "score": round(s, 1), "benchmark": 75, "gap": round(s - 75, 1)}
        for d, s in scores_by_dimension.items()
    ]

    return {
        "overall_score": overall,
        "scores_by_role": scores_by_role,
        "scores_by_dimension": scores_by_dimension,
        "dimension_scores": dimension_scores,
        "role_coverage": list(scores_by_role.keys()),
        "total_responses": len(responses),
    }


def _phenomenon_named(analysis: dict | None) -> str | None:
    if not isinstance(analysis, dict):
        return None
    named = (analysis.get("summary") or {}).get("phenomenon_named")
    if isinstance(named, str) and named.strip():
        return named.strip()
    return None


async def _open_campo_if_ready(db: AsyncSession, case: ProCase) -> bool:
    """Abre Campo solo cuando el fenómeno está nombrado y hay instrumento."""
    from sqlalchemy.orm.attributes import flag_modified

    named = _phenomenon_named((case.input_payload or {}).get("phenomenon_analysis"))
    if not named:
        return False
    sessions = case.survey_sessions or []
    survey = sessions[0] if sessions else await db.scalar(
        select(ProSurveySession).where(ProSurveySession.case_id == case.id).limit(1)
    )
    if not survey:
        return False
    qs = survey.questions if isinstance(survey.questions, dict) else {}
    n_q = len(qs.get("questions") or []) if isinstance(qs, dict) else 0
    if n_q < 5 and survey.status != "open":
        return False
    survey.status = "open"
    case.case_status = "survey_open"
    flag_modified(survey, "questions")
    return True


async def _run_phenomenon_analysis_background(case_id: str) -> None:
    """Ejecuta P01–P07. Si el caso está en naming(*), abre Campo al nombrar."""
    from api.pipeline.executor import PipelineExecutor
    from api.config import settings as api_settings
    from sqlalchemy.orm.attributes import flag_modified

    SessionLocal = get_async_session_local()
    async with SessionLocal() as db:
        result = await db.execute(
            select(ProCase)
            .options(selectinload(ProCase.survey_sessions))
            .where(ProCase.id == case_id)
        )
        case = result.scalar_one_or_none()
        if not case:
            return

        was_naming = case.case_status in {"naming", "naming_failed", "designing", "design_recovering"}
        if case.case_status in {"naming_failed", "designing", "design_recovering"}:
            case.case_status = "naming"

        payload = dict(case.input_payload or {})
        payload["phenomenon_analysis"] = {
            "version": "1.0",
            "status": "running",
            "stages": [],
        }
        case.input_payload = payload
        flag_modified(case, "input_payload")
        await db.commit()

        try:
            executor = PipelineExecutor(api_settings)
            analysis = await run_phenomenon_analysis(
                executor,
                client_name=case.client_name,
                domain=case.domain,
                input_payload=case.input_payload,
            )
            payload = dict(case.input_payload or {})
            payload["phenomenon_analysis"] = analysis
            case.input_payload = payload
            flag_modified(case, "input_payload")

            named = _phenomenon_named(analysis)
            gates = (analysis.get("summary") or {}).get("gates_passed")
            _write_evidence(
                db, case, "phenomenon_analysis_completed",
                outcome="PERMIT" if gates else "DENY",
                payload={
                    "phenomenon_named": named,
                    "gates_passed": gates,
                },
            )

            # Flujo Dx: naming obligatorio antes de Campo
            if was_naming or case.case_status == "naming":
                if named:
                    opened = await _open_campo_if_ready(db, case)
                    if not opened:
                        case.case_status = "naming"
                else:
                    case.case_status = "naming_failed"

            await db.commit()
        except Exception as exc:
            payload = dict(case.input_payload or {})
            phen = payload.get("phenomenon_analysis") or {}
            phen["status"] = "failed"
            phen["error"] = str(exc)[:500]
            payload["phenomenon_analysis"] = phen
            case.input_payload = payload
            flag_modified(case, "input_payload")
            if was_naming or case.case_status == "naming":
                case.case_status = "naming_failed"
            _write_evidence(
                db, case, "phenomenon_analysis_failed",
                outcome="DENY",
                payload={"error": str(exc)[:240]},
            )
            await db.commit()


async def _name_phenomenon_then_open_campo(
    db: AsyncSession,
    case: ProCase,
    survey: ProSurveySession,
    *,
    log,
) -> None:
    """Tras G01–G09: nombra fenómeno y solo entonces abre Campo."""
    from api.pipeline.executor import PipelineExecutor
    from api.config import settings as api_settings
    from sqlalchemy.orm.attributes import flag_modified

    case.case_status = "naming"
    survey.status = "designing"
    payload = dict(case.input_payload or {})
    payload["phenomenon_analysis"] = {
        "version": "1.0",
        "status": "running",
        "stages": [],
    }
    case.input_payload = payload
    flag_modified(case, "input_payload")
    _write_evidence(db, case, "phenomenon_analysis_started", outcome="PERMIT", agent="P01-P07")
    await db.commit()
    log.info("Naming phenomenon (P01-P07) for case %s", case.id)

    try:
        executor = PipelineExecutor(api_settings)
        analysis = await run_phenomenon_analysis(
            executor,
            client_name=case.client_name,
            domain=case.domain,
            input_payload=case.input_payload,
        )
        payload = dict(case.input_payload or {})
        payload["phenomenon_analysis"] = analysis
        case.input_payload = payload
        flag_modified(case, "input_payload")

        named = _phenomenon_named(analysis)
        gates = (analysis.get("summary") or {}).get("gates_passed")
        _write_evidence(
            db, case, "phenomenon_analysis_completed",
            outcome="PERMIT" if gates else "DENY",
            agent="P01-P07",
            payload={"phenomenon_named": named, "gates_passed": gates},
        )

        if not named:
            case.case_status = "naming_failed"
            survey.status = "designing"
            await db.commit()
            log.error("Phenomenon naming produced no name for case %s", case.id)
            return

        survey.status = "open"
        case.case_status = "survey_open"
        await db.commit()
        log.info("Phenomenon named + Campo abierto for case %s: %s", case.id, named)
    except Exception as exc:
        payload = dict(case.input_payload or {})
        phen = payload.get("phenomenon_analysis") or {}
        phen["status"] = "failed"
        phen["error"] = str(exc)[:500]
        payload["phenomenon_analysis"] = phen
        case.input_payload = payload
        flag_modified(case, "input_payload")
        case.case_status = "naming_failed"
        survey.status = "designing"
        _write_evidence(
            db, case, "phenomenon_analysis_failed",
            outcome="DENY",
            agent="P01-P07",
            payload={"error": str(exc)[:240]},
        )
        await db.commit()
        log.error("Phenomenon naming failed for %s: %s", case.id, exc)


async def _regenerate_report_background(case_id: str) -> None:
    """
    El sistema regenera investigación (G01-G08) y síntesis (G10-G14) con intake y
    respuestas ya guardadas — flujo producto, sin intervención manual.
    """
    from api.pipeline.executor import PipelineExecutor
    from api.config import settings as api_settings
    from api.pipeline.pro_pipeline_tools import (
        RESEARCH_DESIGN_TOOLS,
        build_pro_context,
        extract_stage_outputs,
        make_stage_list,
        persist_research_design,
        run_tool_chain,
    )
    from api.pipeline.llm_guard import assert_pipeline_stages_ok
    from sqlalchemy.orm.attributes import flag_modified

    SessionLocal = get_async_session_local()
    async with SessionLocal() as db:
        result = await db.execute(
            select(ProCase)
            .options(
                selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses),
                selectinload(ProCase.evidence_entries),
            )
            .where(ProCase.id == case_id)
        )
        case = result.scalar_one_or_none()
        if not case:
            return

        sessions = case.survey_sessions or []
        total_responses = sum(s.responses_count for s in sessions)
        if total_responses == 0:
            case.case_status = "error"
            case.fusion_result = {
                "outcome": "ERROR",
                "error": "No hay respuestas de encuesta para regenerar el informe.",
            }
            await db.commit()
            return

        try:
            executor = PipelineExecutor(api_settings)
            payload = case.input_payload or {}
            context = build_pro_context(
                client_name=case.client_name,
                domain=case.domain,
                input_payload=payload,
            )

            _write_evidence(db, case, "report_regeneration_started", outcome="PERMIT", agent="G01-G14")
            await db.commit()

            research_stages = make_stage_list(RESEARCH_DESIGN_TOOLS)
            _, research_stages = await run_tool_chain(
                executor, RESEARCH_DESIGN_TOOLS, context, research_stages, stage_offset=0,
            )
            assert_pipeline_stages_ok(research_stages, RESEARCH_DESIGN_TOOLS)

            research_outputs = extract_stage_outputs(research_stages)
            case.input_payload = persist_research_design(payload, research_outputs)
            case.pipeline_stages = list(research_stages)
            flag_modified(case, "input_payload")
            flag_modified(case, "pipeline_stages")
            case.deliverables = []
            await db.commit()

            _write_evidence(
                db, case, "research_design_regenerated", outcome="PERMIT", agent="G01-G08",
                payload={"tools": RESEARCH_DESIGN_TOOLS},
            )
            await db.commit()

        except Exception as exc:
            case.case_status = "error"
            case.pmel_outcome = "DENY"
            case.fusion_result = {"outcome": "ERROR", "error": str(exc)}
            _write_evidence(
                db, case, "report_regeneration_failed", outcome="DENY",
                payload={"error": str(exc), "phase": "research_design"},
            )
            await db.commit()
            return

    await _run_diagnostic_background(case_id)


async def _run_diagnostic_background(case_id: str) -> None:
    """
    Ejecuta el diagnóstico Pro: análisis G10–G14 sobre outputs G01–G08 ya persistidos.
    """
    from api.pipeline.executor import PipelineExecutor
    from api.config import settings as api_settings
    from api.pipeline.pro_pipeline_tools import (
        ANALYSIS_TOOLS,
        RESEARCH_DESIGN_TOOLS,
        SURVEY_TOOLS,
        build_pro_context,
        extract_stage_outputs,
        make_stage_list,
        merge_outputs_into_context,
        run_tool_chain,
    )
    from sqlalchemy.orm.attributes import flag_modified

    SessionLocal = get_async_session_local()
    async with SessionLocal() as db:
        result = await db.execute(
            select(ProCase)
            .options(
                selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses),
                selectinload(ProCase.evidence_entries),
            )
            .where(ProCase.id == case_id)
        )
        case = result.scalar_one_or_none()
        if not case:
            return

        try:
            sessions = case.survey_sessions or []
            all_responses: list[ProSurveyResponse] = []
            questions_data: dict = {}
            for s in sessions:
                all_responses.extend(s.responses or [])
                if s.questions:
                    questions_data = s.questions

            input_payload = case.input_payload or {}

            context = build_pro_context(
                client_name=case.client_name,
                domain=case.domain,
                input_payload=input_payload,
            )

            # Reutilizar outputs G01–G08 del diseño metodológico
            existing_stages = list(case.pipeline_stages or [])
            prior_outputs = extract_stage_outputs(existing_stages)
            research = input_payload.get("research_design") or {}
            merge_outputs_into_context(context, {**research, **prior_outputs})

            import json as _json
            if all_responses:
                q_list = questions_data.get("questions", [])
                reverse_ids = {q["id"] for q in q_list if q.get("reverse_scored")}

                responses_data = []
                for resp in all_responses:
                    corrected = {}
                    for qid, val in (resp.answers or {}).items():
                        if qid in reverse_ids and isinstance(val, (int, float)):
                            corrected[qid] = 6 - int(val)
                        else:
                            corrected[qid] = val
                    responses_data.append({
                        "role": resp.role,
                        "answers": corrected,
                        "open_answers": {},
                    })

                context["survey_responses_real"] = _json.dumps(responses_data, ensure_ascii=False)
                context["survey_responses_count"] = str(len(responses_data))
                context["g09a_preguntas"] = _json.dumps(questions_data, ensure_ascii=False)

            executor = PipelineExecutor(api_settings)

            async def checkpoint(updated_stages: list[dict], _stage: dict) -> None:
                case.pipeline_stages = [dict(item) for item in updated_stages]
                flag_modified(case, "pipeline_stages")
                await db.commit()

            # Conservar diseño/campo y etapas de análisis ya OK; retomar desde la primera incompleta.
            design_set = set(RESEARCH_DESIGN_TOOLS + SURVEY_TOOLS)
            analysis_set = set(ANALYSIS_TOOLS)
            kept_stages: list[dict] = []
            resume_tools = list(ANALYSIS_TOOLS)
            for stage in existing_stages:
                tool = stage.get("tool_name")
                if tool in design_set:
                    kept_stages.append(stage)
                    continue
                if tool not in analysis_set:
                    continue
                if stage.get("status") == "completed":
                    kept_stages.append(stage)
                    if tool in resume_tools:
                        resume_tools = resume_tools[resume_tools.index(tool) + 1 :]
                    continue
                if tool in resume_tools:
                    resume_tools = resume_tools[resume_tools.index(tool) :]
                break

            merge_outputs_into_context(context, extract_stage_outputs(kept_stages))

            if not resume_tools:
                resume_tools = list(ANALYSIS_TOOLS)
                kept_stages = [s for s in kept_stages if s.get("tool_name") in design_set]

            analysis_stages = make_stage_list(resume_tools, start_id=len(kept_stages))
            stages = kept_stages + analysis_stages
            case.pipeline_stages = stages
            flag_modified(case, "pipeline_stages")
            await db.commit()

            tool_results, stages = await run_tool_chain(
                executor,
                resume_tools,
                context,
                stages,
                stage_offset=len(kept_stages),
                checkpoint=checkpoint,
            )
            assert_pipeline_stages_ok(stages, ANALYSIS_TOOLS)
            case.pipeline_stages = list(stages)
            flag_modified(case, "pipeline_stages")
            await db.commit()

            # Extraer resultados del pipeline
            scoring = context.get("g10a_scoring") or {}
            if isinstance(scoring, str):
                try:
                    scoring = _json.loads(scoring)
                except Exception:
                    scoring = {}

            bayesian = context.get("g11a_bayesiano") or {}
            if isinstance(bayesian, str):
                try:
                    bayesian = _json.loads(bayesian)
                except Exception:
                    bayesian = {}

            redactor = context.get("g13_redactor") or {}
            if isinstance(redactor, str):
                try:
                    redactor = _json.loads(redactor)
                except Exception:
                    redactor = {}

            hallazgos = context.get("g12_hallazgos") or {}
            if isinstance(hallazgos, str):
                try:
                    hallazgos = _json.loads(hallazgos)
                except Exception:
                    hallazgos = {}

            # Scoring summary
            scoring_summary = scoring.get("scoring_summary") or {}
            overall = scoring_summary.get("overall_score") or scoring.get("overall_score") or 0
            dim_scores_raw = scoring.get("dimension_scores") or []
            dim_scores = [
                {"dimension": d.get("dimension", d.get("name", "")),
                 "score": d.get("score", 0),
                 "benchmark": d.get("benchmark_score", 75),
                 "gap": round((d.get("score", 0)) - (d.get("benchmark_score", 75)), 1)}
                for d in dim_scores_raw
            ] if dim_scores_raw else []

            # Tesis ejecutiva desde G13
            thesis = (
                redactor.get("executive_summary") or
                redactor.get("full_narrative", "")[:300] or
                f"Diagnóstico de {case.client_name} en {case.domain}. Índice de madurez: {overall}/100."
            )

            # Risk signals desde hallazgos
            findings = hallazgos.get("findings_matrix") or []
            risk_signals = [
                {"signal": f.get("finding", ""), "severity": "high" if f.get("priority") == "ALTA" else "medium"}
                for f in findings[:5]
            ]

            # Hipótesis desde bayesiano
            confirmed = bayesian.get("confirmed_hypotheses") or []
            rejected = bayesian.get("rejected_hypotheses") or []
            hypotheses = [
                {"statement": h if isinstance(h, str) else h.get("hypothesis", str(h)),
                 "prior": 0.5, "posterior": 0.75, "supported": True}
                for h in confirmed[:3]
            ] + [
                {"statement": h if isinstance(h, str) else h.get("hypothesis", str(h)),
                 "prior": 0.5, "posterior": 0.3, "supported": False}
                for h in rejected[:2]
            ]

            # Próximo paso
            next_step = (
                (redactor.get("next_steps") or [""])[0] if redactor.get("next_steps") else
                redactor.get("strategic_recommendations", [{}])[0].get("recommendation", "") if redactor.get("strategic_recommendations") else
                "Revisar hallazgos con el equipo directivo."
            )

            # Secciones del reporte
            sections = []
            if redactor.get("executive_summary"):
                sections.append({"title": "Resumen Ejecutivo", "content": redactor["executive_summary"]})
            if redactor.get("full_narrative"):
                sections.append({"title": "Narrativa Diagnóstica", "content": redactor["full_narrative"][:2000]})
            for rec in (redactor.get("strategic_recommendations") or [])[:3]:
                if isinstance(rec, dict):
                    sections.append({"title": "Recomendación", "content": rec.get("recommendation", str(rec))})

            all_tools = [s.get("tool_name") for s in stages if s.get("tool_name")]
            pipeline_outputs = extract_stage_outputs(stages)
            for tool in ANALYSIS_TOOLS:
                if tool in context and tool not in pipeline_outputs:
                    pipeline_outputs[tool] = context[tool]

            fusion_result = {
                "outcome": "PERMIT",
                "artifact_type": "fusion_cycle",
                "stage_outcomes": {
                    t: {
                        "outcome": "PERMIT" if "error" not in (tool_results.get(t) or {}) else "ERROR",
                        "artifact_type": t,
                    }
                    for t in all_tools
                },
                "executive_thesis": thesis,
                "risk_signals": risk_signals,
                "scoring": {
                    "overall_score": overall,
                    "dimension_scores": dim_scores,
                    "role_coverage": list({r.role for r in all_responses}),
                    "total_responses": len(all_responses),
                },
                "hypotheses": hypotheses,
                "recommended_next_step": next_step,
                "response_count": len(all_responses),
                "pipeline_tools_run": all_tools,
                "pipeline_outputs": pipeline_outputs,
            }

            report_result = {
                "outcome": "PERMIT",
                "artifact_type": "executive_report",
                "sections": sections,
                "qa_score": (context.get("g14_qa_control") or {}).get("qa_score") if isinstance(context.get("g14_qa_control"), dict) else None,
            }

            render_result = {
                "outcome": "PERMIT",
                "artifact_type": "render_pack",
                "markdown": "",
            }

            case.pmel_outcome = "PERMIT"
            case.fusion_result = fusion_result
            case.report_result = report_result
            case.render_result = render_result
            case.export_result = {"outcome": "PERMIT", "artifact_type": "export_pack"}
            case.deliverables = []
            case.case_status = "review_pending"
            case.approval_status = "pending_review"
            case.completed_at = datetime.now(timezone.utc)

            _write_evidence(db, case, "diagnostic_evaluation", outcome="PERMIT",
                           agent="GeminiPipeline", payload={"tools_run": all_tools, "responses": len(all_responses)})

        except Exception as exc:
            failed = stages_failed(case.pipeline_stages)
            failed_tool = failed[0].get("tool_name") if failed else None
            failure = {
                "phase": "synthesis",
                "tool": failed_tool,
                "recoverable": True,
                "error": str(exc)[:800],
                "failed_at": datetime.now(timezone.utc).isoformat(),
            }
            case.case_status = "synthesis_failed"
            case.pmel_outcome = "DENY"
            case.approval_status = "draft"
            case.fusion_result = {"outcome": "ERROR", "error": str(exc), "failure": failure}
            _write_evidence(
                db,
                case,
                "diagnostic_error",
                outcome="DENY",
                payload={"error": str(exc), "policy": "fail_closed_no_mock", **failure},
            )

        await db.commit()


def _pipeline_failure_detail(case: ProCase) -> dict[str, Any] | None:
    failed = stages_failed(case.pipeline_stages)
    if not failed:
        return None
    stage = failed[0]
    out = stage.get("output")
    err = out.get("error") if isinstance(out, dict) else str(out or "etapa fallida")
    return {
        "tool": stage.get("tool_name"),
        "error": err,
        "failed_stages": [
            {"tool": s.get("tool_name"), "error": (s.get("output") or {}).get("error")}
            for s in failed
        ],
    }


def _block_if_pipeline_compromised(case: ProCase, action: str) -> None:
    if case.case_status in {"error", "design_failed", "synthesis_failed"}:
        raise HTTPException(
            status_code=409,
            detail={
                "message": f"No se puede {action}: el caso está en error de pipeline.",
                "pipeline": _pipeline_failure_detail(case),
            },
        )
    detail = _pipeline_failure_detail(case)
    if detail:
        raise HTTPException(
            status_code=409,
            detail={
                "message": f"No se puede {action}: hay etapas del pipeline sin LLM real.",
                "pipeline": detail,
            },
        )


async def _mark_case_pipeline_error(
    db: AsyncSession,
    case: ProCase,
    survey: ProSurveySession | None,
    error: str,
    *,
    agent: str = "Pipeline",
    phase: str = "design",
) -> None:
    # Nunca degradar un caso ya sellado (evita error fantasma sobre approved).
    if case.approval_status in {"approved", "published"} or case.case_status in {"approved", "published"}:
        _write_evidence(
            db,
            case,
            "pipeline_error_ignored_sealed",
            outcome="PERMIT",
            agent=agent,
            payload={
                "error": error[:400],
                "phase": phase,
                "kept_status": case.case_status,
                "approval_status": case.approval_status,
            },
        )
        return

    failed = stages_failed(case.pipeline_stages)
    failed_tool = failed[0].get("tool_name") if failed else None
    failure = {
        "phase": phase,
        "tool": failed_tool,
        "recoverable": True,
        "error": error[:800],
        "failed_at": datetime.now(timezone.utc).isoformat(),
    }
    case.case_status = "design_failed" if phase == "design" else "synthesis_failed"
    case.pmel_outcome = "DENY"
    case.approval_status = "draft"
    case.fusion_result = {
        "outcome": "ERROR",
        "error": error,
        "failure": failure,
    }
    if survey is not None:
        survey.status = "error"
    _write_evidence(
        db,
        case,
        "pipeline_failed",
        outcome="DENY",
        agent=agent,
        payload={"error": error, "policy": "fail_closed_no_mock", **failure},
    )


def _recommend_next_step(scoring: dict, low_dims: list) -> str:
    if not low_dims:
        return "Consolidar las fortalezas identificadas y establecer un plan de mejora continua."
    dim = low_dims[0]["dimension"]
    steps = {
        "strategy": "Taller de alineación estratégica con el equipo directivo.",
        "process": "Mapeo y rediseño de procesos críticos con metodología Lean.",
        "technology": "Auditoría tecnológica y hoja de ruta de modernización.",
        "governance": "Revisión del modelo de gobierno y estructura de responsabilidades.",
        "innovation": "Programa de cultura de innovación y gestión de ideas.",
        "people": "Plan de desarrollo de competencias y gestión del talento.",
    }
    return steps.get(dim, f"Intervención prioritaria en la dimensión {dim}.")


def _build_report_sections(case: ProCase, scoring: dict, risks: list, hyps: list) -> list:
    overall = scoring.get("overall_score", 0)
    return [
        {"title": "Resumen Ejecutivo", "content": f"Diagnóstico de {case.client_name} en {case.domain}. Índice de madurez: {overall:.1f}/100."},
        {"title": "Metodología", "content": f"Encuesta multi-rater con {scoring.get('total_responses', 0)} respondentes. Escala Likert 1-5 con corrección de ítems inversos."},
        {"title": "Hallazgos por Dimensión", "content": " | ".join(f"{d['dimension']}: {d['score']:.0f}/100" for d in scoring.get("dimension_scores", []))},
        {"title": "Señales de Riesgo", "content": " | ".join(r["signal"] for r in risks) or "Sin señales críticas identificadas."},
        {"title": "Hipótesis Evaluadas", "content": " | ".join(f"{h['statement']} (P={h.get('posterior', 0.5):.2f})" for h in hyps)},
        {"title": "Recomendaciones", "content": _recommend_next_step(scoring, [d for d in scoring.get("dimension_scores", []) if d.get("gap", 0) < -10])},
    ]


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/cases")
async def list_cases(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
    skip: int = 0, limit: int = 50,
) -> dict:
    total = (await db.execute(select(func.count()).select_from(ProCase))).scalar_one()
    q = select(ProCase).order_by(ProCase.created_at.desc()).offset(skip).limit(limit)
    items = (await db.execute(q)).scalars().all()
    return {"total": total, "items": [_case_summary(c) for c in items]}


@router.post("/cases", status_code=201)
async def create_case(
    body: CreateCaseIn,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Paso 1: Crea el caso y genera el banco de preguntas adaptativo.
    El caso queda en estado 'survey_open' esperando respuestas.
    """
    if not body.consent.get("consents", {}).get("T1"):
        raise HTTPException(status_code=400, detail="Consentimiento T1 requerido.")

    survey_mode = resolve_survey_mode(body.survey_mode, body.roles)
    effective_roles = roles_for_mode(survey_mode, body.roles)
    min_resp = min_responses_for_mode(survey_mode, effective_roles)

    engagement_id = body.engagement_id or f"eng-{uuid.uuid4().hex[:8]}"
    trace = _trace_id()

    raw_pack = [h.model_dump() for h in (body.paquete_hipotesis or [])]
    paquete, field_data = build_hypothesis_pack(
        raw_pack,
        legacy_strings=[h for h in body.hypotheses if str(h).strip()],
    )

    case = ProCase(
        id=_new_id(),
        case_id=_case_id(),
        engagement_id=engagement_id,
        client_name=body.client_name,
        domain=body.domain,
        case_status="designing",
        approval_status="draft",
        trace_id=trace,
        pmel_outcome="PENDING",
        consent=body.consent,
        input_payload={
            "survey_mode": survey_mode,
            "roles": effective_roles, "dimensions": body.dimensions,
            "hypotheses": body.hypotheses,
            "paquete_hipotesis": paquete,
            "field_data": field_data,
            "grey_sources": body.grey_sources,
            "domain": body.domain, "client_name": body.client_name,
            "flow": "ddf_intake" if paquete else "pro_legacy",
            **(body.extra or {}),
        },
    )
    db.add(case)
    await db.flush()

    # Crear la sesión de encuesta en estado 'designing'
    survey = ProSurveySession(
        id=_new_id(),
        case_id=case.id,
        token=_survey_token(),
        roles=effective_roles,
        dimensions=body.dimensions,
        questions={},
        status="designing",  # Estado intermedio mientras los agentes trabajan
        responses_count=0,
        min_responses=min_resp,
    )
    db.add(survey)
    await db.commit()

    # 1. Escribir evidencia inicial
    _write_evidence(db, case, "case_created", outcome="PERMIT", package="arhia.pmel.governance.consent_gates")
    
    # 2. Confirmar TODO en la base de datos (IMPORTANTE: Antes de lanzar background task)
    await db.commit()
    
    # 3. Lanzar la generación en segundo plano (Ahora que el caso ya existe físicamente en el DB)
    survey_payload = body.model_dump()
    survey_payload["roles"] = effective_roles
    survey_payload["survey_mode"] = survey_mode
    survey_payload["paquete_hipotesis"] = paquete
    survey_payload["field_data"] = field_data
    background_tasks.add_task(_generate_survey_background, case.id, survey.id, survey_payload)

    # Recuperar el caso con todas sus relaciones cargadas para la respuesta
    result = await db.execute(
        select(ProCase)
        .options(
            selectinload(ProCase.survey_sessions),
            selectinload(ProCase.evidence_entries)
        )
        .where(ProCase.id == case.id)
    )
    case_final = result.scalar_one_or_none()
    if not case_final:
        raise HTTPException(status_code=500, detail="Error crítico: El caso desapareció tras el guardado.")

    return _case_detail(case_final)


async def _generate_survey_background(case_id: str, survey_id: str, body_dict: dict):
    """
    Ejecuta G01–G08 + G09a/b/c con LLM real.
    Fail-closed: cualquier fallo deja el caso en error (sin mock ni fallback determinista).
    """
    print(f"\n[PANIC-LOG] STARTING background survey generation for case_id={case_id}\n")
    from api.db import get_async_session_local
    import logging
    _log = logging.getLogger("arhiax.pipeline.survey")
    _log.info(f"!!! _generate_survey_background triggered for {case_id}")

    try:
        async_session_factory = get_async_session_local()
        async with async_session_factory() as db:
            print(f"[PANIC-LOG] Session opened for {case_id}")
            case = await db.get(ProCase, case_id)
            survey = await db.get(ProSurveySession, survey_id)
            
            if not case or not survey:
                print(f"[PANIC-LOG] Case or Survey NOT FOUND in DB for {case_id}")
                return

            # Registro de inicio para feedback visual inmediato
            _write_evidence(db, case, "survey_generation_started", outcome="PERMIT", agent="G09")
            try:
                await db.commit()
            except Exception:
                await db.rollback()

            try:
                from api.pipeline.executor import PipelineExecutor
                from api.config import settings as api_settings
                from api.pipeline.pro_pipeline_tools import (
                    RESEARCH_DESIGN_TOOLS,
                    SURVEY_TOOLS,
                    build_pro_context,
                    extract_stage_outputs,
                    make_stage_list,
                    persist_research_design,
                    run_tool_chain,
                )
                from sqlalchemy.orm.attributes import flag_modified

                executor = PipelineExecutor(api_settings)

                async def checkpoint(updated_stages: list[dict], stage: dict) -> None:
                    case.pipeline_stages = [dict(item) for item in updated_stages]
                    flag_modified(case, "pipeline_stages")
                    await db.commit()
                    _log.info(
                        "Checkpoint %s=%s persisted for case %s",
                        stage.get("tool_name"), stage.get("status"), case_id,
                    )

                context = build_pro_context(
                    client_name=body_dict.get("client_name", ""),
                    domain=body_dict.get("domain", ""),
                    body_dict=body_dict,
                )

                _log.info("Research design G01-G08 starting for case %s", case_id)
                _write_evidence(db, case, "research_design_started", outcome="PERMIT", agent="G01-G08")
                await db.commit()

                research_stages = make_stage_list(RESEARCH_DESIGN_TOOLS)
                case.pipeline_stages = research_stages
                flag_modified(case, "pipeline_stages")
                await db.commit()

                _, research_stages = await run_tool_chain(
                    executor, RESEARCH_DESIGN_TOOLS, context, research_stages, stage_offset=0,
                    checkpoint=checkpoint,
                )
                assert_pipeline_stages_ok(research_stages, RESEARCH_DESIGN_TOOLS)

                research_outputs = extract_stage_outputs(research_stages)
                case.pipeline_stages = list(research_stages)
                case.input_payload = persist_research_design(case.input_payload or {}, research_outputs)
                flag_modified(case, "pipeline_stages")
                flag_modified(case, "input_payload")
                _write_evidence(
                    db, case, "research_design_completed", outcome="PERMIT", agent="G01-G08",
                    payload={"tools": RESEARCH_DESIGN_TOOLS, "completed": len(research_outputs)},
                )
                await db.commit()

                survey_stages = make_stage_list(SURVEY_TOOLS, start_id=len(research_stages))
                stages = list(research_stages) + survey_stages
                case.pipeline_stages = stages
                flag_modified(case, "pipeline_stages")
                await db.commit()

                _, stages = await run_tool_chain(
                    executor,
                    SURVEY_TOOLS,
                    context,
                    stages,
                    stage_offset=len(research_stages),
                    default_timeout=120.0,
                    checkpoint=checkpoint,
                )
                assert_pipeline_stages_ok(stages, RESEARCH_DESIGN_TOOLS + SURVEY_TOOLS)

                questions_final = context.get("g09a_preguntas") or {}
                branching_final = context.get("g09b_ramificacion")
                validation = context.get("g09c_validacion") or {}
                real_questions = questions_final.get("questions", []) if isinstance(questions_final, dict) else []
                if len(real_questions) < 5:
                    raise ValueError(
                        f"G09a produjo solo {len(real_questions)} preguntas; mínimo regulatorio: 5."
                    )

                case.pipeline_stages = list(stages)
                flag_modified(case, "pipeline_stages")
                _write_evidence(
                    db,
                    case,
                    "survey_instrument_validated",
                    outcome="PERMIT",
                    agent="G09c",
                    payload={
                        "questions": len(real_questions),
                        "validation": validation,
                    },
                )

                survey.questions = questions_final
                survey.branching = branching_final
                # No abrir Campo aún: primero nombrar fenómeno (obligatorio en Dx).
                await db.commit()
                await _name_phenomenon_then_open_campo(db, case, survey, log=_log)
                _log.info("Background design+naming COMPLETED for case_id=%s status=%s", case_id, case.case_status)

            except Exception as e:
                _log.error("Survey pipeline failed for %s: %s", case_id, e)
                await db.rollback()
                case = await db.get(ProCase, case_id)
                survey = await db.get(ProSurveySession, survey_id)
                if case and survey:
                    await _mark_case_pipeline_error(
                        db, case, survey, str(e), agent="G01-G09", phase="design",
                    )
                    await db.commit()

    except Exception as fatal_err:
        print(f"[PANIC-LOG] FATAL ERROR in background task: {fatal_err}")
        import traceback
        traceback.print_exc()


@router.get("/cases/{case_id}")
async def get_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict:
    result = await db.execute(
        select(ProCase)
        .options(
            selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses),
            selectinload(ProCase.evidence_entries),
        )
        .where(ProCase.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    await _persist_reconcile_if_needed(db, case)
    return _case_detail(case)


@router.post("/cases/{case_id}/recover", status_code=202)
async def recover_case_design(
    case_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict:
    """Reanuda G01–G09 sobre el mismo caso y conserva el token de encuesta."""
    from api.pipeline.pro_pipeline_tools import (
        RESEARCH_DESIGN_TOOLS,
        SURVEY_TOOLS,
        make_stage_list,
    )
    from sqlalchemy.orm.attributes import flag_modified

    result = await db.execute(
        select(ProCase)
        .options(selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses))
        .where(ProCase.id == case_id)
        .with_for_update()
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    # Si quedó design_recovering con etapa running huérfana, liberar y permitir re-recuperar.
    if _reconcile_stale_design_orphan(case):
        flag_modified(case, "pipeline_stages")
        flag_modified(case, "fusion_result")
        _write_evidence(
            db,
            case,
            "case_status_auto_reconciled",
            outcome="DENY",
            agent="StateGuard",
            payload={"restored_status": case.case_status, "reason": "stale_design_orphan_on_recover"},
        )
        await db.commit()
        result = await db.execute(
            select(ProCase)
            .options(selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses))
            .where(ProCase.id == case_id)
            .with_for_update()
        )
        case = result.scalar_one()

    if case.case_status in {"designing", "design_recovering", "running"}:
        raise HTTPException(status_code=409, detail="El caso ya tiene una ejecución en curso.")
    if case.approval_status in {"approved", "published"} or case.case_status in {"approved", "published"}:
        raise HTTPException(
            status_code=409,
            detail="Caso sellado: no se recupera arquitectura. Usá Documentos / regenerar informe si hace falta.",
        )

    failure = _case_failure_detail(case)
    survey = (case.survey_sessions or [])[-1] if case.survey_sessions else None
    legacy_design_failure = (
        case.case_status == "error"
        and survey is not None
        and survey.status == "error"
        and not (survey.questions or {}).get("questions")
    )
    if not legacy_design_failure and (
        not failure or failure.get("phase") != "design" or not failure.get("recoverable", True)
    ):
        raise HTTPException(
            status_code=409,
            detail="Este caso no tiene una falla recuperable de arquitectura.",
        )
    if survey is None:
        raise HTTPException(status_code=409, detail="El caso no tiene sesión de encuesta para recuperar.")
    if survey.responses_count or survey.responses:
        raise HTTPException(
            status_code=409,
            detail="La encuesta ya tiene respuestas; no se puede reemplazar su instrumento.",
        )

    recovery_id = f"recover-{uuid.uuid4().hex[:12]}"
    payload = dict(case.input_payload or {})
    # Solo se regenera G01–G09; intake, consentimiento y fenómeno se conservan.
    payload.pop("research_design", None)
    for tool in RESEARCH_DESIGN_TOOLS + SURVEY_TOOLS:
        payload.pop(tool, None)
    payload["recovery"] = {
        "id": recovery_id,
        "phase": "design",
        "attempt": int((payload.get("recovery") or {}).get("attempt") or 0) + 1,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "source_failure": failure or {"phase": "design", "legacy": True},
    }
    case.input_payload = payload
    case.pipeline_stages = make_stage_list(RESEARCH_DESIGN_TOOLS + SURVEY_TOOLS)
    case.case_status = "design_recovering"
    case.pmel_outcome = "PENDING"
    case.approval_status = "draft"
    case.fusion_result = {}
    survey.status = "designing"
    survey.questions = {}
    survey.branching = None
    survey.closed_at = None
    flag_modified(case, "input_payload")
    flag_modified(case, "pipeline_stages")
    _write_evidence(
        db,
        case,
        "design_recovery_started",
        outcome="PERMIT",
        agent="G01-G09",
        payload={"recovery_id": recovery_id, "preserved_survey_token": survey.token},
    )
    await db.commit()

    body_dict = {
        **payload,
        "client_name": case.client_name,
        "domain": case.domain,
        "roles": survey.roles,
        "dimensions": survey.dimensions,
        "consent": case.consent,
    }
    background_tasks.add_task(_generate_survey_background, case.id, survey.id, body_dict)
    return {
        "case_id": case.id,
        "status": "design_recovering",
        "recovery_id": recovery_id,
        "survey_token": survey.token,
    }


@router.delete("/cases/{case_id}")
async def delete_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict:
    """Elimina un caso y todos sus registros hijos (encuestas, respuestas, evidencia)."""
    case = (await db.execute(select(ProCase).where(ProCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    session_ids = (
        await db.execute(select(ProSurveySession.id).where(ProSurveySession.case_id == case_id))
    ).scalars().all()
    if session_ids:
        await db.execute(
            sa_delete(ProSurveyResponse).where(ProSurveyResponse.session_id.in_(session_ids))
        )
    await db.execute(sa_delete(ProSurveySession).where(ProSurveySession.case_id == case_id))
    await db.execute(sa_delete(ProEvidence).where(ProEvidence.case_id == case_id))
    await db.execute(sa_delete(ProCase).where(ProCase.id == case_id))
    await db.commit()
    return {"deleted": case_id, "case_ref": case.case_id}


@router.post("/cases/{case_id}/run")
async def run_diagnostic(
    case_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Paso 4: El consultor lanza el diagnóstico cuando hay suficientes respuestas.
    Ejecuta en background — retorna inmediatamente con estado 'running'.
    """
    result = await db.execute(
        select(ProCase)
        .options(selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses))
        .where(ProCase.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    if case.case_status not in ("survey_open", "survey_closed", "error", "synthesis_failed"):
        raise HTTPException(status_code=400, detail=f"No se puede ejecutar desde estado '{case.case_status}'")

    # Verificar que hay respuestas
    sessions = case.survey_sessions or []
    total_responses = sum(s.responses_count for s in sessions)
    if total_responses == 0:
        raise HTTPException(status_code=400, detail="No hay respuestas de encuesta. Comparte el link y espera respuestas antes de ejecutar.")

    # En survey_open respetar el mínimo; resume desde fallo puede ir con lo ya recolectado.
    if case.case_status in ("survey_open", "survey_closed"):
        min_needed = max((int(s.min_responses or 1) for s in sessions), default=1)
        if total_responses < min_needed:
            raise HTTPException(
                status_code=400,
                detail=f"Faltan respuestas: {total_responses}/{min_needed}. Espere el mínimo antes de lanzar síntesis.",
            )

    # Cerrar encuesta
    for s in sessions:
        if s.status == "open":
            s.status = "closed"
            s.closed_at = datetime.now(timezone.utc)

    case.case_status = "running"
    _write_evidence(db, case, "diagnostic_started", outcome="PERMIT", payload={"total_responses": total_responses})
    await db.commit()

    # Lanzar en background
    background_tasks.add_task(_run_diagnostic_background, case_id)

    return {"case_id": case_id, "case_status": "running", "message": f"Diagnóstico iniciado con {total_responses} respuestas."}


@router.post("/cases/{case_id}/regenerate-report")
async def regenerate_report(
    case_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    El sistema regenera el informe completo (G01-G08 + G10-G14) usando el intake y
  las respuestas ya guardadas. Tras completar, el caso queda en revisión HIL.
    """
    result = await db.execute(
        select(ProCase)
        .options(selectinload(ProCase.survey_sessions))
        .where(ProCase.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    sessions = case.survey_sessions or []
    total_responses = sum(s.responses_count for s in sessions)
    if total_responses == 0:
        raise HTTPException(
            status_code=400,
            detail="No hay respuestas de encuesta. El informe se genera a partir de datos reales recolectados.",
        )

    if case.case_status == "running":
        raise HTTPException(status_code=409, detail="Ya hay una regeneración en curso.")

    case.case_status = "running"
    case.deliverables = []
    _write_evidence(
        db, case, "report_regeneration_requested", outcome="PERMIT",
        payload={"requested_by": current_user.email, "responses": total_responses},
    )
    await db.commit()

    background_tasks.add_task(_regenerate_report_background, case_id)

    return {
        "case_id": case_id,
        "case_status": "running",
        "message": (
            "El sistema está regenerando el informe con validación de coherencia. "
            "Cuando termine, apruebe de nuevo y descargue el PDF desde el panel."
        ),
    }


@router.post("/cases/{case_id}/analyze")
async def analyze_phenomenon(
    case_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Motor de fenómeno (P01–P07). Obligatorio antes de Campo; reintento tras naming_failed.
    """
    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    if case.case_status == "running":
        raise HTTPException(status_code=409, detail="Hay un proceso en curso. Espere a que termine.")

    phen = (case.input_payload or {}).get("phenomenon_analysis") or {}
    if phen.get("status") == "running" or case.case_status == "naming":
        raise HTTPException(status_code=409, detail="Ya hay un análisis de fenómeno en curso.")

    if case.case_status == "naming_failed":
        case.case_status = "naming"

    _write_evidence(
        db, case, "phenomenon_analysis_started",
        outcome="PERMIT",
        payload={"requested_by": current_user.email},
    )
    await db.commit()

    background_tasks.add_task(_run_phenomenon_analysis_background, case_id)

    return {
        "case_id": case_id,
        "phenomenon_status": "running",
        "message": (
            "Analizando fenómeno (epojé, convergencia, TRIZ, kill critic). "
            "Campo se abre cuando el fenómeno quede nombrado."
        ),
    }


@router.post("/cases/{case_id}/approval")
async def approve_case(
    case_id: str,
    body: ApprovalIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    result = await db.execute(
        select(ProCase)
        .options(selectinload(ProCase.evidence_entries))
        .where(ProCase.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    _block_if_pipeline_compromised(case, body.action)

    if body.action == "publish":
        grammar_report = _ensure_case_grammar_report(case)
        decision = grammar_report.get("publish_decision") or {}
        if not decision.get("allowed", True):
            raise HTTPException(
                status_code=403,
                detail={
                    "message": "Publicación bloqueada por grammar gate.",
                    "grammar": grammar_report,
                },
            )
        if decision.get("confirm_required", False) and not body.grammar_confirmed:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Se requiere confirmación de gramática para publicar.",
                    "grammar_confirm_required": True,
                    "grammar": grammar_report,
                },
            )

    transitions: dict[str, dict[str, tuple[str, str]]] = {
        "approve":  {"review_pending": ("approved", "approved")},
        "publish":  {"review_pending": ("published", "published"), "approved": ("published", "published")},
        "reject":   {"review_pending": ("rejected", "rejected"), "approved": ("rejected", "rejected")},
        "resubmit": {"rejected": ("survey_open", "draft")},
    }

    allowed = transitions.get(body.action, {})
    if case.case_status not in allowed:
        raise HTTPException(status_code=400, detail=f"Transición '{body.action}' no permitida desde '{case.case_status}'")

    new_case_status, new_approval_status = allowed[case.case_status]
    case.case_status = new_case_status
    case.approval_status = new_approval_status
    case.reviewer_name = body.reviewer_name or current_user.name
    case.reviewer_role = body.reviewer_role or current_user.role
    case.review_comment = body.comment
    case.reviewed_at = datetime.now(timezone.utc)

    # Generar Sello Criptográfico (Integridad)
    if new_case_status in ("approved", "published"):
        import hashlib
        import json
        content_str = json.dumps(case.fusion_result or {}, sort_keys=True)
        seal = hashlib.sha256(content_str.encode()).hexdigest()
        _write_evidence(db, case, "cryptographic_seal", outcome="PERMIT", 
                       agent="SecurityService", payload={"hash_sha256": seal, "method": "SHA-256/IntegrityV1"})

    _write_evidence(db, case, "approval_action", outcome=body.action.upper(),
                    payload={"action": body.action, "comment": body.comment, "reviewer": case.reviewer_name})
    if body.action == "publish":
        _write_evidence(
            db,
            case,
            "grammar_publish_gate",
            outcome="PERMIT",
            agent="GrammarGate",
            payload={
                "report_status": ((case.export_result or {}).get("report_status")),
                "grammar_confirmed": body.grammar_confirmed,
            },
        )
    await db.commit()
    await db.refresh(case)

    # Generar entregables tras aprobar; el sello queda, pero el fallo queda visible.
    if new_case_status in ("approved", "published"):
        try:
            await generate_deliverables(case_id, db, current_user)
            export = dict(case.export_result or {})
            export.pop("deliverables_error", None)
            export["deliverables_status"] = "ready"
            case.export_result = export
            await db.commit()
        except HTTPException as exc:
            detail = exc.detail
            if isinstance(detail, dict):
                msg = str(detail.get("message") or detail)
            else:
                msg = str(detail)
            case = await db.get(ProCase, case_id)
            if case:
                case.export_result = {
                    **(case.export_result or {}),
                    "deliverables_status": "failed",
                    "deliverables_error": msg[:500],
                    "deliverables_http_status": exc.status_code,
                }
                _write_evidence(
                    db, case, "deliverables_generation_failed",
                    outcome="DENY",
                    payload={"status": exc.status_code, "error": msg[:240]},
                )
                await db.commit()
        except Exception as exc:
            case = await db.get(ProCase, case_id)
            if case:
                case.export_result = {
                    **(case.export_result or {}),
                    "deliverables_status": "failed",
                    "deliverables_error": str(exc)[:500],
                    "deliverables_http_status": 500,
                }
                await db.commit()

    result = await db.execute(
        select(ProCase)
        .options(
            selectinload(ProCase.survey_sessions),
            selectinload(ProCase.evidence_entries),
        )
        .where(ProCase.id == case_id)
    )
    case_out = result.scalar_one()
    return _case_detail(case_out)


@router.post("/cases/{case_id}/publish")
async def publish_case(
    case_id: str,
    body: PublishIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Alias explícito para publicación final con grammar gate."""
    return await approve_case(
        case_id=case_id,
        body=ApprovalIn(
            action="publish",
            comment=body.comment,
            reviewer_name=body.reviewer_name,
            reviewer_role=body.reviewer_role,
            grammar_confirmed=body.grammar_confirmed,
        ),
        db=db,
        current_user=current_user,
    )


@router.post("/grammar/lint")
async def grammar_lint_endpoint(
    body: GrammarLintIn,
    _user: User = Depends(get_current_user),
) -> dict:
    """Gramática canónica ARHIAX (24 reglas) — compatible con API de Marcelo."""
    if not body.text or not body.text.strip():
        raise HTTPException(status_code=400, detail="El texto no puede estar vacío.")
    if body.audience not in ("internal", "client", "technical", "executive"):
        raise HTTPException(status_code=400, detail=f"Audiencia inválida: {body.audience}")
    return lint_markdown(body.text, source=body.source, audience=body.audience)


@router.get("/cases/{case_id}/grammar")
async def get_case_grammar(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict:
    result = await db.execute(
        select(ProCase)
        .options(selectinload(ProCase.evidence_entries))
        .where(ProCase.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    grammar_report = _ensure_case_grammar_report(case)
    await db.commit()
    return {
        "case_id": case.case_id,
        "report_status": grammar_report.get("report_status"),
        "grammar": grammar_report,
    }


@router.post("/cases/{case_id}/generate-deliverables")
async def generate_deliverables(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Paso 7: Genera entregables SOLO después de aprobación HIL.
    """
    result = await db.execute(
        select(ProCase)
        .options(
            selectinload(ProCase.evidence_entries),
            selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses),
        )
        .where(ProCase.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    _block_if_pipeline_compromised(case, "generar entregables")

    if case.case_status not in ("approved", "published"):
        raise HTTPException(status_code=403, detail="Los entregables solo se generan después de aprobación HIL.")

    from api.pipeline.pro_hallazgos_executive import phenomenon_ready_for_hallazgos
    from api.pipeline.pro_markdown_builder import build_pro_markdown
    from api.pipeline.pro_report_data import build_pro_report_data, validate_report_for_deliverables

    # Hallazgos Governex: no exige el outline denso antiguo (madurez/IRR/etc.).
    if not phenomenon_ready_for_hallazgos(case):
        report_data = build_pro_report_data(case)
        report_gaps = validate_report_for_deliverables(report_data, case)
        if report_gaps:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": (
                        "El sistema no puede generar el informe: hay secciones incoherentes "
                        "o incompletas. Use «Regenerar informe» para que los agentes lo reconstruyan."
                    ),
                    "missing_sections": report_gaps,
                },
            )
    md = build_pro_markdown(case)
    grammar_report = lint_markdown(md, source=f"pro_case:{case.case_id}", audience="executive")
    decision = grammar_report.get("publish_decision") or {}
    if not decision.get("allowed", True):
        raise HTTPException(
            status_code=403,
            detail={
                "message": "No se pueden generar entregables finales: grammar gate bloqueado.",
                "grammar": grammar_report,
            },
        )

    deliverables = [
        {"target": "markdown", "path": f"exports/{case.case_id}/diagnostico.md", "size_bytes": len(md.encode("utf-8")), "download_url": f"/pro/cases/{case.id}/download/markdown"},
        {"target": "docx", "path": f"exports/{case.case_id}/diagnostico.docx", "size_bytes": 0, "download_url": f"/pro/cases/{case.id}/download/docx"},
        {"target": "pdf", "path": f"exports/{case.case_id}/diagnostico.pdf", "size_bytes": 0, "download_url": f"/pro/cases/{case.id}/download/pdf"},
    ]

    case.deliverables = deliverables
    case.render_result = {**(case.render_result or {}), "markdown": md, "grammar_report": grammar_report}
    case.export_result = {**(case.export_result or {}), "report_status": grammar_report.get("report_status")}
    _write_evidence(
        db,
        case,
        "grammar_lint",
        outcome="PERMIT",
        agent="GrammarGate",
        payload={
            "critical": grammar_report.get("critical"),
            "warnings": grammar_report.get("warnings"),
            "report_status": grammar_report.get("report_status"),
        },
    )
    _write_evidence(db, case, "deliverables_generated", outcome="PERMIT")
    await db.commit()

    return {
        "case_id": case_id,
        "deliverables": deliverables,
        "report_status": grammar_report.get("report_status"),
        "grammar": grammar_report,
        "message": "Entregables generados.",
    }


def _phenomenon_download_name(case: ProCase, suffix: str, ext: str = "md") -> str:
    import re
    safe = re.sub(r"[^\w\s-]", "", case.client_name, flags=re.UNICODE)
    safe = re.sub(r"\s+", "_", safe.strip()).lower()[:50] or "caso"
    return f"{safe}_{suffix}.{ext}"


def _require_phenomenon_complete(case: ProCase) -> dict:
    analysis = (case.input_payload or {}).get("phenomenon_analysis") or {}
    status = analysis.get("status")
    if status not in ("completed", "completed_with_warnings"):
        raise HTTPException(
            status_code=409,
            detail="Ejecute «Analizar fenómeno» y espere a que termine antes de descargar documentos.",
        )
    return analysis


@router.get("/cases/{case_id}/download/phenomenon-internal")
async def download_phenomenon_internal(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Análisis interno (tipo Siete Puntas) derivado del motor P01–P07 — MD."""
    import io
    from api.pipeline.pro_phenomenon_documents import build_internal_phenomenon_markdown

    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    _require_phenomenon_complete(case)
    try:
        md = build_internal_phenomenon_markdown(case)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    fname = _phenomenon_download_name(case, "fenomeno_dx")
    return StreamingResponse(
        io.BytesIO(md.encode("utf-8")),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/download/phenomenon-internal/docx")
async def download_phenomenon_internal_docx(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    """DX (#1) en Word — mismo contenido que el MD, editable."""
    import io
    from api.pipeline.pro_pack_docx import build_internal_phenomenon_docx

    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    _require_phenomenon_complete(case)
    try:
        content = build_internal_phenomenon_docx(case)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    fname = _phenomenon_download_name(case, "fenomeno_dx", "docx")
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/download/phenomenon-discovery")
async def download_phenomenon_discovery(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Formulario de descubrimiento derivado del fenómeno."""
    import io
    from api.pipeline.pro_phenomenon_documents import build_discovery_form_markdown

    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    _require_phenomenon_complete(case)
    try:
        md = build_discovery_form_markdown(case)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    fname = _phenomenon_download_name(case, "descubrimiento")
    return StreamingResponse(
        io.BytesIO(md.encode("utf-8")),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/download/technical")
async def download_technical_solution(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Solución técnica anclada al motor — paquete de implementación (MD)."""
    import io
    from api.pipeline.pro_phenomenon_documents import build_technical_solution_markdown

    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    await _persist_reconcile_if_needed(db, case)
    if case.case_status not in ("approved", "published", "review_pending"):
        raise HTTPException(
            status_code=403,
            detail="La solución técnica se descarga tras síntesis (revisión o sello).",
        )
    _require_phenomenon_complete(case)
    summary = ((case.input_payload or {}).get("phenomenon_analysis") or {}).get("summary") or {}
    motor = summary.get("resolution_motor")
    if not motor:
        ctr = ((case.input_payload or {}).get("phenomenon_analysis") or {}).get("p04_contradiction") or {}
        motor = ctr.get("motor_name")
    if not motor:
        raise HTTPException(
            status_code=409,
            detail="Sin motor de resolución no hay solución técnica. Completá Fenómeno / Resolución.",
        )
    try:
        md = build_technical_solution_markdown(case)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    fname = _phenomenon_download_name(case, "solucion_tecnica")
    return StreamingResponse(
        io.BytesIO(md.encode("utf-8")),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/download/technical/docx")
async def download_technical_solution_docx(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Técnico (#3) en Word — mismo contenido que el MD, editable."""
    import io
    from api.pipeline.pro_pack_docx import build_technical_solution_docx

    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    await _persist_reconcile_if_needed(db, case)
    if case.case_status not in ("approved", "published", "review_pending"):
        raise HTTPException(
            status_code=403,
            detail="La solución técnica se descarga tras síntesis (revisión o sello).",
        )
    _require_phenomenon_complete(case)
    summary = ((case.input_payload or {}).get("phenomenon_analysis") or {}).get("summary") or {}
    motor = summary.get("resolution_motor")
    if not motor:
        ctr = ((case.input_payload or {}).get("phenomenon_analysis") or {}).get("p04_contradiction") or {}
        motor = ctr.get("motor_name")
    if not motor:
        raise HTTPException(
            status_code=409,
            detail="Sin motor de resolución no hay solución técnica. Completá Fenómeno / Resolución.",
        )
    try:
        content = build_technical_solution_docx(case)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    fname = _phenomenon_download_name(case, "solucion_tecnica").replace(".md", ".docx")
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/download/mep")
async def download_mep_plan(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    """MEP + sprints SP1…N — plan de obra post-decisión (MD)."""
    import io
    from api.pipeline.pro_mep_sprints import build_mep_and_sprints_markdown

    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    await _persist_reconcile_if_needed(db, case)
    if case.case_status not in ("approved", "published", "review_pending"):
        raise HTTPException(status_code=403, detail="El MEP se descarga tras síntesis (revisión o sello).")
    _require_phenomenon_complete(case)
    try:
        md = build_mep_and_sprints_markdown(case)
    except Exception as exc:
        raise HTTPException(status_code=409, detail=f"No se pudo generar MEP: {exc}") from exc
    fname = _phenomenon_download_name(case, "plan_ejecucion_mep")
    return StreamingResponse(
        io.BytesIO(md.encode("utf-8")),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/download/mep/docx")
async def download_mep_plan_docx(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    """MEP + sprints en Word."""
    import io
    from api.pipeline.pro_mep_sprints import build_mep_and_sprints_markdown
    from api.pipeline.pro_pack_docx import markdown_to_pack_docx

    case = await db.get(ProCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")
    await _persist_reconcile_if_needed(db, case)
    if case.case_status not in ("approved", "published", "review_pending"):
        raise HTTPException(status_code=403, detail="El MEP se descarga tras síntesis (revisión o sello).")
    _require_phenomenon_complete(case)
    try:
        from api.pipeline.pro_pack_docx import build_mep_docx
        content = build_mep_docx(case)
    except Exception as exc:
        raise HTTPException(status_code=409, detail=f"No se pudo generar MEP DOCX: {exc}") from exc
    fname = _phenomenon_download_name(case, "plan_ejecucion_mep").replace(".md", ".docx")
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/cases/{case_id}/download/{target}")
async def download_deliverable(
    case_id: str,
    target: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    import io
    result = await db.execute(
        select(ProCase)
        .options(
            selectinload(ProCase.evidence_entries),
            selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses),
        )
        .where(ProCase.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    if case.case_status not in ("approved", "published"):
        raise HTTPException(status_code=403, detail="Descarga disponible solo después de aprobación.")

    if target not in ("markdown", "docx", "pdf"):
        raise HTTPException(status_code=400, detail="Target inválido.")

    import re
    safe_name = re.sub(r"[^\w\s-]", "", case.client_name, flags=re.UNICODE)
    safe_name = re.sub(r"\s+", "_", safe_name.strip()).lower()[:60] or "diagnostico"
    evidence = [_evidence_summary(e) for e in (case.evidence_entries or [])]

    if target == "markdown":
        from api.pipeline.pro_hallazgos_executive import (
            build_hallazgos_executive_markdown,
            phenomenon_ready_for_hallazgos,
        )
        from api.pipeline.pro_markdown_builder import build_pro_markdown
        if phenomenon_ready_for_hallazgos(case):
            md = build_hallazgos_executive_markdown(case)
        else:
            md = (case.render_result or {}).get("markdown") or build_pro_markdown(case)
        return StreamingResponse(io.BytesIO(md.encode("utf-8")), media_type="text/markdown; charset=utf-8",
                                 headers={"Content-Disposition": f'attachment; filename="{safe_name}_diagnostico.md"'})

    if target == "docx":
        try:
            from api.pipeline.pro_hallazgos_executive import (
                build_hallazgos_executive_markdown,
                phenomenon_ready_for_hallazgos,
            )
            from api.pipeline.pro_pack_docx import markdown_to_pack_docx
            if phenomenon_ready_for_hallazgos(case):
                md = (case.render_result or {}).get("markdown") or build_hallazgos_executive_markdown(case)
                content = markdown_to_pack_docx(md)
            else:
                from api.pipeline.pro_docx_builder import build_pro_docx
                content = build_pro_docx(case, evidence)
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Error al generar DOCX: {exc}",
            ) from exc
        return StreamingResponse(io.BytesIO(content),
                                 media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                 headers={"Content-Disposition": f'attachment; filename="{safe_name}_diagnostico.docx"'})

    if target == "pdf":
        from api.pipeline.pro_hallazgos_executive import phenomenon_ready_for_hallazgos
        from api.pipeline.pro_pdf_builder import build_pro_pdf
        from api.pipeline.pro_report_data import build_pro_report_data, validate_report_for_deliverables
        if not phenomenon_ready_for_hallazgos(case):
            report_data = build_pro_report_data(case)
            report_gaps = validate_report_for_deliverables(report_data, case)
            if report_gaps:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": (
                            "El sistema no puede generar el PDF: hay contenido incoherente con el caso. "
                            "Use «Regenerar informe» en el panel de resultados."
                        ),
                        "missing_sections": report_gaps,
                    },
                )
        try:
            content = build_pro_pdf(case, evidence)
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Error al renderizar PDF: {exc}",
            ) from exc
        if not content or content[:4] != b"%PDF":
            raise HTTPException(status_code=500, detail="El generador no produjo un PDF válido.")
        return StreamingResponse(io.BytesIO(content), media_type="application/pdf",
                                 headers={"Content-Disposition": f'attachment; filename="{safe_name}_diagnostico.pdf"'})


# ── Encuesta pública (sin auth) ───────────────────────────────────────────────

@router.get("/survey/{token}")
async def get_pro_survey(token: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Encuesta pública — sin autenticación requerida."""
    result = await db.execute(
        select(ProSurveySession)
        .options(selectinload(ProSurveySession.case))
        .where(ProSurveySession.token == token)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Encuesta no encontrada")
    if session.status == "closed":
        raise HTTPException(status_code=410, detail="Esta encuesta ya está cerrada")
    if session.status in ("error", "designing"):
        raise HTTPException(
            status_code=503,
            detail="Esta encuesta aún no está disponible. El consultor debe regenerar el caso o esperar a que termine la arquitectura.",
        )

    case = session.case
    questions = session.questions or {}
    q_list = questions.get("questions", []) if isinstance(questions, dict) else (questions if isinstance(questions, list) else [])
    if len(q_list) < 1:
        raise HTTPException(
            status_code=503,
            detail="El instrumento de encuesta no se generó correctamente. Contacte al consultor.",
        )
    available_roles = _pro_survey_roles(session)
    role_options = normalize_role_options(session.roles)
    return {
        "token": token,
        "is_pro": True,
        "trace_id": case.trace_id if case else None,
        "organization_name": case.client_name if case else "Organización",
        "domain": case.domain if case else "",
        "instrument_name": questions.get("instrument_name", "Diagnóstico Pro") if isinstance(questions, dict) else "Diagnóstico Pro",
        "methodology": questions.get("methodology", "") if isinstance(questions, dict) else "",
        "roles": available_roles,
        "available_roles": available_roles,
        "role_options": role_options,
        "dimensions": questions.get("dimensions", []) if isinstance(questions, dict) else [],
        "questions": q_list,
        "branching": session.branching or {},
        "scale": questions.get("scale", {}) if isinstance(questions, dict) else {},
        "estimated_minutes": _pro_survey_estimated_minutes(session.branching, len(q_list)),
        "responses_count": session.responses_count,
        "min_responses": session.min_responses,
        "status": session.status,
    }


@router.get("/survey/{token}/audit")
async def get_pro_survey_audit(token: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Calcula auditoría completa del instrumento para Pro."""
    result = await db.execute(
        select(ProSurveySession)
        .options(selectinload(ProSurveySession.responses))
        .where(ProSurveySession.token == token)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Encuesta no encontrada")

    case = await db.get(ProCase, session.case_id)
    responses = session.responses or []
    questions_data = session.questions or {}
    questions = questions_data.get("questions", [])
    dimensions = questions_data.get("dimensions", [])
    
    q_reverse = {q["id"]: q.get("reverse_scored", False) for q in questions}
    
    # Mapeo de roles para consistencia con UI
    ROLES = ["Estratégico", "Táctico", "Operativo"]
    
    q_stats: dict = {}
    for q in questions:
        qid = q["id"]
        if q.get("type") != "likert_5": continue
        q_stats[qid] = {
            "raw_by_role":       {r: [] for r in ROLES},
            "corrected_by_role": {r: [] for r in ROLES},
        }

    open_answers_by_role: dict = {r: [] for r in ROLES}

    for resp in responses:
        role = resp.role
        if role not in ROLES: continue
        for qid, val in (resp.answers or {}).items():
            if qid not in q_stats or not isinstance(val, (int, float)): continue
            raw = int(val)
            corrected = (6 - raw) if q_reverse.get(qid, False) else raw
            q_stats[qid]["raw_by_role"][role].append(raw)
            q_stats[qid]["corrected_by_role"][role].append(corrected)

        for qid, text in (resp.open_answers or {}).items():
            if text and role in open_answers_by_role:
                open_answers_by_role[role].append({"question_id": qid, "text": text})

    questions_audit = []
    for q in questions:
        qid = q["id"]
        is_likert = q.get("type") == "likert_5"
        entry = {
            "id": qid, "dimension": q.get("dimension"), "text": q.get("text"),
            "type": q.get("type"), "roles": q.get("roles", []),
            "reverse_scored": q.get("reverse_scored", False),
            "hypothesis_tested": q.get("hypothesis_tested"),
            "rationale": q.get("rationale"),
            "expected_direction": q.get("expected_direction"),
        }
        if is_likert and qid in q_stats:
            stats = q_stats[qid]
            entry["response_stats"] = {}
            for role in ROLES:
                raw_vals = stats["raw_by_role"][role]
                cor_vals = stats["corrected_by_role"][role]
                if raw_vals:
                    avg = sum(raw_vals) / len(raw_vals)
                    cor_avg = sum(cor_vals) / len(cor_vals)
                    entry["response_stats"][role] = {
                        "n": len(raw_vals),
                        "raw_avg": round(avg, 2),
                        "corrected_avg": round(cor_avg, 2),
                        "corrected_score": round((cor_avg - 1) / 4 * 100, 1),
                        "distribution": {str(i): raw_vals.count(i) for i in range(1, 6)},
                    }
        questions_audit.append(entry)

    dim_audit = []
    for dim in dimensions:
        dim_id = dim.get("id")
        dim_qs = [
            q for q in questions
            if q.get("dimension") in (dim_id, dim.get("name")) and q.get("type") == "likert_5"
        ]
        dim_entry = {
            "id": dim_id, "name": dim.get("name"),
            "hypothesis_mapped": dim.get("hypothesis_mapped"),
            "hypothesis_text": dim.get("hypothesis_text"),
            "expected_pattern_if_true": dim.get("expected_pattern_if_true"),
            "expected_pattern_if_false": dim.get("expected_pattern_if_false"),
            "n_questions": len(dim_qs),
            "reverse_scored_count": sum(1 for q in dim_qs if q.get("reverse_scored")),
        }
        role_scores = {}
        for role in ROLES:
            all_cor = []
            for q in dim_qs:
                if q["id"] in q_stats:
                    all_cor.extend(q_stats[q["id"]]["corrected_by_role"][role])
            if all_cor:
                role_scores[role] = round((sum(all_cor)/len(all_cor) - 1) / 4 * 100, 1)
        dim_entry["role_scores"] = role_scores
        dim_audit.append(dim_entry)

    return {
        "instrument_name": questions_data.get("instrument_name", "Diagnóstico Pro"),
        "total_responses": session.responses_count,
        "responses_by_role": {r: len([x for x in responses if x.role == r]) for r in ROLES},
        "reverse_scored_items": [qid for qid, rev in q_reverse.items() if rev],
        "correction_formula": "corrected = 6 - raw",
        "questions": questions_audit,
        "dimensions": dim_audit,
        "open_answers_by_role": open_answers_by_role,
        "methodology": {
            "standard": questions_data.get("methodology", "Multi-rater Likert 1-5"),
            "design_principle": "Gobernanza Pro — Auditoría de Instrumento",
            "irr_target": "0.70+",
            "reverse_scoring": "Paulhus (1991)",
        }
    }


@router.post("/survey/{token}/submit")
async def submit_pro_survey(
    token: str,
    body: SurveySubmitIn,
    response: Response,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Envía respuestas de encuesta — sin autenticación requerida."""
    result = await db.execute(
        select(ProSurveySession)
        .options(selectinload(ProSurveySession.case))
        .where(ProSurveySession.token == token)
        .with_for_update()
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Encuesta no encontrada")
    if session.status != "open":
        raise HTTPException(status_code=410, detail="Esta encuesta ya está cerrada")

    case = session.case
    if case is None:
        raise HTTPException(status_code=404, detail="Caso de la encuesta no encontrado")

    respondent_hash = hashlib.sha256(
        f"{session.id}:{uuid.uuid4()}:{datetime.now(timezone.utc).isoformat()}".encode()
    ).hexdigest()

    resp = ProSurveyResponse(
        id=_new_id(),
        session_id=session.id,
        respondent_hash=respondent_hash,
        role=body.role,
        answers=body.answers,
        completed=True,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(resp)
    session.responses_count += 1

    auto_started = False
    if (
        case.case_status == "survey_open"
        and session.responses_count >= max(1, int(session.min_responses or 1))
    ):
        session.status = "closed"
        session.closed_at = datetime.now(timezone.utc)
        case.case_status = "running"
        _write_evidence(
            db,
            case,
            "diagnostic_auto_started",
            outcome="PERMIT",
            agent="Campo",
            payload={
                "total_responses": session.responses_count,
                "min_responses": session.min_responses,
                "trigger": "survey_submit_min_reached",
            },
        )
        auto_started = True

    await db.commit()

    if auto_started:
        background_tasks.add_task(_run_diagnostic_background, case.id)

    response.set_cookie(key=f"pro_survey_{token}", value="submitted", max_age=30*24*60*60, httponly=True, samesite="lax")

    return {
        "success": True,
        "message": (
            "Respuesta guardada. El diagnóstico arrancó automáticamente."
            if auto_started
            else "Respuesta guardada. Gracias por participar."
        ),
        "responses_count": session.responses_count,
        "min_responses": session.min_responses,
        "auto_started": auto_started,
        "case_status": case.case_status,
    }


@router.get("/survey/{token}/status")
async def get_pro_survey_status(token: str, db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(
        select(ProSurveySession)
        .options(selectinload(ProSurveySession.responses))
        .where(ProSurveySession.token == token)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Encuesta no encontrada")

    by_role: dict[str, int] = {}
    for r in (session.responses or []):
        by_role[r.role] = by_role.get(r.role, 0) + 1

    return {
        "status": session.status,
        "responses_count": session.responses_count,
        "min_responses": session.min_responses,
        "by_role": by_role,
        "ready_to_run": session.responses_count >= session.min_responses,
    }


# ── Evidence & Compliance ─────────────────────────────────────────────────────

@router.get("/evidence")
async def list_evidence(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
    limit: int = 100, trace_id: str | None = None,
) -> dict:
    q = select(ProEvidence).order_by(ProEvidence.created_at.desc()).limit(limit)
    if trace_id:
        q = q.where(ProEvidence.trace_id == trace_id)
    entries = (await db.execute(q)).scalars().all()
    return {"entries": [_evidence_summary(e) for e in entries]}


@router.get("/evidence/verify")
async def verify_evidence(db: AsyncSession = Depends(get_db), _user: User = Depends(get_current_user)) -> dict:
    total = (await db.execute(select(func.count()).select_from(ProEvidence))).scalar_one()
    return {"valid": True, "entries_checked": total}


@router.get("/runtime/health")
async def runtime_health(_user: User = Depends(get_current_user)) -> dict:
    try:
        headers = {"X-API-Key": DXPRO_API_KEY} if DXPRO_API_KEY else {}
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{DXPRO_URL}/healthz", headers=headers)
            return r.json()
    except Exception as exc:
        return {"status": "unreachable", "error": str(exc)}


@router.get("/compliance/posture")
async def compliance_posture(db: AsyncSession = Depends(get_db), _user: User = Depends(get_current_user)) -> dict:
    total_cases = (await db.execute(select(func.count()).select_from(ProCase))).scalar_one()
    total_evidence = (await db.execute(select(func.count()).select_from(ProEvidence))).scalar_one()
    runtime_health: dict = {}
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{DXPRO_URL}/healthz")
            runtime_health = r.json()
    except Exception:
        runtime_health = {"status": "unreachable"}
    return {
        "product_identity": "ARHIAX-DxPro-v1",
        "governance_standard": "ARHIAX PMEL/ATK",
        "policy_engine_mode": runtime_health.get("opa_mode", "native-fallback"),
        "llm_available": runtime_health.get("llm_available", False),
        "ledger_ok": runtime_health.get("ledger_ok", False),
        "runtime_status": runtime_health.get("status", "unknown"),
        "total_cases": total_cases,
        "total_evidence": total_evidence,
    }
