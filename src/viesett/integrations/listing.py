"""Bounded, opt-in, single-page address hints. No JS execution or content archive."""

import asyncio
import json
import logging
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx

from viesett.domain.listing import ListingPreview

MAX_BYTES = 1024 * 1024
PATH = re.compile(
    r"/(?:nl/zoekertje|fr/annonce|en/classified)/[a-z-]+/[a-z-]+/"
    r"[a-z0-9-]+/[0-9]{4}/([1-9][0-9]{0,15})/?"
)


def listing_url(value: str) -> tuple[str, str] | None:
    """Normalize only the known public listing family; discard share tracking."""
    try:
        value = value.strip()
        if any(ord(c) < 33 for c in value) or "\\" in value:
            return None
        parts = urlsplit(value)
        match = PATH.fullmatch(parts.path)
        if (
            parts.scheme != "https"
            or parts.hostname not in {"www.immoweb.be", "immoweb.be"}
            or parts.username is not None
            or parts.password is not None
            or parts.port not in {None, 443}
            or not match
        ):
            return None
        return "https://www.immoweb.be" + parts.path.rstrip("/"), match[1]
    except ValueError:
        return None


def text(value: object, maximum: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    if not value or len(value) > maximum or any(c in value for c in "<>\\") or "://" in value:
        return None
    return value


class AddressHintParser(HTMLParser):
    def __init__(self, expected_id: str) -> None:
        super().__init__()
        self.expected_id = expected_id
        self.in_script = False
        self.parts: list[str] = []
        self.hints: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self.in_script = True
            self.parts = []

    def handle_data(self, data: str) -> None:
        if self.in_script:
            self.parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "script" or not self.in_script:
            return
        self.in_script = False
        script = "".join(self.parts)
        self.parts = []
        for match in re.finditer(r"\bwindow\.classified\s*=", script):
            try:
                data, _ = json.JSONDecoder().raw_decode(script[match.end() :].lstrip())
                hint = self.address_hint(data)
                if hint:
                    self.hints.append(hint)
            except (ValueError, RecursionError, TypeError):
                continue

    def address_hint(self, data: object) -> str | None:
        if not isinstance(data, dict) or str(data.get("id")) != self.expected_id:
            return None
        prop = data.get("property")
        loc = prop.get("location") if isinstance(prop, dict) else None
        flags = data.get("displayFlags")
        if not isinstance(loc, dict) or loc.get("approximated") is True:
            return None
        if (
            loc.get("isAddressHidden") is True
            or loc.get("isStreetHidden") is True
            or (
                isinstance(flags, dict)
                and (flags.get("isAddressHidden") is True or flags.get("showAddress") is False)
            )
            or loc.get("country") not in {"België", "Belgique", "Belgien", "Belgium", "BE"}
        ):
            return None
        street, number, postal, city = (
            text(loc.get(key), limit)
            for key, limit in [
                ("street", 150),
                ("number", 30),
                ("postalCode", 4),
                ("locality", 100),
            ]
        )
        if not street or not number or not postal or not postal.isdecimal() or not city:
            return None
        box = loc.get("box")
        if box is not None and not text(box, 30):
            return None
        return (
            f"{street} {number}" + (f" bus {text(box, 30)}" if box else "") + f", {postal} {city}"
        )


def address_hint(html: str, expected_id: str) -> str | None:
    parser = AddressHintParser(expected_id)
    try:
        parser.feed(html)
    except (ValueError, RecursionError):
        return None
    hints = set(parser.hints)
    return next(iter(hints)) if len(hints) == 1 else None


async def preview_listing(
    value: str, *, transport: httpx.AsyncBaseTransport | None = None
) -> ListingPreview:
    normalized = listing_url(value)
    if normalized is None:
        return ListingPreview(status="UNSUPPORTED_LINK")
    url, expected_id = normalized
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    unavailable = ListingPreview(status="UNAVAILABLE", listing_url=url)
    try:
        async with asyncio.timeout(8):
            async with httpx.AsyncClient(
                transport=transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(connect=2, read=4, write=2, pool=1),
                headers={"User-Agent": "Viesett/0.6 (property review)", "Accept": "text/html"},
            ) as client:
                async with client.stream("GET", url) as response:
                    if response.status_code != 200 or not response.headers.get(
                        "content-type", ""
                    ).lower().startswith("text/html"):
                        return unavailable
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            return unavailable
        hint = address_hint(body.decode("utf-8", errors="replace"), expected_id)
        return ListingPreview(
            status="ADDRESS_FOUND" if hint else "ADDRESS_REQUIRED",
            listing_url=url,
            address_query=hint,
        )
    except (httpx.HTTPError, TimeoutError, ValueError):
        return unavailable
