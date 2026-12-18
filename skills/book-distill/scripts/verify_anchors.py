#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Book-distill source-evidence verifier.

New anchors.json format: each anchor object has claim, source_chapter, evidence,
and page or paragraph_id. Legacy string anchors are accepted as manual-review
items only; they are never reported as verified.

Statuses: hit=source evidence/numbers/locator found; cross=source found outside
the primary chapter (B); review_*=human review needed (B); miss=evidence absent (C).
Exit codes: 0=all hit; 1=review/cross-chapter; 2=evidence miss; 3=input error.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
import unicodedata
from decimal import Decimal
from typing import Any

_NUMBER_RE = re.compile(
    r"(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
    r"(?P<unit>万亿|千亿|百亿|十亿|亿|千万|百万|十万|万|千|百)?(?P<pct>%)?"
)
_UNIT = {
    "": Decimal("1"), "百": Decimal("100"), "千": Decimal("1000"),
    "万": Decimal("10000"), "十万": Decimal("100000"),
    "百万": Decimal("1000000"), "千万": Decimal("10000000"),
    "亿": Decimal("100000000"), "十亿": Decimal("1000000000"),
    "百亿": Decimal("10000000000"), "千亿": Decimal("100000000000"),
    "万亿": Decimal("1000000000000"),
}


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    return "".join(ch for ch in value if not ch.isspace() and not unicodedata.category(ch).startswith("P"))


def numeric_facts(value: str) -> list[tuple[str, str]]:
    result = []
    for match in _NUMBER_RE.finditer(unicodedata.normalize("NFKC", value)):
        number = Decimal(match.group("num").replace(",", "")) * _UNIT[match.group("unit") or ""]
        result.append(("percent" if match.group("pct") else "number", format(number.normalize(), "f")))
    return result


def load_chapters(chapters_dir: str) -> dict[str, str]:
    chapters = {}
    for filename in sorted(os.listdir(chapters_dir)):
        match = re.match(r"(ch\d+)", filename)
        if match and filename.endswith(".txt"):
            with open(os.path.join(chapters_dir, filename), encoding="utf-8", errors="replace") as handle:
                chapters[match.group(1)] = handle.read()
    return chapters


def check_anchor(anchor: Any, primary: str, chapters: dict[str, str]) -> tuple[str, str, dict[str, Any]]:
    if isinstance(anchor, str):
        return "review_no_evidence", "旧版字符串锚点没有原文证据字段，不能自动判命中", {}
    if not isinstance(anchor, dict):
        return "review_invalid_format", "锚点必须是字符串（旧格式人工复核）或对象", {}

    claim = str(anchor.get("claim", "")).strip()
    evidence = str(anchor.get("evidence", "")).strip()
    source_chapter = str(anchor.get("source_chapter") or primary).strip()
    locator = str(anchor.get("page") or anchor.get("paragraph_id") or anchor.get("locator") or "").strip()
    meta = {"claim": claim, "source_chapter": source_chapter,
            "page": anchor.get("page"), "paragraph_id": anchor.get("paragraph_id"),
            "evidence": evidence}

    if not claim:
        return "review_missing_claim", "缺少 claim 字段", meta
    if not evidence:
        return "review_no_evidence", "缺少 evidence 原文片段；不可用数字散点命中代替回书核验", meta
    evidence_norm = normalize_text(evidence)
    if len(evidence_norm) < 8:
        return "review_evidence_too_short", "证据片段少于8个有效字符，定位能力不足", meta

    primary_hit = source_chapter in chapters and evidence_norm in normalize_text(chapters[source_chapter])
    if not primary_hit:
        # If declared chapter is wrong or the excerpt is absent there, search the
        # whole book and retain the actual chapter as a cross-chapter B review.
        cross_hits = [chapter for chapter, chapter_text in chapters.items()
                      if evidence_norm in normalize_text(chapter_text)]
        if not cross_hits:
            return "miss", f"原文证据片段未在 {source_chapter} 找到（全书检索也未命中）", meta
        source_chapter = cross_hits[0]
        meta["source_chapter"] = source_chapter

    claim_numbers = numeric_facts(claim)
    evidence_numbers = numeric_facts(evidence)
    if claim_numbers and not all(number in evidence_numbers for number in claim_numbers):
        return "review_number_mismatch", (
            f"claim 数字 {claim_numbers} 未全部出现在证据片段数字 {evidence_numbers} 中；"
            "检查单位换算、口径或锚点是否写错"
        ), meta
    if not claim_numbers:
        return "review_non_arabic_number", "未识别到阿拉伯数字；中文数字/分数/口径仍需人工逐项核对", meta
    if not locator:
        return "review_missing_locator", "证据片段命中，但缺 page / paragraph_id 定位信息", meta
    if primary and source_chapter != primary:
        return "cross", f"证据在 {source_chapter} 命中，和主标章 {primary} 不同；需人工复核语境并标为B", meta
    return "hit", f"原文证据、数字与定位均在 {source_chapter} 命中", meta


def main() -> int:
    parser = argparse.ArgumentParser(description="数字锚点回书核验：以原文证据片段为核验对象")
    parser.add_argument("--chapters-dir", required=True)
    parser.add_argument("--anchors", required=True, help="anchors.json 路径")
    parser.add_argument("--out", help="报告输出 JSON 路径")
    args = parser.parse_args()
    try:
        chapters = load_chapters(args.chapters_dir)
        if not chapters:
            print("[ERROR] chapters 目录为空或命名不符 chNN.txt", file=sys.stderr)
            return 3
        with open(args.anchors, encoding="utf-8-sig") as handle:
            items = json.load(handle)
        if not isinstance(items, list) or not items:
            raise ValueError("anchors.json 顶层必须是非空数组；零锚点不得自动通过")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 3

    report = []
    exit_code = 0
    for item in items:
        if not isinstance(item, dict):
            report.append({"status": "review_invalid_item", "detail": "期条目必须是对象"})
            exit_code = max(exit_code, 1)
            continue
        episode = item.get("episode", "?")
        primary = str(item.get("chapter", ""))
        anchors = item.get("anchors")
        if not isinstance(anchors, list) or not anchors:
            report.append({"episode": episode, "primary_chapter": primary,
                           "status": "review_missing_anchors",
                           "detail": "本期 anchors 缺失或为空；不能以零条锚点视为自动通过"})
            exit_code = max(exit_code, 1)
            continue
        for anchor in anchors:
            status, detail, meta = check_anchor(anchor, primary, chapters)
            claim = anchor if isinstance(anchor, str) else anchor.get("claim", "") if isinstance(anchor, dict) else str(anchor)
            report.append({"episode": episode, "primary_chapter": primary,
                           "anchor": claim, "status": status, "detail": detail, **meta})
            level = "A候选" if status == "hit" else "C待整改" if status == "miss" else "B人工复核"
            icon = "✅" if status == "hit" else "❌" if status == "miss" else "⚠️"
            print(f"{icon} 期{episode}({primary}) [{level}/{status}] {str(claim)[:50]} | {detail}")
            if status == "miss":
                exit_code = 2
            elif status != "hit":
                exit_code = max(exit_code, 1)

    total = len(report)
    hits = sum(row.get("status") == "hit" for row in report)
    crosses = sum(row.get("status") == "cross" for row in report)
    misses = sum(row.get("status") == "miss" for row in report)
    reviews = total - hits - misses
    print(f"\n锚点 {total} 条：证据完整命中 {hits}，跨章待复核 {crosses}，其他人工复核 {reviews}，证据未命中 {misses}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print("报告已存:", args.out)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
