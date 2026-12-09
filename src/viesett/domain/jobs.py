from datetime import datetime
from enum import StrEnum
from uuid import UUID

from viesett.domain.base import Schema


class JobStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    FAILED_TERMINAL = "FAILED_TERMINAL"
    CANCELLED = "CANCELLED"


ACTIVE_JOB_STATES = {JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.FAILED_RETRYABLE}

# The OCR adapter, reader and worker share this policy. Format/quality and
# configured document limits are deliberately outside the operational reasons.
OCR_OPERATIONAL_FAILURES = {
    "ocr_resource_exhausted": True,
    "ocr_process_interrupted": True,
    "ocr_timeout": True,
    "ocr_raster_timeout": True,
    "ocr_engine_failed": True,
    "ocr_unavailable": True,
    "ocr_languages_unavailable": False,
    "ocr_output_invalid": False,
}
OPERATIONAL_FAILURES = {
    *OCR_OPERATIONAL_FAILURES,
    "parser_timeout",
    "parser_process_failed",
    "parser_resource_exhausted",
    "parser_output_invalid",
    "private_storage_unavailable",
    "processing_timeout",
    "processing_interrupted",
    "processing_database_error",
    "processing_failed",
}


class DocumentJobResponse(Schema):
    id: UUID
    document_id: UUID
    status: JobStatus
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
