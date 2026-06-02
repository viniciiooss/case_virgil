"""Construction-level tests for the G-Eval evaluator (no provider key needed)."""
from __future__ import annotations

import pytest

deepeval = pytest.importorskip("deepeval")  # only runs when the [eval] extra is installed


def test_metric_builds_with_rubric_and_steps():
    from app.eval.golden_dataset import COPY_GOLDEN, GOLDEN, INTELLIGENCE_GOLDEN, INTENT_GOLDEN
    from app.eval.metrics import (
        build_copy_quality_br_metric,
        build_correctness_br_metric,
        build_intelligence_quality_br_metric,
    )

    metric = build_correctness_br_metric(threshold=0.7)
    assert metric.name == "Correctness BR"
    assert len(metric.evaluation_steps) == 5
    assert len(metric.rubric) == 4
    assert metric.threshold == 0.7
    assert len(GOLDEN) >= 5

    copy_metric = build_copy_quality_br_metric(threshold=0.75)
    assert copy_metric.name == "Copy Quality BR"
    assert len(copy_metric.evaluation_steps) == 6
    assert copy_metric.threshold == 0.75
    assert len(COPY_GOLDEN) >= 14

    intelligence_metric = build_intelligence_quality_br_metric(threshold=0.75)
    assert intelligence_metric.name == "Intelligence Quality BR"
    assert len(intelligence_metric.evaluation_steps) == 5
    assert intelligence_metric.threshold == 0.75
    assert len(INTELLIGENCE_GOLDEN) >= 4

    assert len(INTENT_GOLDEN) >= 8


def test_copy_golden_covers_every_cadence_step():
    from app.cadence.post_event import POST_EVENT
    from app.cadence.rules import PRE_EVENT
    from app.eval.golden_dataset import COPY_GOLDEN

    expected_steps = {step.key for step in [*PRE_EVENT, *POST_EVENT]}
    covered_steps = {case["step_key"] for case in COPY_GOLDEN if "step_key" in case}

    assert expected_steps <= covered_steps
    assert any(case.get("reply_type") == "decline_retry" for case in COPY_GOLDEN)


def test_intelligence_golden_covers_core_segments():
    from app.eval.golden_dataset import INTELLIGENCE_GOLDEN

    companies = {case["lead"]["company"] for case in INTELLIGENCE_GOLDEN}
    roles = {case["lead"]["role"] for case in INTELLIGENCE_GOLDEN}

    assert {"Banco Atlas", "SaudePlus Hospital", "MetalForte Industrial", "CloudWave Data"} <= companies
    assert {"CEO", "DPO", "Diretor de Operações", "CTO"} <= roles


def test_judge_model_name():
    from app.eval.judge_model import VigilJudge

    assert "vigil-judge" in VigilJudge().get_model_name()
