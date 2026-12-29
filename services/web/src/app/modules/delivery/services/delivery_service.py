import re
from uuid import UUID

from app.modules.access import DirectoryRepository
from app.modules.delivery.repositories.delivery_repository import DeliveryRepository
from app.modules.delivery.repositories.mailer import Mailer
from app.modules.delivery.schemas import DeliveryRequest

ADDRESS = re.compile(
    r"[a-zA-Z0-9_+%-]+(?:\.[a-zA-Z0-9_+%-]+)*@"
    r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}"
)


class DeliveryService:
    def __init__(self, repository: DeliveryRepository, directory: DirectoryRepository):
        self.repository = repository
        self.directory = directory

    def queue(self, actor: UUID, run: UUID, request: DeliveryRequest) -> UUID | None:
        address = request.recipient
        if address is None:
            address = self.directory.verified_email(actor)
            if not address:
                raise ValueError("Verify your account email before sending to yourself.")
        if not ADDRESS.fullmatch(address) or len(address) > 254 or len(address.split("@")[0]) > 64:
            raise ValueError("Enter one valid email address.")
        return self.repository.queue(actor, run, address.lower(), request.format)

    def history(self, actor: UUID, run: UUID) -> list[dict]:
        return self.repository.history(actor, run)

    def result(self, actor: UUID, key: UUID) -> str | None:
        address = self.directory.verified_email(actor)
        return self.repository.result(key, address.lower()) if address else None

    def retry(self, actor: UUID, key: UUID) -> bool:
        return self.repository.retry(actor, key)


def deliver(repository: DeliveryRepository, mailer: Mailer, origin: str, key: UUID) -> None:
    message = repository.claim(key)
    if not message:
        return
    body = message.output
    if message.format == "link":
        body = (
            "Sign in to PromptHive with the verified email address that received this message.\n"
            f"Open your result while the run is available:\n{origin.rstrip('/')}/prompts/results/{key}"
        )
    status = mailer.send(key, message.recipient, body)
    if status == "temporary":
        if message.attempts < 3:
            repository.finish(key, "retrying", 10 * message.attempts)
            return
        status = "failed"
    repository.finish(key, status, 0)
