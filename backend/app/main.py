from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.config import get_settings
from app.routers import admin, audit, auth, documents, shares

settings = get_settings()

if settings.is_production and settings.SECRET_KEY.startswith("dev-only-"):
    raise RuntimeError("SECRET_KEY must be set to a strong random value in production")

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url=None,
)

allowed_origins = [
    origin.strip().rstrip("/")
    for origin in settings.FRONTEND_ORIGIN.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Return JSON inside CORSMiddleware so browsers receive a clear 500 error instead of a masked CORS error.
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.get("/", tags=["health"])
def root_status() -> dict[str, str]:
    return {
        "service": settings.APP_NAME,
        "status": "ok",
        "health": "/health",
        "message": "TrustVault backend API is running. Use the deployed frontend app to sign in.",
    }


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.APP_NAME}


app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(shares.router)
app.include_router(audit.router)
app.include_router(admin.router)
