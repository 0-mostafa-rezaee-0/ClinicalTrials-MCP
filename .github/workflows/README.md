# workflows

[`ci.yml`](ci.yml) runs on every push to `main`, on pull requests, every Monday and on demand.

| Job | Steps |
|---|---|
| **Tests + evaluation gate** | install the package, run `pytest` (32 offline tests including the evaluation gate), publish the evaluation table to the run summary, run the agent end to end over stdio MCP |
| **Live smoke test** | ask the real ClinicalTrials.gov registry a few questions; marked `continue-on-error` so a registry outage never blocks a merge |

No secrets or API keys are needed.
