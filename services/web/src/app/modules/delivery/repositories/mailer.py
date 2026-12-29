from typing import Literal, Protocol
from uuid import UUID


class Mailer(Protocol):
    def send(self, key: UUID, recipient: str, body: str) -> Literal[
        "sent", "temporary", "failed", "unknown"
    ]: ...
