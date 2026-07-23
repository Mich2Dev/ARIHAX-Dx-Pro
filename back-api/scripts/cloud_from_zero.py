#!/usr/bin/env python3
"""Crear caso en Cloud y seguirlo de 0: diseño → naming → campo → síntesis → sello."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone

import httpx

BASE = os.getenv(
    "ARHIAX_CLOUD_API",
    "https://arhiax-dx-pro-187668243215.southamerica-east1.run.app/api/backend",
)
APP = os.getenv(
    "ARHIAX_CLOUD_APP",
    "https://arhiax-dx-pro-187668243215.southamerica-east1.run.app",
)
EMAIL = os.getenv("ARHIAX_EMAIL", "admin@arhiax.com")
PASSWORD = os.getenv("ARHIAX_PASSWORD", "arhiax-admin-2026")


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%m%d-%H%M")


def poll(client: httpx.Client, cid: str, want: set[str] | str, timeout: int = 1200) -> dict:
    if isinstance(want, str):
        want = {want}
    t0 = time.time()
    last = ""
    while time.time() - t0 < timeout:
        d = client.get(f"{BASE}/pro/cases/{cid}").json()
        st = d.get("case_status")
        err = (d.get("pipeline_error") or "")[:160]
        phen = ((d.get("phenomenon") or {}).get("summary") or {}).get("phenomenon_named") or ""
        line = f"  t={int(time.time()-t0):4d}s  status={st}  phen={phen[:50]!r}  err={err!r}"
        if line != last:
            print(line, flush=True)
            last = line
        if st in want:
            return d
        if st in {"design_failed", "naming_failed", "synthesis_failed", "error", "rejected"}:
            raise RuntimeError(f"Caso detenido en {st}: {err or d.get('failure')}")
        time.sleep(15)
    raise TimeoutError(f"Timeout esperando {want} (último={last})")


def main() -> int:
    tag = stamp()
    payload = {
        "consent": {"action": "ingest_to_llm", "consents": {"T1": True, "T3": True}},
        "engagement_id": f"eng-from0-{tag}",
        "client_name": f"Prueba 0→fin — HVAC {tag}",
        "domain": "Ingeniería en climatización / HVAC retail",
        "roles": ["executive", "operations", "technology"],
        "dimensions": ["strategy", "process", "technology", "governance"],
        "hypotheses": [],
        "paquete_hipotesis": [
            {
                "hipotesis_id": "H-01",
                "enunciado": (
                    "El saber operativo de cotización HVAC está cautivo en ingenieros "
                    "y no sedimenta en sistema"
                ),
                "confianza": "ALTA",
                "observacion_refutadora": "Si hay APU reutilizable por tipología, se refuta",
                "incidente_texto": "Cada cotización parte de cero; listas de materiales incompletas",
                "informante_id": "INF-01",
                "dato_duro": "ALTO",
            },
            {
                "hipotesis_id": "H-02",
                "enunciado": "Las requisiciones llegan tarde porque no se derivan del APU aprobado",
                "confianza": "ALTA",
                "observacion_refutadora": "Si el sistema genera BOM automático, se refuta",
                "incidente_texto": "Obra retail: materiales incompletos a 48h del montaje",
                "informante_id": "INF-02",
                "dato_duro": "ALTO",
            },
        ],
        "extra": {
            "symptom": (
                "En cotizaciones de climatización retail, cada proyecto parte de cero: "
                "el conocimiento de tipologías, APU y listas de materiales vive en "
                "ingenieros individuales. Las requisiciones llegan tarde e incompletas "
                "y el seguimiento se dispersa por WhatsApp, alargando plazos y "
                "dependencia de personas."
            ),
            "expected_outcome": (
                "Sedimentar tipologías y APU en un sistema operativo reutilizable, "
                "con requisiciones derivadas y trazabilidad de obra."
            ),
            "intentos_previos": "Hojas Excel y grupos WhatsApp sin gobierno",
            "size_org": "51-200",
        },
    }

    print("=== Cloud from-zero ===", flush=True)
    print("API:", BASE, flush=True)
    with httpx.Client(timeout=120.0, follow_redirects=True) as c:
        hz = c.get(f"{BASE}/healthz")
        print("0. health", hz.status_code, hz.text[:120], flush=True)
        hz.raise_for_status()

        login = c.post(f"{BASE}/auth/login", data={"username": EMAIL, "password": PASSWORD})
        login.raise_for_status()
        c.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        print("1. login OK", flush=True)

        created = c.post(f"{BASE}/pro/cases", json=payload)
        print("2. create", created.status_code, flush=True)
        created.raise_for_status()
        case = created.json()
        cid = case["id"]
        href = f"{APP}/dashboard-pro/cases/{cid}"
        print(f"   id={cid}")
        print(f"   ref={case.get('case_id')}")
        print(f"   UI={href}", flush=True)

        print("3. Esperar survey_open (diseño + naming)…", flush=True)
        case = poll(c, cid, {"survey_open"}, timeout=1500)
        survey = case.get("survey") or {}
        token = survey.get("token")
        print(f"   survey_token={token} q={survey.get('question_count')}", flush=True)
        print(f"   survey_url={APP}/survey/pro/{token}", flush=True)

        print("4. Cargar instrumento y enviar 3 respuestas…", flush=True)
        sr = c.get(f"{BASE}/pro/survey/{token}")
        sr.raise_for_status()
        sdata = sr.json()
        questions = sdata.get("questions") or []
        if isinstance(questions, dict):
            questions = questions.get("questions") or []
        print(f"   preguntas={len(questions)}", flush=True)

        role_map = [
            ("executive", "Estratégico"),
            ("operations", "Operativo"),
            ("technology", "Táctico"),
        ]
        for i, (role_id, role_label) in enumerate(role_map):
            answers: dict[str, int] = {}
            for q in questions:
                qid = q.get("id")
                if not qid:
                    continue
                qtype = str(q.get("type") or "likert_5").lower()
                if "open" in qtype or qtype in {"text", "textarea"}:
                    continue  # API solo acepta int (Likert)
                answers[qid] = 2 + (i % 3)
            if not answers:
                raise RuntimeError("Instrumento sin ítems Likert para responder")
            body = {"role": role_label, "answers": answers}
            sub = c.post(f"{BASE}/pro/survey/{token}/submit", json=body)
            if sub.status_code >= 400:
                body["role"] = role_id
                sub = c.post(f"{BASE}/pro/survey/{token}/submit", json=body)
            print(f"   submit {role_label}/{role_id} -> {sub.status_code}", flush=True)
            if sub.status_code >= 400:
                print(sub.text[:300], flush=True)
                sub.raise_for_status()

        print("5. Esperar review_pending (síntesis)…", flush=True)
        # min_responses puede auto-arrancar; si no, forzar run
        d = c.get(f"{BASE}/pro/cases/{cid}").json()
        if d.get("case_status") == "survey_open":
            rr = c.post(f"{BASE}/pro/cases/{cid}/run")
            print(f"   force run → {rr.status_code}", flush=True)
        case = poll(c, cid, {"review_pending", "approved"}, timeout=1500)

        print("6. Sellar (approve)…", flush=True)
        ar = c.post(
            f"{BASE}/pro/cases/{cid}/approval",
            json={
                "action": "approve",
                "comment": "Prueba from-zero Cloud",
                "reviewer_name": "Admin ARHIAX",
            },
        )
        print(f"   approval → {ar.status_code}", flush=True)
        if ar.status_code >= 400:
            print(ar.text[:400], flush=True)
            ar.raise_for_status()

        print("7. Esperar approved + generar entregables…", flush=True)
        case = poll(c, cid, {"approved", "published"}, timeout=300)
        gr = c.post(f"{BASE}/pro/cases/{cid}/generate-deliverables")
        print(f"   deliverables → {gr.status_code}", flush=True)
        if gr.status_code >= 400:
            print(gr.text[:400], flush=True)

        print("8. Probar descargas clave…", flush=True)
        for path, label in [
            (f"/pro/cases/{cid}/download/pdf", "PDF #2"),
            (f"/pro/cases/{cid}/download/phenomenon-internal/docx", "DX DOCX"),
            (f"/pro/cases/{cid}/download/technical/docx", "Técnico DOCX"),
        ]:
            r = c.get(f"{BASE}{path}")
            print(f"   {label}: {r.status_code} bytes={len(r.content)}", flush=True)

        final = c.get(f"{BASE}/pro/cases/{cid}").json()
        summary = {
            "id": cid,
            "case_id": final.get("case_id"),
            "status": final.get("case_status"),
            "ui": href,
            "survey": f"{APP}/survey/pro/{token}",
            "phenomenon": ((final.get("phenomenon") or {}).get("summary") or {}).get("phenomenon_named"),
        }
        print("DONE", json.dumps(summary, ensure_ascii=False), flush=True)
        return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        raise SystemExit(1)
