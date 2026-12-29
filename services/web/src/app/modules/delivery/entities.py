from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class Message:
    id: UUID
    recipient: str
    format: str
    output: str
    attempts: int
