from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
INDEX_PATH = ROOT / "review_sheets" / "index.json"
DECISIONS_PATH = ROOT / "review_decisions.jsonl"
MANIFEST_PATH = ROOT / "dataset_manifest.json"
TAXONOMY_PATH = ROOT.parent / "_taxonomy_final.json"
DIFFICULTIES = {"easy", "medium", "hard"}


def load_taxonomy() -> dict[str, str]:
    data = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    return {
        sub["code"]: major["code"]
        for major in data
        for sub in major.get("subcategories", [])
    }


def load_decisions() -> list[dict[str, Any]]:
    if not DECISIONS_PATH.exists():
        return []
    rows = []
    for line in DECISIONS_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def validate_label(label: dict[str, Any], major_by_sub: dict[str, str]) -> None:
    text_in_image = label.get("text_in_image")
    if not isinstance(text_in_image, bool):
        raise ValueError("text_in_image must be boolean")
    if not str(label.get("notes", "")).strip():
        raise ValueError("notes is required")

    status = label.get("label_status")
    if status == "excluded":
        if label.get("has_hazard") is not None:
            raise ValueError("excluded label must have has_hazard=null")
        if label.get("major_category") or label.get("subcategory") or label.get("difficulty"):
            raise ValueError("excluded label must not contain category or difficulty")
        if not str(label.get("exclude_reason", "")).strip():
            raise ValueError("excluded label requires exclude_reason")
        return

    if status != "reviewed":
        raise ValueError("label_status must be reviewed or excluded")
    has_hazard = label.get("has_hazard")
    if not isinstance(has_hazard, bool):
        raise ValueError("reviewed label requires boolean has_hazard")
    if label.get("difficulty") not in DIFFICULTIES:
        raise ValueError("invalid difficulty")
    major = str(label.get("major_category", "")).strip()
    sub = str(label.get("subcategory", "")).strip()
    if has_hazard:
        if not major or not sub:
            raise ValueError("positive label requires major_category and subcategory")
        if major_by_sub.get(sub) != major:
            raise ValueError(f"subcategory {sub!r} does not belong to {major!r}")
    elif major or sub:
        raise ValueError("negative label must not contain category fields")


def main() -> int:
    parser = argparse.ArgumentParser(description="Record direct AI labels for one review batch")
    parser.add_argument("--batch", required=True, help="key in review_sheets/index.json, e.g. batch_03.jpg")
    parser.add_argument("--labels", type=Path, required=True, help="JSON array of labels keyed by batch index")
    args = parser.parse_args()

    index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    if args.batch not in index:
        raise SystemExit(f"unknown batch: {args.batch}")
    batch_items = {item["index"]: item for item in index[args.batch]}
    labels = json.loads(args.labels.read_text(encoding="utf-8"))
    major_by_sub = load_taxonomy()
    existing = load_decisions()
    existing_paths = {row["source_path"] for row in existing}
    review_time = datetime.now().astimezone().isoformat(timespec="seconds")

    additions = []
    for label in labels:
        pos = int(label["index"])
        if pos not in batch_items:
            raise ValueError(f"index {pos} is not in {args.batch}")
        item = batch_items[pos]
        validate_label(label, major_by_sub)
        if item["source_path"] in existing_paths:
            continue
        additions.append({
            "source_path": item["source_path"],
            "file": item["file"],
            "has_hazard": label.get("has_hazard"),
            "major_category": str(label.get("major_category", "")).strip(),
            "subcategory": str(label.get("subcategory", "")).strip(),
            "difficulty": str(label.get("difficulty", "")).strip(),
            "text_in_image": label["text_in_image"],
            "notes": str(label["notes"]).strip(),
            "reviewer": "Codex AI",
            "review_time": review_time,
            "label_status": label["label_status"],
            "label_source": "ai_direct",
            **({"exclude_reason": str(label["exclude_reason"]).strip()} if label["label_status"] == "excluded" else {}),
        })
        existing_paths.add(item["source_path"])

    if additions:
        with DECISIONS_PATH.open("a", encoding="utf-8", newline="\n") as handle:
            for row in additions:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    rows = existing + additions
    total = len(json.loads(MANIFEST_PATH.read_text(encoding="utf-8")).get("items", []))
    reviewed = sum(1 for row in rows if row.get("label_status") == "reviewed")
    excluded = sum(1 for row in rows if row.get("label_status") == "excluded")
    positive = sum(1 for row in rows if row.get("has_hazard") is True)
    negative = sum(1 for row in rows if row.get("has_hazard") is False)
    print(
        f"batch={args.batch} added={len(additions)} total={len(rows)}/{total} "
        f"reviewed={reviewed} excluded={excluded} positive={positive} negative={negative}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
