import secrets
from typing import Optional
from fastapi import Header, HTTPException, status, Depends
from app.config import get_settings, Settings


def verify_api_key(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key", description="API Secret Key for authentication"),
    settings: Settings = Depends(get_settings)
) -> Optional[str]:
    """
    Validates X-API-Key header against configured API_KEY setting.
    If API_KEY is not set in environment, authentication runs in pass-through mode.
    """
    if not settings.API_KEY:
        return x_api_key

    if not x_api_key or not secrets.compare_digest(x_api_key, settings.API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key authentication header.",
            headers={"WWW-Authenticate": "ApiKey"}
        )
    return x_api_key
