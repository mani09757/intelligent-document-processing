from datetime import timedelta

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.exceptions import InvalidCredentialsError, UserAlreadyExistsError
from app.core.rate_limit import ip_key, limiter
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.session import get_async_db
from app.models.user import User
from app.schemas.auth import Token
from app.schemas.user import UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().RATE_LIMIT_REGISTER, key_func=ip_key)
async def register(request: Request, body: UserCreate, db: AsyncSession = Depends(get_async_db)) -> User:
    email = body.email.lower()
    if await db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise UserAlreadyExistsError(email)
    user = User(email=email, hashed_password=get_password_hash(body.password))
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:  # two registrations racing for the same email
        await db.rollback()
        raise UserAlreadyExistsError(email) from exc
    await db.refresh(user)
    return user


@router.post("/token", response_model=Token)
@limiter.limit(lambda: get_settings().RATE_LIMIT_LOGIN, key_func=ip_key)
async def login(
    request: Request, form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_async_db)
) -> Token:
    """OAuth2 password flow; the `username` field carries the email address."""
    user = await db.scalar(select(User).where(func.lower(User.email) == form.username.strip().lower()))
    if user is None or not verify_password(form.password, user.hashed_password) or not user.is_active:
        raise InvalidCredentialsError()
    expires = timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES)
    return Token(access_token=create_access_token(str(user.id), expires), expires_in_seconds=int(expires.total_seconds()))


@router.get("/me", response_model=UserRead)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
