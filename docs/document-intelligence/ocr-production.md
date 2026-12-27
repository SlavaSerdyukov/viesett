# Local OCR and page readability

M11 exposes `OCR_READING` only after a running worker reaches the OCR adapter for its current attempt. The worker records an internal attempt number in the existing job JSON under the current lease. The value carries no content, cannot be supplied by an API caller and does not apply to a later attempt. A short job can finish between two browser polls. This status covers the OCR phase through finalization and says nothing about recognition accuracy.

An unreadable, failed or unprocessed page can coexist with useful text on another page. Preserve that text and its original page number for review. Incomplete readings cannot establish certificate presence under [the M11 content policy](adapters.md#m11-current-policy). A usable OCR page can still have an unreadable date, a lost accent or an ambiguous conclusion. Inspect the PDF before relying on an observation. See the [synthetic scan results](m11-measurements.md) and [operator exercise](../private-beta/m10-m11-acceptance.md).

The bounded pypdf subprocess reads native text first. It accepts a page with at least 30 alphanumeric characters and at most 10% non-whitespace control or private-use characters. A physically empty content stream without annotation is blank. Short covers, plans, photos and other pages with content and insufficient text are OCR candidates. When their content cannot be distinguished safely, they stay unreadable for review.

| Page state | Meaning |
| --- | --- |
| `NATIVE_TEXT` | Native text passed the page gate |
| `OCR_TEXT` | OCR text passed the page gate |
| `UNREADABLE` | OCR ran and the text failed the gate |
| `BLANK` | The PDF page has no page-marking content or annotation |
| `NOT_PROCESSED` | OCR was unavailable or the request exceeded the OCR page budget |
| `FAILED` | The requested OCR page encountered a typed processing error |

Analysis records keep the one-based page number, state, usable character count, OCR attempt flag, known engine/version and a bounded failure code. The document summary carries only aggregate page counts. Accepted content retains the original PDF page numbers in citations. The classifier checks the existing heading rules on the first readable pages of incomplete PDFs and can use later pages for supporting signals. Extractors get the whole ordered page stream with gaps represented as empty text.

An unreadable page may contain relevant information. A result meeting its field and association profile is therefore PARTIAL when an unknown page gap remains. A verified blank separator can coexist with COMPLETE. MINIMAL covers recognized documents with weak structured extraction, even if the OCR engine returned legible text on every page. OCR_REQUIRED covers a complete shortage of usable text and an unreadable opening page with fewer than 160 remaining characters when no supported family can be established. Sufficient readable text of an unsupported type yields UNSUPPORTED.

## Portable worker

The PDFium binding, pypdfium2 5.15.2, reads document bytes and renders one original page in a disposable subprocess. The renderer honors PDF page rotation. Tesseract via tesserocr 2.13.0 uses Pillow 12.2.0 with Dutch and French language models. Dependencies are locked in the optional `ocr` group. Raster bytes stay in pipes and memory. Individual renderer failures can leave a typed page gap while the worker moves to subsequent pages. CoreGraphics remains available through the trusted M7 executable contract. [PDFium binding documentation](https://pypdfium2.readthedocs.io/en/stable/readme.html) · [tesserocr release](https://pypi.org/project/tesserocr/2.13.0/)

Linux images and the private-beta template select PDFium. For local setup, install the locked group and set the trusted absolute directory containing `nld.traineddata` and `fra.traineddata`. The Docker image uses the Debian trixie models in `/usr/share/tesseract-ocr/5/tessdata`. The optional CoreGraphics setup is in the compatibility guide. [Language data](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0) · [Compatibility guide](../private-beta/document-compatibility.md)

| Configuration | Default | Cap |
| --- | --- | --- |
| `VIESETT_OCR_MAX_PAGES` | 30 pages | 40 |
| `VIESETT_OCR_MAX_SIDE` | 2,400 pixels | 3,000 |
| `VIESETT_OCR_MAX_PIXELS` | 5,760,000 | 9,000,000 |
| `VIESETT_OCR_MAX_TEXT_BYTES` | 2,000,000 UTF-8 bytes | 2,000,000 |
| `VIESETT_OCR_RASTER_TIMEOUT_SECONDS` | 5 seconds per page | 10 seconds |
| `VIESETT_OCR_TIMEOUT_SECONDS` | 75 seconds | 120 seconds |
| `VIESETT_DOCUMENT_JOB_TIMEOUT_SECONDS` | 110 seconds | 180 seconds |

The portable renderer rejects page dimensions above 20,000 PDF points and checks rounded pixel dimensions before allocation. The child process group can be killed at deadline. The OCR transport caps JSON at 12 MiB. The merged stream remains subject to existing PDF upload, page, decompressed-stream and character limits. The legacy CoreGraphics adapter keeps its own fixed raster caps. A short HTTP request deadline can coexist with a longer job deadline.

The reader records `ocr_timeout`, `ocr_process_interrupted` or `ocr_resource_exhausted` for operational interruptions. Explicit allocation failure and a killed child accompanied by an increase in the bounded worker cgroup's local OOM-kill counter are evidence of resource exhaustion. An unexplained process signal remains a process interruption, including on hosts without cgroup metrics. The worker stops the raster pass on either outcome and marks remaining pages as skipped. Native text and OCR output already delivered by the adapter remain available. A killed or timed-out adapter cannot return text it had yet to send.

An empty result from a completed recognition pass remains a text-quality outcome. Known rendering and pixel-policy failures retain their own reasons. Operational failures that exhaust retries are visible as processing failures even when some pages produced useful information. [Private-beta worker settings and retry behavior](../private-beta/document-processing-worker.md)

To check the real engine using a synthetic image-only PDF:

```sh
uv sync --frozen --group ocr
VIESETT_OCR_PORTABLE=true PYTHONPATH=src:. \
  uv run --no-sync python scripts/verify_portable_ocr.py
```

The script also verifies rotation and pixel limits. The fixture is generated in memory. Both native and OCR-derived document fields pass the same parser validation and are marked DOCUMENTED with original page citations. Derived text remains in the private analysis artifact and follows source deletion. The job and page metadata contain no raw document text. OCR stays local under the existing document-processing purpose.
