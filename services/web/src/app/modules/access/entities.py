from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Account:
    issuer: str
    subject: UUID
    admin: bool
    handle: str | None = None
    verified: bool = False
