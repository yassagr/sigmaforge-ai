import pytest

from sigmaforge.compare import Run
from sigmaforge.dataset import ROOT, load_events, load_scenarios
from sigmaforge.engine import evaluate, validate
from sigmaforge.final import main, measure, report, totals
from sigmaforge.generate import Attempt, Draft

SAM = "t1003_002_sam"
BASELINE = (ROOT / "rules" / "baseline" / f"{SAM}.yml").read_text(encoding="utf-8")


def run(*texts: str) -> Run:
    attempts = []
    for text in texts:
        v = validate(text)
        e = evaluate(text, load_events(SAM, "dev")) if v.ok else None
        attempts.append(Attempt(text=text, invented_sources=[], validation=v, evaluation=e))
    return Run(model="m", seed=1, seconds=1, draft=Draft(scenario_id=SAM, sources=[], attempts=attempts))


# Ces tests notent sur dev : le lot test reste réservé à l'évaluation finale.
def test_llm_rules_are_scored_before_and_after_correction():
    rows = measure({"LLM": [run("cassé", BASELINE)]}, "dev")
    first, final = (next(r for r in rows if r.method == m) for m in ("LLM, premier essai", "LLM"))
    assert (first.valid, first.tp, first.fn) == (False, 0, 4)
    assert (final.valid, final.tp, final.fp, final.fn) == (True, 4, 0, 0)


def test_fixed_rules_are_scored_for_every_scenario():
    rows = measure({}, "dev")
    for method in ("Règle SigmaHQ", "Baseline adaptée"):
        assert {r.scenario_id for r in rows if r.method == method} == {s.id for s in load_scenarios()}


def test_totals_add_up_over_scenarios():
    t = totals([r for r in measure({}, "dev") if r.method == "Baseline adaptée"])
    assert (t.precision, t.recall, t.f1, t.fp, t.valid) == (1, 1, 1, 0, "5/5")


def test_totals_without_alert():
    t = totals([r for r in measure({"LLM": [run("cassé")]}, "dev") if r.method == "LLM"])
    assert t.precision is None and t.recall == 0 and t.f1 == 0


def test_report_lists_the_missed_attacks_and_every_technique():
    text = report(measure({"LLM": [run("cassé")]}, "dev"), "dev")
    assert all(s.technique in text for s in load_scenarios())
    assert "t1003_002_sam-dev-a1" in text


def test_final_evaluation_runs_only_once(tmp_path):
    done = tmp_path / "final_test.json"
    done.write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit, match="déjà"):
        main("m", done)

