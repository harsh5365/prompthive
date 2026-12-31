from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.modules.access import DirectoryUnavailable, require_user
from app.modules.access.entities import Account
from app.modules.delivery.schemas import DeliveryRequest
from app.modules.delivery.services.delivery_service import DeliveryService

router = APIRouter(tags=["delivery"])
User = Annotated[Account, Depends(require_user)]


def service(request: Request) -> DeliveryService:
    return request.app.state.delivery


Delivery = Annotated[DeliveryService, Depends(service)]


@router.post("/runs/{run}/emails", status_code=202)
def queue(request: Request, run: UUID, body: DeliveryRequest, user: User, delivery: Delivery) -> dict:
    try:
        key = delivery.queue(user.subject, run, body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except DirectoryUnavailable as exc:
        raise HTTPException(503, "Account directory unavailable") from exc
    if not key:
        raise HTTPException(404, "Run unavailable")
    request.state.job_id = key
    return {"id": key}


@router.get("/runs/{run}/emails")
def history(run: UUID, user: User, delivery: Delivery) -> list[dict]:
    return delivery.history(user.subject, run)


@router.post("/emails/{key}/retry", status_code=202)
def retry(request: Request, key: UUID, user: User, delivery: Delivery) -> None:
    if not delivery.retry(user.subject, key):
        raise HTTPException(404, "Retry unavailable")
    request.state.job_id = key


@router.get("/emails/{key}/result")
def result(key: UUID, user: User, delivery: Delivery) -> dict:
    try:
        output = delivery.result(user.subject, key)
    except DirectoryUnavailable as exc:
        raise HTTPException(503, "Account directory unavailable") from exc
    if output is None:
        raise HTTPException(404, "Result unavailable")
    return {"output": output}
