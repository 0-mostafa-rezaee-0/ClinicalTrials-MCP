import asyncio
import json

from mcp.shared.memory import create_connected_server_and_client_session

from trials_mcp import server


async def _with_session(fn):
    async with create_connected_server_and_client_session(server.mcp._mcp_server) as session:
        return await fn(session)


def test_three_tools_are_listed_with_descriptions():
    tools = asyncio.run(_with_session(lambda s: s.list_tools())).tools
    assert {t.name for t in tools} == {"search_trials", "get_trial", "trial_stats"}
    assert all(t.description for t in tools)
    search = next(t for t in tools if t.name == "search_trials")
    assert search.inputSchema["required"] == ["condition"]


def test_search_over_the_mcp_protocol():
    async def run(s):
        return await s.call_tool("search_trials", {"condition": "breast cancer", "location": "Toronto"})

    result = asyncio.run(_with_session(run))
    assert not result.isError
    data = json.loads(result.content[0].text)
    assert [t["nct_id"] for t in data["trials"]] == ["NCT99000008"]


def test_bad_input_comes_back_as_a_tool_error_not_a_crash():
    async def run(s):
        return await s.call_tool("get_trial", {"nct_id": "not-an-id"})

    result = asyncio.run(_with_session(run))
    assert result.isError
    assert "NCT" in result.content[0].text


def test_stats_tool():
    async def run(s):
        return await s.call_tool("trial_stats", {"condition": "asthma"})

    data = json.loads(asyncio.run(_with_session(run)).content[0].text)
    assert data["studies_counted"] == 4
