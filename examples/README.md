# examples

[`claude_desktop_config.json`](claude_desktop_config.json) registers the server with Claude Desktop (or any MCP client that reads the same format).

1. Install the package in a virtual environment: `pip install -e .`
2. Replace `/full/path/to/...` with the path of that environment's Python (Windows: `...\\.venv\\Scripts\\python.exe`).
3. Merge the `mcpServers` entry into your client's config and restart the client.
4. Ask, for example: *"Find recruiting phase 3 asthma trials in Ohio and summarize who can join."*

To use offline sample data instead of the live registry, add `"env": {"TRIALS_MCP_OFFLINE": "1"}` next to `"args"`.
