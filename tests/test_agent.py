import asyncio

import pytest

from trials_mcp.agent import DISCLAIMER, in_memory_agent, plan


@pytest.mark.parametrize("question,tool,args", [
    ("Recruiting phase 3 asthma trials in Ohio?", "search_trials",
     {"condition": "asthma", "location": "Ohio", "status": "RECRUITING", "phase": "PHASE3"}),
    ("completed breast cancer studies", "search_trials", {"condition": "breast cancer", "status": "COMPLETED"}),
    ("How many migraine trials are there?", "trial_stats", {"condition": "migraine"}),
    ("eligibility for NCT99000001", "get_trial", {"nct_id": "NCT99000001"}),
])
def test_planner_picks_tool_and_arguments(question, tool, args):
    got_tool, got_args = plan(question)
    assert got_tool == tool
    for k, v in args.items():
        assert got_args[k] == v


def _ask(q):
    async def run():
        async with in_memory_agent() as agent:
            return await agent.ask(q)

    return asyncio.run(run())


def test_search_answer_cites_every_trial_and_enriches_top_results():
    ans = _ask("Hypertension trials in Ohio")
    assert ans.citations == ["NCT99000011"]
    assert "[NCT99000011](https://clinicaltrials.gov/study/NCT99000011)" in ans.answer
    assert [s.tool for s in ans.steps] == ["search_trials", "get_trial"]
    assert DISCLAIMER in ans.answer


def test_agent_relaxes_filters_when_nothing_matches():
    ans = _ask("Phase 4 migraine trials in Berlin")
    assert "dropped: phase" in ans.answer
    assert ans.citations == ["NCT99000010"]


def test_agent_says_so_when_nothing_exists_and_invents_nothing():
    ans = _ask("Psoriasis trials in Ohio")
    assert ans.citations == []
    assert "NCT" not in ans.answer
    assert "found no registered trials" in ans.answer


def test_agent_asks_back_when_no_condition_is_given():
    ans = _ask("Any trials in Ohio?")
    assert "Which condition" in ans.answer and not ans.steps


def test_bad_nct_lookup_is_reported_not_raised():
    ans = _ask("Tell me about NCT99000099")
    assert "could not get an answer" in ans.answer
