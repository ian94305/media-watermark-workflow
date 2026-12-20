"""Bind independent detector observations to the exact tested file by SHA-256."""
import argparse
import json
import sys
from pathlib import Path

from media import info, compare, require


def build(source, variants, evidence):
    original = info(source)
    files = {"original": original}
    checks = {}
    for key, path in variants.items():
        require(key in ("A", "B", "C", "D"), "Use A, B, C or D")
        result = compare(source, path)
        require(result["before"] == original, "Original changed during comparison")
        files[key] = result["after"]
        checks[key] = result["differences"]
    for row in evidence:
        require(row["sha256"] in {v["sha256"] for v in files.values()}, "Unknown file digest")
        require(all(isinstance(row[k], str) and row[k].strip() for k in
                    ("tool", "date", "signal", "result", "scope")), "Incomplete evidence")
    rows = []
    for label, file in files.items():
        matches = [e for e in evidence if e["sha256"] == file["sha256"]]
        rows.append(dict(label=label, media=file, differences=checks.get(label, []),
                         observations=matches, evidence_status="recorded" if matches else "not_tested"))
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    for key in "ABCD":
        cli.add_argument("--" + key, type=Path)
    cli.add_argument("--evidence", type=Path)
    cli.add_argument("--report", type=Path, required=True)
    args = cli.parse_args()
    variants = {key: getattr(args, key) for key in "ABCD" if getattr(args, key)}
    evidence = json.loads(args.evidence.read_text(encoding="utf-8-sig")) if args.evidence else []
    require(isinstance(evidence, list), "Expected an evidence array")
    rows = build(args.original, variants, evidence)
    with args.report.open("x", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    for row in rows:
        print(row["label"], row["media"]["sha256"], row["evidence_status"], row["differences"])
    return 3 if any(r["differences"] for r in rows) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"Error: {exc}")
