"""FastAPI application: routes, error handling and startup recovery."""
import asyncio
import logging
import platform
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.deps import get_rag_service
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import limiter
from app.db.session import AsyncSessionLocal, check_db_connectivity
from app.services.rag.ingestion import reconcile_vector_store, requeue_interrupted

# psycopg/asyncpg on Windows need the selector event loop.
if platform.system() == "Windows":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logger = logging.getLogger("app")
settings = get_settings()


async def _recover_and_resume() -> None:
    """Finish what a crash or restart interrupted: clean FAISS, then re-run
    ingestion for documents that never reached a final state."""
    rag = get_rag_service()
    async with AsyncSessionLocal() as db:
        await reconcile_vector_store(rag, db)
        pending = await requeue_interrupted(db)
    for document_id in pending:
        await rag.ingest_document(document_id)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=settings.LOG_LEVEL.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings.upload_path, settings.faiss_path  # create storage folders
    if await check_db_connectivity():
        await asyncio.to_thread(get_rag_service)  # load models before the first request
        app.state.recovery = asyncio.create_task(_recover_and_resume())
    else:
        logger.error("Database is not reachable at startup; check DATABASE_URL.")
    yield


app = FastAPI(title=settings.PROJECT_NAME, version=settings.VERSION, lifespan=lifespan,
              openapi_url=f"{settings.API_V1_STR}/openapi.json")
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Authorization", "Content-Type", "Accept"])
app.include_router(api_v1_router, prefix=settings.API_V1_STR)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy", "service": settings.PROJECT_NAME, "version": settings.VERSION,
            "environment": settings.ENVIRONMENT}


@app.get("/health/db", tags=["Health"])
async def health_db():
    if await check_db_connectivity():
        return {"status": "healthy", "database": "connected"}
    return JSONResponse(status_code=503, content={"status": "unhealthy", "database": "disconnected"})


def _error(status_code: int, message, code: str, **extra) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": message, "error_code": code, **extra})


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return _error(exc.status_code, exc.message, exc.error_code)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    response = _error(429, f"Rate limit exceeded: {exc.detail}", "RATE_LIMIT_EXCEEDED")
    response.headers["Retry-After"] = "60"
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return _error(422, "Request validation failed.", "VALIDATION_ERROR", details=jsonable_errors(exc))


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    return _error(exc.status_code, exc.detail, "HTTP_ERROR")


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return _error(500, "An unexpected server error occurred.", "INTERNAL_SERVER_ERROR")


def jsonable_errors(exc: RequestValidationError):
    return [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
