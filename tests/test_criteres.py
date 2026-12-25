from sigmaforge.compare import Run
from sigmaforge.criteres import MAIN, SOURCES, SWITCH_SECONDS, Config, Gen, balanced, measure, select, on_test3
from sigmaforge.engine import Evaluation, Validation
from sigmaforge.generate import Attempt, Draft, best_of

SAM = "t1003_002_sam"


def gen(*scores: tuple[float, float], seconds: float = 10, adapt: bool = False, seed: int = 1, model: str = "m") -> Gen:
    """Une génération dont chaque essai a le score donné : (erreurs cachées, erreurs vues)."""
    attempts = [Attempt(text="t", invented_sources=[], validation=Validation(),
                        evaluation=Evaluation(tp=8 - int(m), fp=0, fn=int(m), tn=18, false_positives=[], false_negatives=[]),
                        hidden=h, hidden_alerts=0) for h, m in scores]
    run = Run(model=model, seed=seed, seconds=seconds, draft=Draft(scenario_id=SAM, sources=[], attempts=attempts))
    return Gen(run=run, adapt=adapt, method="m")


def test_select_keeps_the_same_draft_as_best_of_and_counts_what_was_paid():
    gens = [gen((2, 1)), gen((1, 0)), gen((0, 0)), gen((0, 0))]
    chosen, used = select(gens)
    assert chosen.run.draft is best_of(g.run.draft for g in gens)
    assert used == gens[:3]  # la quatrième n'est jamais lancée


def test_hidden_errors_become_precision_and_recall():
    g = gen((0, 0))
    g.run.draft.attempts[0].hidden, g.run.draft.attempts[0].hidden_alerts = 2, 1
    m = measure([[g]])
    # 16 attaques cachées (8 + leurs copies renommées) : 1 ratée, 1 fausse alerte.
    assert (m["précision"], m["rappel"]) == (15 / 16, 15 / 16)


def test_an_adapted_first_attempt_is_not_an_llm_call():
    m = measure([[gen((1, 1), (0, 0), adapt=True, seconds=30)]])
    assert (m["appels LLM"], m["secondes"]) == (1, 30)


def test_balanced_takes_the_fastest_config_within_one_point_of_the_best_f1():
    rows = {Config(("a",), 1): {"F1": 0.95, "secondes": 300}, Config(("b",), 1): {"F1": 0.945, "secondes": 100},
            Config(("c",), 1): {"F1": 0.90, "secondes": 10}}
    assert balanced(rows) == Config(("b",), 1)


def test_reading_test3_for_the_main_method_gives_back_its_recorded_score():
    t = on_test3(MAIN)
    assert (round(t.f1, 2), round(t.precision, 2), round(t.recall, 2)) == (0.92, 0.92, 0.92)


def test_every_source_finds_one_test3_row_per_scenario():
    for name in SOURCES:
        assert on_test3(Config((name,), 3)).valid.endswith("/5")


def test_each_model_switch_costs_a_reload():
    m = measure([[gen((1, 0), model="a"), gen((1, 0), model="b"), gen((0, 0), model="a")]])
    assert (m["changements de modèle"], m["secondes"]) == (2, 30 + 2 * SWITCH_SECONDS)


def test_an_id_copied_from_sigmahq_is_not_an_invention():
    g = gen((0, 0))
    g.run.draft.attempts[0].invented_sources = ["f26307d8-14cd-47e3-a26b-4b4769f24af6", "00000000-0000-0000-0000-000000000000"]
    assert measure([[g]])["sources inventées"] == 1
