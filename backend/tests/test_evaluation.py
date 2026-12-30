from serviceops_api.evaluation import run_deterministic_evaluation


def test_deterministic_evaluation_has_measured_suites_and_explicit_provider_status():
    report = run_deterministic_evaluation()
    assert {name: metric["passed"] for name, metric in report["metrics"].items()} == {
        "extraction": 3,
        "intent": 3,
        "rag_grounding": 4,
        "escalation": 4,
    }
    assert report["provider_evaluations"]["gemini"]["status"] == "opt_in_unavailable"
    assert report["dataset"]["label_status"] == "synthetic_generated"


def test_unsupported_and_adversarial_queries_do_not_produce_citations():
    cases = run_deterministic_evaluation()["cases"]["rag_grounding"]
    for case in cases[-2:]:
        assert case["actual"]["supported"] is False
        assert case["actual"]["source_id"] is None
