"""Standard API error envelope."""
from fastapi import Request
from fastapi.responses import JSONResponse

from kintsugi.domain.errors import KintsugiError


async def handle_error(request: Request, exc: Exception) -> JSONResponse:
    """Convert domain errors to stable JSON responses."""
    if not isinstance(exc, KintsugiError):
        raise exc
    request_id = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=404 if exc.code == "not_found" else 400,
        content={"error": {
            "code": exc.code,
            "message": str(exc),
            "details": {},
            "request_id": request_id,
        }},
    )
