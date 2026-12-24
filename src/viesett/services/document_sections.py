"""Internal, ephemeral, untrusted excerpts. Never forward a LocalSection to a provider."""

import asyncio
import hashlib
import re
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.core.config import Settings
from viesett.db.intelligence_models import (
    DocumentAnalysis,
    DocumentProcessingJob,
    DocumentTextArtifact,
)
from viesett.db.models import PropertyDocument
from viesett.document_intelligence.association import associate
from viesett.document_intelligence.pdf import ExtractionFailure, PdfLimits, extract_isolated
from viesett.domain.coownership import CO_KINDS
from viesett.domain.intelligence import (
    AssociationStatus,
    ExtractedField,
    PageReadability,
    PageText,
    PageTextState,
)
from viesett.domain.jobs import ACTIVE_JOB_STATES
from viesett.services.document_analysis import analysis_outdated
from viesett.services.ownership import owned_document, owned_workspace
from viesett.services.property_snapshot import snapshot
from viesett.storage.private import LocalPrivateStorage


@dataclass(frozen=True)
class LocalSection:
    document_id: UUID
    analysis_id: UUID
    page: int
    heading: str | None
    reading: PageReadability
    association: AssociationStatus
    generation: int
    start: int
    text: str = field(repr=False)
    whole_line: bool = False
    previous: str = field(default="", repr=False)


HEADINGS = {
    "soil": r"bodemattest|bodemkwaliteit|grondeninformatieregister|bodemonderzoek",
    "finance": r"financiële gegevens|werkkapitaal|reservekapitaal|fonds de réserve",
    "works": r"werken en beslissingen|geplande werken|agendapunt|notulen",
    "disputes": r"geschillen|gerechtelijke procedures|hangende rechtszaken",
    "parcel": r"kadastrale gegevens|perceel|gegevens opvraging",
}


def ranked_sections(
    pages: PageText,
    query: str,
    document_id: UUID,
    run: DocumentAnalysis,
    association: AssociationStatus,
) -> list[LocalSection]:
    words = set(re.findall(r"[^\W_]{3,48}", query.casefold()))
    if not words or len(words) > 8:
        return []
    readings = {
        p["number"]: PageReadability.model_validate(p)
        for p in (run.page_readability or [])
        if isinstance(p, dict) and isinstance(p.get("number"), int)
    }
    hits = []
    for page in pages.pages:
        reading = readings.get(page.number)
        if (
            not reading
            or reading.state != page.state
            or reading.character_count != len(page.text)
            or page.state not in {PageTextState.NATIVE_TEXT, PageTextState.OCR_TEXT}
        ):
            continue
        heading = None
        best = None
        for line in re.finditer(r"[^\n]{1,500}", page.text):
            plain = line.group().strip().casefold()
            marker = next(
                (
                    key
                    for key, pattern in HEADINGS.items()
                    if re.match(r"^(?:\d+[. ]*)?(?:" + pattern + r")\b", plain)
                ),
                None,
            )
            if marker:
                heading = marker
            score = sum(term in plain for term in words)
            if not score:
                continue
            rank = score * 2 + bool(marker)
            if best is None or rank > best[0]:
                best = (rank, line.start(), heading)
        if best:
            rank, start, heading = best
            hits.append(
                (
                    -rank,
                    page.number,
                    LocalSection(
                        document_id,
                        run.id,
                        page.number,
                        heading,
                        reading,
                        association,
                        run.generation,
                        start,
                        page.text[start : start + 520],
                        (start == 0 or page.text[start - 1] == "\n")
                        and (
                            "\n" in page.text[start : start + 520] or start + 520 >= len(page.text)
                        ),
                        page.text[max(0, start - 160) : max(0, start - 1)].rsplit("\n", 1)[-1],
                    ),
                )
            )
    return [hit[2] for hit in sorted(hits, key=lambda h: h[:2])[:3]]


async def retrieve_sections(
    db: AsyncSession,
    user: UUID,
    wid: UUID,
    did: UUID,
    query: str,
    config: Settings,
    storage: LocalPrivateStorage,
) -> list[LocalSection]:
    """Caller owns the transaction. Only the locked current generation may be served."""
    if len(query) > 160:
        raise ValueError("Local query too long")
    workspace = await owned_workspace(db, user, wid, lock=True)
    doc = await owned_document(db, user, wid, did)
    await db.refresh(doc)
    if workspace.status != "ACTIVE" or doc.status != "READY":
        raise HTTPException(404, "Not found")
    if await db.scalar(
        select(DocumentProcessingJob.id).where(
            DocumentProcessingJob.workspace_id == wid,
            DocumentProcessingJob.document_id == did,
            DocumentProcessingJob.status.in_(ACTIVE_JOB_STATES),
        )
    ):
        return []
    if await db.scalar(
        select(PropertyDocument.id)
        .where(
            PropertyDocument.workspace_id == wid,
            PropertyDocument.status == "READY",
            PropertyDocument.supersedes_document_id == did,
        )
        .limit(1)
    ):
        return []
    run = await db.scalar(
        select(DocumentAnalysis)
        .where(DocumentAnalysis.workspace_id == wid, DocumentAnalysis.document_id == did)
        .order_by(DocumentAnalysis.generation.desc())
        .limit(1)
        .execution_options(populate_existing=True)
    )
    if (
        not run
        or run.status != "READY"
        or analysis_outdated(run)
        or run.source_sha256 != doc.sha256
    ):
        return []
    artifact = await db.scalar(
        select(DocumentTextArtifact).where(
            DocumentTextArtifact.workspace_id == wid,
            DocumentTextArtifact.document_id == did,
            DocumentTextArtifact.analysis_id == run.id,
        )
    )
    if (
        not artifact
        or artifact.storage_key != run.artifact_storage_key
        or not 1 <= artifact.page_count == run.page_count <= config.pdf_max_pages
    ):
        return []
    try:
        raw = await asyncio.to_thread(
            storage.read_bounded, artifact.storage_key, config.pdf_max_characters * 6 + 131072
        )
        if hashlib.sha256(raw).hexdigest() != artifact.content_hash:
            return []
        if run.effective_classification in CO_KINDS:
            # The minimized artifact stores facts only. Never fall back to an older
            # UNKNOWN artifact, run OCR here or persist another copy of the text.
            data = await asyncio.to_thread(
                storage.read_bounded, doc.storage_key, config.max_upload_bytes
            )
            if len(data) != doc.size_bytes or hashlib.sha256(data).hexdigest() != doc.sha256:
                return []
            pages = await extract_isolated(
                data,
                PdfLimits(
                    config.max_upload_bytes,
                    config.pdf_max_pages,
                    config.pdf_max_characters,
                    config.pdf_max_stream_bytes,
                    config.pdf_timeout_seconds,
                ),
                collect_poor_pages=True,
            )
        else:
            pages = PageText.model_validate_json(raw)
        if (
            pages.parser_version != artifact.parser_version
            or len(pages.pages) != run.page_count
            or any(p.number != i for i, p in enumerate(pages.pages, 1))
            or sum(len(p.text) for p in pages.pages) > config.pdf_max_characters
        ):
            return []
        association = associate(
            [ExtractedField.model_validate(f) for f in run.fields], await snapshot(db, wid, user)
        )
        return ranked_sections(pages, query, did, run, association.status)
    except (OSError, ValueError, ExtractionFailure):
        return []
