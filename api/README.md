# api

[`index.py`](index.py) is the entry point for the free Vercel Hobby deployment. It adds `src/` to the import path and exposes the FastAPI `app` from [`trials_mcp/web.py`](../src/trials_mcp/web.py), so Vercel runs the web page, `/api/ask` and `/api/health` as one Python function.

- Vercel settings: framework **FastAPI**, root directory = repo root. Dependencies come from the root [`requirements.txt`](../requirements.txt).
- The deployed app uses the live ClinicalTrials.gov API (no key). Each question opens an in-process MCP client session to the same server the CLI and Claude Desktop use.
- Local development does not use this folder: run `uvicorn trials_mcp.web:app --reload`.

Live: https://clinicaltrials-mcp.vercel.app (Vercel Hobby, free; project `clinicaltrials-mcp`). It calls the live ClinicalTrials.gov API, since the sample fixtures are not deployed.
