"""Print a compact summary and the slowest recipe images from a browser report.

PowerShell usage:
    Get-Clipboard -Raw | python tools/summarize_performance.py
"""

from __future__ import annotations

import json
import sys
from typing import Any


def summarize(report: dict[str, Any], limit: int = 10) -> dict[str, Any]:
    image_resources = report.get("imageResources") or {}
    rows = image_resources.get("perRecipe") or []

    def duration(row: dict[str, Any], field: str) -> float:
        value = row.get(field)
        return float(value) if isinstance(value, (int, float)) else 0.0

    ranked = sorted(
        (row for row in rows if isinstance(row, dict)),
        key=lambda row: (
            max(duration(row, "decodeMs"), duration(row, "loadMs")),
            duration(row, "decodeMs"),
            duration(row, "loadMs"),
        ),
        reverse=True,
    )

    compact_rows = []
    for row in ranked[:limit]:
        compact_rows.append(
            {
                "recipe": row.get("recipe"),
                "loadMs": row.get("loadMs"),
                "decodeMs": row.get("decodeMs"),
                "naturalWidth": row.get("naturalWidth"),
                "naturalHeight": row.get("naturalHeight"),
                "url": row.get("url"),
            }
        )

    return {
        "capturedAt": report.get("capturedAt"),
        "scroll": report.get("scroll"),
        "imageResources": {
            "count": image_resources.get("count"),
            "p95LoadMs": image_resources.get("p95LoadMs"),
            "observedLoadFailures": image_resources.get("observedLoadFailures"),
            "slowestRecipes": compact_rows,
        },
        "mainThreadLongTasks": report.get("mainThreadLongTasks"),
    }


def main() -> int:
    raw = sys.stdin.read()
    try:
        report = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"Clipboard does not contain valid JSON: {exc}", file=sys.stderr)
        return 2
    if not isinstance(report, dict):
        print("Expected a JSON object at the top level.", file=sys.stderr)
        return 2

    # ASCII escapes preserve Korean names when PowerShell uses a legacy code page.
    print(json.dumps(summarize(report), ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
