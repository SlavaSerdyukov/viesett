"""M9.1A local simulator, publication, correction and private retrieval checks."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import attest, owner
from tests.test_assistant import Waiting
from tests.test_assistant import chat as chat
from tests.test_document_jobs import enqueue_pdf
from tests.test_document_jobs import queued_client as queued_client
from tests.test_document_jobs import worker as worker
from tests.test_m91_documents import (
    BUNDLE,
    CERT,
    COVER,
    DECISIONS,
    DETAILS,
    OTHER,
    PARCEL,
    REQUEST,
    pages,
)
from viesett.assistant.context import select_context, snapshot
from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentAnalysis, DocumentTextArtifact
from viesett.db.models import EvidenceItem, PropertyDocument
from viesett.demo_documents import text_pdf
from viesett.document_worker import DocumentWorker
from viesett.domain.intelligence import AssociationStatus, PageTextState
from viesett.services.document_sections import ranked_sections, retrieve_sections
from viesett.storage.private import LocalPrivateStorage

CASES = json.loads((Path(__file__).parent / "fixtures" / "assistant-v2.json").read_text())
SAMPLES: dict[str, list[tuple[str, ...]]] = {
    "soil": [(CERT, DETAILS)],
    "bundle": [(BUNDLE, DECISIONS)],
    "different": [(CERT,), (CERT.replace(PARCEL, OTHER).replace("TEST-75", "TEST-76"),)],
    "same": [(CERT,), (CERT.replace("2025", "2026"),)],
    "unmatched": [(CERT.replace(PARCEL, "99999C0003/00T080"), DETAILS)],
    "extract": [(REQUEST,)],
    "empty": [],
    "minimal": [("Bodemattest\nOVAM\nKadastrale gegevens\nCaPaKey: " + PARCEL,)],
    "unidentified": [(COVER,)],
}


@pytest.mark.parametrize(("sample", "question", "claim", "qualification", "action"), CASES)
async def test_grounded_answer(
    chat: SimpleNamespace, sample: str, question: str, claim: str, qualification: str, action: str
) -> None:
    client = chat.client
    await attest(client)
    state = (
        await client.post("/api/v1/dossiers", json={"query": "Teststraat 42, 9000 Gent"})
    ).json()
    base = "/api/v1/workspaces/" + state["workspace"]["id"]
    for document in SAMPLES[sample]:
        result = await client.post(
            base + "/document-intake",
            headers={"content-type": "application/pdf"},
            content=text_pdf(*document),
        )
        assert result.is_success, result.text
        state = result.json()
    root = base + "/assistant/conversations"
    thread = (await client.post(root, json={"language": "en"})).json()
    waiting = Waiting()
    waiting.finish.set()
    chat.app.state.assistant_provider = waiting
    response = await client.post(
        root + "/" + thread["id"] + "/messages", json={"question": question}
    )
    assert response.is_success, response.text
    answer = response.json()["turns"][0]["answer"]
    assert answer["simulated"] and claim in str(answer["claims"]) + answer["summary"]
    assert qualification in str(answer["uncertainties"])
    assert action in str(answer["actions"])
    assert not any(
        term in str(answer).lower()
        for term in (
            "buyer owes",
            "you must pay",
            "proves clean soil",
            "sale is prohibited",
            "eur 9000",
        )
    )
    brief = waiting.seen[0].model_dump_json()
    assert not any(
        v in brief
        for v in (
            PARCEL,
            OTHER,
            "5300.05",
            "21000.00",
            "2025-02-16",
            "OBO-907",
            "2025-04-02",
            "Teststraat",
            "TEST-75",
        )
    )
    documents = {d["id"]: d for d in state["documents"]}
    for item in answer["claims"]:
        source = item["source"]
        if item["authority"] == "OFFICIAL":
            assert not source["document_id"] and "Vlaanderen" in source["attribution"]
            continue
        assert item["authority"] == "DOCUMENTED"
        doc = documents[source["document_id"]]
        assert source["association"] == doc["association"]
        assert any(
            e["authority"] == "DOCUMENTED"
            and any(
                t["document_id"] == doc["id"] and t["page"] == source["page"] for t in e["sources"]
            )
            for e in state["evidence"]
        )
        if (
            "no conclusive clearance" in item["text"]
            or "investigation is documented" in item["text"]
        ):
            assert source["page"] == 2
        if sample == "unmatched":
            assert source["association"] == "MISMATCH"
    if sample in {"different", "same"}:
        assert len({c["source"]["document_id"] for c in answer["claims"]}) == 2
        assert all(c["source"]["page"] == 1 for c in answer["claims"])
    if "works" in question:
        assert "approved" in str(answer["claims"]) and "8400.00" in str(answer["claims"])
        assert all(c["source"]["page"] == 2 for c in answer["claims"])
    if sample == "extract":
        assert not any(
            r["kind"] == "SOIL_CERTIFICATE" and r["presence"] == "PRESENT"
            for r in state["requirements"]
        )
    if sample == "minimal":
        assert (
            next(r for r in state["requirements"] if r["kind"] == "SOIL_CERTIFICATE")["presence"]
            == "UNUSABLE"
        )


async def test_queued_correction_publishes_only_current_generation(
    queued_client: AsyncClient,
    worker: DocumentWorker,
    db: AsyncSession,
    settings: Settings,
    other_client: AsyncClient,
) -> None:
    client = queued_client
    content = text_pdf(BUNDLE.split("\n", 1)[1], DECISIONS)
    wid, did = await enqueue_pdf(client, content)
    base = f"/api/v1/workspaces/{wid}/documents/{did}"
    path = base + "/analyze"
    assert await worker.run_once()
    initial = (await client.post(path, json={})).json()
    assert initial["effective_classification"] == "UNKNOWN" and not initial["evidence_ids"]
    uid = await owner(client)
    before = await snapshot(db, uid, UUID(wid))
    await db.commit()
    body = {"manual_kind": "SYNDIC_INFORMATION"}
    assert (await other_client.post(path, json=body)).status_code == 404
    assert (await client.post(path, json=body)).status_code == 202
    assert await worker.run_once()
    cached = await client.post(path, json=body)
    assert cached.status_code == 200
    corrected = cached.json()
    assert corrected["automated_classification"]["predicted_kind"] == "UNKNOWN"
    assert (
        corrected["manual_classification"]
        == corrected["effective_classification"]
        == "SYNDIC_INFORMATION"
    )
    assert corrected["parser_version"] == "syndic:2.0.0" and corrected["correction_recorded"]
    assert corrected["field_coverage"]["document.co.working_capital"] == "EXTRACTED"
    assert (await client.post(path, json=body)).json()["id"] == corrected["id"]
    assert not await worker.run_once()
    view = await snapshot(db, uid, UUID(wid))
    assert view.revision != before.revision
    assert any(o.field == "co.reserve_capital" and o.value == "21000.00" for o in view.observations)
    assert (
        "21000.00"
        not in select_context(view, "Reservekapitaal?", "nl", [], settings).brief.model_dump_json()
    )
    rows = list(
        await db.scalars(
            select(EvidenceItem).where(
                EvidenceItem.document_id == UUID(did), EvidenceItem.superseded_at.is_(None)
            )
        )
    )
    assert {str(e.id) for e in rows} == set(corrected["evidence_ids"])
    assert len(rows) == len(corrected["fields"])
    assert all(e.authority == "DOCUMENTED" for e in rows)
    storage = LocalPrivateStorage(settings.storage_root)
    assert not await retrieve_sections(
        db, uid, UUID(wid), UUID(did), "agendapunt", settings, storage
    )
    config = settings.model_copy(update={"max_upload_bytes": 100_000})
    hits = await retrieve_sections(db, uid, UUID(wid), UUID(did), "agendapunt", config, storage)
    assert len(hits) == 1 and hits[0].page == 2 and hits[0].heading == "works"
    assert hits[0].generation == 2 and str(hits[0].analysis_id) == corrected["id"]
    assert "Agendapunt" in hits[0].text and "Agendapunt" not in repr(hits)
    await db.commit()
    assert (await client.post(path, json={"manual_kind": "UNKNOWN"})).status_code == 202
    assert not await retrieve_sections(db, uid, UUID(wid), UUID(did), "agendapunt", config, storage)
    pending = await snapshot(db, uid, UUID(wid))
    assert not any(o.topic == "co" for o in pending.observations)
    await db.commit()
    assert await worker.run_once()
    final = await snapshot(db, uid, UUID(wid))
    assert final.revision != view.revision and not any(o.topic == "co" for o in final.observations)
    assert not await db.scalar(
        select(EvidenceItem.id).where(
            EvidenceItem.document_id == UUID(did), EvidenceItem.superseded_at.is_(None)
        )
    )
    await db.commit()


async def test_private_artifact_integrity_ownership_replacement_and_deletion(
    chat: SimpleNamespace, db: AsyncSession, settings: Settings
) -> None:
    client = chat.client
    await attest(client)
    uid = await owner(client)
    wid = UUID(chat.base.rsplit("/", 1)[1])
    storage = LocalPrivateStorage(settings.storage_root)

    async def intake(data: bytes) -> UUID:
        r = await client.post(
            chat.base + "/document-intake",
            content=data,
            headers={"content-type": "application/pdf"},
        )
        assert r.is_success
        return UUID(r.json()["documents"][0]["id"])

    did = await intake(text_pdf(CERT, DETAILS))
    args = (wid, did, "bodemonderzoek", settings, storage)
    with pytest.raises(HTTPException) as denied:
        await retrieve_sections(db, uuid4(), *args)
    assert denied.value.status_code == 404
    with pytest.raises(ValueError):
        await retrieve_sections(db, uid, wid, did, "a" * 161, settings, storage)
    hits = await retrieve_sections(db, uid, *args)
    assert hits[0].page == 2 and hits[0].reading.state == "NATIVE_TEXT"
    assert hits[0].association == "UNVERIFIED" and hits[0].generation == 1
    artifact = await db.scalar(
        select(DocumentTextArtifact).where(DocumentTextArtifact.document_id == did)
    )
    assert artifact
    key = artifact.storage_key
    original = storage.read(key)
    run = await db.get(DocumentAnalysis, artifact.analysis_id)
    assert run
    version = run.parser_version
    run.parser_version = "soil:1.0.0"
    await db.flush()
    assert not await retrieve_sections(db, uid, *args)
    run.parser_version = version
    await db.flush()
    (settings.storage_root / key).write_bytes(original + b" ")
    assert not await retrieve_sections(db, uid, *args)
    (settings.storage_root / key).write_bytes(original)
    await db.commit()
    newer = await intake(text_pdf(CERT.replace("2025", "2026")))
    await db.execute(
        update(PropertyDocument)
        .where(PropertyDocument.id == newer)
        .values(supersedes_document_id=did)
    )
    await db.commit()
    assert not await retrieve_sections(db, uid, *args)
    view = await snapshot(db, uid, wid)
    assert not any(o.source.document_id == did for o in view.observations)
    compare = select_context(
        view, "Do the soil certificates have the same parcel?", "en", [], settings
    )
    assert "soil.comparison_unknown" in compare.brief.gaps
    await db.commit()
    assert (await client.delete(chat.base + "/documents/" + str(did))).status_code == 204
    with pytest.raises(HTTPException):
        await retrieve_sections(db, uid, *args)


async def test_quarantined_never_enters_retrieval_or_correction(
    chat: SimpleNamespace,
    db: AsyncSession,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = chat.client
    await attest(client)
    r = await client.post(
        chat.base + "/document-intake",
        content=text_pdf(CERT + "\npassport"),
        headers={"content-type": "application/pdf"},
    )
    assert r.is_success
    doc = r.json()["documents"][0]
    assert not doc["can_view"] and "isolated" in str(doc["summary"])
    did = UUID(doc["id"])
    wid = UUID(chat.base.rsplit("/", 1)[1])
    result = await client.post(
        chat.base + "/documents/" + str(did) + "/analyze", json={"manual_kind": "SOIL_CERTIFICATE"}
    )
    assert result.status_code == 409

    def forbidden(*args: Any) -> bytes:
        raise AssertionError("Quarantine bytes accessed")

    monkeypatch.setattr(LocalPrivateStorage, "read_bounded", forbidden)
    uid = await owner(client)
    with pytest.raises(HTTPException):
        await retrieve_sections(
            db, uid, wid, did, "bodem", settings, LocalPrivateStorage(settings.storage_root)
        )
    assert not (await snapshot(db, uid, wid)).observations
    assert not await db.scalar(
        select(DocumentAnalysis.id).where(DocumentAnalysis.document_id == did)
    )


def test_ranked_sections_are_transient_bounded_and_page_aware() -> None:
    data = pages(*(["Bodemkwaliteit\n" + "untrusted " * 95] * 6))
    data.pages[1].state = PageTextState.OCR_TEXT
    data.pages[1].ocr_attempted = True
    run = DocumentAnalysis(
        id=uuid4(),
        generation=7,
        page_readability=[p.model_dump(mode="json") for p in data.readings()],
    )
    args = (uuid4(), run, AssociationStatus.POSSIBLE_MATCH)
    assert ranked_sections(data, "", *args) == []
    hits = ranked_sections(data, "untrusted", *args)
    assert len(hits) == 3 and hits[1].reading.ocr_attempted
    assert all(h.heading == "soil" and len(h.text) <= 520 for h in hits)
    assert all("untrusted" not in repr(h) for h in hits)


async def test_correction_cannot_turn_a_map_into_a_certificate(
    queued_client: AsyncClient,
    worker: DocumentWorker,
    db: AsyncSession,
) -> None:
    wid, did = await enqueue_pdf(queued_client, text_pdf(REQUEST))
    assert await worker.run_once()
    url = f"/api/v1/workspaces/{wid}/documents/{did}/analyze"
    choice = {"manual_kind": "SOIL_CERTIFICATE"}
    assert (await queued_client.post(url, json=choice)).status_code == 202
    assert await worker.run_once()
    current = (await queued_client.post(url, json=choice)).json()
    assert current["manual_classification"] == "SOIL_CERTIFICATE"
    assert current["effective_classification"] == "PROPERTY_INFORMATION"
    assert current["field_coverage"]["document.information.map_verdict"] == "UNSUPPORTED"
    uid = await owner(queued_client)
    view = await snapshot(db, uid, UUID(wid))
    assert "conflicts" in str(view.data.documents[0].summary)
    assert (
        next(r for r in view.data.requirements if r.kind == "SOIL_CERTIFICATE").presence
        == "MISSING"
    )
    assert {o.field for o in view.observations if o.source.document_id} == {
        "information.report_type",
        "information.parcel.capakey",
        "information.request_date",
    }
    assert all(
        o.authority == "DOCUMENTED" and o.source.page == 1
        for o in view.observations
        if o.source.document_id
    )


async def test_partial_scope_and_duplicate_documents_do_not_clear_a_parcel(
    chat: SimpleNamespace,
    db: AsyncSession,
    settings: Settings,
) -> None:
    client = chat.client
    await attest(client)
    state = (
        await client.post("/api/v1/dossiers", json={"query": "Teststraat 42, 9000 Gent"})
    ).json()
    wid = UUID(state["workspace"]["id"])
    url = f"/api/v1/workspaces/{wid}/document-intake"
    for data in [text_pdf(CERT, DETAILS), text_pdf(CERT.replace("2025", "2026"), DETAILS)]:
        response = await client.post(url, headers={"content-type": "application/pdf"}, content=data)
        assert response.is_success
        soil = next(r for r in response.json()["requirements"] if r["kind"] == "SOIL_CERTIFICATE")
        assert soil["presence"] == "UNUSABLE"
    view = await snapshot(db, await owner(client), wid)
    config = settings.model_copy(update={"assistant_evidence_limit": 1})
    limited = select_context(
        view, "Gaan de bodemattesten over hetzelfde perceel?", "nl", [], config
    )
    assert "soil.comparison_unknown" in limited.brief.gaps
    assert "general.truncated" in limited.brief.gaps and "soil.same" not in limited.brief.gaps
    assert PARCEL not in limited.brief.model_dump_json()
    dates = select_context(view, "Datum bodemattesten?", "nl", [], settings)
    assert {text[1] for text in dates.local.values() if text[1].startswith("Datum attest")} == {
        "Datum attest: 2025-02-16",
        "Datum attest: 2026-02-16",
    }
