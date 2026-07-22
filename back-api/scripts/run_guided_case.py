"""Ejecuta un caso Pro guiado real: diseño → respuesta de campo → síntesis automática."""
from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

import httpx
from sqlalchemy import select

API = "http://127.0.0.1:8000"


async def main() -> int:
    from api.auth import create_access_token
    from api.db import get_async_session_local
    from api.models import User

    SessionLocal = get_async_session_local()
    async with SessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.email == "admin@arhiax.com"))
        ).scalar_one_or_none()
        if not user:
            print("NO_ADMIN")
            return 1
        token = create_access_token(user.id, user.role)

    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "consent": {"consents": {"T1": True}},
        "client_name": "Caso Guiado Real — Flujo Interáreas",
        "domain": "Operaciones logísticas",
        "survey_mode": "single_rater",
        "roles": ["executive"],
        "dimensions": ["process", "governance", "technology"],
        "hypotheses": [
            "Los criterios distintos entre áreas generan esperas, devoluciones y retrabajo."
        ],
        "grey_sources": [],
        "extra": {
            "sector": "Logística y servicios B2B",
            "legal_name": "Caso Guiado Real — Flujo Interáreas",
            "city": "Bogotá",
            "country": "Colombia",
            "contact_name": "María Fernanda Ortiz",
            "contact_role": "Directora de Operaciones",
            "contact_email": "mfortiz@caso-guiado.demo",
            "contact_phone": "+57 310 555 0142",
            "symptom": (
                "Demoras y retrabajos por criterios distintos entre Comercial, "
                "Operaciones y Finanzas al procesar solicitudes de clientes"
            ),
            "subprocess": (
                "recepción, validación, cotización, aprobación y entrega de solicitudes"
            ),
            "expected_outcome": "Reducir tiempo de ciclo y devoluciones entre áreas",
            "problem_since": "14 meses (empeoró al unificar el canal digital)",
            "areas_count": "3",
            "size_org": "51-200",
            "previous_attempts": "Reuniones de coordinación sin criterios compartidos",
        },
    }

    async with httpx.AsyncClient(base_url=API, timeout=120.0) as client:
        created = await client.post("/pro/cases", headers=headers, json=payload)
        created.raise_for_status()
        case = created.json()
        case_id = case["id"]
        survey_token = case["survey"]["token"]
        print(json.dumps({"phase": "created", "id": case_id, "case_id": case["case_id"], "status": case["case_status"]}, ensure_ascii=False))

        # Esperar instrumento
        for _ in range(180):
            detail = (await client.get(f"/pro/cases/{case_id}", headers=headers)).json()
            status = detail["case_status"]
            stages = detail.get("stages") or []
            done = sum(1 for s in stages if s.get("status") == "completed")
            running = next((s.get("tool_name") for s in stages if s.get("status") == "running"), "")
            print(json.dumps({
                "phase": "design",
                "status": status,
                "done": done,
                "running": running,
                "questions": (detail.get("survey") or {}).get("question_count", 0),
            }, ensure_ascii=False), flush=True)
            if status == "survey_open":
                break
            if status in {"design_failed", "error"}:
                print(json.dumps({"phase": "design_failed", "error": detail.get("pipeline_error")}, ensure_ascii=False))
                return 2
            await asyncio.sleep(5)
        else:
            print(json.dumps({"phase": "design_timeout"}))
            return 3

        # Respuesta real de campo (endpoint público)
        survey = (await client.get(f"/pro/survey/{survey_token}")).json()
        questions = survey.get("questions") or []
        role = (survey.get("available_roles") or survey.get("roles") or ["executive"])[0]
        answers: dict[str, int] = {}
        for i, q in enumerate(questions):
            if q.get("type") and q.get("type") != "likert_5":
                continue
            qid = q.get("id")
            if not qid:
                continue
            # Escala real 1–5, con patrón de fricción en proceso/gobernanza
            dim = str(q.get("dimension") or "").lower()
            if "process" in dim or "gobern" in dim or "govern" in dim:
                answers[qid] = 2 if i % 2 == 0 else 3
            elif "techn" in dim:
                answers[qid] = 3
            else:
                answers[qid] = 4 if i % 3 else 3

        if len(answers) < 5:
            print(json.dumps({"phase": "bad_instrument", "answers": len(answers), "questions": len(questions)}))
            return 4

        submitted = await client.post(
            f"/pro/survey/{survey_token}/submit",
            json={"role": role, "answers": answers},
        )
        submitted.raise_for_status()
        submit_body = submitted.json()
        print(json.dumps({"phase": "campo", **submit_body}, ensure_ascii=False), flush=True)

        # Esperar síntesis automática
        for _ in range(240):
            detail = (await client.get(f"/pro/cases/{case_id}", headers=headers)).json()
            status = detail["case_status"]
            stages = detail.get("stages") or []
            done = sum(1 for s in stages if s.get("status") == "completed")
            running = next((s.get("tool_name") for s in stages if s.get("status") == "running"), "")
            print(json.dumps({
                "phase": "synthesis",
                "status": status,
                "done": done,
                "running": running,
                "next_step": detail.get("next_step"),
            }, ensure_ascii=False), flush=True)
            if status in {"review_pending", "synthesis_failed", "error", "design_failed"}:
                thesis = ((detail.get("fusion_result") or {}).get("executive_thesis") or "")[:240]
                print(json.dumps({
                    "phase": "done",
                    "status": status,
                    "id": case_id,
                    "case_id": detail.get("case_id"),
                    "thesis": thesis,
                    "url": f"http://localhost:3001/dashboard-pro/cases/{case_id}",
                }, ensure_ascii=False))
                return 0 if status == "review_pending" else 5
            await asyncio.sleep(5)

        print(json.dumps({"phase": "synthesis_timeout", "id": case_id}))
        return 6


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
