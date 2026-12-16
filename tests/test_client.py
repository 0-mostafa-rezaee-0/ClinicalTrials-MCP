import json

import httpx
import pytest

from trials_mcp.client import TrialsAPIError, TrialsClient, normalize_phase, normalize_status, to_detail

client = TrialsClient(offline=True)


def test_search_filters_by_condition_location_status_and_phase():
    res = client.search("asthma", location="Ohio", status="RECRUITING", phase="PHASE3")
    assert res.total == 1
    t = res.trials[0]
    assert t.nct_id == "NCT99000001"
    assert t.url == "https://clinicaltrials.gov/study/NCT99000001"
    assert "Toledo, Ohio, United States" in t.locations


def test_search_status_none_means_any_status():
    assert client.search("asthma", status=None).total == 4
    assert client.search("asthma").total == 2  # default is RECRUITING


def test_search_caps_max_results_and_rejects_empty_condition():
    assert len(client.search("a", status=None, max_results=500).trials) <= 20
    with pytest.raises(ValueError):
        client.search("  ")


@pytest.mark.parametrize("raw,expected", [("phase 2", "PHASE2"), ("Phase III", "PHASE3"), ("3", "PHASE3"), ("NA", "NA")])
def test_phase_normalization(raw, expected):
    assert normalize_phase(raw) == expected


def test_bad_status_and_phase_are_explained():
    with pytest.raises(ValueError, match="RECRUITING"):
        normalize_status("ongoing-ish")
    with pytest.raises(ValueError, match="PHASE1"):
        normalize_phase("phase 9")


def test_get_trial_returns_details_without_contact_data():
    d = client.get("nct99000005")
    assert d.nct_id == "NCT99000005"
    assert d.interventions == ["Drug: GLP-1 receptor agonist"]
    assert d.minimum_age == "18 Years" and d.maximum_age == "75 Years"
    assert "Inclusion Criteria" in d.eligibility_criteria
    dumped = json.dumps(d.model_dump()).lower()
    assert "email" not in dumped and "phone" not in dumped


def test_get_trial_validates_and_reports_missing():
    with pytest.raises(ValueError):
        client.get("12345")
    with pytest.raises(LookupError):
        client.get("NCT99000099")


def test_long_eligibility_is_trimmed():
    study = {"protocolSection": {"identificationModule": {"nctId": "NCT99000077", "briefTitle": "x"},
                                 "eligibilityModule": {"eligibilityCriteria": "y" * 5000}}}
    assert len(to_detail(study).eligibility_criteria) < 1300


def test_stats_counts_status_and_phase():
    s = client.stats("type 2 diabetes")
    assert s.studies_counted == 3
    assert s.by_status == {"RECRUITING": 1, "NOT_YET_RECRUITING": 1, "COMPLETED": 1}
    assert sum(s.by_phase.values()) == 3


def test_live_mode_builds_the_right_api_request(monkeypatch):
    seen = {}

    def fake_get(url, params=None, timeout=None, headers=None):
        seen.update(url=url, params=params)
        return httpx.Response(200, json={"totalCount": 0, "studies": []})

    monkeypatch.setattr(httpx, "get", fake_get)
    TrialsClient(offline=False).search("asthma", location="Ohio", phase="3")
    assert seen["url"] == "https://clinicaltrials.gov/api/v2/studies"
    assert seen["params"]["query.cond"] == "asthma"
    assert seen["params"]["query.locn"] == "Ohio"
    assert seen["params"]["filter.overallStatus"] == "RECRUITING"
    assert seen["params"]["filter.advanced"] == "AREA[Phase]PHASE3"


def test_live_mode_turns_network_errors_into_clear_errors(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "get", boom)
    with pytest.raises(TrialsAPIError, match="could not be reached"):
        TrialsClient(offline=False).get("NCT99000001")


def test_sites_near_the_requested_place_are_listed_first():
    locs = [{"city": c, "state": st, "country": "United States"} for c, st in
            [("Aurora", "Colorado"), ("Chicago", "Illinois"), ("Denver", "Colorado"), ("Austin", "Texas"),
             ("Miami", "Florida"), ("Cincinnati", "Ohio")]]
    study = {"protocolSection": {"identificationModule": {"nctId": "NCT99000088", "briefTitle": "x"},
                                 "contactsLocationsModule": {"locations": locs},
                                 "armsInterventionsModule": {"interventions": [{"type": "DIAGNOSTIC_TEST", "name": "Breath test"}]}}}
    from trials_mcp.client import to_summary
    assert to_summary(study, near="Ohio").locations[0] == "Cincinnati, Ohio, United States"
    assert "Cincinnati, Ohio, United States" not in to_summary(study).locations  # only first 5 without a place
    assert to_detail(study).interventions == ["Diagnostic Test: Breath test"]
