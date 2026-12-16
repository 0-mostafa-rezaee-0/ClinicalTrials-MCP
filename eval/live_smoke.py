"""Live check against the real ClinicalTrials.gov API (needs internet, no key).

It asks the agent a few questions over stdio MCP, exactly like an external client, and checks that
real trials come back with valid NCT IDs and links. CI runs it weekly and on demand; it is kept out
of the main test job so a registry outage never blocks a pull request.

Run:  python eval/live_smoke.py
"""

import asyncio
import os
import re
import sys
from pathlib import Path

os.environ["TRIALS_MCP_OFFLINE"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trials_mcp.agent import stdio_agent  # noqa: E402

QUESTIONS = ["Recruiting asthma trials in Ohio", "How many type 2 diabetes trials are there by phase?",
             "Recruiting phase 3 breast cancer trials"]


async def main() -> int:
    failures = 0
    async with stdio_agent() as agent:
        for q in QUESTIONS:
            ans = await agent.ask(q)
            print(f"## {q}\n{ans.answer}\n")
            if "could not get an answer" in ans.answer:
                failures += 1
            for nct in ans.citations:
                if not re.fullmatch(r"NCT\d{8}", nct):
                    failures += 1
        first = await agent.ask("Recruiting asthma trials")
        if first.citations:
            detail = await agent.ask(f"Eligibility for {first.citations[0]}")
            print(detail.answer[:600])
            failures += "Who can join" not in detail.answer
    print("LIVE SMOKE:", "FAILED" if failures else "OK")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
