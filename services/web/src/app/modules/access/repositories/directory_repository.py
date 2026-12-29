from typing import Protocol
from uuid import UUID

from app.modules.access.directory_page import DirectoryPage


class DirectoryRepository(Protocol):
    def users(self, offset: int, limit: int) -> DirectoryPage: ...
    def verified_email(self, actor: UUID) -> str | None: ...
