from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "dataset_manifest.json"
WORKSHEET = ROOT / "review_worksheet.csv"
DECISIONS = ROOT / "review_decisions.jsonl"
SUMMARY = ROOT / "REVIEW_SUMMARY.md"
FIELDS = [
    "file", "source_path", "source_category", "candidate_kind",
    "has_hazard", "major_category", "subcategory", "difficulty",
    "text_in_image", "notes", "reviewer", "review_time", "label_status",
]


def bool_text(value: object) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    return ""


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = manifest.get("items", [])
    by_path = {item["source_path"]: item for item in items}
    decisions = [
        json.loads(line)
        for line in DECISIONS.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_decision = {row["source_path"]: row for row in decisions}
    if len(by_decision) != len(decisions):
        raise SystemExit("duplicate source_path in review decisions")
    if set(by_path) != set(by_decision):
        raise SystemExit(
            f"decision coverage mismatch: missing={len(set(by_path)-set(by_decision))} "
            f"extra={len(set(by_decision)-set(by_path))}"
        )

    # Preserve the original pending files before writing the merged result.
    worksheet_backup = ROOT / "review_worksheet.pending_backup.csv"
    manifest_backup = ROOT / "dataset_manifest.pending_backup.json"
    if not worksheet_backup.exists():
        worksheet_backup.write_bytes(WORKSHEET.read_bytes())
    if not manifest_backup.exists():
        manifest_backup.write_bytes(MANIFEST.read_bytes())

    worksheet_rows = []
    for item in items:
        decision = by_decision[item["source_path"]]
        item.update({
            "has_hazard": decision.get("has_hazard"),
            "major_category": decision.get("major_category", ""),
            "subcategory": decision.get("subcategory", ""),
            "difficulty": decision.get("difficulty", ""),
            "text_in_image": decision.get("text_in_image"),
            "notes": decision.get("notes", ""),
            "reviewer": decision.get("reviewer", ""),
            "review_time": decision.get("review_time", ""),
            "label_status": decision.get("label_status", ""),
            "label_source": decision.get("label_source", "legacy_review"),
        })
        if decision.get("label_status") == "excluded":
            item["exclude_reason"] = decision.get("exclude_reason", "")
        worksheet_rows.append({
            "file": item.get("file", ""),
            "source_path": item["source_path"],
            "source_category": item.get("source_category", ""),
            "candidate_kind": item.get("candidate_kind", ""),
            "has_hazard": bool_text(item.get("has_hazard")),
            "major_category": item.get("major_category", ""),
            "subcategory": item.get("subcategory", ""),
            "difficulty": item.get("difficulty", ""),
            "text_in_image": bool_text(item.get("text_in_image")),
            "notes": item.get("notes", ""),
            "reviewer": item.get("reviewer", ""),
            "review_time": item.get("review_time", ""),
            "label_status": item.get("label_status", ""),
        })

    with WORKSHEET.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(worksheet_rows)

    reviewed = [item for item in items if item["label_status"] == "reviewed"]
    excluded = [item for item in items if item["label_status"] == "excluded"]
    positives = [item for item in reviewed if item["has_hazard"] is True]
    negatives = [item for item in reviewed if item["has_hazard"] is False]
    split_counts = defaultdict(Counter)
    for item in items:
        split_counts[item["split"]][item["label_status"]] += 1
    major_counts = Counter(item["major_category"] for item in positives)
    label_sources = Counter(item.get("label_source", "legacy_review") for item in items)

    manifest["_meta"]["review_completed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    manifest["_meta"]["review_summary"] = {
        "reviewed": len(reviewed),
        "excluded": len(excluded),
        "positive": len(positives),
        "negative": len(negatives),
        "label_sources": dict(label_sources),
        "splits": {split: dict(counts) for split, counts in sorted(split_counts.items())},
        "positive_by_major": dict(sorted(major_counts.items())),
        "benchmark_ready": len(positives) >= 100 and len(negatives) >= 100 and all(
            counts.get("reviewed", 0) == 100 for counts in split_counts.values()
        ),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")

    lines = [
        "# Vision V2 标注复核摘要",
        "",
        "> 状态：evidence",
        "> 最后核对：2026-11-06",
        "> 来源：`review_decisions.jsonl`",
        "",
        "## 总体结果",
        "",
        "| 项目 | 数量 |",
        "|---|---:|",
        f"| 总候选 | {len(items)} |",
        f"| 可用 reviewed | {len(reviewed)} |",
        f"| 排除 excluded | {len(excluded)} |",
        f"| 正样本 | {len(positives)} |",
        f"| 负样本 | {len(negatives)} |",
        "",
        "## 分 split",
        "",
        "| split | reviewed | excluded |",
        "|---|---:|---:|",
    ]
    for split, counts in sorted(split_counts.items()):
        lines.append(f"| {split} | {counts.get('reviewed', 0)} | {counts.get('excluded', 0)} |")
    lines += [
        "",
        "## 标注来源",
        "",
        "| 来源 | 数量 | 说明 |",
        "|---|---:|---|",
        f"| ai_direct | {label_sources.get('ai_direct', 0)} | 本轮 AI 直接标注，未逐张人工确认 |",
        f"| human_confirmed_ai_prelabel | {label_sources.get('human_confirmed_ai_prelabel', 0)} | AI 初标后由用户确认 |",
        f"| legacy_review | {label_sources.get('legacy_review', 0)} | 早期人工记录，原数据未写 label_source |",
        "",
        "按当前协议，`ai_direct` 标签只能作为复核辅助。冻结正式 benchmark 前仍需人工抽检或逐张确认。",
        "",
    ]
    lines += ["", "## 正样本大类分布", "", "| 大类 | 数量 |", "|---|---:|"]
    for major, count in sorted(major_counts.items()):
        lines.append(f"| {major} | {count} |")
    lines += [
        "",
        "## 结论",
        "",
        "当前候选池**不能冻结为原计划的 100 正 / 100 负 benchmark**。",
        "",
        "- 原始 100 个正样本候选中只有 22 个最终确认为正样本；",
        "- 另有 3 个负样本候选被复核为真实隐患；",
        "- test split 只有 8 个正样本，达不到 30 个正样本的冻结门槛；",
        "- 需要补充正样本候选并重新抽样，或把目标改为更小的不平衡诊断集。",
        "",
        "在补齐正样本并与用户确认最终口径前，不应运行 `freeze_test.py`，也不应把该结果写成已完成 benchmark。",
        "",
    ]
    SUMMARY.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(manifest["_meta"]["review_summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
