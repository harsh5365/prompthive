from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DeliveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["link", "response"]
    recipient: str | None = Field(default=None, min_length=3, max_length=254)
