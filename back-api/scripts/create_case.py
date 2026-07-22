import asyncio
import json

import httpx
from sqlalchemy import select

from api.auth import create_access_token
from api.db import get_async_session_local
from api.models import User


async def main() -> None:
    async with get_async_session_local()() as db:
        user = (
            await db.execute(select(User).where(User.email == "admin@arhiax.com"))
        ).scalar_one()
        token = create_access_token(user.id, user.role)

    payload = {
        "consent": {"consents": {"T1": True}},
        "client_name": "Nuevo Caso — Coordinación Comercial/Ops",
        "domain": "Operaciones",
        "survey_mode": "single_rater",
        "roles": ["executive"],
        "dimensions": ["process", "governance", "technology"],
        "hypotheses": [
            "La falta de criterios compartidos entre Comercial y Operaciones genera devoluciones y demoras."
        ],
        "grey_sources": [],
        "extra": {
            "sector": "Servicios B2B",
            "symptom": (
                "Retrasos y devoluciones al pasar solicitudes de Comercial a Operaciones "
                "por criterios distintos de validación"
            ),
            "subprocess": (
                "recepción, validación y entrega de solicitudes entre Comercial y Operaciones"
            ),
            "expected_outcome": "Reducir devoluciones y acortar el tiempo de ciclo",
            "size_org": "51-200",
            "previous_attempts": "Reuniones semanales sin acuerdo de criterios",
        },
    }

    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=60.0) as client:
        response = await client.post(
            "/pro/cases",
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        print(
            json.dumps(
                {
                    "id": data["id"],
                    "case_id": data["case_id"],
                    "status": data["case_status"],
                    "url": f"http://localhost:3001/dashboard-pro/cases/{data['id']}",
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
