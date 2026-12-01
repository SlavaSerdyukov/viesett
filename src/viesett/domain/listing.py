"""A listing address is a lookup hint, never authoritative property evidence."""

from typing import Literal

from pydantic import Field

from viesett.domain.base import Schema


class ListingRequest(Schema):
    url: str = Field(min_length=1, max_length=2048)


class ListingPreview(Schema):
    status: Literal[
        "ADDRESS_FOUND", "ADDRESS_REQUIRED", "UNAVAILABLE", "UNSUPPORTED_LINK", "DISABLED"
    ]
    listing_url: str | None = None
    address_query: str | None = None
    authority: Literal["UNVERIFIED"] = "UNVERIFIED"
