"""Optional Tesseract worker. Invoke with an isolated Python containing tesserocr and Pillow."""

import argparse
import io
import json
import os
import resource
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

from PIL import Image  # type: ignore[import-not-found]
from tesserocr import RIL, PyTessBaseAPI, iterate_level, tesseract_version  # type: ignore[import-not-found]

from viesett.document_intelligence.process_health import ocr_interruption, oom_kill_count

MAX_BYTES = 50 * 1024 * 1024
MAX_PIXELS = 5_760_000


def fail(code: str) -> NoReturn:
    print(code, end="")
    raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rasterizer", type=Path, required=True)
    parser.add_argument("--tessdata", type=Path, required=True)
    parser.add_argument("pages", type=int, nargs="+")
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (75, 75))
    if (
        len(args.pages) > 40
        or len(set(args.pages)) != len(args.pages)
        or not all(1 <= i <= 500 for i in args.pages)
    ):
        fail("ocr_page_limit")
    if not args.rasterizer.is_absolute() or not args.tessdata.is_absolute():
        fail("ocr_unavailable")
    languages = ["nld", "fra"]
    if not all((args.tessdata / (lang + ".traineddata")).is_file() for lang in languages):
        fail("ocr_languages_unavailable")
    content = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        fail("ocr_render_failed")
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    pages = []
    text_bytes = 0
    with PyTessBaseAPI(path=str(args.tessdata), lang="+".join(languages), oem=1) as api:
        for index, page in enumerate(args.pages):
            oom_before = oom_kill_count()
            failure = None
            try:
                raster = subprocess.run(
                    [str(args.rasterizer), str(page)],
                    input=content,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    env={"PATH": os.defpath},
                    check=False,
                )
            except subprocess.TimeoutExpired:
                failure = "ocr_raster_timeout"
            else:
                if raster.returncode < 0:
                    failure = ocr_interruption(raster.returncode, oom_before)
                elif raster.returncode:
                    fail(
                        "ocr_pixel_limit"
                        if raster.stdout == b"ocr_pixel_limit"
                        else "ocr_render_failed"
                    )
            if failure:
                pages.append(
                    {"number": page, "text": "", "state": "FAILED", "failure_code": failure}
                )
                pages.extend(
                    {
                        "number": number,
                        "text": "",
                        "state": "NOT_PROCESSED",
                        "failure_code": failure,
                    }
                    for number in args.pages[index + 1 :]
                )
                break
            with Image.open(io.BytesIO(raster.stdout), formats=["PNG"]) as image:
                if max(image.size) > 2400 or image.width * image.height > MAX_PIXELS:
                    fail("ocr_pixel_limit")
                api.SetImage(image)
                api.Recognize()
                level = RIL.TEXTLINE
                iterator = api.GetIterator()
                lines = []
                if iterator is not None:
                    for line in iterate_level(iterator, level):
                        if line.Empty(level):
                            continue
                        value = line.GetUTF8Text(level)
                        if value and line.Confidence(level) >= 75:
                            lines.append(value.strip())
                text = "\n".join(lines)
                api.Clear()
            text_bytes += len(text.encode())
            if text_bytes > 2_000_000:
                fail("ocr_text_limit")
            pages.append({"number": page, "text": text})
    print(
        json.dumps(
            {
                "engine": "tesseract",
                "version": tesseract_version().splitlines()[0],
                "languages": languages,
                "pages": pages,
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except MemoryError:
        fail("ocr_resource_exhausted")
    except Exception:
        fail("ocr_engine_failed")
