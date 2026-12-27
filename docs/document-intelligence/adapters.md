# Deterministic document adapters

## M11 current policy

The [coverage audit and source review](m11-coverage.md) describes the M10 starting point. The [M11 verification report](../implementation-report-m11.md) and [measured cases](m11-measurements.md) describe the following changes.

* `signals:2.4.0` uses NFKC and removes soft hyphens for classification. Early readable pages supply headings. Additional headings anywhere can disqualify a packet. Structured requests and Waterinfo covers have their own checks. An invitation, an advertisement with the supported rejection pattern or contradictory structure stays UNKNOWN. The chosen correction is kept separately. A conclusive family wins over a conflicting selection. A selection can still guide an undecided parser, with field and association checks intact.
* `epc:2.1.0` keeps a printed label separate from a score, recognizes wrapped headings, spaced thousands and decimal commas and only records an annual unit where printed. A score-only cover cannot establish a label. A certificate reference accepts numeric identifiers and structured uppercase alphabetic codes with multiple hyphenated segments. Single words and missing references need review.
* `electrical:2.1.0` supports a bounded French RGIE heading, installation, date and explicit decision wording. An exception after a positive phrase defeats the simple assertion. `asbestos:2.1.0` keeps inspection scope, conclusion, count, advice and action distinct. Neither family establishes safety outside the documented scope.
* `soil:2.1.0` checks labelled or standalone full parcel keys and additional partial-scope wording. A neighbouring parcel mentioned in prose provides no coverage. GIR, risk, investigation and contamination statements retain distinct meanings. The property-information adapter remains separate.
* `waterinfo-report:1.2.0` reads literal P and G cover values before supported legend headings. Several full keys on the cover suppress unallocated scores. Several numbered buildings suppress an ambiguous G. Short components need a unique comparable division. Graphic symbols, colors and nearby parcels convey no grade.
* `syndic:2.1.0` and `co-ownership:1.1.0` support explicit Dutch and French building and lot headers, either column order, repeated headers and wrapped meeting titles. A page needs its own column context. An orphaned or ragged row provides no allocation. Existing exact costs, declarations, project and period rules still apply. Multi-page prose, legal clauses and arbitrary accounting tables need review.

The `certificate-content:2` policy is part of the evaluation fingerprint. A current, readable, matched document with consistent observations must also supply the required evidence below. Applicability, legal obligations, adverse findings and content checks remain separate. This is a conservative product policy. It does not authenticate a certificate.

|Family|Minimum supported evidence, subject to current date and validity checks|
|---|---|
|Residential EPC|Reference, eligible issue date, explicit residential scope and printed label|
|Asbestos|Reference, issue date, conclusion and the relevant scope variant|
|Installation|Inspection type, inspection date and explicit outcome. A documented negative outcome can satisfy the information check.|
|Soil|Reference and issue date per eligible certificate, qualifying GIR, risk or conclusion evidence and no partial scope. Together the eligible certificates must cover every selected parcel.|

Under `co-ownership-evaluation:1.2.0`, a matching packet containing an unreadable page leaves the case open for review. Its readable document observations remain available to inspect. They cannot establish an enterprise anchor, absence of arrears, financial balance, package completeness or allocation. A separate complete copy can support the check.

Keep all conflicting addresses and unit identifiers for matching. Contradictory singleton certificate readings are withheld or marked for review. A failed, pending, replaced or version-incompatible analysis cannot supply current evidence. Re-read older documents in the application before comparing results. New locators preserve analysis generation, page, normalized page-text span, parser version, extraction method and applicable context. OCR locators include the engine and version. No character offsets are inferred from the classification-only string.

## Historical version 1.0.0

This page describes the original adapter baseline. See the [M9.1A report](../implementation-report-m9-1a.md) for updated classification, soil, syndic and property information formats, correction policy and retrieval limits.

Classifier `signals:1.0.0`: distinct heading weight 0.6, issuer marker 0.2, characteristic field vocabulary 0.2. Acceptance requires score >=0.8, at least two signals and exactly one family heading. UNKNOWN is retained for weak or mixed packets. Signals and confidence are returned even when the prediction is UNKNOWN. A manual correction records a new generation without replacing the automatic prediction.

Adapters parse explicit labeled Dutch fields and narrowly recognized statements. They support next-line label values, conservative date formats (ISO or day/month/year), decimal commas and exact standardized identifiers. They do not use a language model or general layout inference. Conflicting singleton values are omitted; repeated parcels, actions, investigation references and violations remain separate. At most 300 fields are allowed; an excess fails explicitly rather than truncating facts. Text offsets refer to the retained normalized page. No missing field is converted into a guessed favorable outcome.

| Adapter | Explicit supported fields |
| --- | --- |
| `epc:1.0.0` | Certificate/reference code, labeled property address/box, issue and printed end dates, EPC label, bounded numeric kWh/m²/year score, explicit residential designation |
| `asbestos:1.0.0` | Attest/reference code, address/box, issue/end dates, asbestveilig/niet-asbestveilig conclusion, explicit material count, structured management/removal action lines, private/common/common-used scope |
| `electrical:1.0.0` | Inspection body, reference, installation address/box, inspection date/type, explicit conforming/non-conforming conclusion, structured infringement and follow-up lines |
| `soil:1.0.0` | Reference/date, cadastral division, section, parcel numbers, all explicit normalized CaPaKeys, GIR statement/recorded flag, explicit risk-ground statement, labeled soil conclusion, investigation references/advice |

An absent asbestos scope is typed UNSPECIFIED; it cannot prove private/common-part coverage. A missing validity end date is UNVERIFIED. Document presence is separate from validity and does not authenticate a signature or check an OVAM/VEKA registry. No ten-year asbestos or EPC expiry is silently synthesized. No-GIR wording means absence of recorded information, never uncontaminated soil.

EPC scores can be negative and use printed units such as `kWh/(m².jaar)`. These are preserved numerically; an absent label is never calculated from a score. The official [VEKA explanation](https://www.vlaanderen.be/bouwen-wonen-en-energie/energieprestatiecertificaten-epcs/epc-van-een-residentiele-gebouweenheid/uitleg-bij-het-epc-res?language=nl) explicitly warns that its score-to-label table is indicative rather than a replacement for the certificate's actual label.

Supported fixtures are generated small PDFs from `tests/document_fixtures.py`: fictional Teststraat identities and SYNTHETIC reference numbers. No customer documents or copied official PDF contents are committed. All four were rendered locally with macOS `sips` and inspected; this QA tool is not a runtime/CI dependency. Normal CI needs only Python and PostgreSQL.

Intentionally unsupported: image-only/mixed scans without usable text, encrypted PDFs, packet splitting, handwriting, signature validation, graphical-only EPC selection arrows, arbitrary electrical drawings, full asbestos inventories, irregular tables, multilingual template coverage, old cadastral notations without an explicit unambiguous CaPaKey, unlabeled/multicolumn addresses and automatic certificate authenticity checks. Such fields remain absent, documents UNKNOWN/OCR_REQUIRED, or checks require review. Production compatibility with a broad representative corpus remains unverified; synthetic correctness is not measured real-world extraction accuracy.
