# Document compatibility and local corpus evaluation

M7 evaluated four authorized PDFs and observed one unreadable text layer. M7.1 reevaluated the same PDFs with [page-aware local OCR](../document-intelligence/ocr-production.md). See the [M7.1 report](../implementation-report-m7-1.md) for counts and remaining compatibility limits.

M8 extends bounded reading of the residential EPC cover and Waterinfo parcel references. The buyer dossier distinguishes document readings, findings and transaction applicability. Its portable print view uses document names and page references. The source PDFs stay in private storage and can be shared separately by the buyer. See the [M8 source review](../rules/source-review-2026-12-08-m8.md).

Keep documents and manifests under the gitignored `.local/evaluation-corpus/` (or another subdirectory of repository `.local/`). The evaluator has no account/database/provider client and never uploads files. It uses the existing bounded isolated PDF parser/classifier/extractors; transient page text is not written to reports/logs. Inputs must be entitled/authorized, locally vetted material as described in [the evaluation guide](evaluation-guide.md). This tool is not a replacement for production upload safety.

`manifest.json` example, containing only local opaque IDs and expected field **names**, never expected personal values:

```json
{
  "version": "corpus:1.0.0",
  "material": "AUTHORIZED_REAL",
  "evaluation_date": "2026-11-13",
  "documents": [{
    "document_id": "sample-001",
    "file": "sample-001.pdf",
    "expected_family": "EPC",
    "language": "nl",
    "expected_layout_class": "LABELED_TEXT",
    "expected_key_fields": ["document.epc.label", "document.epc.issue_date"],
    "expected_observations": [
      {"key": "document.epc.label", "page": 1, "value": "E"}
    ],
    "forbidden_fields": ["document.soil.risk_ground"]
  }]
}
```

Families use the supported AnalysisKind vocabulary. Layouts include LABELED_TEXT, MULTI_SECTION, SCAN, COMPLEX_TABLE and UNSUPPORTED. Languages are nl, fr and unknown. Up to 100 entries are accepted with bounded manifest, anchor and PDF sizes. Absolute paths, escapes, out-of-root symlinks and duplicate opaque IDs are rejected. Do not put names, addresses, dispute details or free interview notes into metadata.

The optional observations above are fictional. For authorized material, inspect the source manually before entering any expected value. Keep the manifest private. Use only field names for sensitive fields. Each check requires an exact typed value and page. For money, use a decimal string such as `"125.00"` and supply currency, context and effective_date when known. A section may also be specified. Each extracted observation satisfies at most one check. A Boolean cannot satisfy a numeric expectation. Put the most specific expected observation first if deliberately testing overlapping checks.

The optional `manual_kind` selects the correction path while preserving automatic predictions. The family counters distinguish `classification_success` and `effective_family_success`. Check `semantic_matches` against `semantic_checks`, review the per-document mismatch counts and inspect `forbidden_field_hits`. These measure only the stated expectations. Semantic checks are counted for parsed entries. Review unavailable, failed, safety-excluded and OCR-required files separately so that failures are visible.

Only supply independently authorized, pre-vetted files. Never export quarantined documents to this harness. Local development safety checks exclude recognized active or sensitive inputs before parsing. They cannot establish production malware clearance or detect every scanned identifier.

```sh
uv run python -m viesett.tools.evaluate_corpus
uv run python -m viesett.tools.evaluate_corpus --authorized
```

Real material requires explicit operator acknowledgement; this flag is not third-party consent or legal approval. An optional local `property_snapshot` JSON filename can reference a normalized PropertySnapshot for association and bounded M3 rule-impact counts. Without it, those results are NOT_EVALUATED. The anchor is not fetched or independently verified live. Full M4 cross-document impact must be evaluated inside the private dossier workflow; the offline report states that limit.

Output aggregates classification, extraction, association and rule-code counts by family. Document-level diagnostics use ordinal numbers and include field keys, expected-field presence, important missing-field names, semantic match counts and safe OCR results. Field presence coverage includes expected fields on failed/OCR inputs in its denominator. Co-ownership extraction supplies observed language. Manifest language/layout entries describe operator expectations. Reports omit names, paths, input IDs, raw text and values. Remove temporary links and any exported identity snapshot when the run finishes.

## CoreGraphics compatibility adapter on macOS

The app worker and corpus evaluator share the same adapter selection. Use the [portable adapter](../document-intelligence/ocr-production.md) for the standard path. To select the legacy macOS adapter, set `VIESETT_OCR_EXECUTABLE` to an operator-controlled absolute executable and leave `VIESETT_OCR_PORTABLE=false`. The compatibility adapter uses Tesseract via tesserocr and Apple's local CoreGraphics PDF rasterizer. It uses a separate environment and Dutch/French assets.

From the repository root with the Swift command-line tools installed:

```sh
mkdir -p .local/ocr/tessdata
uv venv --python 3.12 .local/ocr/runtime
uv pip install --python .local/ocr/runtime/bin/python 'tesserocr==2.13.0' 'Pillow==12.2.0'
curl --fail --location --output .local/ocr/tessdata/nld.traineddata \
  https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/nld.traineddata
curl --fail --location --output .local/ocr/tessdata/fra.traineddata \
  https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/fra.traineddata
swiftc -O -module-cache-path .local/ocr/swift-cache scripts/raster_ocr_page.swift \
  -o .local/ocr/raster-ocr-page
cat > .local/ocr/worker <<EOF
#!/bin/sh
exec "$PWD/.local/ocr/runtime/bin/python" "$PWD/scripts/tesseract_ocr.py" \
  --rasterizer "$PWD/.local/ocr/raster-ocr-page" --tessdata "$PWD/.local/ocr/tessdata" "\$@"
EOF
chmod 700 .local/ocr/worker
export VIESETT_OCR_EXECUTABLE="$PWD/.local/ocr/worker"
uv run python -m viesett.tools.evaluate_corpus --root .local/evaluation-corpus --authorized
```

The worker receives PDF bytes on stdin and the original page numbers as numeric arguments. The rasterizer passes ephemeral bounded PNGs through pipes. Native pages stay native. Recognized lines below confidence 75 are discarded. Accepted pages continue through classification and extraction while remaining page gaps appear as limitations. See the [production OCR guide](../document-intelligence/ocr-production.md) for page states and limits.

Only an active workspace's READY source can create application analysis artifacts. Successful OCR text uses the same private artifact lifecycle as native text. The artifact records engine, version, languages, pages and creation time. Citations retain the original page and internal OCR metadata for affected fields. Source deletion removes OCR-derived artifacts and dependent records through the existing deletion flow. Page images are ephemeral. The document-processing purpose is unchanged. OCR and corpus runs use local processing without a cloud OCR provider, training or external document transmission.
