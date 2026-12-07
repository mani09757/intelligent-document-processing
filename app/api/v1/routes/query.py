"""Question answering: a plain JSON endpoint and a Server-Sent Events stream."""
import json
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_document, get_rag_service
from app.core.config import get_settings
from app.core.exceptions import AppError, DocumentNotReadyError
from app.core.rate_limit import limiter
from app.db.session import AsyncSessionLocal, get_async_db
from app.models.document import DocumentStatus
from app.models.user import User
from app.schemas.rag import QueryRequest, QueryResponse
from app.services.rag import RAGService

router = APIRouter(prefix="/query", tags=["Questions"])


async def _check_scope(document_id: Optional[uuid.UUID], user: User, db: AsyncSession) -> None:
    if document_id is None:
        return
    document = await get_owned_document(document_id, user, db)
    if document.status != DocumentStatus.COMPLETED.value:
        raise DocumentNotReadyError(f"'{document.filename}' is still {document.status}; try again when it is ready.")


@router.post("/ask", response_model=QueryResponse)
@limiter.limit(lambda: get_settings().RATE_LIMIT_QUERY)
async def ask(
    request: Request,
    body: QueryRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    rag: RAGService = Depends(get_rag_service),
) -> QueryResponse:
    await _check_scope(body.document_id, user, db)
    return await rag.ask_question(body.question, user.id, body.document_id, body.top_k, db)


@router.post("/ask/stream")
@limiter.limit(lambda: get_settings().RATE_LIMIT_QUERY)
async def ask_stream(
    request: Request,
    body: QueryRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    rag: RAGService = Depends(get_rag_service),
) -> StreamingResponse:
    await _check_scope(body.document_id, user, db)
    user_id = user.id

    async def events():
        # Starlette cancels this generator when the client disconnects, which
        # stops llama.cpp generation (see LLMService.stream).
        try:
            async with AsyncSessionLocal() as session:
                async for event in rag.ask_question_stream(body.question, user_id, body.document_id, body.top_k, session):
                    yield f"data: {json.dumps(event)}\n\n"
        except AppError as exc:
            yield f"data: {json.dumps({'type': 'error', 'error': exc.message, 'error_code': exc.error_code})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
