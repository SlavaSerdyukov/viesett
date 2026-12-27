import re
import unicodedata

from viesett.domain.intelligence import Association, AssociationStatus, ExtractedField
from viesett.domain.property import PropertySnapshot


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFC", value).casefold()
    value = re.sub(r"\bstr\.(?=\s|$)", "straat", value)
    value = re.sub(r"(?<=\w)str\.(?=\s|$)", "straat", value)
    return re.sub(r"[\W_]+", " ", value).strip()


def address_parts(value: str) -> tuple[str, str, str | None, str] | None:
    match = re.fullmatch(
        (
            "\\s*(.+?)\\s+(\\d+[a-zA-Z]?)(?:\\s*(?:bus|box|bte)\\s*([\\w-]+))?\\"
            "s*[,;]?\\s+(\\d{4})\\s+[^\\d\\n]+\\s*"
        ),
        value,
        re.I,
    )
    if not match:
        return None
    street, number, box, postal = match.groups()
    return normalize(street), normalize(number), normalize(box) if box else None, postal


def flood_parcel_references(fields: list[ExtractedField]) -> tuple[set[str], bool]:
    """Assemble a key only from explicit, independently labelled components."""
    references = {
        str(f.value).upper() for f in fields if f.key == "document.flood.parcel_section_number"
    }
    divisions = {str(f.value) for f in fields if f.key == "document.flood.parcel.division_code"}
    if len(references) != 1 or len(divisions) != 1:
        return set(), bool(references and len(divisions) > 0) or len(references) > 1
    division = next(iter(divisions))
    components = re.fullmatch(
        r"AFDELING\s+\d{1,5}\s+SECTIE\s+([A-Z])\s+PERCEELNUMMER\s+"
        r"(\d{4}/\d{2}[A-Z_0]\d{3})",
        next(iter(references)),
    )
    if components and re.fullmatch(r"[0-9]{5}", division):
        return {division + components[1] + components[2]}, False
    return set(), True


def associate(fields: list[ExtractedField], snapshot: PropertySnapshot) -> Association:
    revision = snapshot.identity_revision
    default = {"identity_revision": revision}
    if (
        snapshot.address is None
        or snapshot.stale
        or snapshot.resolution_status not in {"RESOLVED", "PARTIALLY_RESOLVED"}
    ):
        return Association(reason="A current selected official identity is unavailable", **default)
    address = snapshot.address
    official_parcels = {p.capakey for p in snapshot.parcels}
    parcels = {str(f.value) for f in fields if f.key.endswith(".parcel.capakey")}
    components, ambiguous = flood_parcel_references(fields)
    comparison = parcels | components
    flood = any(f.key.startswith("document.flood.") for f in fields)
    ambiguous = ambiguous or (flood and len(comparison) > 1)
    matched = sorted(comparison & official_parcels)
    boxes = {normalize(str(f.value)) for f in fields if f.key.endswith(".box_number")}
    statuses = []
    signals = []
    if comparison and official_parcels:
        statuses.append(
            AssociationStatus.MATCHED
            if comparison <= official_parcels and not (parcels and components - parcels)
            else AssociationStatus.MISMATCH
        )
        signals.append(
            "exact_capakey"
            if parcels & official_parcels
            else "exact_labelled_cadastral_components"
            if matched
            else "different_capakey"
        )
    elif any(f.key == "document.flood.parcel_section_number" for f in fields):
        signals.append(
            "ambiguous_cadastral_reference" if ambiguous else "short_cadastral_reference"
        )
    for f in fields:
        if not f.key.endswith(".address"):
            continue
        parsed = address_parts(str(f.value))
        if parsed is None:
            continue
        street, number, box, postal = parsed
        if not box and len(boxes) == 1 and address.box_number:
            box = next(iter(boxes))
        if (street, number, postal) != (
            normalize(address.street_name),
            normalize(address.house_number),
            address.postal_code,
        ):
            statuses.append(AssociationStatus.MISMATCH)
            signals.append("different_address")
        elif box != (normalize(address.box_number) if address.box_number else None):
            statuses.append(
                AssociationStatus.MISMATCH
                if box is not None and address.box_number is not None
                else AssociationStatus.POSSIBLE_MATCH
            )
            signals.append("box_missing_or_different")
        else:
            statuses.append(AssociationStatus.MATCHED)
            signals.append("exact_address_components")
    # A separately printed bus number must also agree, even if the address line
    # omits it. A parcel match never overrides a conflicting private unit.
    if len({normalize(str(f.value)) for f in fields if f.key.endswith(".address")}) > 1:
        statuses.append(AssociationStatus.POSSIBLE_MATCH)
        signals.append("conflicting_addresses")
    if boxes and boxes != {normalize(address.box_number or "")}:
        statuses.append(AssociationStatus.MISMATCH)
        signals.append("different_explicit_box")
    if ambiguous and statuses:
        statuses.append(AssociationStatus.POSSIBLE_MATCH)
        signals.append("ambiguous_cadastral_reference")
    status = AssociationStatus.UNVERIFIED
    if AssociationStatus.MISMATCH in statuses:
        status = AssociationStatus.MISMATCH
    elif AssociationStatus.POSSIBLE_MATCH in statuses:
        status = AssociationStatus.POSSIBLE_MATCH
    elif AssociationStatus.MATCHED in statuses:
        status = AssociationStatus.MATCHED
    return Association(
        status=status,
        reason={
            AssociationStatus.MATCHED: "Explicit document identifiers match the official property",
            AssociationStatus.MISMATCH: (
                "Document address/unit/parcel conflicts with the official property"
            ),
            AssociationStatus.POSSIBLE_MATCH: (
                "Property components agree but private-unit identity needs review"
            ),
            AssociationStatus.UNVERIFIED: "No sufficiently precise comparable document identity",
        }[status],
        signals=signals,
        matched_parcels=matched,
        **default,
    )
