"""CI quality gate: the build fails if any evaluation score drops below its threshold."""

from run_eval import THRESHOLDS, evaluate


def test_agent_meets_every_evaluation_threshold():
    result = evaluate()
    low = {k: v for k, v in result["scores"].items() if v < THRESHOLDS[k]}
    assert not low, f"Scores below threshold: {low}"
