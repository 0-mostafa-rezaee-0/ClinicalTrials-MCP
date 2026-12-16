# docs

Design notes for the project.

## Why MCP instead of plain function calling

Function calling ties tools to one model provider's SDK. An MCP server is a separate process with a standard protocol, so the same three tools work in Claude Desktop, IDE agents and this repo's own agent without changes. The agent here deliberately calls the tools through an MCP `ClientSession` (in-process for the web app and tests, stdio for the CLI), so the protocol layer is exercised everywhere.

## Tool design checklist used here

1. **Clear names and docstrings:** the docstring is what the model reads to choose a tool.
2. **Few required arguments:** only `condition` is required for search; everything else has a safe default.
3. **Validate and explain:** wrong input returns an error message that says what valid input looks like.
4. **Bounded output:** at most 20 results, eligibility text trimmed, about ten fields per trial.
5. **Stable links:** every trial carries its registry URL, so citations are always possible.
6. **No personal data:** contact details are dropped in the client, before the server returns anything.

## Agent loop

`plan -> act -> recover -> enrich -> answer`. Recovery drops one filter at a time (phase, then status, then location) and the answer says which filter was dropped, so a user is never shown looser results without being told.

## Data source

[ClinicalTrials.gov API v2](https://clinicaltrials.gov/data-api/api): public, free, no key. Endpoints used: `GET /api/v2/studies` (search with `query.cond`, `query.locn`, `filter.overallStatus`, `filter.advanced=AREA[Phase]...`, `countTotal`) and `GET /api/v2/studies/{nctId}`.
