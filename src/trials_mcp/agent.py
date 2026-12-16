"""A small tool-using agent that talks to the MCP server through a real MCP client session.

It answers questions like
    "Recruiting phase 3 asthma trials in Ohio?"
    "How many type 2 diabetes trials are there, by phase?"
    "What are the eligibility criteria for NCT99000005?"

The loop (every step is recorded, so the answer can show its work):
1. plan     - read the question and choose a tool with arguments
2. act      - call the tool over MCP and observe the result
3. recover  - if a search finds nothing, relax one filter (phase, then status, then location) and retry
4. enrich   - fetch details for the top results
5. answer   - write the answer from tool outputs only; every trial is cited by NCT ID and link

The planner is rule based on purpose: it runs with no model and no API key, so the tests and the
evaluation are exact. An LLM planner can replace `plan()` without changing the rest of the loop.
"""

from __future__ import annotations

import json
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date
from typing import Any, AsyncIterator

from mcp import ClientSession

NCT_RE = re.compile(r"\bNCT\d{8}\b", re.I)
PHASE_RE = re.compile(r"\bphase\s*(1|2|3|4|i{1,3}|iv)\b", re.I)
STATUS_WORDS = {
    "not yet recruiting": "NOT_YET_RECRUITING",
    "recruiting": "RECRUITING",
    "open": "RECRUITING",
    "enrolling": "RECRUITING",
    "completed": "COMPLETED",
    "finished": "COMPLETED",
    "active": "ACTIVE_NOT_RECRUITING",
    "any status": None,
    "all": None,
}
US_STATES = {"ohio", "texas", "massachusetts", "california", "new york", "michigan", "florida", "ontario"}
STOP = {"trials", "trial", "studies", "study", "clinical", "are", "there", "any", "what", "which", "show", "me",
        "find", "list", "the", "for", "of", "on", "a", "an", "is", "please", "currently", "how", "many", "by",
        "count", "breakdown", "phase", "status", "new", "near", "in", "with", "people", "patients", "i", "can",
        "join", "about", "do", "you", "know", "give", "summary", "stats", "statistics", "per", "and"}
DISCLAIMER = "Registry information from ClinicalTrials.gov, not medical advice."


@dataclass
class Step:
    tool: str
    args: dict[str, Any]
    result_summary: str


@dataclass
class AgentAnswer:
    question: str
    answer: str
    citations: list[str] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"question": self.question, "answer": self.answer, "citations": self.citations,
                "steps": [s.__dict__ for s in self.steps]}


def _status(q: str) -> str | None:
    low = q.lower()
    for word, value in STATUS_WORDS.items():
        if re.search(rf"\b{word}\b", low):
            return value
    return "RECRUITING"


def _phase(q: str) -> str | None:
    m = PHASE_RE.search(q)
    if not m:
        return None
    v = m.group(1).lower()
    return "PHASE" + {"i": "1", "ii": "2", "iii": "3", "iv": "4"}.get(v, v)


def _location(q: str) -> str | None:
    m = re.search(r"\b(?:in|near|around)\s+([A-Z][\w.]*(?:\s+[A-Z][\w.]*)*)", q)
    if m:
        return m.group(1).strip(" ?.")
    for state in US_STATES:
        if re.search(rf"\b{state}\b", q, re.I):
            return state.title()
    return None


def _condition(q: str, location: str | None) -> str:
    text = NCT_RE.sub(" ", q)
    if location:
        text = re.sub(rf"\b(in|near|around)?\s*{re.escape(location)}\b", " ", text, flags=re.I)
    text = PHASE_RE.sub(" ", text)
    for word in STATUS_WORDS:
        text = re.sub(rf"\b{word}\b", " ", text, flags=re.I)
    words = [w for w in re.findall(r"[A-Za-z0-9-]+", text) if w.lower() not in STOP]
    return " ".join(words).strip()


def plan(question: str) -> tuple[str, dict[str, Any]]:
    """Choose the first tool call for a question."""
    nct = NCT_RE.search(question)
    if nct:
        return "get_trial", {"nct_id": nct.group(0).upper()}
    location = _location(question)
    condition = _condition(question, location)
    if re.search(r"\b(how many|count|number of|breakdown|stats|statistics)\b", question, re.I):
        return "trial_stats", {"condition": condition, "location": location}
    return "search_trials", {"condition": condition, "location": location, "status": _status(question),
                             "phase": _phase(question), "max_results": 5}


def _payload(result: Any) -> dict[str, Any]:
    if getattr(result, "isError", False):
        text = " ".join(getattr(c, "text", "") for c in result.content)
        raise RuntimeError(text or "tool error")
    for c in result.content:
        if getattr(c, "type", "") == "text":
            return json.loads(c.text)
    raise RuntimeError("tool returned no text content")


def _phase_text(phases: list[str]) -> str:
    names = {"NA": "not applicable", "EARLY_PHASE1": "early phase 1", "NOT_STATED": "not stated"}
    return "/".join(names.get(p, p.replace("PHASE", "Phase ")) for p in phases) or "not stated"


def _ages(d: dict[str, Any]) -> str:
    lo, hi = d.get("minimum_age"), d.get("maximum_age")
    if lo and hi:
        return f"ages {lo} to {hi}"
    if lo:
        return f"ages {lo} and older"
    return f"ages up to {hi}" if hi else "any age"


def _cite(t: dict[str, Any]) -> str:
    return f"[{t['nct_id']}]({t['url']})"


class TrialAgent:
    def __init__(self, session: ClientSession, max_relaxations: int = 3, enrich_top: int = 2):
        self.session = session
        self.max_relaxations = max_relaxations
        self.enrich_top = enrich_top

    async def _call(self, steps: list[Step], tool: str, args: dict[str, Any]) -> dict[str, Any]:
        clean = {k: v for k, v in args.items() if v is not None or k == "status"}
        try:
            data = _payload(await self.session.call_tool(tool, clean))
        except RuntimeError as exc:
            steps.append(Step(tool, clean, f"error: {exc}"))
            raise
        if tool == "search_trials":
            note = f"{data['total']} found, {len(data['trials'])} returned"
        elif tool == "trial_stats":
            note = f"{data['studies_counted']} studies counted"
        else:
            note = f"{data['nct_id']} ({data['status']})"
        steps.append(Step(tool, clean, note))
        return data

    async def ask(self, question: str) -> AgentAnswer:
        steps: list[Step] = []
        tool, args = plan(question)
        if tool != "get_trial" and not args.get("condition"):
            return AgentAnswer(question, "Which condition should I search for? For example: asthma trials in Ohio.")
        try:
            if tool == "get_trial":
                return self._answer_detail(question, steps, await self._call(steps, tool, args))
            if tool == "trial_stats":
                return self._answer_stats(question, steps, await self._call(steps, tool, args))
            return await self._search_flow(question, steps, args)
        except RuntimeError as exc:
            return AgentAnswer(question, f"I could not get an answer from the registry: {exc}", steps=steps)

    async def _search_flow(self, question: str, steps: list[Step], args: dict[str, Any]) -> AgentAnswer:
        data = await self._call(steps, "search_trials", args)
        relaxed: list[str] = []
        for key in ("phase", "status", "location"):
            if data["trials"] or len(relaxed) >= self.max_relaxations:
                break
            if args.get(key) is None:
                continue
            args = {**args, key: None}
            relaxed.append(key)
            data = await self._call(steps, "search_trials", args)
        details = {}
        for t in data["trials"][: self.enrich_top]:
            details[t["nct_id"]] = await self._call(steps, "get_trial", {"nct_id": t["nct_id"]})
        return self._answer_search(question, steps, data, relaxed, details)

    # ---------- answer writers: they only use what the tools returned ----------
    def _answer_search(self, question, steps, data, relaxed, details) -> AgentAnswer:
        q = data["query"]
        if not data["trials"]:
            return AgentAnswer(question, f"I found no registered trials for '{q['condition']}', even after "
                               f"widening the search. {DISCLAIMER}", steps=steps)
        scope = [q["condition"]]
        if q.get("status"):
            scope.append(q["status"].lower().replace("_", " "))
        if q.get("phase"):
            scope.append(q["phase"].lower().replace("phase", "phase "))
        if q.get("location"):
            scope.append(f"in {q['location']}")
        lines = [f"{data['total']} trial(s) match {', '.join(scope)}. Top {len(data['trials'])}:"]
        if relaxed:
            lines.insert(0, f"Nothing matched every filter, so I dropped: {', '.join(relaxed)}.")
        for t in data["trials"]:
            phase = _phase_text(t["phases"])
            where = "; ".join(t["locations"][:3]) or "location not listed"
            line = f"- {t['title']} ({t['status'].lower().replace('_', ' ')}, {phase}). {where}. {_cite(t)}"
            d = details.get(t["nct_id"])
            if d and d.get("interventions"):
                line += f"\n  Tests: {d['interventions'][0]}. Open to {_ages(d)}."
            lines.append(line)
        lines.append(f"{DISCLAIMER} Retrieved {date.today().isoformat()}.")
        return AgentAnswer(question, "\n".join(lines), [t["nct_id"] for t in data["trials"]], steps)

    def _answer_detail(self, question, steps, d) -> AgentAnswer:
        parts = [f"{d['title']} {_cite(d)}", f"Status: {d['status'].lower().replace('_', ' ')}. "
                 f"Phase: {_phase_text(d['phases'])}. Sponsor: {d.get('sponsor') or 'not listed'}."]
        if d.get("interventions"):
            parts.append("Interventions: " + "; ".join(d["interventions"]))
        if d.get("primary_outcomes"):
            parts.append("Primary outcome: " + d["primary_outcomes"][0])
        parts.append(f"Who can join: {(d.get('sex') or 'all').lower().replace('all', 'any')} sex, {_ages(d)}.")
        if d.get("eligibility_criteria"):
            parts.append("Eligibility (from the registry):\n" + d["eligibility_criteria"])
        parts.append(DISCLAIMER)
        return AgentAnswer(question, "\n".join(parts), [d["nct_id"]], steps)

    def _answer_stats(self, question, steps, s) -> AgentAnswer:
        status = ", ".join(f"{k.lower().replace('_', ' ')} {v}" for k, v in s["by_status"].items()) or "none"
        phase = ", ".join(f"{_phase_text([k])} {v}" for k, v in s["by_phase"].items()) or "none"
        where = f" in {s['location']}" if s.get("location") else ""
        text = (f"{s['studies_counted']} trial(s) for {s['condition']}{where}.\n- By status: {status}\n"
                f"- By phase: {phase}\n{s['note']} {DISCLAIMER}")
        return AgentAnswer(question, text, [], steps)


@asynccontextmanager
async def in_memory_agent() -> AsyncIterator[TrialAgent]:
    """Agent connected to the server in the same process (used by the web app, tests and eval)."""
    from mcp.shared.memory import create_connected_server_and_client_session

    from .server import mcp as server

    async with create_connected_server_and_client_session(server._mcp_server) as session:
        yield TrialAgent(session)


@asynccontextmanager
async def stdio_agent() -> AsyncIterator[TrialAgent]:
    """Agent that starts the server as a separate process over stdio, like Claude Desktop does."""
    import os
    import sys

    from mcp import StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=["-m", "trials_mcp.server"], env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield TrialAgent(session)


def main() -> None:
    import argparse
    import asyncio

    ap = argparse.ArgumentParser(description="Ask the ClinicalTrials.gov agent a question.")
    ap.add_argument("question", nargs="+")
    ap.add_argument("--show-steps", action="store_true", help="print each tool call")
    a = ap.parse_args()

    async def run() -> None:
        async with stdio_agent() as agent:
            ans = await agent.ask(" ".join(a.question))
        print(ans.answer)
        if a.show_steps:
            print("\nSteps:")
            for i, s in enumerate(ans.steps, 1):
                print(f"{i}. {s.tool}({json.dumps(s.args)}) -> {s.result_summary}")

    asyncio.run(run())


if __name__ == "__main__":
    main()
