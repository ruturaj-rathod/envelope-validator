from fastapi import APIRouter
from fastapi.responses import JSONResponse

from schema.envelope import Envelope
from services.validate_envelope import validate_and_enrich

router = APIRouter(
    prefix="/validate",
    tags=["envelope"],
)


@router.post("", response_model=Envelope, status_code=200)
def validate_envelope(envelope: Envelope) -> Envelope:
    result = validate_and_enrich(envelope=envelope)

    return JSONResponse(
        status_code=200,
        content=result.model_dump(mode="json"),
    )
