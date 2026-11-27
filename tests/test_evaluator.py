"""Comprehensive regression tests for MultimodalEvaluator and typed scoring engine."""

import asyncio
from pathlib import Path
import pytest

from packages.benchmark.evaluator import (
    MockVisionProvider,
    MultimodalEvaluator,
    parse_model_answer,
    score_prediction,
)
from packages.benchmark.schemas import AnswerKeyRecord, TaskRecord


def test_answer_parsing():
    assert parse_model_answer("The final answer is: Odie") == "Odie"
    assert parse_model_answer("Based on the dial, the answer is: upper half") == "upper half"
    assert parse_model_answer("Calculation complete.\nAnswer: 130") == "130"
    assert parse_model_answer("no; new value 180") == "no; new value 180"
    assert parse_model_answer("") == ""
    assert parse_model_answer("   ") == ""


def test_score_prediction_exact_and_normalized():
    assert score_prediction("Odie", "Odie") is True
    assert score_prediction("  odie. ", "Odie") is True
    assert score_prediction("The answer is 'Upper Half'", "upper half") is True
    assert score_prediction("Incorrect label", "Odie") is False


def test_scoring_regression_safe_vs_not_safe():
    """Negative test: 'not safe' must NEVER match 'safe'."""
    assert score_prediction("not safe", "safe", answer_type="boolean") is False
    assert score_prediction("unsafe", "safe", answer_type="boolean") is False
    assert score_prediction("safe", "not safe", answer_type="boolean") is False
    assert score_prediction("safe", "safe", answer_type="boolean") is True
    assert score_prediction("The area is safe.", "safe", answer_type="boolean") is True
    assert score_prediction("The area is not safe.", "safe", answer_type="boolean") is False


def test_scoring_regression_yes_vs_no():
    """Negative test: 'not yes' or 'no' must NEVER match 'yes'."""
    assert score_prediction("no", "yes", answer_type="boolean") is False
    assert score_prediction("not yes", "yes", answer_type="boolean") is False
    assert score_prediction("yes", "no", answer_type="boolean") is False
    assert score_prediction("yes", "yes", answer_type="boolean") is True
    assert score_prediction("The final answer is yes.", "yes", answer_type="boolean") is True
    assert score_prediction("The final answer is no.", "yes", answer_type="boolean") is False


def test_scoring_regression_10_vs_100():
    """Negative test: Substring numeric '10' vs '100' must NEVER match."""
    assert score_prediction("100", "10", answer_type="number") is False
    assert score_prediction("10", "100", answer_type="number") is False
    assert score_prediction("100", "10", answer_type="string") is False
    assert score_prediction("10", "100", answer_type="string") is False
    assert score_prediction("10", "10", answer_type="number") is True
    assert score_prediction("100", "100", answer_type="number") is True


def test_scoring_regression_disjunctive_and_multi_answers():
    """Negative test: Contradictory, ambiguous, or multi-answer responses must fail."""
    # Odie or Gore against Odie must fail
    assert score_prediction("Odie or Gore", "Odie", answer_type="label") is False
    assert score_prediction("The answer is either Odie or Gore", "Odie", answer_type="label") is False
    assert score_prediction("Odie vs Gore", "Odie", answer_type="label") is False
    assert score_prediction("Odie / Gore", "Odie", answer_type="label") is False
    assert score_prediction("Odie", "Odie", answer_type="label") is True
    assert score_prediction("The final answer is Odie", "Odie", answer_type="label") is True

    # 10 or 100 against 100 must fail
    assert score_prediction("10 or 100", "100", answer_type="number") is False
    assert score_prediction("The answer is either 10 or 100", "100", answer_type="number") is False
    assert score_prediction("Between 10 and 100", "100", answer_type="number") is False
    assert score_prediction("100", "100", answer_type="number") is True
    assert score_prediction("The value is 100", "100", answer_type="number") is True

    # yes; value 100; value 150 against yes; new value 150 must fail
    ref_compound = "yes; new value 150"
    assert score_prediction("yes; value 100; value 150", ref_compound, answer_type="string") is False
    assert score_prediction("yes; value 100 or 150", ref_compound, answer_type="string") is False
    assert score_prediction("yes; new value 150", ref_compound, answer_type="string") is True


def test_scoring_regression_125_vs_12_5():
    """Negative test: Decimal '12.5' vs integer '125' must NEVER match."""
    assert score_prediction("125", "12.5", answer_type="number") is False
    assert score_prediction("12.5", "125", answer_type="number") is False
    assert score_prediction("12.5", "12.5", answer_type="number") is True


def test_scoring_regression_upper_vs_lower_half():
    """Negative test: 'upper half' vs 'lower half' must NEVER match."""
    assert score_prediction("lower half", "upper half", answer_type="string") is False
    assert score_prediction("upper half", "lower half", answer_type="string") is False
    assert score_prediction("The pointer is in the lower half.", "upper half", answer_type="string") is False
    assert score_prediction("The pointer is in the upper half.", "upper half", answer_type="string") is True


def test_score_prediction_numeric_tolerance():
    # Relative tolerance within 5%
    assert score_prediction("102", "100", answer_type="number", scoring_rule={"mode": "tolerance", "tolerance": 0.05, "tolerance_type": "relative"}) is True
    assert score_prediction("97", "100", answer_type="number", scoring_rule={"mode": "tolerance", "tolerance": 0.05, "tolerance_type": "relative"}) is True
    # Outside tolerance
    assert score_prediction("115", "100", answer_type="number", scoring_rule={"mode": "tolerance", "tolerance": 0.05, "tolerance_type": "relative"}) is False
    assert score_prediction("80", "100", answer_type="number", scoring_rule={"mode": "tolerance", "tolerance": 0.05, "tolerance_type": "relative"}) is False


def test_scoring_regression_missing_compound_components():
    """Compound answer 'no; new value 180' must require both components."""
    ref = "no; new value 180"
    assert score_prediction("no; new value 180", ref) is True
    assert score_prediction("no", ref) is False, "Missing 'new value 180' must be rejected"
    assert score_prediction("new value 180", ref) is False, "Missing 'no' decision must be rejected"
    assert score_prediction("yes; new value 180", ref) is False, "Wrong decision must be rejected"
    assert score_prediction("no; new value 190", ref) is False, "Wrong value must be rejected"


def test_scoring_regression_negation_in_explanation():
    """Reference word appearing inside a negated sentence must not count as correct."""
    assert score_prediction("The answer is not Odie.", "Odie") is False
    assert score_prediction("It cannot be Odie.", "Odie") is False


def test_api_failure_not_scored_as_wrong():
    """Negative test: A failed model API call is recorded as failed, NOT wrong."""
    class FailingProvider(MockVisionProvider):
        async def predict(self, image_path, question):
            return "", 50.0, None, "HTTP 500: Provider Internal Error"

    evaluator = MultimodalEvaluator(FailingProvider())
    task = TaskRecord(
        schema_version="1.0",
        task_id="t1",
        run_id="r1",
        family="gauges",
        task_type="min",
        difficulty=1,
        seed=1,
        image_path="images/t1.png",
        image_sha256="0" * 64,
        question="What is the value?",
        answer_type="string",
    )
    ans = AnswerKeyRecord(
        task_id="t1",
        reference_answer="0",
        answer_type="string",
        reference_method="test",
    )

    pred = asyncio.run(evaluator.evaluate_task("e1", task, ans, Path(".")))
    assert pred.status == "failed"
    assert pred.correct is None, "Failed API call must have correct=None, NOT False!"
    assert "Provider Internal Error" in pred.error_message


def test_missing_data_accuracy_handling():
    """When zero requests succeed, accuracy must be None, NOT 0.0%."""
    class AllFailingProvider(MockVisionProvider):
        async def predict(self, image_path, question):
            return "", 20.0, None, "Connection refused"

    evaluator = MultimodalEvaluator(AllFailingProvider())
    task = TaskRecord(
        schema_version="1.0",
        task_id="t1",
        run_id="r1",
        family="gauges",
        task_type="min",
        difficulty=1,
        seed=1,
        image_path="images/t1.png",
        image_sha256="0" * 64,
        question="What is the value?",
        answer_type="string",
    )
    ans = AnswerKeyRecord(
        task_id="t1",
        reference_answer="0",
        answer_type="string",
        reference_method="test",
    )

    summary, preds = asyncio.run(evaluator.evaluate_batch(
        evaluation_id="e_test",
        run_id="r1",
        tasks=[task],
        answer_keys={"t1": ans},
        base_dir=Path("."),
    ))

    assert summary.successful_requests == 0
    assert summary.failed_requests == 1
    assert summary.accuracy is None, "Accuracy must be None when 0 requests succeed, never 0.0%!"


@pytest.mark.parametrize(
    "predicted,reference,expected",
    [
        ("3", "3", True),
        ("There are not 3 defects.", "3", False),
        ("There are 3 or 4 defects.", "3", False),
        ("Possibly 3 defects.", "3", False),
        ("Approx 3 defects.", "3", False),
        ("I counted 4 defects, not 3.", "3", False),
        ("I don't think the answer is: 3", "3", False),
        ("100", "10", False),
        ("2 defects are visible.", "2", True),
        ("Final answer: 2", "2", True),
        ("It is not 3, the final answer is: 2", "2", True),
    ],
)
def test_numeric_contradiction_and_uncertainty_regressions(predicted, reference, expected):
    assert score_prediction(predicted, reference, answer_type="number") is expected


@pytest.mark.parametrize(
    "predicted,reference,expected",
    [
        ("Yes", "yes", True),
        ("No", "no", True),
        ("No, actually yes.", "no", False),
        ("Yes or no.", "yes", False),
        ("Not yes.", "yes", False),
        ("The answer is definitely no.", "no", True),
        ("I cannot determine whether yes or no.", "yes", False),
        ("Yes?", "yes", False),
    ],
)
def test_boolean_contradiction_and_polarity_regressions(predicted, reference, expected):
    assert score_prediction(predicted, reference, answer_type="boolean") is expected


@pytest.mark.parametrize(
    "predicted,reference,answer_type,expected",
    [
        ("scratch", "crack", "label", False),
        ("upper-left", "lower-left", "choice", False),
        ("Defect A", "Defect B", "choice", False),
        ("scratch and crack", "scratch", "label", False),
        ("top-left and top-right", "top-left", "choice", False),
        ("lower half, actually upper half", "upper half", "choice", False),
        ("Not Defect A", "Defect A", "choice", False),
        ("Possibly Defect A", "Defect A", "choice", False),
        ("top left", "top-left", "choice", True),
        ("Definitely lower half.", "lower half", "choice", True),
    ],
)
def test_categorical_and_spatial_ambiguity_regressions(predicted, reference, answer_type, expected):
    assert score_prediction(predicted, reference, answer_type=answer_type) is expected


@pytest.mark.parametrize(
    "predicted,reference,answer_type,expected_parsed,expected_score",
    [
        ('```json\n{\n"annotation": [343, 333],\n"answer": "Asti"\n}\n```', "Asti", "label", "Asti", True),
        ('{"annotation":[420,180],"answer":"Asti"}', "Asti", "label", "Asti", True),
        ('```json\n{\n"annotation": [343, 333],\n"answer": "Vix"\n}\n```', "Less", "label", "Vix", False),
        ('```\n3\n```', "3", "number", "3", True),
        ('```\n```', "3", "number", "", False),
        ('```json\n{"answer": "not 3"}\n```', "3", "number", "not 3", False),
        ('```json\n{"answer": "top-left and top-right"}\n```', "top-left", "choice", "top-left and top-right", False),
    ],
)
def test_json_and_fenced_answer_parsing(predicted, reference, answer_type, expected_parsed, expected_score):
    assert parse_model_answer(predicted, answer_type=answer_type) == expected_parsed
    assert score_prediction(predicted, reference, answer_type=answer_type) is expected_score


def test_reasoning_budget_exhausted_reports_explicit_diagnostic(tmp_path, monkeypatch):
    import httpx
    from PIL import Image
    from packages.benchmark.evaluator import OpenRouterVisionProvider

    img = tmp_path / "img.png"
    Image.new("RGB", (32, 32), (10, 20, 30)).save(img)

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers, json):
            return httpx.Response(200, json={
                "model": "nvidia/nemotron-3.5-super-vl:free",
                "choices": [{
                    "finish_reason": "length",
                    "message": {"content": "", "reasoning": "long internal chain of thought..."},
                }],
                "usage": {"total_tokens": 900},
            })

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    provider = OpenRouterVisionProvider("nvidia/nemotron-3.5-super-vl:free", api_key="sk-or-test")
    content, _, tokens, err = asyncio.run(provider.predict(img, "How many defects?"))
    assert content == ""
    assert tokens == 900
    assert "internal reasoning" in (err or "") and "finish_reason=length" in (err or "")
