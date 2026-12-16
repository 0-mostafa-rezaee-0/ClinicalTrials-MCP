# tests

34 tests, all offline (`conftest.py` sets `TRIALS_MCP_OFFLINE=1`). Run from the repo root with `pytest`.

| File | What it covers |
|---|---|
| [`test_client.py`](test_client.py) | Filters, status/phase normalization, input validation, trimmed eligibility text, no contact data, the exact live API request (with `httpx` mocked) and clear network errors |
| [`test_server.py`](test_server.py) | The MCP layer through a real client session: tools are listed with schemas, calls work, bad input comes back as a tool error |
| [`test_agent.py`](test_agent.py) | Planner choices, citations, filter relaxation, honest "nothing found", asking back when no condition is given |
| [`test_web.py`](test_web.py) | Health check, `/api/ask` by POST and by link, input validation, page served |
| [`test_eval_gate.py`](test_eval_gate.py) | Runs the evaluation and fails if any score is below its threshold |
| [`fixtures/`](fixtures/) | Fictional sample records used by offline mode |
