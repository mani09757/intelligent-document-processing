import time
from fastapi import APIRouter, Response, status
from app.schemas.document import HealthResponse, DatabaseHealthResponse
from app.database import check_database_connection

router = APIRouter(prefix="/health", tags=["Health Checks"])


@router.get("", response_model=HealthResponse, summary="Application Health Check")
def get_health() -> HealthResponse:
    """
    Returns application status and version.
    """
    return HealthResponse(status="ok", version="0.1.0")


@router.get("/db", response_model=DatabaseHealthResponse, summary="Database Connectivity Health Check")
def get_db_health(response: Response) -> DatabaseHealthResponse:
    """
    Checks PostgreSQL database connection readiness and measures query ping latency.
    """
    start_time = time.perf_counter()
    is_connected = check_database_connection()
    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

    if is_connected:
        return DatabaseHealthResponse(
            status="healthy",
            database_reachable=True,
            response_time_ms=latency_ms
        )
    else:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return DatabaseHealthResponse(
            status="unhealthy",
            database_reachable=False,
            response_time_ms=None
        )
