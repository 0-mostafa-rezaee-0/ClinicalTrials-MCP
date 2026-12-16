# src

Source code lives in one installable package, [`trials_mcp/`](trials_mcp/). The `src/` layout keeps tests honest: they import the installed package, not files that happen to sit next to them.

Install it in editable mode from the repo root:

```bash
pip install -e ".[dev]"
```

This also installs two commands: `trials-mcp` (the MCP server) and `trials-agent` (ask a question from the terminal).
