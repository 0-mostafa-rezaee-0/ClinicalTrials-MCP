<h1 align="center">ClinicalTrials MCP</h1>

<p align="center">
  <b>An MCP server that gives any AI agent safe, typed tools over the public ClinicalTrials.gov registry, plus a small agent that answers questions and cites every trial it names.</b><br>
  Model Context Protocol (MCP) · tool use · agent loop with recovery · FastAPI · Pydantic · step-by-step evaluation gate · GitHub Actions · no API key
</p>

<p align="center">
  <img alt="tests" src="https://img.shields.io/badge/tests-34%20passing-2E7D32">
  <img alt="eval" src="https://img.shields.io/badge/tool%20path%20%26%20citations-100%25%20(offline%20set)-2E7D32">
  <img alt="api key" src="https://img.shields.io/badge/API%20key-not%20needed-2E7D32">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-blue">
</p>

<p align="center"><b>Live demo:</b> <a href="https://clinicaltrials-mcp.vercel.app">clinicaltrials-mcp.vercel.app</a> (free Vercel Hobby plan, live ClinicalTrials.gov data)</p>

<details>
<summary><b>Table of Contents</b></summary>

- [1. Why this project](#1-why-this-project)
- [2. What it does](#2-what-it-does)
- [3. How it works](#3-how-it-works)
- [4. Quick start](#4-quick-start)
- [5. Use it from Claude Desktop or any MCP client](#5-use-it-from-claude-desktop-or-any-mcp-client)
- [6. Evaluation](#6-evaluation)
- [7. Repository structure](#7-repository-structure)
- [8. Testing and CI](#8-testing-and-ci)
- [9. Design decisions](#9-design-decisions)
- [10. Roadmap](#10-roadmap)
- [11. License](#11-license)

</details>

# 1. Why this project

Agents are only as useful as the tools they can call. The **Model Context Protocol (MCP)** is the open standard for giving an agent tools, so one server works with Claude Desktop, IDE agents and custom agents alike.

Public-health data is a good place to show this well, because the details matter:

- **Typed, small tool outputs:** the registry returns deep nested JSON; an agent needs ten clear fields.
- **Input checks with useful errors:** a bad NCT ID or an unknown phase should come back as a message the agent can act on, not a crash.
- **Citations, never invented trials:** every trial in an answer links to its registry page, and the evaluation checks that no ID was made up.
- **No personal data:** contact names, phones and e-mails are dropped before anything reaches the model.

# 2. What it does

The MCP server exposes three tools over the [ClinicalTrials.gov API v2](https://clinicaltrials.gov/data-api/api) (free, public, no key):

| Tool | What it returns |
|---|---|
| `search_trials(condition, location, status, phase, max_results)` | Matching trials: title, status, phase, sponsor, enrollment, locations and link |
| `get_trial(nct_id)` | One trial: summary, interventions, primary outcome, ages, sex and eligibility criteria |
| `trial_stats(condition, location)` | Counts by recruitment status and by phase |

The **agent** answers plain questions with those tools:

```text
$ trials-agent --show-steps "Phase 4 migraine trials in Berlin"
Nothing matched every filter, so I dropped: phase.
1 trial(s) match migraine, recruiting, in Berlin. Top 1:
- Preventive Nerve-Block Injection for Chronic Migraine (Sample) (recruiting, Phase 2). Berlin, Germany; ... [NCT99000010](https://clinicaltrials.gov/study/NCT99000010)
  Tests: Procedure: Occipital nerve block. Open to ages 18 Years to 60 Years.
Registry information from ClinicalTrials.gov, not medical advice. Retrieved 2026-12-16.

Steps:
1. search_trials({"condition": "migraine", "location": "Berlin", "status": "RECRUITING", "phase": "PHASE4", ...}) -> 0 found
2. search_trials({"condition": "migraine", "location": "Berlin", "status": "RECRUITING", ...}) -> 1 found
3. get_trial({"nct_id": "NCT99000010"}) -> NCT99000010 (RECRUITING)
```

*(Shown in offline mode, which uses fictional sample records.)*

Live mode returns real registry data. From the CI live smoke test on 2026-12-16, *"Recruiting asthma trials in Ohio"* found 19 matching trials, listing for example the SMART@Home Feasibility Trial in Cincinnati, Ohio ([NCT06159127](https://clinicaltrials.gov/study/NCT06159127)), with Ohio sites shown first for multi-site trials.

A one-page **web app** ([live demo](https://clinicaltrials-mcp.vercel.app), or locally `uvicorn trials_mcp.web:app`) shows the answer with clickable citations and every MCP tool call the agent made.

# 3. How it works

```mermaid
flowchart LR
    U[Question] --> P[Plan: pick tool + arguments]
    P --> C[MCP client session]
    C -->|call_tool| S[MCP server: 3 typed tools]
    S --> API[(ClinicalTrials.gov API v2)]
    S -->|small JSON| C
    C --> O{Any results?}
    O -- no --> R[Relax one filter: phase, status, location] --> C
    O -- yes --> E[Enrich: get_trial for top results]
    E --> A[Answer from tool outputs only, with NCT citations]
```

1. **Plan:** read the question and choose a tool and its arguments (condition, place, status, phase, NCT ID).
2. **Act:** call the tool through a real MCP client session and record the step.
3. **Recover:** if a search finds nothing, drop one filter at a time (at most three retries) and say which one was dropped.
4. **Enrich:** fetch details for the top results so the answer can say what each trial tests and who can join.
5. **Answer:** write only from tool outputs, cite each trial by NCT ID and link, and add a not-medical-advice line.

The planner is rule based on purpose: it runs with no model and no key, so the tests and the evaluation are exact. An LLM planner can replace `plan()` without changing the rest of the loop (see the roadmap).

# 4. Quick start

```bash
git clone https://github.com/0-mostafa-rezaee-0/ClinicalTrials-MCP.git
cd ClinicalTrials-MCP
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pytest                                                  # 34 tests, offline
trials-agent --show-steps "Recruiting asthma trials in Ohio"          # live registry
TRIALS_MCP_OFFLINE=1 trials-agent "Breast cancer trials in Toronto"   # sample data, no internet
uvicorn trials_mcp.web:app --reload                     # web app at http://127.0.0.1:8000
```

# 5. Use it from Claude Desktop or any MCP client

Add the server to your MCP client's config (Claude Desktop: `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "clinical-trials": {
      "command": "trials-mcp"
    }
  }
}
```

If `trials-mcp` is not on the client's PATH, use the full path of the virtual environment's Python with `"args": ["-m", "trials_mcp.server"]`. A full example is in [`examples/`](examples/). You can also inspect the tools with the official MCP Inspector: `npx @modelcontextprotocol/inspector trials-mcp`.

# 6. Evaluation

[`eval/run_eval.py`](eval/run_eval.py) runs 15 questions on the offline sample data and scores each step:

| Metric | What it checks | Score |
|---|---|---|
| Tool path accuracy | the agent called the expected tools in the expected order (including retries) | 100% |
| Citation precision / recall | it cited exactly the expected trials | 100% / 100% |
| Grounding | every NCT ID in the answer came from a tool result | 100% |
| Disclaimer | every answer that names trials says it is not medical advice | 100% |

The test suite fails if any score drops below its threshold, so a change to the planner or the answer writer cannot quietly break behavior. These are regression scores on a hand-written set, not a claim about every possible question.

A separate **live smoke test** ([`eval/live_smoke.py`](eval/live_smoke.py)) asks the real registry a few questions over stdio MCP and checks that valid NCT IDs and eligibility details come back. CI runs it weekly and on every push, without blocking merges if the registry is down.

# 7. Repository structure

```text
ClinicalTrials-MCP/
├── api/index.py             # Vercel entry point (serves the web app as one Python function)
├── src/trials_mcp/          # the package: API client, MCP server, agent, web app
│   ├── client.py            # ClinicalTrials.gov API v2 client (live or offline sample data)
│   ├── models.py            # Pydantic models: small, typed tool outputs
│   ├── server.py            # MCP server with 3 tools (stdio)
│   ├── agent.py             # plan -> act -> recover -> enrich -> answer, over an MCP client session
│   ├── web.py               # FastAPI app: /api/ask (POST or GET link), /api/health, one HTML page
│   └── static/index.html    # the page
├── tests/                   # 34 tests: client, MCP protocol, agent, web, evaluation gate
│   └── fixtures/            # fictional sample records in the API's JSON shape
├── eval/                    # step-by-step evaluation + live smoke test
├── examples/                # MCP client config example
├── docs/                    # design notes
├── .github/workflows/       # CI
├── requirements.txt         # runtime pins, used by Vercel
└── pyproject.toml           # package, pinned dependencies, CLI entry points
```

Each folder has its own README.

# 8. Testing and CI

- `pytest` runs 34 tests with no network: the API client (filters, validation, request building, error handling), the MCP layer (tool listing, schemas, calls, errors over the protocol), the agent (planning, recovery, no invented trials), the web app and the evaluation gate.
- GitHub Actions installs the package, runs the tests and the evaluation, publishes the evaluation table in the run summary, and runs the agent end to end over stdio MCP.
- A second job runs the live smoke test against the real registry (weekly, on push and on demand).

# 9. Design decisions

- **Offline sample data with the real JSON shape.** Tests and CI never depend on the network, and the client code that parses live responses is the same code the tests exercise. Sample IDs use the unissued `NCT990000xx` range, so they can never be confused with real trials.
- **Flatten before the model sees it.** Tools return ten or so fields, not the full registry record. Smaller outputs cost fewer tokens and leave less room for the model to misread.
- **Errors are tool results.** Bad input comes back as an MCP tool error with a hint (for example, what an NCT ID looks like), so an agent can correct itself.
- **Privacy by default.** Contact names, phones and e-mails are never returned.
- **Answers come only from tool outputs.** The evaluation checks grounding on every question.

# 10. Roadmap

- Optional LLM planner (Ollama or any OpenAI-compatible API) behind the same `plan()` interface, scored on the same evaluation set.
- More public-health tools: openFDA drug labels and adverse events, CDC open data.
- Publish the server to PyPI and the MCP server registry.
- Caching and rate limiting for the live API.

# 11. License

MIT. See [LICENSE](LICENSE). Trial data comes from ClinicalTrials.gov, a service of the U.S. National Library of Medicine. This project is not affiliated with it and gives no medical advice.
