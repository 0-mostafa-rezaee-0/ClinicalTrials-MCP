"""Typed records the MCP tools return.

The ClinicalTrials.gov API v2 returns deep, nested JSON (protocolSection -> modules -> fields).
These models flatten it into the few fields an agent or a person actually needs, so tool
outputs stay small and predictable.

Contact names, phone numbers and e-mails are left out on purpose: an agent that answers
questions about trials does not need personal contact data.
"""

from pydantic import BaseModel, Field

TRIAL_URL = "https://clinicaltrials.gov/study/{nct_id}"


class TrialSummary(BaseModel):
    nct_id: str
    title: str
    status: str
    phases: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    sponsor: str | None = None
    enrollment: int | None = None
    start_date: str | None = None
    locations: list[str] = Field(default_factory=list, description="'City, State, Country' strings, max 5")
    url: str


class TrialDetail(TrialSummary):
    brief_summary: str | None = None
    interventions: list[str] = Field(default_factory=list)
    primary_outcomes: list[str] = Field(default_factory=list)
    sex: str | None = None
    minimum_age: str | None = None
    maximum_age: str | None = None
    eligibility_criteria: str | None = Field(None, description="Trimmed to keep tool output small")


class SearchResult(BaseModel):
    query: dict[str, str | int | None]
    total: int
    trials: list[TrialSummary]


class TrialStats(BaseModel):
    condition: str
    location: str | None = None
    studies_counted: int
    by_status: dict[str, int]
    by_phase: dict[str, int]
    note: str
