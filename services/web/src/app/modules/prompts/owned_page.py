from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.modules.prompts.entities import Prompt

Position = tuple[datetime, UUID]


@dataclass(frozen=True, slots=True)
class OwnedPage:
    items: list[Prompt]
    previous: Position | None
    following: Position | None
