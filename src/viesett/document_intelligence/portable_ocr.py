"""Local PDFium/Tesseract worker. All PDF and raster data stays in pipes or memory."""

import io
import json
import re
import resource
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

from viesett.document_intelligence.epc_scale import read_scale
from viesett.document_intelligence.process_health import ocr_interruption, oom_kill_count
from viesett.domain.intelligence import PageTextState, TextPage

LANGUAGES = ["nld", "fra"]


def fail(code: str) -> NoReturn:
    print(code, end="")
    raise SystemExit(1)


def render_page(
    content: bytes, number: int, seconds: float, side: str, pixels: str, max_input: str
) -> tuple[bytes, str | None]:
    oom_before = oom_kill_count()
    try:
        child = subprocess.run(
            [
                sys.executable,
                "-m",
                "viesett.document_intelligence.raster",
                str(number),
                side,
                pixels,
                max_input,
            ],
            input=content,
            capture_output=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return b"", "ocr_raster_timeout"
    if child.returncode < 0:
        return b"", ocr_interruption(child.returncode, oom_before)
    if child.returncode:
        for reason in ("ocr_pixel_limit", "ocr_resource_exhausted"):
            if child.stdout == reason.encode():
                return b"", reason
        return b"", "ocr_render_failed"
    return child.stdout, None


def main() -> None:
    from PIL import Image, ImageOps  # type: ignore[import-not-found]
    from tesserocr import PSM, RIL, PyTessBaseAPI, iterate_level, tesseract_version  # type: ignore[import-not-found]

    root, seconds, side, pixels, max_text, max_input, *page_args = sys.argv[1:]
    numbers = list(map(int, page_args))
    if (
        not 0 < len(numbers) <= 40
        or len(set(numbers)) != len(numbers)
        or not all(1 <= i <= 500 for i in numbers)
    ):
        fail("ocr_page_limit")
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    language_data = Path(root)
    if not language_data.is_absolute() or not all(
        (language_data / f"{language}.traineddata").is_file() for language in LANGUAGES
    ):
        fail("ocr_languages_unavailable")
    content = sys.stdin.buffer.read(int(max_input) + 1)
    if len(content) > int(max_input):
        fail("ocr_render_failed")
    Image.MAX_IMAGE_PIXELS = int(pixels)
    pages = []
    derived_bytes = 0
    with PyTessBaseAPI(path=root, lang="+".join(LANGUAGES), oem=1) as api:
        for index, number in enumerate(numbers):
            raster, failure = render_page(content, number, float(seconds), side, pixels, max_input)
            if failure:
                pages.append(
                    TextPage(
                        number=number, text="", state=PageTextState.FAILED, failure_code=failure
                    )
                )
                if failure in {"ocr_resource_exhausted", "ocr_process_interrupted"}:
                    pages.extend(
                        TextPage(
                            number=skipped,
                            text="",
                            state=PageTextState.NOT_PROCESSED,
                            failure_code=failure,
                        )
                        for skipped in numbers[index + 1 :]
                    )
                    break
                continue
            with Image.open(io.BytesIO(raster), formats=["PNG"]) as image:
                if max(image.size) > int(side) or image.width * image.height > int(pixels):
                    fail("ocr_pixel_limit")
                api.SetImage(image)
                api.Recognize()
                iterator = api.GetIterator()
                lines: list[str] = []
                score_rows = []
                if iterator is not None:
                    for line in iterate_level(iterator, RIL.TEXTLINE):
                        if line.Empty(RIL.TEXTLINE):
                            continue
                        value = line.GetUTF8Text(RIL.TEXTLINE)
                        if value and line.Confidence(RIL.TEXTLINE) >= 75:
                            if (
                                lines
                                and lines[-1].casefold() == "energielabel"
                                and re.match(r"(?i)^\s*-?\d{1,4}(?:[,.]\d+)?\s+kwh\b", value)
                            ):
                                score_rows.append(line.BoundingBox(RIL.TEXTLINE)[3])
                            lines.append(value.strip())
                page_text = "\n".join(lines)
                api.Clear()
                grade = None
                if number == 1 and score_rows:

                    def row(y: int) -> bytes:
                        return bytes(image.crop((0, y, image.width, y + 1)).tobytes())

                    def glyph(box: tuple[int, int, int, int], threshold: int) -> tuple[str, int]:
                        tile = image.crop(box).point(
                            [255 if v < threshold else 0 for v in range(256)]
                        )
                        bounds = ImageOps.invert(tile).getbbox()
                        if not bounds:
                            return "", 0
                        letter = tile.crop(bounds)
                        if not (
                            image.width * 0.010 < letter.height < image.width * 0.018
                            and 0.29 < letter.width / letter.height < 2.2
                        ):
                            return "", 0
                        patch = ImageOps.expand(
                            letter.resize((letter.width * 3, letter.height * 3)), 18, 255
                        )
                        api.SetPageSegMode(PSM.SINGLE_CHAR)
                        api.SetVariable("tessedit_char_whitelist", "ABCDEF+")
                        api.SetImage(patch)
                        return api.GetUTF8Text().strip(), api.MeanTextConf()

                    mode = api.GetPageSegMode()
                    try:
                        grade = read_scale(page_text, score_rows, image.size, row, glyph)
                    except (RuntimeError, ValueError, OSError):
                        grade = None
                    finally:
                        api.Clear()
                        api.SetVariable("tessedit_char_whitelist", "")
                        api.SetPageSegMode(mode)
                    if grade:
                        page_text += "\n" + grade
            derived_bytes += len(page_text.encode())
            if derived_bytes > int(max_text):
                fail("ocr_text_limit")
            pages.append(TextPage(number=number, text=page_text, scale_label=grade))
    print(
        json.dumps(
            {
                "engine": "tesseract",
                "version": tesseract_version().splitlines()[0],
                "languages": LANGUAGES,
                "pages": [page.model_dump(mode="json") for page in pages],
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except ImportError:
        fail("ocr_unavailable")
    except MemoryError:
        fail("ocr_resource_exhausted")
    except Exception:
        fail("ocr_engine_failed")
