import json
from uuid import UUID

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.document_fixtures import EPC, text_pdf
from tests.helpers import attest
from tests.official_fixtures import OfficialFixtureService
from viesett.api.app import create_app
from viesett.core.config import Settings
from viesett.db.models import EvidenceItem, PropertyWorkspace
from viesett.db.product_models import DemoWorkspace
from viesett.integrations.listing import MAX_BYTES, address_hint, listing_url, preview_listing
from viesett.services.auth import provision_account
from viesett.services.due_diligence import current_evaluation_date

URL = "https://www.immoweb.be/nl/zoekertje/huis/te-koop/gent/9000/8811001"


def html(**changes: object) -> str:
    loc = {
        "street": "Teststraat",
        "number": "42",
        "box": None,
        "postalCode": "9000",
        "locality": "Gent",
        "country": "België",
        "approximated": None,
        **changes,
    }
    return (
        "<script>window.classified = "
        + json.dumps(
            {
                "id": 8811001,
                "property": {"location": loc},
                "customers": [{"email": "PRIVATE_CONTACT_SENTINEL"}],
                "price": 987654,
            }
        )
        + '; window.unrelated = "not executed";</script>'
    )


@pytest.mark.parametrize(
    "language,family", [("nl", "zoekertje"), ("fr", "annonce"), ("en", "classified")]
)
def test_listing_share_url_strips_tracking_without_changing_the_property(
    language: str, family: str
) -> None:
    value = URL.replace("nl/zoekertje", language + "/" + family)
    assert listing_url(value + "?utm_source=SECRET_TRACKING#photos") == (value, "8811001")
    assert listing_url(value.replace("www.immoweb", "immoweb")) == (value, "8811001")


@pytest.mark.parametrize(
    "value",
    [
        "http://www.immoweb.be/nl/zoekertje/huis/te-koop/gent/9000/8811001",
        "https://www.immoweb.be.evil.example/nl/zoekertje/huis/te-koop/gent/9000/8811001",
        "https://www.immoweb.be@127.0.0.1/nl/zoekertje/huis/te-koop/gent/9000/8811001",
        URL.replace("www.immoweb.be", "127.0.0.1"),
        URL.replace("www.immoweb.be", "[::1]"),
        URL.replace("www.immoweb.be", "user:password@www.immoweb.be"),
        URL.replace("www.immoweb.be", "www.immoweb.be:8443"),
        URL.replace("huis", "%2e%2e"),
        URL.replace("huis", ".."),
        URL + "/extra",
        "https://www.immoweb.be/nl/zoeken",
        "file:///private/secret",
        "https://www.immoweb.be\\@127.0.0.1/",
        URL + "\nprivate",
        "https://www.immoweb.be:invalid/",
    ],
)
async def test_unapproved_listing_urls_are_rejected_without_fetching(value: str) -> None:
    def reject(request: httpx.Request) -> httpx.Response:
        raise AssertionError("No request permitted")

    result = await preview_listing(value, transport=httpx.MockTransport(reject))
    assert result.status == "UNSUPPORTED_LINK" and result.listing_url is None


def test_exact_listing_address_hint_and_box_without_importing_marketing_claims() -> None:
    assert address_hint(html(), "8811001") == "Teststraat 42, 9000 Gent"
    assert address_hint(html(box="2"), "8811001") == "Teststraat 42 bus 2, 9000 Gent"
    assert address_hint(html(), "999999") is None
    assert address_hint(html() + html(street="Other street"), "8811001") is None


@pytest.mark.parametrize(
    "changes",
    [
        {"street": None},
        {"number": None},
        {"postalCode": "90xx"},
        {"locality": None},
        {"approximated": True},
        {"isAddressHidden": True},
        {"isStreetHidden": True},
        {"country": "France"},
        {"country": {}},
        {"box": {"secret": "body"}},
        {"street": "https://127.0.0.1/private"},
        {"street": "x" * 151},
    ],
)
def test_missing_hidden_or_invalid_listing_address_requires_user_input(
    changes: dict[str, object],
) -> None:
    assert address_hint(html(**changes), "8811001") is None


def test_scripts_are_not_executed_and_hidden_display_flag_is_respected() -> None:
    assert address_hint("<script>window.classified = {broken};</script>", "8811001") is None
    assert (
        address_hint('<script src="https://private.example/code.js"></script>', "8811001") is None
    )
    value = {
        "id": 8811001,
        "property": {"location": {"country": "BE"}},
        "displayFlags": {"showAddress": False},
    }
    assert (
        address_hint("<script>window.classified = " + json.dumps(value) + "</script>", "8811001")
        is None
    )


async def test_listing_fetch_returns_only_the_address_hint(
    caplog: pytest.LogCaptureFixture,
) -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert str(request.url) == URL and request.method == "GET"
        return httpx.Response(200, text=html(), headers={"Content-Type": "text/html"})

    caplog.set_level("DEBUG")
    result = await preview_listing(
        URL + "?utm_source=SECRET_TRACKING", transport=httpx.MockTransport(handler)
    )
    assert result.status == "ADDRESS_FOUND" and result.authority == "UNVERIFIED"
    assert result.address_query == "Teststraat 42, 9000 Gent"
    assert len(requests) == 1
    assert "PRIVATE_CONTACT_SENTINEL" not in result.model_dump_json() + caplog.text
    assert "SECRET_TRACKING" not in caplog.text and "987654" not in result.model_dump_json()


@pytest.mark.parametrize(
    "status,media,body",
    [
        (403, "text/html", "PRIVATE_PROVIDER_BODY"),
        (429, "text/html", "PRIVATE_PROVIDER_BODY"),
        (302, "text/html", "PRIVATE_PROVIDER_BODY"),
        (200, "application/json", "PRIVATE_PROVIDER_BODY"),
        (200, "text/html", "x" * (MAX_BYTES + 1)),
    ],
)
async def test_failed_or_oversized_fetch_does_not_leak_or_follow(
    status: int, media: str, body: str
) -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            status,
            text=body,
            headers={"Content-Type": media, "Location": "http://127.0.0.1/private"},
        )

    result = await preview_listing(URL, transport=httpx.MockTransport(handler))
    assert result.status == "UNAVAILABLE" and len(requests) == 1
    assert "PRIVATE_PROVIDER_BODY" not in result.model_dump_json()


async def test_listing_transport_failure_is_safe() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("PRIVATE_EXCEPTION_BODY")

    result = await preview_listing(URL, transport=httpx.MockTransport(handler))
    assert (
        result.status == "UNAVAILABLE" and "PRIVATE_EXCEPTION_BODY" not in result.model_dump_json()
    )


async def test_live_listing_dossiers_keep_uploads_and_ownership_isolated(
    settings: Settings,
    db: AsyncSession,
    other_client: AsyncClient,
    official_service: OfficialFixtureService,
) -> None:
    _, token = await provision_account(db)
    app = create_app(
        settings.model_copy(
            update={
                "demo_mode": False,
                "listing_intake_enabled": True,
                "source_min_interval": 0,
                "source_retry_base": 0,
                "max_upload_bytes": 128 * 1024,
                "max_request_bytes": 130 * 1024,
            }
        ),
        source_transport=httpx.MockTransport(official_service.handler),
        listing_transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text=html(), headers={"Content-Type": "text/html"})
        ),
    )
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            headers={"Authorization": "Bearer " + token},
        ) as client:
            found = (await client.post("/api/v1/listing-preview", json={"url": URL})).json()
            assert found["status"] == "ADDRESS_FOUND"
            assert await db.scalar(select(func.count()).select_from(PropertyWorkspace)) == 0
            preview = await client.post(
                "/api/v1/property-preview", json={"query": found["address_query"]}
            )
            assert preview.json()["status"] == "RESOLVED" and not preview.json()["is_demo"]
            created = await client.post("/api/v1/dossiers", json={"query": found["address_query"]})
            first = created.json()
            wid = first["workspace"]["id"]
            assert not first["is_demo"] and not first["documents"]
            assert await db.get(DemoWorkspace, UUID(wid)) is None
            assert first["evaluation_date"] == current_evaluation_date().isoformat()
            official_service.search_ids = ["2"]
            second = (
                await client.post("/api/v1/dossiers", json={"query": "Teststraat 42 bus 1 Gent"})
            ).json()
            second_id = second["workspace"]["id"]
            assert second_id != wid
            assert second["property"]["address_id"] != first["property"]["address_id"]
            await attest(client)
            uploaded = await client.post(
                f"/api/v1/workspaces/{wid}/document-intake",
                content=text_pdf(EPC),
                headers={"Content-Type": "application/pdf", "X-Filename": "epc.pdf"},
            )
            assert (
                uploaded.status_code == 200
                and uploaded.json()["documents"][0]["status"] == "ANALYZED"
            )
            assert not (await client.get(f"/api/v1/workspaces/{second_id}/dossier")).json()[
                "documents"
            ]
            assert (await other_client.get(f"/api/v1/workspaces/{wid}/dossier")).status_code == 404
            assert (await client.delete(f"/api/v1/workspaces/{second_id}")).status_code == 204
            assert (await client.get(f"/api/v1/workspaces/{wid}/dossier")).status_code == 200
            assert not await db.scalar(
                select(EvidenceItem).where(
                    EvidenceItem.workspace_id == UUID(wid), EvidenceItem.key.like("listing.%")
                )
            )
    finally:
        await app.state.runtime.sources.aclose()
        await app.state.engine.dispose()


@pytest.mark.parametrize("demo,enabled", [(True, True), (False, False)])
async def test_listing_import_requires_live_mode_and_optin(
    settings: Settings, demo: bool, enabled: bool
) -> None:
    app = create_app(
        settings.model_copy(update={"demo_mode": demo, "listing_intake_enabled": enabled})
    )
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            assert not (await client.get("/api/v1/web-config")).json()["listing_links"]
            assert (await client.post("/api/v1/listing-preview", json={"url": URL})).json()[
                "status"
            ] == "DISABLED"
    finally:
        await app.state.runtime.sources.aclose()
        await app.state.engine.dispose()


def test_production_listing_fetch_requires_separate_provider_review() -> None:
    with pytest.raises(ValidationError, match="reviewed provider access"):
        Settings(
            environment="production",
            listing_intake_enabled=True,
            database_url="postgresql+asyncpg://user:configured@db/viesett",
        )
