"""Summarize only the fictional M11 evaluation runs. Prints aggregate Markdown."""

import json
from collections import Counter
from pathlib import Path
from statistics import median

from viesett.tools.evaluate_corpus import CorpusManifest

ROOT = Path(".local/m11")


def ratio(hits: int, total: int) -> str:
    return f"{hits}/{total} ({hits / total:.1%})" if total else "—"


def results(name: str, split: str) -> dict[str, dict[str, str]]:
    manifest = CorpusManifest.model_validate_json(
        (ROOT / f"synthetic-{split}" / "manifest.json").read_bytes()
    )
    report = json.loads((ROOT / f"{name}.json").read_bytes())
    if not (
        report["material"] == manifest.material == "SYNTHETIC"
        and report["split"] == manifest.split == split.upper()
        and report["evaluated_documents"]
        == len(manifest.documents)
        == len(report["document_coverage"])
    ):
        raise ValueError("Incomplete or unexpected synthetic run")
    groups: dict[str, Counter[str]] = {}
    times: dict[str, list[float]] = {}
    for i, (expected, actual) in enumerate(
        zip(manifest.documents, report["document_coverage"], strict=True), 1
    ):
        assert actual["document_number"] == i
        scores: dict[str, int] = actual["scores"]
        method = "Native"
        if expected.expected_layout_class == "SCAN":
            method = "Mixed" if actual.get("pages", 0) > 1 else "Scan"
        for label in ("All", expected.expected_family.value, expected.language, method):
            c = groups.setdefault(label, Counter())
            times.setdefault(label, []).append(actual["elapsed_ms"])
            c.update(scores)
            c["documents"] += 1
            c["auto"] += actual.get("predicted_kind") == expected.expected_family
            c["effective"] += actual.get("kind") == expected.expected_family
            c["unknown"] += actual.get("predicted_kind") == "UNKNOWN"
            c["wrong_positive"] += actual.get("predicted_kind") not in {
                None,
                "UNKNOWN",
                expected.expected_family,
            }
            c["stop"] += "kind" not in actual
            c["association_n"] += expected.expected_association is not None
            c["ocr_pages"] += actual.get("ocr_pages", 0)
            c["read"] += actual.get("usable_ocr_pages", 0)
            for value in (actual.get("coverage") or {}).values():
                c["diagnostics"] += 1
                c[value] += 1
            for key, want in expected.expected_presence.items():
                c["positive" if want else "negative"] += 1
                c["missed" if want else "false"] += (
                    actual.get("presence", {}).get(key) == "PRESENT"
                ) != want
            for key, want in expected.expected_findings.items():
                c["finding_n"] += 1
                c["finding_ok"] += (key in actual.get("findings", [])) == want
    result = {}
    for label, c in groups.items():
        n = c["documents"]
        result[label] = {
            "Automatic family": ratio(c["auto"], n),
            "Effective family": ratio(c["effective"], n),
            "Wrong positive family": ratio(c["wrong_positive"], n),
            "UNKNOWN": ratio(c["unknown"], n),
            "No reading": ratio(c["stop"], n),
            "Precision": ratio(c["located"], c["returned"]),
            "Recall": ratio(c["located"], c["expected"]),
            "Exact value": ratio(c["exact"], c["expected"]),
            "Scope given exact value": ratio(c["scoped"], c["exact"]),
            "Page given scoped value": ratio(c["page_matches"], c["scoped"]),
            "Locator given correct page": ratio(c["located"], c["page_matches"]),
            "Forbidden returns": str(c["forbidden"]),
            "Association": ratio(c["association_correct"], c["association_n"]),
            "False completion": ratio(c["false"], c["negative"]),
            "Missed completion": ratio(c["missed"], c["positive"]),
            "Finding decisions": ratio(c["finding_ok"], c["finding_n"]),
            "Unreliable": ratio(c["UNRELIABLE"], c["diagnostics"]),
            "Unsupported": ratio(c["UNSUPPORTED"], c["diagnostics"]),
            "OCR usable": ratio(c["read"], c["ocr_pages"]),
            "OCR failed": ratio(c["ocr_pages"] - c["read"], c["ocr_pages"]),
            "Median ms": f"{median(times[label]):.1f} (n={n})",
        }
    return result


def compare(title: str, runs: dict[str, dict[str, dict[str, str]]]) -> None:
    print(f"\n## {title}\n")
    print("|Metric|" + "|".join(runs) + "|\n|---|" + "---|" * len(runs))
    first = next(iter(runs.values()))
    for key in first["All"]:
        print("|" + key + "|" + "|".join(r["All"][key] for r in runs.values()) + "|")
    for keys in (
        ["Automatic family", "Precision", "Recall", "Association", "Median ms"],
        [
            "Wrong positive family",
            "UNKNOWN",
            "False completion",
            "Missed completion",
            "Finding decisions",
        ],
        [
            "Exact value",
            "Scope given exact value",
            "Page given scoped value",
            "Locator given correct page",
            "Unreliable",
            "Unsupported",
            "OCR usable",
        ],
    ):
        print("\n|Group|Run|" + "|".join(keys) + "|\n|---|---|" + "---|" * len(keys))
        for label in sorted(set(first) - {"All"}):
            for name, data in runs.items():
                print(
                    "|"
                    + label
                    + "|"
                    + name
                    + "|"
                    + "|".join(data[label][key] for key in keys)
                    + "|"
                )


if __name__ == "__main__":
    print("# M11 synthetic measurements\n")
    print("See [method, denominators and limitations](../implementation-report-m11.md).")
    compare(
        "Regression",
        {"M10": results("before", "regression"), "M11": results("after", "regression")},
    )
    compare(
        "French development control",
        {
            "M10": results("control-before", "development"),
            "M11": results("control-after", "development"),
        },
    )
    compare("Independent synthetic holdout", {"M11": results("holdout", "holdout")})
