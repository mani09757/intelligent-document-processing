"""Per-user (or per-IP) rate limiting with slowapi, stored in memory.

In-memory storage is correct for this app because it runs as a single
process; a multi-process deployment would need a shared store such as Redis.
"""
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings
from app.core.exceptions import InvalidTokenError
from app.core.security import decode_access_token


def ip_key(request: Request) -> str:
    return f"ip:{get_remote_address(request)}"


def user_or_ip_key(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            return f"user:{decode_access_token(auth[7:].strip())['sub']}"
        except InvalidTokenError:
            pass
    return ip_key(request)


limiter = Limiter(key_func=user_or_ip_key, enabled=get_settings().RATE_LIMITING_ENABLED)
