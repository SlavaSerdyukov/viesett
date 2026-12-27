#!/usr/bin/env python3
"""Deterministic OCR double for the browser test. The actual engine has a separate check."""

import json
import sys
import time

sys.stdin.buffer.read(1_000_000)
time.sleep(7)
print(
    json.dumps(
        {
            "engine": "browser-fixture",
            "version": "1",
            "languages": ["nld", "fra"],
            "pages": [
                {
                    "number": int(number),
                    "text": (
                        "Energieprestatiecertificaat\nVEKA\nEPC Residentieel\n"
                        "Adres: Teststraat 42, 9000 Gent\n"
                        "Certificaatnummer: SYNTHETIC-EPC-2026\n"
                        "Datum van opmaak: 12/01/2026\nGeldig tot: 12/01/2036\nEPC-label: E"
                    ),
                }
                for number in sys.argv[1:]
            ],
        }
    )
)
