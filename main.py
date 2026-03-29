from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from core.config import settings
from routes import validate, match, process

app = FastAPI()


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """
    Return HTTP 422 with a structured body listing which fields failed.
    """
    structured_errors = []
    for error in exc.errors():
        ctx = error.get("ctx", {})
        inner = ctx.get("error", None)
        # Our raised ValueError carries a dict as its first arg
        if isinstance(inner, ValueError) and inner.args:
            payload = inner.args[0]
            if isinstance(payload, dict):
                structured_errors.append(payload)
                continue
        # Generic pydantic field error
        structured_errors.append(
            {
                "loc": " → ".join(str(x) for x in error.get("loc", [])),
                "message": error.get("msg", ""),
                "type": error.get("type", ""),
            }
        )

    return JSONResponse(
        status_code=422,
        content={"detail": structured_errors},
    )


@app.get("/health")
def read_root():
    return {
        "status": "ok",
        "service_name": settings.SERVICE_NAME,
        "version": settings.VERSION,
    }


app.include_router(validate.router, prefix=settings.API_PREFIX)
app.include_router(match.router, prefix=settings.API_PREFIX)
app.include_router(process.router, prefix=settings.API_PREFIX)
