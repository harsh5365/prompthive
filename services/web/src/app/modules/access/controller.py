import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.exceptions import RedisError

from app.modules.access.rate_limit import RateLimiter
from app.modules.access.entities import Account

router = APIRouter(tags=["access"])


def enforce_limit(request: Request, identity: str, route: str = "") -> dict[str, str]:
    limiter: RateLimiter = request.app.state.rate_limiter
    route_limit = None
    if route:
        default = getattr(request.scope["endpoint"], "__requests_per_minute__", None)
        route_limit = limiter.route_limits.get(route, default)
    try:
        retry, remaining = limiter.consume(identity, route, route_limit)
    except RedisError as error:
        raise HTTPException(503, "Rate limiter unavailable") from error
    headers = {
        "X-RateLimit-Limit": str(limiter.limit),
        "X-RateLimit-Remaining": str(remaining[0]),
    }
    if route_limit is not None:
        headers["X-RateLimit-Route-Limit"] = str(route_limit)
        headers["X-RateLimit-Route-Remaining"] = str(remaining[1])
    if retry:
        headers["Retry-After"] = str(retry)
        raise HTTPException(429, "Too many requests", headers=headers)
    return headers


def require_user(
    request: Request,
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False)),
) -> Account:
    try:
        if credentials is None:
            raise jwt.InvalidTokenError
        account = request.app.state.keycloak.authenticate(credentials.credentials)
    except jwt.PyJWKClientConnectionError as error:
        raise HTTPException(503, "Identity provider unavailable") from error
    except (jwt.PyJWTError, PermissionError) as error:
        host = request.client.host if request.client else "unknown"
        headers = enforce_limit(request, f"failed:{host}")
        if isinstance(error, PermissionError):
            raise HTTPException(403, "Application role required", headers=headers) from error
        headers["WWW-Authenticate"] = "Bearer"
        raise HTTPException(401, "Invalid or missing token", headers=headers) from error

    request.state.actor_id = account.subject
    route = f"{request.method} {request.scope['route'].path}"
    response.headers.update(enforce_limit(request, f"user:{account.subject}", route))
    if metrics := getattr(request.app.state, "metrics", None):
        metrics.record_user(account.subject)
    return account


def require_admin(account: Account = Depends(require_user)) -> Account:
    if not account.admin:
        raise HTTPException(403, "Administrator role required")
    return account


@router.get("/me")
def current_account(request: Request, account: Account = Depends(require_user)) -> Account:
    request.app.state.credits.allocate(account.subject, account.verified)
    return account
