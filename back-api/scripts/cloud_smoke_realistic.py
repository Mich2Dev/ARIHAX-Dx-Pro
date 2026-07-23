#!/usr/bin/env python3
"""Cloud smoke: health + login + create realistic case + poll design."""
from __future__ import annotations

import json
import os
import time

import httpx

BASE = os.getenv(
    "ARHIAX_CLOUD_API",
    "https://arhiax-dx-pro-187668243215.southamerica-east1.run.app/api/backend",
)
EMAIL = os.getenv("ARHIAX_EMAIL", "admin@arhiax.com")
PASSWORD = os.getenv("ARHIAX_PASSWORD", "arhiax-admin-2026")

PAYLOAD = {
    "consent": {"action": "ingest_to_llm", "consents": {"T1": True, "T3": True}},
    "engagement_id": "eng-cloud-ok-test",
    "client_name": "Cloud OK — HVAC Retail",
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
        }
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
    },
}


def main() -> None:
    with httpx.Client(timeout=90.0) as c:
        hz = c.get(f"{BASE}/healthz")
        print("health:", hz.status_code, hz.text[:160])
        hz.raise_for_status()

        login = c.post(
            f"{BASE}/auth/login",
            data={"username": EMAIL, "password": PASSWORD},
        )
        print("login:", login.status_code)
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        created = c.post(f"{BASE}/pro/cases", headers=headers, json=PAYLOAD)
        print("create:", created.status_code)
        print(created.text[:300])
        created.raise_for_status()
        case = created.json()
        cid = case["id"]
        print("case_id:", cid, "status:", case.get("case_status"))

        for i in range(18):
            d = c.get(f"{BASE}/pro/cases/{cid}", headers=headers).json()
            st = d.get("case_status")
            err = (d.get("pipeline_error") or "")[:200]
            print(f"t={i * 20}s status={st} err={err!r}")
            if st not in ("designing", "design_recovering", "naming"):
                if st == "design_failed":
                    print("failure:", json.dumps(d.get("failure") or {}, ensure_ascii=False)[:500])
                print("FINAL", st)
                return
            time.sleep(20)
        print("TIMEOUT still designing")


if __name__ == "__main__":
    main()
