"""Optional, identity-scoped transaction context."""

from datetime import date
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.db.models import EvidenceItem, utcnow
from viesett.domain.intelligence import EvaluationOut
from viesett.domain.product import ContextAnswerResponse, ContextCode, MissingContextQuestion
from viesett.domain.types import Authority, SourceType
from viesett.services.due_diligence import current_evaluation_date, refresh_due_diligence
from viesett.services.ownership import owned_workspace
from viesett.services.property_snapshot import snapshot

KEY = "transaction.authentic_deed_date"
METHOD = "user-transaction-context:1.0.0"
PURCHASE_KEY = "transaction.buyer_purchase_intent"
PURCHASE_METHOD = "user-transaction-context:2.0.0"
CONTEXT_KEYS: dict[ContextCode, str] = {"KNOWN_DEED_DATE": KEY, "PURCHASE_INTENT": PURCHASE_KEY}
PURCHASE_CHOICES = {
    "PURCHASE": "I am considering a purchase",
    "OTHER": "Another situation",
    "NOT_SURE": "Not sure yet",
}


def deed_questions(due: EvaluationOut) -> list[MissingContextQuestion]:
    facts = due.inputs.get("facts", {})
    blocked = due.inputs.get("blocked_context_keys", [])
    if (
        not isinstance(facts, dict)
        or KEY in facts
        or (isinstance(blocked, list) and KEY in blocked)
    ):
        return []
    prerequisites = {
        "transaction.qualifying_transfer": True,
        "transaction.renovation_exemption": False,
        "transaction.existing_renovation_obligation": False,
    }
    for key, expected in prerequisites.items():
        fact = facts.get(key)
        if not isinstance(fact, dict) or fact.get("value") is not expected:
            return []
    docs = due.inputs.get("documents", [])
    if not isinstance(docs, list):
        return []
    if not any(r.kind == "EPC" and r.presence == "PRESENT" for r in due.requirements):
        return []
    all_labels: set[str] = set()
    all_residential: set[bool] = set()
    for doc in docs:
        if (
            not isinstance(doc, dict)
            or doc.get("kind") != "EPC"
            or doc.get("association") != "MATCHED"
            or doc.get("status") != "READY"
        ):
            continue
        fields = doc.get("fields", {})
        if not isinstance(fields, dict):
            continue
        labels, residential = fields.get("label", []), fields.get("residential", [])
        if isinstance(labels, list):
            all_labels.update(
                str(f["value"])
                for f in labels
                if isinstance(f, dict) and isinstance(f.get("value"), str)
            )
        if isinstance(residential, list):
            all_residential.update(
                bool(f["value"])
                for f in residential
                if isinstance(f, dict) and isinstance(f.get("value"), bool)
            )
    residential_fact = facts.get("property.residential")
    if isinstance(residential_fact, dict) and isinstance(residential_fact.get("value"), bool):
        all_residential = {bool(residential_fact["value"])}
    return (
        [MissingContextQuestion()]
        if all_labels in ({"E"}, {"F"}) and all_residential == {True}
        else []
    )


def purchase_questions(due: EvaluationOut) -> list[MissingContextQuestion]:
    facts = due.inputs.get("facts", {})
    blocked = due.inputs.get("blocked_context_keys", [])
    if (
        not due.identity_revision
        or due.inputs.get("identity_stale")
        or due.inputs.get("resolution_status") not in {"RESOLVED", "PARTIALLY_RESOLVED"}
        or not isinstance(facts, dict)
        or PURCHASE_KEY in facts
        or "transaction.qualifying_transfer" in facts
        or (
            isinstance(blocked, list)
            and {"transaction.qualifying_transfer", PURCHASE_KEY}.intersection(
                k for k in blocked if isinstance(k, str)
            )
        )
    ):
        return []
    codes = [
        r.rule.code
        for r in due.requirements
        if r.applicability == "CONDITIONAL"
        and (
            r.rule.code == "FL_EPC_REQUIRED"
            or (r.rule.code == "FL_SOIL_REQUIRED" and "transaction.ground_transfer" not in facts)
        )
    ]
    return (
        [
            MissingContextQuestion(
                code="PURCHASE_INTENT",
                question="Are you considering buying this property?",
                why_needed="This helps identify the EPC and soil checks to review for a purchase.",
                answer_type="CHOICE",
                choices=PURCHASE_CHOICES,
                affected_rule_codes=codes,
            )
        ]
        if codes
        else []
    )


def missing_questions(due: EvaluationOut) -> list[MissingContextQuestion]:
    return deed_questions(due) or purchase_questions(due)


async def answers(
    db: AsyncSession,
    wid: UUID,
    identity_revision: str | None,
    due: EvaluationOut | None = None,
) -> list[ContextAnswerResponse]:
    rows = (
        await db.scalars(
            select(EvidenceItem).where(
                EvidenceItem.workspace_id == wid,
                EvidenceItem.key.in_(CONTEXT_KEYS.values()),
                EvidenceItem.authority == Authority.UNVERIFIED,
                EvidenceItem.superseded_at.is_(None),
            )
        )
    ).all()
    facts = due.inputs.get("facts", {}) if due else {}
    transfer = facts.get("transaction.qualifying_transfer") if isinstance(facts, dict) else None
    return [
        ContextAnswerResponse.model_validate(
            {
                "code": "KNOWN_DEED_DATE" if e.key == KEY else "PURCHASE_INTENT",
                "value": e.typed_value["value"],
                "evidence_id": e.id,
                "review_needed": (
                    e.key == PURCHASE_KEY
                    and e.typed_value["value"] == "PURCHASE"
                    and isinstance(transfer, dict)
                    and transfer.get("value") is False
                ),
            }
        )
        for e in rows
        if e.source_locator.get("identity_revision") == identity_revision
    ]


async def record_answer(
    db: AsyncSession,
    user: UUID,
    wid: UUID,
    value: str | date,
    code: ContextCode = "KNOWN_DEED_DATE",
) -> None:
    key = CONTEXT_KEYS[code]
    method = METHOD if code == "KNOWN_DEED_DATE" else PURCHASE_METHOD
    kind = "date" if code == "KNOWN_DEED_DATE" else "text"
    if code == "KNOWN_DEED_DATE":
        try:
            day = date.fromisoformat(value) if isinstance(value, str) else value
            if isinstance(value, str) and value != day.isoformat():
                raise ValueError
            if not date(1900, 1, 1) <= day <= current_evaluation_date():
                raise ValueError
            recorded = day.isoformat()
        except ValueError:
            raise HTTPException(422, "Enter a known past or current deed date") from None
    elif isinstance(value, str) and value in PURCHASE_CHOICES:
        recorded = value
    else:
        raise HTTPException(422, "Choose one of the proposed answers")
    due = await refresh_due_diligence(db, user, wid)
    await owned_workspace(db, user, wid, lock=True)
    prop = await snapshot(db, wid, user)
    if (
        prop.stale
        or prop.identity_revision is None
        or prop.identity_revision != due.identity_revision
    ):
        raise HTTPException(409, "Confirm current property information first")
    current = await answers(db, wid, prop.identity_revision)
    eligible = deed_questions(due) if code == "KNOWN_DEED_DATE" else purchase_questions(due)
    if not eligible and not any(a.code == code for a in current):
        raise HTTPException(409, "No buyer transaction answer is needed")
    facts = due.inputs.get("facts", {})
    existing = facts.get(key) if isinstance(facts, dict) else None
    if isinstance(existing, dict) and existing.get("authority") != "UNVERIFIED":
        raise HTTPException(409, "Use the available source information")
    rows = (
        await db.scalars(
            select(EvidenceItem).where(
                EvidenceItem.workspace_id == wid,
                EvidenceItem.key == key,
                EvidenceItem.authority == Authority.UNVERIFIED,
                EvidenceItem.superseded_at.is_(None),
            )
        )
    ).all()
    if (
        len(rows) == 1
        and rows[0].typed_value.get("value") == recorded
        and rows[0].source_locator.get("identity_revision") == prop.identity_revision
    ):
        await db.commit()
        return
    for row in rows:
        row.superseded_at = utcnow()
    db.add(
        EvidenceItem(
            workspace_id=wid,
            key=key,
            typed_value={"kind": kind, "value": recorded},
            source_type=SourceType.MANUAL,
            authority=Authority.UNVERIFIED,
            source_locator={
                "method": method,
                "question_code": code,
                "identity_revision": prop.identity_revision,
            },
            observed_at=utcnow(),
            supersedes_evidence_id=rows[0].id if rows else None,
        )
    )
    await db.commit()


async def clear_answer(
    db: AsyncSession, user: UUID, wid: UUID, code: ContextCode = "KNOWN_DEED_DATE"
) -> None:
    await owned_workspace(db, user, wid, lock=True)
    rows = (
        await db.scalars(
            select(EvidenceItem).where(
                EvidenceItem.workspace_id == wid,
                EvidenceItem.key == CONTEXT_KEYS[code],
                EvidenceItem.authority == Authority.UNVERIFIED,
                EvidenceItem.superseded_at.is_(None),
            )
        )
    ).all()
    for row in rows:
        row.superseded_at = utcnow()
    await db.commit()
