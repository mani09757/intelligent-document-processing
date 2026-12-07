import uuid
from functools import lru_cache

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DocumentNotFoundError, InvalidCredentialsError, InvalidTokenError
from app.core.security import decode_access_token, oauth2_scheme
from app.db.session import get_async_db
from app.models.document import Document
from app.models.user import User
from app.services.rag import RAGService


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_async_db)) -> User:
    try:
        user_id = uuid.UUID(decode_access_token(token)["sub"])
    except ValueError as exc:
        raise InvalidTokenError("Malformed user id in token.") from exc
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise InvalidCredentialsError("User account not found or inactive.")
    return user


async def get_owned_document(document_id: uuid.UUID, user: User, db: AsyncSession) -> Document:
    """Return the document if it belongs to the user. Another user's document
    gives the same 404 as a missing one, so ids cannot be probed."""
    document = await db.get(Document, document_id)
    if document is None or document.user_id != user.id:
        raise DocumentNotFoundError(document_id)
    return document


@lru_cache
def get_rag_service() -> RAGService:
    """One shared instance: models are loaded once per process."""
    return RAGService()
