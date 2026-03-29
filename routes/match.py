from fastapi.responses import JSONResponse
from fastapi import APIRouter

from schema.envelope import Envelope
from services.match_envelope import match_and_enrich

router = APIRouter(
    prefix="/match",
    tags=["match"],
)


@router.post(
    "/match",
    response_model=Envelope,
    status_code=200,
    summary="Match commodity code via LLM when OCR confidence is low",
    responses={
        200: {
            "description": "Envelope enriched with matching_results and updated decision."
        },
        422: {
            "description": "Envelope failed schema validation before matching could run."
        },
    },
)
async def match_endpoint(envelope: Envelope) -> JSONResponse:
    result = await match_and_enrich(envelope, action="commodity_match")

    return JSONResponse(
        status_code=200,
        content=result.model_dump(mode="json"),
    )
