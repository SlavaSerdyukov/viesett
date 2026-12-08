import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tests.document_fixtures import EPC, text_pdf
from tests.helpers import attest, workspace
from tests.official_fixtures import OfficialFixtureService
from tests.test_property_resolution import resolve
from viesett.api.app import create_app
from viesett.core.config import Settings
from viesett.db.intelligence_models import (
    DocumentAnalysis,
    DocumentProcessingJob,
    DocumentTextArtifact,
)
from viesett.db.models import EvidenceItem, PropertyDocument, utcnow
from viesett.db.session import create_engine
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_worker import DocumentWorker
from viesett.domain.intelligence import PageText
from viesett.domain.jobs import JobStatus
from viesett.services.auth import provision_account
from viesett.services.document_analysis import read_source
from viesett.storage.private import LocalPrivateStorage, PrivateObjectStorage


@pytest.fixture
async def queued_client(
    settings: Settings, db: AsyncSession, official_service: OfficialFixtureService
) -> AsyncIterator[AsyncClient]:
    _, token = await provision_account(db)
    config = settings.model_copy(
        update={
            "document_background_processing": True,
            "max_upload_bytes": 100_000,
            "max_request_bytes": 101_000,
            "source_min_interval": 0,
        }
    )
    app = create_app(config, source_transport=httpx.MockTransport(official_service.handler))
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        yield client
    await app.state.runtime.sources.aclose()
    await app.state.engine.dispose()


@pytest.fixture
async def worker(settings: Settings) -> AsyncIterator[DocumentWorker]:
    config = settings.model_copy(update={"max_upload_bytes": 100_000})
    engine = create_engine(config)
    yield DocumentWorker(engine, config, LocalPrivateStorage(config.storage_root))
    await engine.dispose()


async def enqueue_pdf(client: AsyncClient, content: bytes | None = None) -> tuple[str, str]:
    wid = await workspace(client)
    await attest(client)
    await resolve(client, wid)
    response = await client.post(
        f"/api/v1/workspaces/{wid}/document-intake",
        content=text_pdf(EPC) if content is None else content,
        headers={"Content-Type": "application/pdf", "X-Filename": "synthetic.pdf"},
    )
    assert response.status_code == 200, response.text
    row = response.json()["documents"][0]
    assert row["job_status"] == "QUEUED" and row["analysis_id"] is None
    return wid, row["id"]


async def change_job(db: AsyncSession, document: str, **values: object) -> None:
    await db.execute(
        update(DocumentProcessingJob)
        .where(DocumentProcessingJob.document_id == UUID(document))
        .values(**values)
    )
    await db.commit()


async def job_state(db: AsyncSession, document: str) -> tuple[JobStatus, int]:
    row = (
        await db.execute(
            select(DocumentProcessingJob.status, DocumentProcessingJob.attempt_count).where(
                DocumentProcessingJob.document_id == UUID(document)
            )
        )
    ).one()
    return row[0], row[1]


async def test_job_is_visible_durable_and_idempotent(
    queued_client: AsyncClient,
    other_client: AsyncClient,
    worker: DocumentWorker,
    db: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wid, did = await enqueue_pdf(queued_client)
    path = f"/api/v1/workspaces/{wid}/documents/{did}/analyze"
    first = await queued_client.post(path, json={})
    second = await queued_client.post(path, json={})
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    assert (await other_client.post(path, json={})).status_code == 404
    assert (
        await queued_client.post(path, json={"manual_kind": "SOIL_CERTIFICATE"})
    ).status_code == 409

    reading, finish = asyncio.Event(), asyncio.Event()

    async def hold(
        doc: PropertyDocument, settings: Settings, storage: PrivateObjectStorage
    ) -> PageText:
        reading.set()
        await finish.wait()
        return await read_source(doc, settings, storage)

    monkeypatch.setattr("viesett.document_worker.read_source", hold)
    run = asyncio.create_task(worker.run_once())
    try:
        await asyncio.wait_for(reading.wait(), 4)
        response = await asyncio.wait_for(queued_client.get(f"/api/v1/workspaces/{wid}/dossier"), 4)
        doc = response.json()["documents"][0]
        assert doc["status"] == "READING" and doc["processing_started_at"] and not doc["can_retry"]
        await change_job(db, did, heartbeat_at=utcnow() - timedelta(minutes=2))
        assert not await worker.run_once()  # The live advisory lock still protects the claim.
        assert (await worker.health())["stale_running"] == 1
    finally:
        finish.set()
        await asyncio.wait_for(run, 6)
    completed = (await queued_client.get(f"/api/v1/workspaces/{wid}/dossier")).json()["documents"][
        0
    ]
    assert completed["job_status"] == "SUCCEEDED" and completed["extraction_quality"] == "COMPLETE"
    assert (await queued_client.post(path, json={})).json()["id"] == completed["analysis_id"]
    assert await job_state(db, did) == (JobStatus.SUCCEEDED, 1)
    assert await db.scalar(select(func.count()).select_from(DocumentAnalysis)) == 1
    assert await db.scalar(select(func.count()).select_from(DocumentTextArtifact)) == 1


async def test_claim_skips_locked_rows_and_fk_rejects_cross_workspace(
    queued_client: AsyncClient, worker: DocumentWorker, db: AsyncSession
) -> None:
    first_wid, first_doc = await enqueue_pdf(queued_client)
    _, second_doc = await enqueue_pdf(queued_client)
    first = await db.scalar(
        select(DocumentProcessingJob)
        .where(DocumentProcessingJob.document_id == UUID(first_doc))
        .with_for_update()
    )
    assert first
    assert await worker.run_once()
    assert await job_state(db, second_doc) == (JobStatus.SUCCEEDED, 1)
    await db.rollback()
    assert await worker.run_once()
    assert await job_state(db, first_doc) == (JobStatus.SUCCEEDED, 1)
    with pytest.raises(IntegrityError):
        await change_job(db, second_doc, workspace_id=UUID(first_wid))
    await db.rollback()


@pytest.mark.parametrize("retry", [True, False])
async def test_worker_retries_only_transient_read_failures(
    queued_client: AsyncClient,
    worker: DocumentWorker,
    db: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    retry: bool,
) -> None:
    _, did = await enqueue_pdf(queued_client)
    code = "private_storage_unavailable" if retry else "malformed_pdf"

    async def fail() -> PageText:
        raise ExtractionFailure(code, retry=retry)

    async def read(
        _doc: PropertyDocument, _settings: Settings, _storage: PrivateObjectStorage
    ) -> PageText:
        return await fail()

    monkeypatch.setattr("viesett.document_worker.read_source", read)
    if retry:
        for attempt in (1, 2):
            assert await worker.run_once()
            assert await job_state(db, did) == (JobStatus.FAILED_RETRYABLE, attempt)
            assert not await worker.run_once()
            assert await db.scalar(select(func.count()).select_from(DocumentAnalysis)) == 0
            await change_job(db, did, available_at=utcnow() - timedelta(seconds=1))
    assert await worker.run_once()
    assert await job_state(db, did) == (JobStatus.FAILED_TERMINAL, 3 if retry else 1)
    assert not await worker.run_once()
    assert await db.scalar(select(func.count()).select_from(DocumentAnalysis)) == 1
    assert await db.scalar(select(func.count()).select_from(DocumentTextArtifact)) == 0


@pytest.mark.parametrize("exhausted", [False, True])
async def test_abandoned_claim_is_heartbeat_protected_and_recovered(
    queued_client: AsyncClient,
    worker: DocumentWorker,
    db: AsyncSession,
    exhausted: bool,
) -> None:
    wid, did = await enqueue_pdf(queued_client)
    async with worker.engine.begin() as guard, worker.sessions.begin() as claiming:
        claim = await worker.claim(guard, claiming)
        assert claim
    assert await worker.heartbeat(claim)
    assert not await worker.run_once()
    await change_job(
        db,
        did,
        attempt_count=3 if exhausted else 1,
        heartbeat_at=utcnow() - timedelta(minutes=2),
    )
    assert await worker.run_once() is not exhausted
    assert await job_state(db, did) == (
        (JobStatus.FAILED_TERMINAL, 3) if exhausted else (JobStatus.SUCCEEDED, 2)
    )
    assert not await worker.heartbeat(claim)
    if exhausted:
        result = await queued_client.get(f"/api/v1/workspaces/{wid}/dossier")
        assert result.json()["documents"][0]["can_retry"]
        response = await queued_client.post(
            f"/api/v1/workspaces/{wid}/documents/{did}/analyze", json={}
        )
        assert response.status_code == 202 and response.json()["id"] != str(claim.id)
        assert await worker.run_once()
        assert await job_state(db, did) == (JobStatus.SUCCEEDED, 1)


@pytest.mark.parametrize("target", ["queued", "running", "workspace", "account"])
async def test_delete_while_job_exists_cannot_resurrect_results(
    queued_client: AsyncClient,
    worker: DocumentWorker,
    db: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    target: str,
) -> None:
    wid, did = await enqueue_pdf(queued_client)
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hold(
        doc: PropertyDocument, settings: Settings, storage: PrivateObjectStorage
    ) -> PageText:
        reading = await read_source(doc, settings, storage)
        entered.set()
        await finish.wait()
        return reading

    monkeypatch.setattr("viesett.document_worker.read_source", hold)
    run = asyncio.create_task(worker.run_once()) if target != "queued" else None
    try:
        if run:
            await asyncio.wait_for(entered.wait(), 4)
        root = f"/api/v1/workspaces/{wid}"
        path = (
            "/api/v1/me"
            if target == "account"
            else root
            if target == "workspace"
            else f"{root}/documents/{did}"
        )
        assert (await asyncio.wait_for(queued_client.delete(path), 4)).status_code == 204
    finally:
        finish.set()
        if run:
            await asyncio.wait_for(run, 6)
    assert not await worker.run_once()
    for model in (DocumentProcessingJob, DocumentAnalysis, DocumentTextArtifact, EvidenceItem):
        assert not await db.scalar(select(model.id).where(model.document_id == UUID(did)))
    assert not list(worker.config.storage_root.iterdir())


async def test_job_errors_omit_exception_text(
    queued_client: AsyncClient,
    worker: DocumentWorker,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    wid, did = await enqueue_pdf(queued_client)

    async def fail(_job: DocumentProcessingJob) -> None:
        raise RuntimeError("PRIVATE_TEXT_DONT_LOG")

    monkeypatch.setattr(worker, "process", fail)
    with caplog.at_level("INFO", logger="viesett.processing"):
        assert await worker.run_once()
    response = await queued_client.get(f"/api/v1/workspaces/{wid}/dossier")
    doc = response.json()["documents"][0]
    assert doc["id"] == did and doc["status"] == "FAILED"
    assert "PRIVATE_TEXT_DONT_LOG" not in response.text + caplog.text
    assert "heartbeat_at" not in response.text and "request_data" not in response.text
