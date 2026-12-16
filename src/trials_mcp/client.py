"""Small client for the public ClinicalTrials.gov API v2 (no key, no account).

Two modes behind one interface:
- live:    calls https://clinicaltrials.gov/api/v2 with httpx
- offline: answers from sample records in tests/fixtures/studies.json, applying the same filters
           locally. Tests, the evaluation and CI use this mode, so nothing depends on the network.

Set TRIALS_MCP_OFFLINE=1 to force offline mode (the default when running tests).
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

import httpx

from .models import TRIAL_URL, SearchResult, TrialDetail, TrialStats, TrialSummary

API_BASE = "https://clinicaltrials.gov/api/v2"
NCT_PATTERN = re.compile(r"^NCT\d{8}$")
DEFAULT_FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "studies.json"

STATUSES = {
    "RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "COMPLETED",
    "ENROLLING_BY_INVITATION", "SUSPENDED", "TERMINATED", "WITHDRAWN",
}
PHASES = {"EARLY_PHASE1", "PHASE1", "PHASE2", "PHASE3", "PHASE4", "NA"}
MAX_RESULTS = 20
CRITERIA_LIMIT = 1200


class TrialsAPIError(RuntimeError):
    """The API could not be reached or returned something unusable."""


def _get(d: dict[str, Any], *path: str, default: Any = None) -> Any:
    for key in path:
        if not isinstance(d, dict) or key not in d:
            return default
        d = d[key]
    return d


def _locations(study: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for loc in _get(study, "protocolSection", "contactsLocationsModule", "locations", default=[]) or []:
        parts = [loc.get("city"), loc.get("state"), loc.get("country")]
        text = ", ".join(p for p in parts if p)
        if text and text not in out:
            out.append(text)
    return out


def to_summary(study: dict[str, Any], near: str | None = None) -> TrialSummary:
    """near: put sites matching this place first, so a multi-site trial shows the sites the user asked about."""
    ps = study.get("protocolSection", {})
    locations = _locations(study)
    if near:
        locations.sort(key=lambda loc: near.lower() not in loc.lower())
    nct_id = _get(ps, "identificationModule", "nctId", default="")
    return TrialSummary(
        nct_id=nct_id,
        title=_get(ps, "identificationModule", "briefTitle", default=""),
        status=_get(ps, "statusModule", "overallStatus", default="UNKNOWN"),
        phases=_get(ps, "designModule", "phases", default=[]) or [],
        conditions=_get(ps, "conditionsModule", "conditions", default=[]) or [],
        sponsor=_get(ps, "sponsorCollaboratorsModule", "leadSponsor", "name"),
        enrollment=_get(ps, "designModule", "enrollmentInfo", "count"),
        start_date=_get(ps, "statusModule", "startDateStruct", "date"),
        locations=locations[:5],
        url=TRIAL_URL.format(nct_id=nct_id),
    )


def to_detail(study: dict[str, Any]) -> TrialDetail:
    ps = study.get("protocolSection", {})
    criteria = _get(ps, "eligibilityModule", "eligibilityCriteria")
    if criteria and len(criteria) > CRITERIA_LIMIT:
        criteria = criteria[:CRITERIA_LIMIT].rstrip() + " ..."
    return TrialDetail(
        **to_summary(study).model_dump(),
        brief_summary=_get(ps, "descriptionModule", "briefSummary"),
        interventions=[
            f"{i.get('type', '').replace('_', ' ').title()}: {i.get('name', '')}".strip(": ")
            for i in _get(ps, "armsInterventionsModule", "interventions", default=[]) or []
        ],
        primary_outcomes=[o.get("measure", "") for o in _get(ps, "outcomesModule", "primaryOutcomes", default=[]) or []],
        sex=_get(ps, "eligibilityModule", "sex"),
        minimum_age=_get(ps, "eligibilityModule", "minimumAge"),
        maximum_age=_get(ps, "eligibilityModule", "maximumAge"),
        eligibility_criteria=criteria,
    )


def normalize_status(status: str | None) -> str | None:
    if not status:
        return None
    s = status.strip().upper().replace(" ", "_").replace(",", "")
    if s not in STATUSES:
        raise ValueError(f"Unknown status '{status}'. Use one of: {', '.join(sorted(STATUSES))}")
    return s


def normalize_phase(phase: str | None) -> str | None:
    if not phase:
        return None
    p = phase.strip().upper().replace(" ", "").replace("_", "")
    p = {"PHASEI": "PHASE1", "PHASEII": "PHASE2", "PHASEIII": "PHASE3", "PHASEIV": "PHASE4",
         "1": "PHASE1", "2": "PHASE2", "3": "PHASE3", "4": "PHASE4", "EARLYPHASE1": "EARLY_PHASE1"}.get(p, p)
    if p not in PHASES:
        raise ValueError(f"Unknown phase '{phase}'. Use one of: {', '.join(sorted(PHASES))}")
    return p


class TrialsClient:
    def __init__(self, offline: bool | None = None, fixtures: Path | None = None, timeout: float = 15.0):
        if offline is None:
            offline = os.getenv("TRIALS_MCP_OFFLINE", "0") == "1"
        self.offline = offline
        self.fixtures = fixtures or Path(os.getenv("TRIALS_MCP_FIXTURES", DEFAULT_FIXTURES))
        self.timeout = timeout
        self._sample: list[dict[str, Any]] | None = None

    # ---------- raw access ----------
    def _sample_studies(self) -> list[dict[str, Any]]:
        if self._sample is None:
            self._sample = json.loads(self.fixtures.read_text(encoding="utf-8"))["studies"]
        return self._sample

    def _live(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            r = httpx.get(f"{API_BASE}{path}", params=params, timeout=self.timeout,
                          headers={"User-Agent": "trials-mcp (open-source demo)"})
        except httpx.HTTPError as exc:
            raise TrialsAPIError(f"ClinicalTrials.gov could not be reached: {exc}") from exc
        if r.status_code == 404:
            raise LookupError("No trial with that NCT ID")
        if r.status_code != 200:
            raise TrialsAPIError(f"ClinicalTrials.gov returned HTTP {r.status_code}")
        return r.json()

    def _raw_search(self, condition: str, location: str | None, status: str | None,
                    phase: str | None, limit: int) -> tuple[int, list[dict[str, Any]]]:
        if self.offline:
            def match(s: dict[str, Any]) -> bool:
                summ = to_summary(s)
                text = " ".join(summ.conditions + [summ.title]).lower()
                if condition.lower() not in text:
                    return False
                if location and not any(location.lower() in loc.lower() for loc in summ.locations):
                    return False
                if status and summ.status != status:
                    return False
                if phase and phase not in summ.phases:
                    return False
                return True

            hits = [s for s in self._sample_studies() if match(s)]
            return len(hits), hits[:limit]

        params: dict[str, Any] = {"query.cond": condition, "pageSize": limit, "countTotal": "true"}
        if location:
            params["query.locn"] = location
        if status:
            params["filter.overallStatus"] = status
        if phase:
            params["filter.advanced"] = f"AREA[Phase]{phase}"
        data = self._live("/studies", params)
        studies = data.get("studies", [])
        return int(data.get("totalCount", len(studies))), studies

    # ---------- the three operations the MCP tools expose ----------
    def search(self, condition: str, location: str | None = None, status: str | None = "RECRUITING",
               phase: str | None = None, max_results: int = 5) -> SearchResult:
        condition = condition.strip()
        if not condition:
            raise ValueError("condition must not be empty")
        status, phase = normalize_status(status), normalize_phase(phase)
        limit = max(1, min(int(max_results), MAX_RESULTS))
        total, studies = self._raw_search(condition, location, status, phase, limit)
        return SearchResult(
            query={"condition": condition, "location": location, "status": status, "phase": phase, "max_results": limit},
            total=total,
            trials=[to_summary(s, near=location) for s in studies],
        )

    def get(self, nct_id: str) -> TrialDetail:
        nct_id = nct_id.strip().upper()
        if not NCT_PATTERN.match(nct_id):
            raise ValueError("An NCT ID looks like NCT01234567 (NCT + 8 digits)")
        if self.offline:
            for s in self._sample_studies():
                if _get(s, "protocolSection", "identificationModule", "nctId") == nct_id:
                    return to_detail(s)
            raise LookupError("No trial with that NCT ID")
        return to_detail(self._live(f"/studies/{nct_id}"))

    def stats(self, condition: str, location: str | None = None, sample_size: int = 100) -> TrialStats:
        total, studies = self._raw_search(condition.strip(), location, None, None, min(sample_size, 100))
        summaries = [to_summary(s) for s in studies]
        by_phase: Counter[str] = Counter()
        for t in summaries:
            for p in t.phases or ["NOT_STATED"]:
                by_phase[p] += 1
        counted = len(summaries)
        note = ("Counts cover every matching study." if counted >= total else
                f"Counts cover the first {counted} of {total} matching studies.")
        return TrialStats(
            condition=condition.strip(), location=location, studies_counted=counted,
            by_status=dict(Counter(t.status for t in summaries).most_common()),
            by_phase=dict(by_phase.most_common()), note=note,
        )
