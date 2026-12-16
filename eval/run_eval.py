"""Step-by-step evaluation of the agent on offline sample data.

For each question in questions.json it checks:
- tool path:   did the agent call the expected tools, in the expected order?
- citations:   did it cite exactly the expected trials (precision and recall)?
- grounding:   is every NCT ID in the answer one that a tool actually returned? (no invented trials)
- disclaimer:  does every answer that names trials say it is not medical advice?

Run:  python eval/run_eval.py        (writes eval/results/report.md and eval/results/results.json)
The test suite imports `evaluate()` and fails CI if a score drops below its threshold.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("TRIALS_MCP_OFFLINE", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trials_mcp.agent import DISCLAIMER, in_memory_agent  # noqa: E402

THRESHOLDS = {"tool_path_accuracy": 1.0, "citation_precision": 1.0, "citation_recall": 1.0, "grounding": 1.0,
              "disclaimer": 1.0}
NCT = re.compile(r"NCT\d{8}")


async def _run(cases: list[dict]) -> list[dict]:
    rows = []
    async with in_memory_agent() as agent:
        for case in cases:
            ans = await agent.ask(case["question"])
            tools = [s.tool for s in ans.steps]
            cited = sorted(set(NCT.findall(ans.answer)))
            seen = {a.get("nct_id") for s in ans.steps for a in [s.args]} | set(ans.citations)
            expected = sorted(case["cites"])
            rows.append({
                "question": case["question"],
                "expected_tools": case["tools"], "tools": tools, "tool_path_ok": tools == case["tools"],
                "expected_cites": expected, "cited": cited,
                "precision": 1.0 if not cited else len(set(cited) & set(expected)) / len(cited),
                "recall": 1.0 if not expected else len(set(cited) & set(expected)) / len(expected),
                "grounded": all(c in seen for c in cited),
                "disclaimer": (not cited) or DISCLAIMER in ans.answer,
            })
    return rows


def evaluate(path: Path = ROOT / "eval" / "questions.json") -> dict:
    rows = asyncio.run(_run(json.loads(path.read_text(encoding="utf-8"))))
    n = len(rows)
    scores = {
        "tool_path_accuracy": sum(r["tool_path_ok"] for r in rows) / n,
        "citation_precision": sum(r["precision"] for r in rows) / n,
        "citation_recall": sum(r["recall"] for r in rows) / n,
        "grounding": sum(r["grounded"] for r in rows) / n,
        "disclaimer": sum(r["disclaimer"] for r in rows) / n,
    }
    return {"questions": n, "scores": scores, "thresholds": THRESHOLDS, "rows": rows}


def report(result: dict) -> str:
    lines = ["# Agent evaluation (offline sample data)", "",
             f"{result['questions']} questions.", "", "| Metric | Score | Threshold |", "|---|---|---|"]
    for k, v in result["scores"].items():
        lines.append(f"| {k.replace('_', ' ')} | {v:.0%} | {THRESHOLDS[k]:.0%} |")
    lines += ["", "| Question | Tools called | Cited | OK |", "|---|---|---|---|"]
    for r in result["rows"]:
        ok = r["tool_path_ok"] and r["precision"] == 1 and r["recall"] == 1 and r["grounded"]
        lines.append(f"| {r['question']} | {' → '.join(r['tools'])} | {', '.join(r['cited']) or '-'} | {'yes' if ok else 'NO'} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    res = evaluate()
    out = ROOT / "eval" / "results"
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    (out / "report.md").write_text(report(res), encoding="utf-8")
    print(report(res))
    failed = [k for k, v in res["scores"].items() if v < THRESHOLDS[k]]
    sys.exit(1 if failed else 0)
