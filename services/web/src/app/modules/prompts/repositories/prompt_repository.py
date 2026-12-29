from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.modules.prompts.discovery import Ranking
from app.modules.prompts.discovery_item import DiscoveryItem
from app.modules.prompts.entities import Prompt
from app.modules.prompts.library_state import LibraryState
from app.modules.prompts.message import Message
from app.modules.prompts.owned_page import Position


class PromptRepository(Protocol):
    def save(
        self,
        actor: UUID,
        key: UUID | None,
        title: str,
        messages: tuple[Message, ...],
        public: bool | None,
        tags: tuple[str, ...],
        note: str | None,
    ) -> Prompt | None: ...

    def visible(self, actor: UUID, keys: list[UUID]) -> dict[UUID, Prompt]: ...

    def owned(
        self, actor: UUID, query: str, position: Position | None, newer: bool, limit: int
    ) -> list[tuple[datetime, Prompt]]: ...

    def history(self, actor: UUID, key: UUID) -> list[Prompt]: ...

    def revision(self, actor: UUID, key: UUID, version: int) -> Prompt | None: ...

    def fork(self, actor: UUID, key: UUID, version: int) -> Prompt | None: ...

    def explore(
        self, featured: bool, query: str, actor: UUID | None
    ) -> list[Prompt]: ...

    def saved(self, actor: UUID, collection: str) -> list[Prompt]: ...

    def remember(self, actor: UUID, key: UUID, collection: str) -> bool: ...

    def forget(self, actor: UUID, key: UUID, collection: str) -> None: ...

    def feature(self, key: UUID, enabled: bool) -> bool: ...

    def collections(self, actor: UUID) -> list[str]: ...

    def state(self, actor: UUID, key: UUID) -> LibraryState | None: ...

    def star(self, actor: UUID, key: UUID, enabled: bool) -> bool: ...

    def report(self, actor: UUID, key: UUID, version: int, reason: str) -> bool: ...

    def record_run(self, key: UUID) -> None: ...

    def identify(self, actor: UUID, handle: str) -> None: ...

    def discover(
        self, actor: UUID, query: str, rank: Ranking, category: str,
        creator: str, hits: list[tuple[UUID, int]],
    ) -> list[DiscoveryItem]: ...

    def categories(self) -> tuple[str, ...]: ...
