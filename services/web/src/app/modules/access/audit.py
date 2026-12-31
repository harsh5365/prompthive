import logging
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import RequestResponseEndpoint

from app.correlation import correlation_id
from app.modules.access.audit_record import AuditRecord
from app.modules.access.outcomes import failure_code

logger = logging.getLogger(__name__)
HEADER = "X-Correlation-ID"


async def audit_http_error(request: Request, error: HTTPException) -> Response:
    request.state.error_code = failure_code(error.status_code, error.detail)
    return await http_exception_handler(request, error)


async def audit_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
    try:
        trace = UUID(request.headers.get(HEADER, ""))
    except ValueError:
        trace = uuid4()
    request.state.correlation_id = trace
    token = correlation_id.set(trace)
    started = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers[HEADER] = str(trace)
        return response
    except OperationalError:
        request.state.error_code = "database_error"
        raise
    finally:
        correlation_id.reset(token)
        route = request.scope.get("route")
        if isinstance(route, APIRoute):
            actor = getattr(request.state, "actor_id", None)
            action = f"{request.method} {route.path}"
            target = None
            for value in request.path_params.values():
                try:
                    target = UUID(str(value))
                    break
                except ValueError:
                    continue
            record = AuditRecord(
                trace, actor, action, target, status, round((perf_counter() - started) * 1000),
                getattr(request.state, "error_code", None) or failure_code(status),
                getattr(request.state, "job_id", None),
            )
            try:
                await run_in_threadpool(request.app.state.admin.record_request, record)
            except SQLAlchemyError:
                # A business transaction may already have committed. Preserve its response.
                logger.error(
                    "Audit write failed correlation_id=%s actor_id=%s action=%s target_id=%s "
                    "status=%d error_code=%s duration_ms=%d job_id=%s",
                    trace, actor, action, target, status, record.error_code, record.duration_ms, record.job_id,
                )


async def server_error(request: Request, error: Exception) -> Response:
    return Response(
        "Internal Server Error", status_code=500, media_type="text/plain",
        headers={HEADER: str(request.state.correlation_id)},
    )
