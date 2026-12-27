"""Local-only bounded extraction evaluation; reports contain counters, not content."""

import argparse
import asyncio
import hashlib
import json
import time
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Annotated, Literal, cast
from uuid import NAMESPACE_URL, uuid5

from pydantic import Field, JsonValue

from viesett.coownership.extraction import extract_co
from viesett.core.config import PROJECT_ROOT, Settings
from viesett.document_intelligence.association import associate
from viesett.document_intelligence.classification import (
    classify,
    effective_kind,
    require_classification_context,
)
from viesett.document_intelligence.extractors import extract_fields
from viesett.document_intelligence.ocr import read_document
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_intelligence.quality import assess_quality, field_coverage
from viesett.document_safety.pipeline import (
    ConservativeSensitiveGate,
    DevelopmentScanner,
    SafetyPipeline,
)
from viesett.domain.base import Schema
from viesett.domain.coownership import CO_KINDS
from viesett.domain.intelligence import (
    UNREADABLE_PAGE_STATES,
    AnalysisKind,
    AssociationStatus,
    ExtractedField,
    ExtractionStatus,
    PageText,
    PageTextState,
)
from viesett.domain.property import PropertySnapshot
from viesett.rules.engine import DocumentInput, Fact, RuleContext, evaluate

DocumentKey = Annotated[str, Field(pattern=r"^document\.[a-z0-9_.]+$", max_length=120)]


class ExpectedField(Schema):
    """Private, manually checked values. Never serialized into evaluation output."""

    key: DocumentKey
    value: str | int | bool | float = Field(repr=False)
    page: int = Field(ge=1)
    context: str | None = None
    currency: str | None = None
    section: str | None = None
    effective_date: date | None = None
    group: str | None = None
    source: str | None = Field(default=None, max_length=500, min_length=1, repr=False)

    def same_value(self, actual: ExtractedField) -> bool:
        return (
            self.key == actual.key
            and type(self.value) is type(actual.value)
            and self.value == actual.value
        )

    def matches(self, actual: ExtractedField) -> bool:
        return (
            self.same_value(actual)
            and (self.group is None or self.group == actual.group)
            and (self.context is None or self.context == actual.context)
            and (self.currency is None or self.currency == actual.currency)
            and (self.section is None or self.section == actual.section)
            and (self.effective_date is None or self.effective_date == actual.effective_date)
        )


class CorpusEntry(Schema):
    document_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,60}$")
    file: str = Field(max_length=240)
    expected_family: AnalysisKind
    language: Literal["nl", "fr", "unknown"]
    expected_layout_class: Literal[
        "LABELED_TEXT", "SCAN", "COMPLEX_TABLE", "MULTI_SECTION", "UNSUPPORTED"
    ]
    expected_key_fields: list[DocumentKey] = Field(default_factory=list, max_length=100)
    expected_observations: list[ExpectedField] = Field(default_factory=list, max_length=300)
    forbidden_fields: list[DocumentKey] = Field(default_factory=list, max_length=100)
    manual_kind: AnalysisKind | None = None
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    expected_association: AssociationStatus | None = None
    expected_presence: dict[str, bool] = Field(default_factory=dict, max_length=10)
    expected_findings: dict[str, bool] = Field(default_factory=dict, max_length=30)


class CorpusManifest(Schema):
    version: Literal["corpus:1.0.0"] = "corpus:1.0.0"
    material: Literal["SYNTHETIC", "PUBLIC_TEMPLATE", "AUTHORIZED_REAL"]
    split: Literal["DEVELOPMENT", "REGRESSION", "HOLDOUT"] = "DEVELOPMENT"
    snapshot_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    evaluation_date: date
    property_snapshot: str | None = None
    documents: list[CorpusEntry] = Field(max_length=100)


def local_file(root: Path, name: str, suffix: str) -> Path:
    path = (root / name).resolve()
    if (
        Path(name).is_absolute()
        or not path.is_relative_to(root.resolve())
        or path.suffix.lower() != suffix
    ):
        raise ValueError("Invalid corpus input")
    return path


def read_bounded(path: Path, maximum: int) -> bytes:
    with path.open("rb") as stream:
        content = stream.read(maximum + 1)
    if len(content) > maximum:
        raise ValueError("Corpus input exceeds limit")
    return content


def page_coverage(pages: PageText) -> dict[str, JsonValue]:
    return {
        "pages": len(pages.pages),
        "usable_pages": sum(bool(page.text) for page in pages.pages),
        "unreadable_pages": sum(page.state in UNREADABLE_PAGE_STATES for page in pages.pages),
        "blank_pages": sum(page.state == PageTextState.BLANK for page in pages.pages),
        "ocr_pages": sum(page.ocr_attempted for page in pages.pages),
        "usable_ocr_pages": len(pages.ocr.pages) if pages.ocr else 0,
        "ocr_engine": pages.ocr.engine if pages.ocr else None,
        "ocr_version": pages.ocr.version if pages.ocr else None,
    }


def score_fields(
    entry: CorpusEntry, fields: list[ExtractedField], pages: PageText
) -> dict[str, int]:
    # One-to-one matching. Prefer a correct location over the same value elsewhere.
    targets = entry.expected_observations
    keys = {item.key for item in targets} | set(entry.forbidden_fields)
    remaining = [f for f in fields if f.key in keys]
    counts = dict(
        expected=len(targets),
        returned=len(remaining),
        exact=0,
        scoped=0,
        page_matches=0,
        located=0,
        forbidden=sum(f.key in entry.forbidden_fields for f in fields),
    )
    texts = {p.number: p.text for p in pages.pages}
    for item in sorted(
        targets, key=lambda x: sum(v is not None for v in x.model_dump().values()), reverse=True
    ):

        def rank(f: ExtractedField, expected: ExpectedField = item) -> int:
            if not expected.same_value(f):
                return 0
            if not expected.matches(f):
                return 1
            if f.page != expected.page:
                return 2
            text = texts.get(f.page, "")
            span = text[f.start : f.end]
            if (
                f.end > len(text)
                or not span.strip()
                or (expected.source and expected.source not in span)
            ):
                return 3
            return 4

        if remaining:
            best = max(remaining, key=rank)
            level = rank(best)
            if level:
                remaining.remove(best)
                for key in ("exact", "scoped", "page_matches", "located")[:level]:
                    counts[key] += 1
    return counts


async def evaluate_corpus(
    root: Path,
    *,
    authorized: bool = False,
    config: Settings | None = None,
    public_reuse_reviewed: bool = False,
    manifest_sha256: str | None = None,
) -> dict[str, JsonValue]:
    root = await asyncio.to_thread(root.resolve)
    local_root = await asyncio.to_thread((PROJECT_ROOT / ".local").resolve)
    if not root.is_relative_to(local_root):
        raise ValueError("Corpus must remain under the private project-local directory")
    manifest_path = local_file(root, "manifest.json", ".json")
    try:
        raw_manifest = await asyncio.to_thread(read_bounded, manifest_path, 256 * 1024)
    except FileNotFoundError:
        return {"status": "NO_CORPUS", "real_corpus_evaluation": "NOT_PERFORMED", "documents": 0}
    manifest = CorpusManifest.model_validate_json(raw_manifest)
    if manifest.material == "PUBLIC_TEMPLATE" and not public_reuse_reviewed:
        raise ValueError("Confirm sample reuse and personal data review")
    holdout = manifest.split == "HOLDOUT"
    if (holdout or manifest_sha256) and manifest_sha256 != hashlib.sha256(raw_manifest).hexdigest():
        raise ValueError("Missing or invalid corpus pin")
    if manifest.material == "AUTHORIZED_REAL" and not authorized:
        raise ValueError("Authorized material requires explicit operator acknowledgement")
    if len({d.document_id for d in manifest.documents}) != len(manifest.documents):
        raise ValueError("Duplicate corpus identifiers")
    anchor = None
    if manifest.property_snapshot:
        path = local_file(root, manifest.property_snapshot, ".json")
        snapshot = await asyncio.to_thread(read_bounded, path, 1024 * 1024)
        if (holdout or manifest.snapshot_sha256) and manifest.snapshot_sha256 != hashlib.sha256(
            snapshot
        ).hexdigest():
            raise ValueError("Property pin mismatch")
        anchor = PropertySnapshot.model_validate_json(snapshot)
    if not anchor and any(
        d.expected_association or d.expected_presence or d.expected_findings
        for d in manifest.documents
    ):
        raise ValueError("Expected property checks require a snapshot")
    config = config or Settings()
    # No runtime provider/account/database is constructed. Text remains transient
    # inside the existing isolated parser and this process, never in a report.
    groups: dict[str, Counter[str]] = {}
    rule_counts: Counter[str] = Counter()
    inputs: list[DocumentInput] = []
    details: list[JsonValue] = []
    attempted = 0
    safety = SafetyPipeline(DevelopmentScanner(), ConservativeSensitiveGate())
    for number, entry in enumerate(manifest.documents, 1):
        start = time.perf_counter()
        counts = groups.setdefault(entry.expected_family.value, Counter())
        counts["documents"] += 1
        counts["expected_layout_" + entry.expected_layout_class] += 1
        counts["expected_fields"] += len(set(entry.expected_key_fields))
        path = local_file(root, entry.file, ".pdf")
        try:
            content = await asyncio.to_thread(read_bounded, path, config.max_upload_bytes)
        except (OSError, ValueError):
            if holdout or entry.sha256:
                raise ValueError("Pinned input unavailable") from None
            counts["input_unavailable"] += 1
            continue
        if (holdout or entry.sha256) and entry.sha256 != hashlib.sha256(content).hexdigest():
            raise ValueError("Document pin mismatch")
        outcome = await safety.inspect(Path(entry.file).name, content)
        if outcome.status != "READY":
            counts["safety_excluded"] += 1
            details.append({"document_number": number, "quality": "EXCLUDED"})
            continue
        try:
            attempted += 1
            pages = await read_document(content, config)
            prediction = classify(pages)
            kind = effective_kind(prediction, entry.manual_kind)
            require_classification_context(pages, kind)
            counts["classification_success"] += prediction.predicted_kind == entry.expected_family
            counts["effective_family_success"] += kind == entry.expected_family
            counts["manual_selections"] += entry.manual_kind is not None
            status = "PARSED"
            if kind in CO_KINDS:
                fields, metadata = extract_co(pages, kind)
                status = metadata.parse_status
                counts["observed_language_" + metadata.detected_language] += 1
            else:
                fields = extract_fields(pages, kind)
                if not fields:
                    status = "UNSUPPORTED_LAYOUT" if kind == AnalysisKind.UNKNOWN else "UNPARSEABLE"
            found = {f.key for f in fields}
            coverage = field_coverage(pages, kind, found)
            scores = score_fields(entry, fields, pages)
            matched = scores["located"]
            counts["semantic_checks"] += len(entry.expected_observations)
            counts["semantic_matches"] += matched
            counts["forbidden_field_hits"] += len(found.intersection(entry.forbidden_fields))
            counts["covered_fields"] += len(found & set(entry.expected_key_fields))
            counts["parsing_success"] += status == "PARSED" and bool(fields)
            counts["partial_extraction"] += status == "PARTIALLY_PARSED"
            counts["unsupported_layout"] += status == "UNSUPPORTED_LAYOUT"
            counts["unparseable"] += status == "UNPARSEABLE"
            association = associate(fields, anchor).status if anchor else None
            quality, missing = assess_quality(
                kind,
                ExtractionStatus.READY,
                found,
                association or AssociationStatus.UNVERIFIED,
                status if kind in CO_KINDS else None,
                unreadable_pages=sum(page.state in UNREADABLE_PAGE_STATES for page in pages.pages),
            )
            detail: dict[str, JsonValue] = {
                "scores": cast(JsonValue, scores),
                "expected_family": entry.expected_family.value,
                "document_number": number,
                "kind": kind.value,
                "predicted_kind": prediction.predicted_kind.value,
                "semantic_matches": matched,
                "semantic_mismatches": len(entry.expected_observations) - matched,
                "coverage": cast(JsonValue, coverage),
                "language_label": entry.language,
                **page_coverage(pages),
                "quality": quality.value if quality else None,
                "fields": cast(list[JsonValue], sorted(found)),
                "expected_field_presence": {
                    key: key in found for key in sorted(set(entry.expected_key_fields))
                },
                "missing_important_fields": cast(list[JsonValue], missing),
                "association": association.value if association else "NOT_EVALUATED",
            }
            details.append(detail)
            counts["association_" + (association.value if association else "NOT_EVALUATED")] += 1
            if anchor:
                grouped: dict[str, list[Fact]] = {}
                for field in fields:
                    grouped.setdefault(field.key.split(".", 2)[2], []).append(Fact(field.value, ()))
                doc = DocumentInput(
                    uuid5(NAMESPACE_URL, "private-corpus:" + entry.document_id),
                    kind,
                    ExtractionStatus.READY,
                    association or AssociationStatus.UNVERIFIED,
                    {k: tuple(v) for k, v in grouped.items()},
                    incomplete_reading=bool(detail["unreadable_pages"]),
                )
                if kind not in CO_KINDS:
                    inputs.append(doc)
                parcels = (
                    frozenset(p.capakey for p in anchor.parcels)
                    if not anchor.stale
                    else frozenset()
                )
                isolated = evaluate(RuleContext(manifest.evaluation_date, (doc,), parcels))
                presence = {r.rule.code: r.presence.value for r in isolated.requirements}
                observed = {f.code for f in isolated.findings}
                if not entry.expected_presence.keys() <= presence.keys():
                    raise ValueError("Unknown requirement")
                detail["presence"] = cast(JsonValue, presence)
                detail["findings"] = cast(JsonValue, sorted(observed))
                if entry.expected_association is not None:
                    scores["association_correct"] = int(association == entry.expected_association)
                scores["incorrect_completion"] = sum(
                    not wanted and presence[k] == "PRESENT"
                    for k, wanted in entry.expected_presence.items()
                )
                scores["missed_completion"] = sum(
                    wanted and presence[k] != "PRESENT"
                    for k, wanted in entry.expected_presence.items()
                )
                scores["finding_errors"] = sum(
                    (k in observed) != wanted for k, wanted in entry.expected_findings.items()
                )
            detail["elapsed_ms"] = round(1000 * (time.perf_counter() - start), 2)
        except ExtractionFailure as failure:
            needs_ocr = failure.code.startswith("ocr_")
            counts["OCR_REQUIRED" if needs_ocr else "parsing_failed"] += 1
            detail = {
                "elapsed_ms": round(1000 * (time.perf_counter() - start), 2),
                "scores": cast(JsonValue, score_fields(entry, [], PageText(pages=[]))),
                "document_number": number,
                "quality": "OCR_REQUIRED" if needs_ocr else "FAILED",
                "reason": failure.code,
            }
            if failure.pages is not None:
                detail.update(page_coverage(failure.pages))
            details.append(detail)
    if anchor:
        parcels = frozenset(p.capakey for p in anchor.parcels) if not anchor.stale else frozenset()
        baseline = {
            f.code for f in evaluate(RuleContext(manifest.evaluation_date, (), parcels)).findings
        }
        for finding in evaluate(
            RuleContext(manifest.evaluation_date, tuple(inputs), parcels)
        ).findings:
            if finding.code not in baseline:
                rule_counts[finding.code] += 1
    total = sum(g["documents"] for g in groups.values())
    ocr = sum(g["OCR_REQUIRED"] for g in groups.values())
    report_groups: dict[str, JsonValue] = {}
    for family, counters in groups.items():
        values: dict[str, JsonValue] = {key: value for key, value in counters.items()}
        denominator = counters["expected_fields"]
        values["field_presence_coverage"] = (
            counters["covered_fields"] / denominator if denominator else None
        )
        report_groups[family] = values
    return {
        "status": "EVALUATED",
        "material": manifest.material,
        "split": manifest.split,
        "real_corpus_evaluation": "PERFORMED"
        if manifest.material == "AUTHORIZED_REAL" and attempted > 0
        else "NOT_PERFORMED",
        "documents": total,
        "evaluated_documents": attempted,
        "OCR_REQUIRED": ocr,
        "ocr_frequency": ocr / total if total else None,
        "families": report_groups,
        "document_coverage": details,
        "rule_impact": {key: value for key, value in sorted(rule_counts.items())}
        if anchor
        else "NOT_EVALUATED",
        "rule_impact_scope": (
            "Existing M3 rules only; M4 cross-document impact requires a private dossier evaluation"
        ),
        "evaluation_date": manifest.evaluation_date.isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT / ".local/evaluation-corpus")
    parser.add_argument("--authorized", action="store_true")
    parser.add_argument("--public-reuse-reviewed", action="store_true")
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args()
    try:
        result = asyncio.run(
            evaluate_corpus(
                args.root,
                authorized=args.authorized,
                public_reuse_reviewed=args.public_reuse_reviewed,
                manifest_sha256=args.manifest_sha256,
            )
        )
        print(json.dumps(result, sort_keys=True))
    except Exception:
        # Validation/parser/filesystem errors may contain filenames or content.
        print(json.dumps({"status": "INVALID_OR_UNAVAILABLE_LOCAL_CORPUS"}))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
