# trials_mcp

The package. Read the files in this order:

| File | Role |
|---|---|
| [`models.py`](models.py) | Pydantic models for tool outputs: `TrialSummary`, `TrialDetail`, `SearchResult`, `TrialStats`. Small and typed on purpose. |
| [`client.py`](client.py) | Client for the ClinicalTrials.gov API v2. Live mode calls the API with `httpx`; offline mode (`TRIALS_MCP_OFFLINE=1`) applies the same filters to the sample records in `tests/fixtures/`. Validates NCT IDs, statuses and phases, trims long eligibility text and drops contact data. |
| [`server.py`](server.py) | The MCP server (`FastMCP`), with three tools: `search_trials`, `get_trial`, `trial_stats`. Runs over stdio: `trials-mcp`. |
| [`agent.py`](agent.py) | The agent. It talks to the server through an MCP `ClientSession` and runs plan, act, recover (relax filters), enrich (fetch details) and answer (with NCT citations). `trials-agent "question"` runs it from the terminal over stdio. |
| [`web.py`](web.py) | FastAPI app: `POST /api/ask` (or `GET /api/ask?question=...` as a shareable link), `GET /api/health`, and the page in `static/`. |
| [`static/`](static/) | The one-page front end. |

Environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `TRIALS_MCP_OFFLINE` | `0` | `1` = use the sample records instead of the live API |
| `TRIALS_MCP_FIXTURES` | `tests/fixtures/studies.json` | sample file for offline mode |
