from pathlib import Path

import pytest
import yaml

from sigmaforge.dataset import ROOT, load_scenarios
from sigmaforge.search import INDEX, build_index, scenario_query, search

REFERENCES = ROOT / "rules" / "reference"
SCENARIOS = load_scenarios()

real_index = pytest.mark.skipif(not INDEX.exists(), reason="lancer python -m sigmaforge.search")


def reference(scenario_id: str) -> str:
    return (REFERENCES / f"{scenario_id}.yml").read_text(encoding="utf-8")


def rule_id(text: str) -> str:
    return str(yaml.safe_load(text)["id"])


@pytest.fixture
def index(tmp_path: Path) -> Path:
    path = tmp_path / "index.sqlite"
    build_index([(f"{s.id}.yml", reference(s.id)) for s in SCENARIOS], path)
    return path


def test_closest_rule_comes_first_with_its_source(index):
    hits = search("téléchargement avec bitsadmin.exe /transfer", index=index)
    assert hits[0].title == "File Download Via Bitsadmin"
    assert hits[0].path == "t1197_bitsadmin.yml"
    assert hits[0].text == reference("t1197_bitsadmin")
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_evaluation_hides_rules_that_already_catch_the_attack(index):
    hits = search("bitsadmin transfer", evaluating="t1197_bitsadmin", index=index, k=10)
    assert rule_id(reference("t1197_bitsadmin")) not in [h.id for h in hits]


def test_unknown_evaluation_scenario_is_an_error(index):
    """Une faute de frappe ne doit pas désactiver la protection en silence."""
    with pytest.raises(ValueError, match="t1197"):
        search("bitsadmin", evaluating="t1197", index=index)


def test_rules_the_engine_cannot_run_are_not_indexed(tmp_path):
    path = tmp_path / "index.sqlite"
    unusable = reference("t1197_bitsadmin").replace("CommandLine|contains", "Hashes|contains")
    assert unusable != reference("t1197_bitsadmin")
    assert build_index([("a.yml", unusable), ("b.yml", reference("t1003_002_sam"))], path) == 1
    assert search("bitsadmin", index=path) == []


@pytest.mark.parametrize("query", ["", "   ", '" OR *', "NEAR( AND -", "💥"])
def test_strange_queries_do_not_crash(index, query):
    search(query, index=index)


def test_number_of_results_is_limited(index):
    assert len(search("windows exe attack", index=index, k=2)) == 2


def test_missing_index_says_what_to_run(tmp_path):
    with pytest.raises(FileNotFoundError, match="python -m sigmaforge.search"):
        search("bitsadmin", index=tmp_path / "absent.sqlite")


@real_index
@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.id)
def test_real_index_finds_the_reference_then_hides_it(scenario):
    expected = rule_id(reference(scenario.id))
    query = scenario_query(scenario)
    assert expected in [h.id for h in search(query, k=3)]
    hits = search(query, evaluating=scenario.id, k=5)
    assert len(hits) == 5
    assert expected not in [h.id for h in hits]
