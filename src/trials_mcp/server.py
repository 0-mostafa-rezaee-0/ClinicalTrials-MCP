"""MCP server: gives any MCP client (Claude Desktop, IDE agents, your own agent) three tools
over the public ClinicalTrials.gov registry.

Tools
- search_trials(condition, location, status, phase, max_results) -> matching trials, each with its link
- get_trial(nct_id)                                              -> one trial: summary, interventions, eligibility
- trial_stats(condition, location)                               -> counts by status and phase

Run over stdio (what Claude Desktop uses):
    trials-mcp                 # after `pip install -e .`
    python -m trials_mcp.server
Offline sample data instead of the live API:
    TRIALS_MCP_OFFLINE=1 trials-mcp
"""

# No "from __future__ import annotations": FastMCP reads real type objects from the signatures.
from functools import lru_cache
from typing import Any

from mcp.server.fastmcp import FastMCP

from .client import TrialsClient

mcp = FastMCP(
    "clinical-trials",
    instructions=(
        "Search the public ClinicalTrials.gov registry. Always cite trials by NCT ID and link. "
        "This is registry information, not medical advice."
    ),
)


@lru_cache(maxsize=1)
def client() -> TrialsClient:
    return TrialsClient()


@mcp.tool()
def search_trials(
    condition: str,
    location: str | None = None,
    status: str | None = "RECRUITING",
    phase: str | None = None,
    max_results: int = 5,
) -> dict[str, Any]:
    """Find clinical trials for a condition. location is a city, state or country.
    status: RECRUITING (default), NOT_YET_RECRUITING, ACTIVE_NOT_RECRUITING, COMPLETED, ... or null for any.
    phase: PHASE1, PHASE2, PHASE3, PHASE4, EARLY_PHASE1 or NA. max_results: 1-20."""
    return client().search(condition, location, status, phase, max_results).model_dump()


@mcp.tool()
def get_trial(nct_id: str) -> dict[str, Any]:
    """Get one trial by NCT ID (for example NCT01234567): summary, interventions, outcomes, eligibility."""
    return client().get(nct_id).model_dump()


@mcp.tool()
def trial_stats(condition: str, location: str | None = None) -> dict[str, Any]:
    """Count trials for a condition by recruitment status and by phase (up to 100 studies)."""
    return client().stats(condition, location).model_dump()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
