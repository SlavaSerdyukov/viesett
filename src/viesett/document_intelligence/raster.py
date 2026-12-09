"""Single-page PDF rendering in an isolated subprocess."""

import io
import math
import sys
from typing import Protocol

from viesett.document_intelligence.pdf import ExtractionFailure


class PdfRasterizer(Protocol):
    def render(self, content: bytes, number: int) -> bytes: ...


class PDFiumRasterizer:
    def __init__(self, max_side: int, max_pixels: int) -> None:
        self.max_side = max_side
        self.max_pixels = max_pixels

    def render(self, content: bytes, number: int) -> bytes:
        import pypdfium2 as pdfium  # type: ignore[import-not-found]

        with pdfium.PdfDocument(content) as document:
            if not 1 <= number <= len(document):
                raise ExtractionFailure("ocr_render_failed")
            page = document[number - 1]
            try:
                w, h = page.get_size()
                if not all(math.isfinite(side) and 1 <= side <= 20_000 for side in (w, h)):
                    raise ExtractionFailure("ocr_pixel_limit")
                # Reserve one pixel for PDFium's upward rounding.
                scale = min(3.0, (self.max_side - 1) / max(w, h))
                if math.ceil(w * scale) * math.ceil(h * scale) > self.max_pixels:
                    scale = min(
                        scale,
                        math.sqrt(self.max_pixels / (w * h)) - 1 / min(w, h),
                    )
                if scale <= 0 or math.ceil(w * scale) * math.ceil(h * scale) > self.max_pixels:
                    raise ExtractionFailure("ocr_pixel_limit")
                bitmap = page.render(scale=scale, grayscale=True, may_draw_forms=False)
                try:
                    if (
                        max(bitmap.width, bitmap.height) > self.max_side
                        or bitmap.width * bitmap.height > self.max_pixels
                    ):
                        raise ExtractionFailure("ocr_pixel_limit")
                    with io.BytesIO() as data:
                        bitmap.to_pil().save(data, format="PNG")
                        return data.getvalue()
                finally:
                    bitmap.close()
            finally:
                page.close()


def main() -> None:
    try:
        number, max_side, max_pixels, max_bytes = map(int, sys.argv[1:])
        if not (
            1 <= number <= 500
            and 256 <= max_side <= 3000
            and 65_536 <= max_pixels <= 9_000_000
            and 1 <= max_bytes <= 50 * 1024 * 1024
        ):
            raise ExtractionFailure("ocr_pixel_limit")
        content = sys.stdin.buffer.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise ExtractionFailure("ocr_render_failed")
        rasterizer: PdfRasterizer = PDFiumRasterizer(max_side, max_pixels)
        sys.stdout.buffer.write(rasterizer.render(content, number))
    except ExtractionFailure as failure:
        print(failure.code, end="")
        raise SystemExit(1) from None
    except MemoryError:
        print("ocr_resource_exhausted", end="")
        raise SystemExit(1) from None
    except Exception:
        print("ocr_render_failed", end="")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
