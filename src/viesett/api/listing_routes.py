import hashlib

import httpx
from fastapi import APIRouter, HTTPException, Request

from viesett.api.dependencies import runtime
from viesett.domain.listing import ListingPreview, ListingRequest
from viesett.integrations.listing import preview_listing

router = APIRouter(prefix="/api/v1")


@router.post("/listing-preview", response_model=ListingPreview)
async def preview(data: ListingRequest, request: Request) -> ListingPreview:
    settings = runtime(request).settings
    if not settings.listing_intake_enabled or settings.demo_mode:
        return ListingPreview(status="DISABLED")
    client = request.client.host if request.client else "unknown"
    if not request.app.state.preview_limiter.allow(hashlib.sha256(client.encode()).hexdigest()):
        raise HTTPException(429, "Preview limit reached; try again shortly")
    transport: httpx.AsyncBaseTransport | None = request.app.state.listing_transport
    return await preview_listing(data.url, transport=transport)
