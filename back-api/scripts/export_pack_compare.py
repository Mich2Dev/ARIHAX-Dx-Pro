"""Generate Dx pack docs for one case and write to /tmp/compare_dx."""
from __future__ import annotations

import asyncio
import pathlib

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from api.db import get_async_session_local
from api.models.pro import ProCase, ProSurveySession
from api.pipeline.pro_hallazgos_executive import (
    build_hallazgos_executive_markdown,
    build_hallazgos_executive_pdf,
    phenomenon_ready_for_hallazgos,
)
from api.pipeline.pro_mep_sprints import build_mep_and_sprints_markdown
from api.pipeline.pro_phenomenon_documents import (
    build_internal_phenomenon_markdown,
    build_technical_solution_markdown,
)

CASE_ID = "52b5edd2-9915-42d5-b54b-e7236255b568"
OUT = pathlib.Path("/tmp/compare_dx")


async def main() -> None:
    OUT.mkdir(exist_ok=True)
    factory = get_async_session_local()
    async with factory() as db:
        result = await db.execute(
            select(ProCase)
            .options(
                selectinload(ProCase.survey_sessions).selectinload(ProSurveySession.responses)
            )
            .where(ProCase.id == CASE_ID)
        )
        case = result.scalar_one()
        print("client=", case.client_name, "status=", case.case_status)
        print("hallazgos_ready=", phenomenon_ready_for_hallazgos(case))

        md2 = build_hallazgos_executive_markdown(case)
        (OUT / "dx_2_ejecutivo_hallazgos.md").write_text(md2, encoding="utf-8")
        (OUT / "dx_2_ejecutivo_hallazgos.pdf").write_bytes(build_hallazgos_executive_pdf(case))
        print("exec md chars=", len(md2))

        try:
            md1 = build_internal_phenomenon_markdown(case)
            (OUT / "dx_1_dx_siete_puntas.md").write_text(md1, encoding="utf-8")
            print("dx1 chars=", len(md1))
            print("dx1 head=", md1[:400].replace("\n", " | "))
        except Exception as e:
            print("dx1 FAIL", type(e).__name__, e)

        try:
            md3 = build_technical_solution_markdown(case)
            (OUT / "dx_3_tecnico.md").write_text(md3, encoding="utf-8")
            print("dx3 chars=", len(md3))
            print("dx3 has MEP?", "Plan de ejecución" in md3 or "MEP" in md3)
        except Exception as e:
            print("dx3 FAIL", type(e).__name__, e)

        try:
            mep = build_mep_and_sprints_markdown(case)
            (OUT / "dx_mep_sprints.md").write_text(mep, encoding="utf-8")
            print("mep chars=", len(mep))
        except Exception as e:
            print("mep FAIL", type(e).__name__, e)


if __name__ == "__main__":
    asyncio.run(main())
