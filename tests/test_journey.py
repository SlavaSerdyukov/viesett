"""Fictional purchase workflow. No provider or third-party calls."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import attest, workspace
from tests.test_m91_documents import REQUEST
from viesett.api.app import create_app
from viesett.assistant.journey import workflow_intent
from viesett.core.config import Settings
from viesett.db.journey import BuyerWorkflow
from viesett.db.models import PropertyWorkspace
from viesett.demo_documents import SOIL, text_pdf
from viesett.domain.product import DossierSnapshotResponse
from viesett.domain.types import WorkspaceStatus
from viesett.domain.workflow import Edits, TrackTask
from viesett.services.auth import provision_account
from viesett.services.journey import Board
from viesett.services.journey_actions import question_origin, suggestions


@pytest.fixture
async def buyer(settings: Settings, db: AsyncSession) -> AsyncIterator[AsyncClient]:
    _, token = await provision_account(db)
    app = create_app(
        settings.model_copy(
            update=dict(
                demo_mode=True,
                assistant_provider="deterministic",
                max_upload_bytes=128 * 1024,
                max_request_bytes=132 * 1024,
                source_min_interval=0,
            )
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
        headers={"Authorization": "Bearer " + token},
    ) as c:
        await attest(c)
        yield c
    await app.state.runtime.sources.aclose()
    await app.state.engine.dispose()


@pytest.fixture
async def sample(buyer: AsyncClient) -> tuple[str, dict[str, Any]]:
    response = await buyer.post("/api/v1/development/demo-dossier")
    assert response.status_code == 201
    d = response.json()
    return "/api/v1/workspaces/" + d["workspace"]["id"], d


def action(j: dict[str, Any], origin: str) -> dict[str, Any]:
    return next(x for x in j["actions"] if x["origin"] == origin)


async def update(
    c: AsyncClient, path: str, j: dict[str, Any], expected: int = 200, **body: object
) -> dict[str, Any]:
    r = await c.post(path + "/journey", json={"revision": j["revision"], **body})
    assert r.status_code == expected, r.text[:200]
    return cast(dict[str, Any], r.json())


async def read(c: AsyncClient, path: str) -> dict[str, Any]:
    r = await c.get(path + "/journey")
    assert r.status_code == 200
    assert "no-store" in r.headers["cache-control"]
    return cast(dict[str, Any], r.json())


async def test_demo_and_clarification_are_private_and_not_facts(
    buyer: AsyncClient, sample: tuple[str, dict[str, Any]], caplog: pytest.LogCaptureFixture
) -> None:
    path, d = sample
    j = await read(buyer, path)
    assert d["is_demo"] and d["evaluation_date"] == "2026-11-12"
    assert j == await read(buyer, path)
    assert len({a["key"] for a in j["actions"]}) == len(j["actions"])
    assert action(j, "FL_SOIL_REQUIRED")["status"] == "AWAITING"
    assert action(j, "buyer")["completed_at"]
    assert action(j, "DOCUMENT_PROPERTY_ASSOCIATION")["recipient"] == "AGENT"
    assert action(j, "question:electrical-transfer")["recipient"] == "NOTARY"
    q = action(j, "question:electrical-works")
    assert q["finding_ids"] and q["sources"][0]["page"] == 1 and q["request_nl"]
    note = "PrivateCanary says everything complies now"
    for status in ("REQUESTED", "AWAITING", "COMPLETED"):
        j = await update(
            buyer,
            path,
            j,
            operation="track",
            key=q["key"],
            status=status,
            note=note,
            target_date="2027-02-01",
        )
    done = action(j, q["origin"])
    assert done["completed_at"] and done["note"] == note and done["target_date"] == "2027-02-01"
    await update(buyer, path, j, 422, operation="track", key=q["key"], status="REQUESTED")
    await update(buyer, path, j, 422, operation="remove", key=q["key"])
    printout = await buyer.get(path + "/journey/handoff")
    assert note not in printout.text and "Visit the property" not in printout.text
    assert any(a["status"] == "COMPLETED" and a["key"] == q["key"] for a in printout.json())
    fresh = await buyer.get(path + "/dossier")
    assert note not in fresh.text
    assert fresh.json()["findings"] == d["findings"]
    assert fresh.json()["evidence"] == d["evidence"]
    assert all(
        k not in fresh.text.casefold()
        for k in ("safe to buy", "safe to make an offer", "legal readiness score")
    )
    assert note not in caplog.text
    j = await update(
        buyer, path, j, operation="track", key=q["key"], status="OPEN", note="", target_date=None
    )
    assert not action(j, q["origin"])["completed_at"]
    assert j["history"][0]["archived"] == "REOPENED"
    assert (
        await buyer.delete(path + "/documents/" + q["sources"][0]["document_id"])
    ).status_code == 204
    assert note not in (await buyer.get("/api/v1/me/export")).text
    assert all(a["key"] != q["key"] for a in (await read(buyer, path))["actions"])


async def test_receipt_is_not_coverage(
    buyer: AsyncClient, sample: tuple[str, dict[str, Any]]
) -> None:
    path, d = sample
    j = await read(buyer, path)
    request = action(j, "FL_SOIL_REQUIRED")
    assert "bodemattest" in request["request_nl"]
    assert request["finding_ids"] and request["question_key"] == "soil-certificate"
    assert {s["kind"] for s in request["sources"]} == {"RULE_AUTHORITY"}
    assert any(s["provider"] == "OVAM" for s in request["sources"])
    for s in ("REQUESTED", "AWAITING", "COMPLETED"):
        j = await update(buyer, path, j, operation="track", key=request["key"], status=s)
    assert (await buyer.get(path + "/dossier")).json()["completeness"] == d["completeness"]
    for body, kind, presence in [
        (REQUEST, "PROPERTY_INFORMATION", "MISSING"),
        (SOIL, "SOIL_CERTIFICATE", "PRESENT"),
    ]:
        result = await buyer.post(
            path + "/document-intake",
            headers={"Content-Type": "application/pdf", "X-Filename": "Report.pdf"},
            content=text_pdf(body),
        )
        assert result.status_code == 200, result.text[:150]
        now = result.json()
        assert now["documents"][0]["kind"] == kind
        assert (
            next(r for r in now["requirements"] if r["kind"] == "SOIL_CERTIFICATE")["presence"]
            == presence
        )
        j = await read(buyer, path)
        if body == REQUEST:
            assert action(j, "FL_SOIL_REQUIRED")["key"] == request["key"]
        else:
            assert all(a["key"] != request["key"] for a in j["actions"])
            assert any(a["origin"] == "FL_SOIL_REQUIRED" for a in j["history"])
            assert (
                await buyer.delete(path + "/documents/" + now["documents"][0]["id"])
            ).status_code == 204
            again = action(await read(buyer, path), "FL_SOIL_REQUIRED")
            assert again["status"] == "OPEN" and again["key"] == request["key"]


async def test_changed_facts_and_reanalysis(
    buyer: AsyncClient, sample: tuple[str, dict[str, Any]]
) -> None:
    path, d = sample
    j = await read(buyer, path)
    q = action(j, "question:electrical-works")
    j = await update(buyer, path, j, operation="track", key=q["key"], status="COMPLETED")
    url = path + "/documents/" + q["sources"][0]["document_id"] + "/analyze"
    assert (await buyer.post(url, json={"manual_kind": "ELECTRICAL_INSPECTION"})).status_code == 200
    assert action(await read(buyer, path), q["origin"])["status"] == "COMPLETED"
    assert (await buyer.post(url, json={"manual_kind": "UNKNOWN"})).status_code == 200
    changed = await read(buyer, path)
    assert all(a["key"] != q["key"] for a in changed["actions"])
    assert any(
        h["origin"] == q["origin"] and h["archived"] == "INACTIVE" for h in changed["history"]
    )
    assert (await buyer.post(url, json={"manual_kind": "ELECTRICAL_INSPECTION"})).status_code == 200
    returned = action(await read(buyer, path), q["origin"])
    assert returned["status"] == "OPEN" and returned["changed"] and not returned["completed_at"]
    await update(buyer, path, j, 409, operation="track", key=q["key"], status="OPEN")


@pytest.mark.parametrize(
    "change", ["identity", "material", "severity", "association", "superseded"]
)
async def test_material_basis_cannot_reuse_buyer_completion(
    sample: tuple[str, dict[str, Any]], change: str
) -> None:
    _, raw = sample
    data = DossierSnapshotResponse.model_validate(raw)
    doc = next(d for d in data.documents if d.kind == "ELECTRICAL_INSPECTION")
    signatures = {doc.id: "first"}

    def make(edits: Edits, old: set[UUID]) -> Board:
        return Board(data, None, edits, suggestions(data, signatures, old), "a" * 64)

    model = make(Edits(), set())
    a = next(x for x in model.view().actions if x.question_key == "electrical-works")
    model.apply(
        TrackTask(revision=model.revision, operation="track", key=a.key, status="COMPLETED")
    )
    if change == "identity":
        data.property.unit_id = "new-unit"
    if change == "material":
        signatures[doc.id] = "changed"
    if change == "severity":
        next(f for f in data.findings if f.id in a.finding_ids).explanation = "Changed conclusion"
    if change == "association":
        signatures[doc.id] = "MISMATCH"
    current = make(model.edits, {doc.id} if change == "superseded" else set())
    assert current.reconcile()
    view = current.view()
    assert any(h.status == "COMPLETED" for h in view.history)
    assert all(t.status == "OPEN" for t in view.actions)


async def test_owner_concurrency_export_and_erasure(
    client: AsyncClient, other_client: AsyncClient, db: AsyncSession
) -> None:
    root = "/api/v1/workspaces/"
    wid = await workspace(client)
    path = root + wid
    second = root + await workspace(client)
    j = await read(client, path)
    assert j["focus"] == "DISCOVERY"
    assert (await other_client.get(path + "/journey")).status_code == 404
    assert (await other_client.get(path + "/journey/handoff")).status_code == 404
    await update(other_client, path, j, 404, operation="decide", decision="PAUSED")
    payload = {
        "revision": j["revision"],
        "operation": "create",
        "stage": "REVIEW",
        "title": "Get an estimate",
        "note": "my private note",
    }
    responses = await asyncio.gather(
        *(client.post(path + "/journey", json=payload) for _ in range(2))
    )
    assert sorted(x.status_code for x in responses) == [200, 409]
    j = await read(client, path)
    own = action(j, "buyer")
    assert own["key"].startswith("own_")
    await update(client, path, j, 409, operation="create", stage="REVIEW", title="get  AN estimate")
    for key in (own["key"], j["actions"][0]["key"], "sys_" + uuid4().hex):
        await update(
            client,
            second,
            await read(client, second),
            404,
            operation="track",
            key=key,
            status="OPEN",
        )
    await update(client, path, j, 422, operation="track", key=own["key"], status="AWAITING")
    for state in ("IN_PROGRESS", "COMPLETED", "OPEN", "DISMISSED"):
        j = await update(client, path, j, operation="track", key=own["key"], status=state)
    for decision in ("PAUSED", "STOPPED", "REVIEWING", None):
        j = await update(client, path, j, operation="decide", decision=decision)
        assert j["decision"] == decision
    export = (await client.get("/api/v1/me/export")).json()["buyer_workflows"]
    assert export[0]["workspace_id"] == wid and "my private note" in str(export)
    assert (await other_client.get("/api/v1/me/export")).json()["buyer_workflows"] == []
    j = await update(client, path, j, operation="remove", key=own["key"])
    assert "my private note" not in str(j)
    assert (await client.delete(path)).status_code == 204
    assert await db.get(BuyerWorkflow, UUID(wid), populate_existing=True) is None
    await update(client, second, await read(client, second), operation="decide", decision="STOPPED")
    assert (await client.delete("/api/v1/me")).status_code == 204
    assert await db.scalar(select(BuyerWorkflow)) is None


@pytest.mark.parametrize(
    "extra",
    [
        {"title": "  "},
        {"title": "x" * 141},
        {"stage": "BINDING_OFFER"},
        {"note": "x" * 601},
        {"source_id": str(uuid4())},
        {"status": "OFFICIAL"},
        {"target_date": "2026-02-29"},
        {"recipient": "bank"},
        {"target_date": 0},
        {"target_date": "2026-03-01T00:00:00Z"},
    ],
)
async def test_reject_unsafe_edits(client: AsyncClient, extra: dict[str, Any]) -> None:
    path = "/api/v1/workspaces/" + await workspace(client)
    req = {"operation": "create", "title": "Review", "stage": "REVIEW", **extra}
    await update(client, path, await read(client, path), 422, **req)


async def test_purchase_intent_synchronizes(buyer: AsyncClient) -> None:
    d = (await buyer.post("/api/v1/dossiers", json={"query": "Teststraat 42, 9000 Gent"})).json()
    path = "/api/v1/workspaces/" + d["workspace"]["id"]
    j = await read(buyer, path)
    assert action(j, "PURCHASE_INTENT")
    for choice in ("PURCHASE", "OTHER", "NOT_SURE"):
        res = await buyer.post(path + "/context/PURCHASE_INTENT", json={"value": choice})
        assert res.status_code == 200
        j = await read(buyer, path)
        assert j["intent"] == choice
        for r in res.json()["requirements"]:
            if r["applicability"] != "REQUIRED":
                assert all(a["origin"] != r["rule"]["code"] for a in j["actions"])
    assert (await buyer.delete(path + "/context/PURCHASE_INTENT")).status_code == 200
    assert action(await read(buyer, path), "PURCHASE_INTENT")


async def test_assistant_reads_tracking_locally(
    buyer: AsyncClient, sample: tuple[str, dict[str, Any]]
) -> None:
    path, d = sample
    chat = path + "/assistant/conversations"
    cid = (await buyer.post(chat, json={})).json()["id"]
    route = chat + "/" + cid
    j = await read(buyer, path)
    q = action(j, "question:electrical-works")
    j = await update(
        buyer, path, j, operation="track", key=q["key"], status="AWAITING", note="MyPrivateCanary"
    )
    previous = await buyer.post(route + "/messages", json={"question": "What is the EPC label?"})
    assert (
        previous.status_code == 200 and previous.json()["turns"][0]["answer"]["origin"] == "local"
    )
    for text, term in [
        ("What should I do next?", "Next steps"),
        ("Which documents am I still waiting for?", "soil certificate"),
        ("What issues have I not investigated yet?", "electrical"),
        ("What should I ask the seller?", "infringements"),
        ("What information should I prepare for the notary?", "inspection"),
        ("Which requested actions have already been completed?", "Personal actions"),
    ]:
        r = await buyer.post(route + "/messages", json={"question": text})
        assert r.status_code == 200, r.text[:120]
        answer = r.json()["turns"][-1]["answer"]
        assert answer["origin"] == "journey" and not answer["claims"]
        assert term in str(answer) and "MyPrivateCanary" not in str(answer)
        if "seller" in text:
            assert answer["journey_sources"]
    assert j == await read(buyer, path)
    await update(buyer, path, j, operation="track", key=q["key"], status="COMPLETED")
    turns = (await buyer.get(route)).json()["turns"]
    assert not turns[0]["stale"] and all(t["stale"] for t in turns[1:])


@pytest.mark.parametrize(
    "question",
    [
        "Wat is mijn volgende stap?",
        "Welke acties heb ik al afgerond?",
        "Op welke documenten wacht ik nog?",
        "Wat moet ik de verkoper vragen?",
        "Wat moet ik voorbereiden voor de notaris?",
        "Welke punten staan nog open?",
    ],
)
def test_nl_tracking(question: str) -> None:
    assert workflow_intent(question)


@pytest.mark.parametrize("code", ["CO_GOVERNANCE_RESTRICTION", "CO_CAPITAL_CALL_RESPONSIBILITY"])
def test_tracking_survives_regenerated_question_reference(code: str) -> None:
    from viesett.domain.product import CitationResponse, QuestionResponse

    q = QuestionResponse(
        key=f"{code}:[{uuid4()}]",
        target_role="NOTARY",
        question_text="Review",
        reason="Check the original",
        sources=[CitationResponse(kind="DOCUMENT", label="Report", document_id=uuid4(), page=1)],
    )
    first = question_origin(q)
    q.key = f"{code}:[{uuid4()}]"
    assert first == question_origin(q)
    q.sources[0].page = 2
    assert first != question_origin(q)


async def test_archived_workspace_is_read_only(client: AsyncClient, db: AsyncSession) -> None:
    wid = await workspace(client)
    path = "/api/v1/workspaces/" + wid
    row = await db.get(PropertyWorkspace, UUID(wid))
    assert row
    row.status = WorkspaceStatus.ARCHIVED
    await db.commit()
    await update(
        client,
        path,
        await read(client, path),
        409,
        operation="create",
        title="Archive",
        stage="REVIEW",
    )


async def test_worker_pause_and_unchanged_recovery(sample: tuple[str, dict[str, Any]]) -> None:
    data = DossierSnapshotResponse.model_validate(sample[1])
    doc = next(d for d in data.documents if d.kind == "ELECTRICAL_INSPECTION")
    edits = Edits()

    def project(fingerprint: str) -> Board:
        return Board(data, None, edits, suggestions(data, {doc.id: fingerprint}, set()), "a" * 64)

    model = project("stable")
    task = next(a for a in model.view().actions if a.question_key == "electrical-works")
    change = TrackTask(
        revision=model.revision, operation="track", key=task.key, status="COMPLETED", note="checked"
    )
    model.apply(change)
    old_status = doc.status
    doc.status = "READING"
    working = project("intermediate")
    assert not working.reconcile()
    item = next(a for a in working.view().actions if a.key == task.key)
    assert not item.options and not item.completed_at and not item.note
    with pytest.raises(HTTPException) as exc:
        working.apply(change)
    assert exc.value.status_code == 409
    doc.status = old_status
    data.property.stale = True
    again = project("stable")
    assert not again.reconcile()
    recovered = next(a for a in again.view().actions if a.key == task.key)
    assert recovered.status == "COMPLETED" and recovered.note == "checked"
    assert any(a.kind == "IDENTITY" for a in again.view().actions)
    final = project("corrected")
    assert final.reconcile()
    assert final.view().history[0].note == "checked"
    assert next(a for a in final.view().actions if a.key == task.key).status == "OPEN"


async def test_personal_limits_and_latest_retirement(sample: tuple[str, dict[str, Any]]) -> None:
    from viesett.domain.workflow import CreateTask
    from viesett.services.journey import MAX_HISTORY, MAX_PERSONAL

    data = DossierSnapshotResponse.model_validate(sample[1])
    model = Board(data, None, Edits(), suggestions(data, {}, set()), "f" * 64)
    for i in range(MAX_PERSONAL):
        model.apply(
            CreateTask(
                operation="create", revision=model.revision, stage="DISCOVERY", title=f"Visit {i}"
            )
        )
    with pytest.raises(HTTPException) as exc:
        model.apply(
            CreateTask(
                operation="create", revision=model.revision, stage="REVIEW", title="Another task"
            )
        )
    assert exc.value.status_code == 409
    task = next(a for a in model.view().actions if a.origin == "FL_SOIL_REQUIRED")
    model.apply(
        TrackTask(
            revision=model.revision,
            operation="track",
            key=task.key,
            status="COMPLETED",
            note="Latest",
        )
    )
    model.edits.records.extend(
        [
            model.edits.records[0].model_copy(update={"archived": "REOPENED", "note": "Earlier"})
            for _ in range(MAX_HISTORY)
        ]
    )
    del model.generated[task.key]
    assert model.reconcile()
    assert len(model.view().history) == MAX_HISTORY
    assert model.view().history[0].note == "Latest"
