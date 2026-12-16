# eval

| File | What it is |
|---|---|
| [`questions.json`](questions.json) | 15 questions, each with the tools the agent should call (in order) and the trials it should cite |
| [`run_eval.py`](run_eval.py) | Runs the agent on the offline sample data and scores tool path, citation precision and recall, grounding and the disclaimer. Writes `results/report.md` and `results/results.json` |
| [`live_smoke.py`](live_smoke.py) | Asks the real registry a few questions over stdio MCP and checks that valid trials and eligibility details come back |

```bash
python eval/run_eval.py      # offline, exits 1 if a score is below its threshold
python eval/live_smoke.py    # needs internet
```

`results/` is created when you run the evaluation and is not committed; CI prints the same table in each run's summary.
