from sigmaforge.compare import Run, summary
from sigmaforge.dataset import ROOT
from sigmaforge.generate import Attempt, Draft
from sigmaforge.engine import evaluate, validate
from sigmaforge.dataset import learning_events

SAM = "t1003_002_sam"


def attempt(text: str) -> Attempt:
    v = validate(text)
    return Attempt(text=text, invented_sources=[], validation=v,
                   evaluation=evaluate(text, learning_events(SAM)[0]) if v.ok else None)


def test_summary_counts_an_unusable_rule_as_all_attacks_missed():
    good = attempt((ROOT / "rules" / "baseline" / f"{SAM}.yml").read_text(encoding="utf-8"))
    bad = attempt("cassé")
    runs = [Run(model="m", seed=1, seconds=10, draft=Draft(scenario_id=SAM, sources=[], attempts=[bad, good])),
            Run(model="m", seed=2, seconds=20, draft=Draft(scenario_id=SAM, sources=[], attempts=[bad, bad, bad]))]
    s = summary(runs)
    assert s["premier essai valide"] == "0/2"
    assert s["règle finale valide"] == "1/2"
    assert s["règle finale parfaite"] == "1/2"
    assert s["rappel"] == "50%"
    assert s["précision"] == "100%"
    assert s["fausses alertes"] == 0
    assert s["secondes par règle"] == 15


def test_summary_without_any_usable_rule():
    run = Run(model="m", seed=1, seconds=1, draft=Draft(scenario_id=SAM, sources=[], attempts=[attempt("cassé")]))
    assert summary([run])["précision"] == "indéfinie"
