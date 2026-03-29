from fastapi import APIRouter

from schema.envelope import Envelope
from services import validate_envelope, match_envelope

router = APIRouter(
    prefix="/process",
    tags=["envelope"],
)


@router.post(
    "",
    response_model=Envelope,
    status_code=200,
    summary="Validate and match envelope with LLM when OCR confidence is low",
)
async def process(envelope: Envelope) -> Envelope:
    result = validate_envelope.validate_and_enrich(envelope=envelope)

    commodity_code = result.extraction.commodity_code
    confidence_threshold = result.processing_instructions.confidence_threshold
    if (
        commodity_code
        and commodity_code.value
        and commodity_code.confidence < confidence_threshold
    ):
        result = await match_envelope.match_and_enrich(result)

    return result
