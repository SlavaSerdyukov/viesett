"""Build disposable fictional PDFs for the local compatibility runner and UI checks."""

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path
from uuid import UUID

from pypdf import PdfReader, PdfWriter

from tests.coownership_fixtures import AGM_FR, IDENTITY_FR, IDENTITY_NL, SAMPLES
from tests.document_fixtures import image_pdf
from tests.test_coownership_engine import context
from tests.test_m91_documents import BUNDLE, COVER, DECISIONS, OTHER, PARCEL, REQUEST
from viesett.core.config import PROJECT_ROOT
from viesett.demo_documents import ADDRESS, ASBESTOS, ELECTRICAL, EPC, SOIL, text_pdf
from viesett.domain.property import OfficialParcel

FR = (
    "Rapport de contrôle de l'installation électrique\nRGIE\n"
    "Adresse de l'installation: Teststraat 42, 9000 Gent\n"
    "Référence: SYN-2026\nDate du contrôle: 5 février 2026\n"
    "Type de contrôle: vente\nConclusion: non conforme\n"
    "Infraction 1: Terre absente\nSuivi: Nouveau contrôle requis"
)
WATER = (
    "Overstromingsrapport 13/06/2026\nIdentificatie perceel en gebouwen\nCaPaKey: "
    + PARCEL
    + "\nPerceelscore (P-score): B\nGebouwenscore (G-score): C\nwaterinfo.be\n"
)
E = "FL_EPC_REQUIRED"
S = "FL_SOIL_REQUIRED"
INSPECTION = "BE_ELECTRICAL_REQUIRED"
R = "FL_EPC_RENOVATION"
N = "BE_ELECTRICAL_NEGATIVE_SALE"
EP = "EPC"
EL = "ELECTRICAL_INSPECTION"
SO = "SOIL_CERTIFICATE"
SY = "SYNDIC_INFORMATION"
F = "FLOOD_REPORT"


def scan(text: str, mode: str, font: str | None = None) -> bytes:
    from PIL import Image, ImageDraw, ImageFont  # type: ignore[import-not-found]

    image = Image.new("L", (1400, 950), "white")
    ImageDraw.Draw(image).multiline_text(
        (70, 90),
        text,
        fill=0,
        font=ImageFont.truetype(font, 38) if font else ImageFont.load_default(size=38),
        spacing=20,
    )
    if mode == "skew":
        image = image.rotate(2, fillcolor=255)
    if mode == "low":
        image = image.resize((260, 176))
    data = image_pdf(
        image.tobytes(), image.width, image.height, rotation=90 if mode == "rotated" else 0
    )
    if mode != "mixed":
        return data
    writer = PdfWriter()
    for part in (text_pdf(COVER), data):
        writer.add_page(PdfReader(BytesIO(part)).pages[0])
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def fact(
    key: str, value: str | bool | float, source: str, page: int = 1, **extra: str
) -> dict[str, object]:
    return dict(key="document." + key, value=value, source=source, page=page, **extra)


def build(split: str, *, scans: bool = True, font: str | None = None) -> Path:
    root = PROJECT_ROOT / ".local" / "m11" / ("synthetic-" + split.lower())
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    snapshot = context().property
    snapshot.workspace_id = UUID(int=11)
    assert snapshot.address
    snapshot.parcels = [
        OfficialParcel(
            official_id=k,
            capakey=k,
            address_official_ids=["1"],
            status="gerealiseerd",
            source_uri="https://example.test/parcels",
            retrieved_at=snapshot.address.retrieved_at,
        )
        for k in (PARCEL, OTHER)
    ]
    raw = snapshot.model_dump_json().encode()
    (root / "anchor.json").write_bytes(raw)
    docs: list[dict[str, object]] = []

    def add(
        name: str,
        kind: str,
        text: str | tuple[str, ...],
        *fields: dict[str, object],
        lang: str = "nl",
        mode: str = "native",
        manual: str | None = None,
        assoc: str | None = "MATCHED",
        forbid: tuple[str, ...] = (),
        presence: dict[str, bool] | None = None,
        findings: dict[str, bool] | None = None,
    ) -> None:
        if mode != "native" and not scans:
            return
        data = (
            text_pdf(*((text,) if isinstance(text, str) else text))
            if mode == "native"
            else scan(str(text), mode, font)
        )
        filename = name + ".pdf"
        (root / filename).write_bytes(data)
        docs.append(
            dict(
                document_id=name,
                file=filename,
                expected_family=kind,
                language=lang,
                expected_layout_class="SCAN"
                if mode != "native"
                else "MULTI_SECTION"
                if isinstance(text, tuple)
                else "LABELED_TEXT",
                sha256=hashlib.sha256(data).hexdigest(),
                manual_kind=manual,
                expected_association=assoc,
                expected_presence=presence or {},
                expected_findings=findings or {},
                forbidden_fields=["document." + k for k in forbid],
                expected_observations=fields,
            )
        )

    label = fact("epc.label", "E", "E")
    soil = fact("soil.gir_recorded", False, "niet opgenomen")
    if split == "DEVELOPMENT":
        add(
            "accented-scan",
            EL,
            FR,
            fact("electrical.conforming", False, "non conforme"),
            fact("electrical.inspection_date", "2026-02-05", "février"),
            lang="fr",
            mode="fr",
            presence={INSPECTION: True},
            findings={N: True},
        )
    elif split == "HOLDOUT":
        add(
            "h01",
            EP,
            EPC.replace("450", "508,25").replace("EPC-label: E", "Energielabel:\nF"),
            fact("epc.energy_score", 508.25, "508,25"),
            fact("epc.label", "F", "F"),
            presence={E: True},
            findings={R: True},
        )
        add(
            "h02",
            EL,
            FR.replace("5 février 2026", "17/04/2025")
            .replace("non conforme", "conforme")
            .split("Infraction")[0],
            fact("electrical.conforming", True, "conforme"),
            fact("electrical.inspection_date", "2025-04-17", "17/04/2025"),
            presence={INSPECTION: True},
            findings={N: False},
            lang="fr",
        )
        add(
            "h03",
            SO,
            SOIL.replace(OTHER, "11001B0022/00X001"),
            soil,
            assoc="MISMATCH",
            presence={S: False},
        )
        add(
            "h04",
            F,
            WATER.replace("G-score): C", "G-score): zie kaart"),
            fact("flood.p_score", "B", "B"),
            forbid=("flood.g_score",),
        )
        add(
            "h05",
            SY,
            "Renseignements article 3.94\n"
            + IDENTITY_FR
            + "Fonds | Immeuble | Lot\nFonds de roulement | EUR 880,22 | EUR 4,75",
            fact("co.working_capital", "880.22", "880,22", context="BUILDING", currency="EUR"),
            fact("co.working_capital", "4.75", "4,75", context="LOT", currency="EUR"),
            lang="fr",
        )
        add(
            "h06",
            "UNKNOWN",
            "Bijlage bij de verkoopovereenkomst\nAdres: Teststraat 42, 9000 Gent\n"
            "EPC-label: C\nEnergieverbruik: 212 kWh/m2",
            assoc="UNVERIFIED",
            presence={E: False},
            forbid=("epc.label",),
        )
    else:
        add(
            "epc",
            EP,
            EPC,
            label,
            fact("epc.energy_score", 450.0, "450"),
            fact("epc.energy_score_unit", "kWh/(m² year)", "kWh"),
            presence={E: True},
            findings={R: True},
        )
        add(
            "wrap",
            EP,
            (
                COVER,
                EPC.replace("prestatiecert", "prestatie-\ncert")
                .replace("12/01/2026", "12 januari 2026")
                .replace("450", "1 040,50")
                .replace("EPC-label", "Energie-\nlabel"),
            ),
            fact("epc.label", "E", "E", 2),
            fact("epc.issue_date", "2026-01-12", "12 januari", 2),
            fact("epc.energy_score", 1040.5, "1 040,50", 2),
            presence={E: True},
            findings={R: True},
        )
        add(
            "advert",
            "UNKNOWN",
            "Te koop met energieprestatiecertificaat\nVEKA\n"
            + ADDRESS
            + "\nEPC-label: E\nDatum van opmaak: 12/01/2026",
            assoc="UNVERIFIED",
            forbid=("epc.label",),
            presence={E: False},
            findings={R: False},
        )
        add(
            "missing",
            EP,
            "Energieprestatiecertificaat\nVEKA\n" + ADDRESS + "\nEPC-label: E",
            label,
            presence={E: False},
        )
        add(
            "expiry",
            EP,
            EPC + "Geldig tot: 19/02/2025",
            label,
            forbid=("epc.valid_until",),
            presence={E: False},
        )
        add(
            "nonres",
            EP,
            EPC.replace("EPC Residentieel", "Bestemming: niet-residentieel"),
            fact("epc.residential", False, "niet-residentieel"),
            presence={E: False},
            findings={R: False},
        )
        add(
            "wrong",
            EP,
            EPC.replace("42,", "43,"),
            label,
            assoc="MISMATCH",
            presence={E: False},
            findings={R: False},
        )
        add(
            "box",
            EP,
            EPC + "Busnummer: 3\nBusnummer: 4",
            assoc="MISMATCH",
            presence={E: False},
            findings={R: False},
        )
        add(
            "conflict",
            EP,
            EPC + "Energielabel: B",
            forbid=("epc.label",),
            presence={E: False},
            findings={R: False},
        )
        add(
            "negative",
            EL,
            ELECTRICAL,
            fact("electrical.conforming", False, "niet-conform"),
            presence={INSPECTION: True},
            findings={N: True},
        )
        add(
            "french",
            EL,
            FR,
            fact("electrical.conforming", False, "non conforme"),
            fact("electrical.inspection_date", "2026-02-05", "février"),
            fact("electrical.violation", "Terre absente", "Terre"),
            fact("electrical.follow_up", "Nouveau contrôle requis", "Nouveau"),
            lang="fr",
            presence={INSPECTION: True},
            findings={N: True},
        )
        add(
            "qualified",
            EL,
            ELECTRICAL.replace(
                "Besluit: niet-conform",
                "De installatie is conform met het AREI, behalve de badkamer.",
            ),
            forbid=("electrical.conforming",),
            presence={INSPECTION: False},
        )
        add(
            "asbestos",
            "ASBESTOS_CERTIFICATE",
            ASBESTOS.replace("privatieve delen", "gemeenschappelijke delen")
            + "Aanbeveling: Jaarlijks controleren",
            fact("asbestos.variant", "COMMON_PARTS", "gemeenschappelijke"),
            fact("asbestos.recommendation", "Jaarlijks controleren", "Jaarlijks"),
            presence={"FL_ASBESTOS_REQUIRED": False, "FL_ASBESTOS_COMMON_PARTS": True},
        )
        add("full", SO, SOIL, soil, presence={S: True})
        add(
            "partial",
            SO,
            SOIL + "Dit bodemattest heeft betrekking op een deel van het perceel.",
            soil,
            fact("soil.scope", "PARTIAL_PARCEL", "deel"),
            presence={S: False},
        )
        add(
            "neighbor",
            SO,
            SOIL.replace("CaPaKey: " + OTHER, "Aangrenzend perceel: " + OTHER),
            fact("soil.parcel.capakey", PARCEL, PARCEL),
            presence={S: False},
        )
        add(
            "request",
            "PROPERTY_INFORMATION",
            REQUEST,
            fact("information.request_date", "2025-04-02", "02/04/2025"),
            manual=SO,
            forbid=("soil.parcel.capakey",),
            presence={S: False},
        )
        add(
            "mixedfamilies",
            "UNKNOWN",
            (EPC, SOIL),
            manual=SO,
            assoc="UNVERIFIED",
            forbid=("soil.parcel.capakey",),
            presence={S: False, E: False},
        )
        add(
            "water",
            F,
            WATER.replace("rapport ", "rapport\n"),
            fact("flood.p_score", "B", "B"),
            fact("flood.g_score", "C", "C"),
            fact("flood.issue_date", "2026-06-13", "13/06"),
        )
        add(
            "legend",
            F,
            WATER.replace("Perceelscore", "Legende\nPerceelscore"),
            forbid=("flood.p_score", "flood.g_score"),
        )
        add(
            "multi",
            F,
            WATER + "CaPaKey: " + OTHER,
            assoc="POSSIBLE_MATCH",
            forbid=("flood.p_score", "flood.g_score"),
        )
        add(
            "map",
            "UNKNOWN",
            WATER.split("\n", 1)[1],
            assoc="UNVERIFIED",
            forbid=("flood.p_score", "flood.g_score"),
        )
        add(
            "fonds",
            SY,
            "Renseignements article 3.94\n"
            + IDENTITY_FR
            + "Fonds | Lot | Immeuble\nFonds de réserve | 0,00 EUR | EUR 7.480,30",
            fact("co.reserve_capital", "0.00", "0,00", currency="EUR", context="LOT"),
            fact("co.reserve_capital", "7480.30", "7.480", currency="EUR", context="BUILDING"),
            lang="fr",
        )
        add(
            "orphan",
            SY,
            "Syndicusinformatie\n"
            + IDENTITY_NL
            + "Fonds | Kavel | Gebouw\nReservekapitaal | EUR 740,00",
            forbid=("co.reserve_capital",),
        )
        add(
            "bundle",
            SY,
            (BUNDLE, DECISIONS),
            fact("co.working_capital", "0.00", "0,00", currency="EUR", context="LOT"),
            fact("co.working_capital", "5300.05", "5.300", currency="EUR", context="BUILDING"),
            fact("co.decision_status", "PROPOSED", "voorgesteld", 2, group="work_2"),
            fact("co.decision_status", "APPROVED", "goedgekeurd", 2, group="work_5"),
        )
        add(
            "meeting",
            "AGM_MINUTES",
            AGM_FR.replace("assemblée générale", "assemblée\ngénérale"),
            fact("co.decision_status", "APPROVED", "approuvé", group="work_1"),
            lang="fr",
        )
        add(
            "invite",
            "UNKNOWN",
            "Uitnodiging gewone algemene vergadering\n"
            + IDENTITY_NL
            + "Agendapunt 1: dakrenovatie",
            assoc="UNVERIFIED",
            forbid=("co.decision_status",),
        )
        for kind, pair in SAMPLES.items():
            for language, sample in zip(("nl", "fr"), pair, strict=True):
                add(
                    kind.value.lower() + "-" + language,
                    kind.value,
                    sample,
                    fact("co.address", "Teststraat 42, 9000 Gent", "Teststraat"),
                    lang=language,
                )
        for mode in ("scan", "rotated", "low", "skew", "mixed", "fr"):
            french = mode == "fr"
            add(
                "scan-" + mode,
                EL,
                FR if french else ELECTRICAL,
                fact(
                    "electrical.conforming",
                    False,
                    "non conforme" if french else "niet-conform",
                    2 if mode == "mixed" else 1,
                ),
                lang="fr" if french else "nl",
                mode=mode,
                presence={INSPECTION: True},
                findings={N: True},
            )
    manifest = dict(
        material="SYNTHETIC",
        split=split,
        evaluation_date="2026-11-12",
        property_snapshot="anchor.json",
        snapshot_sha256=hashlib.sha256(raw).hexdigest(),
        documents=docs,
    )
    path = root / "manifest.json"
    path.write_text(json.dumps(manifest, sort_keys=True, indent=2))
    print(split, len(docs), hashlib.sha256(path.read_bytes()).hexdigest())
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-only", action="store_true")
    parser.add_argument(
        "--font", help="Render a separate French development control using a local font"
    )
    args = parser.parse_args()
    if args.font:
        build("DEVELOPMENT", font=args.font)
    else:
        build("REGRESSION", scans=not args.native_only)
        build("HOLDOUT")
