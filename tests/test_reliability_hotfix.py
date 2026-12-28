"""M11.1. All addresses, accounts, scans and documents here are fictional."""

import asyncio
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.test_journey import buyer as buyer
from viesett.api.app import create_app
from viesett.assistant.context import select_context, snapshot
from viesett.assistant.planning import route
from viesett.assistant.preparation import prepare
from viesett.core.config import Settings
from viesett.db.models import PropertyWorkspace, utcnow
from viesett.db.product_models import DossierCreation
from viesett.db.property_models import PropertyResolution
from viesett.demo_documents import ASBESTOS, DEED_NL, ELECTRICAL, EPC, SOIL, text_pdf
from viesett.document_intelligence.classification import classify
from viesett.document_intelligence.extractors import extract_fields
from viesett.domain.intelligence import AnalysisKind, PageText, PageTextState, TextPage
from viesett.services import product_actions
from viesett.services.auth import provision_account

QUERY = "Teststraat 42, 9000 Gent"
POST = "/api/v1/dossiers"
UNKNOWN = "The EPC label of this property cannot be confirmed from the available evidence."
OTHER = EPC.replace("42,", "43,")
QUESTION = "What is the EPC label?"


def key(minutes: int = 0) -> str:
    ms = int((utcnow() + timedelta(minutes=minutes)).timestamp() * 1000)
    return str(UUID(int=ms << 80 | 7 << 76 | (uuid4().int & ((1 << 76) - 1))))


async def test_lost_response_and_racing_creates(buyer: AsyncClient, db: AsyncSession) -> None:
    headers = {"Idempotency-Key": key()}

    async def create() -> str:
        r = await buyer.post(POST, headers=headers, json={"query": QUERY})
        assert r.status_code == 201, r.text
        assert r.json()["property"]["address"] == QUERY
        return str(r.json()["workspace"]["id"])

    results = await asyncio.gather(*(create() for _ in range(5)))
    assert len(set(results)) == 1
    original = results[0]
    assert await create() == original
    assert await db.scalar(select(func.count()).select_from(PropertyResolution)) == 1
    assert await db.scalar(select(func.count()).select_from(PropertyWorkspace)) == 1
    normalized = await buyer.post(
        POST, headers=headers, json={"query": "  Teststraat   42, 9000 Gent "}
    )
    assert normalized.json()["workspace"]["id"] == original
    for changed in (
        {"query": "Different address"},
        {"query": QUERY, "selected_address_object_id": "1"},
    ):
        assert (await buyer.post(POST, headers=headers, json=changed)).status_code == 409
    _, token = await provision_account(db)
    other_headers = {**headers, "Authorization": "Bearer " + token}
    other = await buyer.post(POST, headers=other_headers, json={"query": QUERY})
    assert other.status_code == 201 and other.json()["workspace"]["id"] != original
    path = "/api/v1/workspaces/" + original
    assert (await buyer.get(path + "/dossier", headers=other_headers)).status_code == 404
    assert (await buyer.delete(path)).status_code == 204
    assert (await buyer.post(POST, headers=headers, json={"query": QUERY})).status_code == 410
    assert (await buyer.post(POST, headers=other_headers, json={"query": QUERY})).json()[
        "workspace"
    ] == other.json()["workspace"]
    headers["Idempotency-Key"] = key()
    assert await create() != original


async def test_bounded_keys_after_purge(
    buyer: AsyncClient, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def status(attempt: str) -> int:
        return (
            await buyer.post(POST, headers={"Idempotency-Key": attempt}, json={"query": QUERY})
        ).status_code

    assert await status("bad") == await status(str(uuid4())) == await status(key(10)) == 422
    attempt = key()
    assert await status(attempt) == 201
    later = utcnow() + timedelta(days=2)
    monkeypatch.setattr(product_actions, "utcnow", lambda: later)
    await product_actions.purge_creations(db)
    await db.commit()
    assert await db.scalar(select(func.count()).select_from(DossierCreation)) == 0
    assert await status(attempt) == 410
    assert await db.scalar(select(func.count()).select_from(PropertyWorkspace)) == 1


async def test_development_cookie_namespaces(settings: Settings, db: AsyncSession) -> None:
    apps = []
    clients = []
    session = "/api/v1/browser-session"
    for i, namespace in enumerate(("operator", "synthetic")):
        origin = f"http://testserver:{5173 + i}"
        cfg = settings.model_copy(
            update=dict(
                browser_sessions_enabled=True,
                browser_cookie_secure=False,
                development_session_namespace=namespace,
                web_origins=[origin],
            )
        )
        app = create_app(cfg)
        apps.append(app)
        clients.append(
            AsyncClient(
                transport=ASGITransport(app=app), base_url=origin, headers={"Origin": origin}
            )
        )
    a, b = clients
    async with a, b:

        async def sign_in(client: AsyncClient) -> str:
            _, token = await provision_account(db)
            result = await client.post(
                session + "/exchange", headers={"Authorization": "Bearer " + token}
            )
            assert result.is_success
            return str(result.json()["csrf_token"])

        left = await sign_in(a)
        b.cookies.update(a.cookies)
        assert (await b.get(session)).status_code == 401
        b.cookies.set(
            "viesett-session-synthetic",
            a.cookies["viesett-session-operator"],
            domain="testserver.local",
            path="/",
        )
        assert (await b.get(session)).status_code == 401
        right = await sign_in(b)
        a.cookies.update(b.cookies)
        assert (await a.get(session)).json()["csrf_token"] == left != right
        assert (await b.get(session)).json()["csrf_token"] == right
        assert (
            await a.post(session + "/logout", headers={"X-CSRF-Token": right})
        ).status_code == 403
        assert (
            await a.post(session + "/logout", headers={"X-CSRF-Token": left})
        ).status_code == 204
        assert (await b.get(session)).json()["csrf_token"] == right
    for instance in apps:
        await instance.state.runtime.sources.aclose()
        await instance.state.engine.dispose()
    with pytest.raises(ValidationError, match="namespaces"):
        Settings(environment="production", development_session_namespace="operator")
    with pytest.raises(ValidationError):
        Settings(development_session_namespace="bad; cookie")


async def dossier(buyer: AsyncClient, *docs: str, query: str = QUERY) -> tuple[str, dict[str, Any]]:
    response = await buyer.post(POST, json={"query": query})
    base = "/api/v1/workspaces/" + response.json()["workspace"]["id"]
    for doc in docs:
        response = await buyer.post(
            base + "/document-intake",
            headers={"Content-Type": "application/pdf"},
            content=text_pdf(doc),
        )
        assert response.status_code == 200, response.text
    return base, response.json()


async def ask(
    buyer: AsyncClient, base: str, question: str = QUESTION, lang: str = "en"
) -> dict[str, Any]:
    root = base + "/assistant/conversations"
    thread = root + "/" + (await buyer.post(root, json={"language": lang})).json()["id"]
    result = await buyer.post(thread + "/messages", json={"question": question})
    assert result.status_code == 200, result.text
    answer: dict[str, Any] = result.json()["turns"][-1]["answer"]
    return answer


@pytest.mark.parametrize("partial", [EPC.replace("EPC-label: E", ""), EPC + "Energielabel: B"])
async def test_foreign_letter_never_fills_a_gap(buyer: AsyncClient, partial: str) -> None:
    base, data = await dossier(buyer, partial, OTHER)
    assert {doc["association"] for doc in data["documents"]} == {"MATCHED", "MISMATCH"}
    for language, question, summary in [
        ("en", QUESTION, UNKNOWN),
        (
            "nl",
            "Wat is het EPC-label?",
            "Het EPC-label van dit pand kan met de beschikbare informatie niet worden bevestigd.",
        ),
    ]:
        answer = await ask(buyer, base, question, language)
        assert answer["summary"] == summary
        assert len(answer["claims"]) == 1
        assert (
            "450" in answer["claims"][0]["text"]
            and answer["claims"][0]["source"]["association"] == "MATCHED"
        )
    assert all(r["presence"] != "PRESENT" for r in data["requirements"] if r["kind"] == "EPC")
    assert "ander pand" in str(answer["uncertainties"])
    excluding = await ask(buyer, base, "What is the EPC label ignoring the mismatched EPC?")
    assert excluding["summary"] == UNKNOWN and "label: E" not in str(excluding["claims"])
    reading = await ask(buyer, base, "What does the mismatched EPC say?")
    assert "Document contents only" in reading["summary"] and "label: E" in str(reading["claims"])
    assert all(
        x["text"].startswith("Document only") and x["source"]["association"] == "MISMATCH"
        for x in reading["claims"]
    )


async def test_current_conflicts_and_source_removal(buyer: AsyncClient) -> None:
    base, data = await dossier(
        buyer, EPC, EPC.replace("label: E", "label: C"), OTHER.replace("label: E", "label: D")
    )
    assert next(r for r in data["requirements"] if r["kind"] == "EPC")["presence"] == "UNUSABLE"
    answer = await ask(buyer, base)
    assert answer["summary"] == UNKNOWN and "conflict" in str(answer["uncertainties"])
    assert "label:" not in str(answer["claims"])
    for idx, expected in [(1, "label: E"), (2, UNKNOWN)]:
        assert (
            await buyer.delete(base + "/documents/" + data["documents"][idx]["id"])
        ).status_code == 204
        answer = await ask(buyer, base)
        assert expected in str(answer) and "label: D" not in str(answer)


@pytest.mark.parametrize(
    ("doc", "address"),
    [
        (EPC, QUERY.replace("42,", "42 bus 1,")),
        (EPC.replace("2036", "2025"), QUERY),
        (EPC.replace("2026", "2029"), QUERY),
        (EPC.replace("EPC Residentieel", ""), QUERY),
    ],
)
async def test_unit_dates_and_scope(buyer: AsyncClient, doc: str, address: str) -> None:
    base, _ = await dossier(buyer, doc, query=address)
    answer = await ask(buyer, base)
    assert answer["summary"] == UNKNOWN and "label: E" not in str(answer["claims"])


@pytest.mark.parametrize(
    ("doc", "topic", "question"),
    [
        (EPC, "epc", QUESTION),
        (ELECTRICAL, "electrical", "Is my wiring compliant?"),
        (ASBESTOS, "asbestos", "Is my property asbestos safe?"),
        (SOIL, "soil", "Is this risk ground?"),
        (DEED_NL, "co", "What is my co-ownership share?"),
        (
            "Overstromingsrapport 12/11/2026\nIdentificatie perceel en gebouwen\n"
            "CaPaKey: 99999C0003/00T080\nPerceelscore (P-score): B\n"
            "Gebouwenscore (G-score): C\nwaterinfo.be\n",
            "flood",
            "What is the P-score?",
        ),
    ],
)
async def test_association_before_any_plan(
    buyer: AsyncClient, settings: Settings, db: AsyncSession, doc: str, topic: str, question: str
) -> None:
    _, data = await dossier(
        buyer, doc.replace("42,", "43,").replace("11001B0001/00S000", "99999C0003/00T080")
    )
    wid = UUID(data["workspace"]["id"])
    row = await db.get(PropertyWorkspace, wid)
    assert row
    view = await snapshot(db, row.owner_user_id, wid)
    assert any(o.topic == topic and o.source.association == "MISMATCH" for o in view.observations)
    for selected in (
        route(view, question, "en", [], settings).selection,
        select_context(view, question, "en", [], settings, interpretation=([topic], "association")),
        select_context(view, question, "en", [], settings),
    ):
        assert not selected.brief.observations and not selected.sources
        assert prepare(view, selected, question, uuid4(), [], settings) is None


async def test_stale_identity_excludes_matched_grade(
    buyer: AsyncClient, db: AsyncSession, settings: Settings
) -> None:
    _, data = await dossier(buyer, EPC)
    wid = UUID(data["workspace"]["id"])
    row = await db.get(PropertyWorkspace, wid)
    assert row
    view = await snapshot(db, row.owner_user_id, wid)
    assert select_context(view, QUESTION, "en", [], settings).brief.observations
    view.data.property.stale = True
    assert not select_context(view, QUESTION, "en", [], settings).brief.observations


@pytest.mark.parametrize(
    ("heading", "result", "expected"),
    [
        ("Rapport de contrXle de l'installation Klectrique", "non conforme", False),
        ("RAPPORT DE CONTRÔLE\nDE L’INSTALLATION ÉLECTRIQUE", "conforme", True),
        ("Rapport de controle de l'installation\nelectrique", "non conforme", False),
        ("Rapport de contrble de l’installation eLectrique", "conforme", True),
        ("Rapport de contrXle de l'installation Klectrique", "non conf0rme", None),
        ("Rapport de vente de l'installation électrique", "conforme", None),
    ],
)
def test_french_classification_scoped_to_ocr(
    heading: str, result: str, expected: bool | None
) -> None:
    text = heading + "\nRGIE\nAdresse de l'installation: Rue Test 3\nConclusion: " + result
    page = TextPage(number=1, text=text, state=PageTextState.OCR_TEXT)
    pages = PageText(pages=[page])
    kind = classify(pages).predicted_kind
    assert page.text == text
    if expected is None:
        assert kind == AnalysisKind.UNKNOWN
    else:
        assert kind == AnalysisKind.ELECTRICAL_INSPECTION
        assert [f.value for f in extract_fields(pages, kind) if f.key.endswith(".conforming")] == [
            expected
        ]
    if "contrXle" in text:
        page.state = PageTextState.NATIVE_TEXT
        assert classify(pages).predicted_kind == AnalysisKind.UNKNOWN
        page.state = PageTextState.OCR_TEXT
        page.text = text.replace("RGIE", "")
        assert classify(pages).predicted_kind == AnalysisKind.UNKNOWN
