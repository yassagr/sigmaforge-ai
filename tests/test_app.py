import hashlib
import io
import json

import pytest
from streamlit.testing.v1 import AppTest

from sigmaforge import review
from sigmaforge.dataset import ROOT

LSASS = "t1003_001_lsass"
GOOD = (ROOT / "rules" / "baseline_v3" / f"{LSASS}.yml").read_text(encoding="utf-8")


class Reply(io.BytesIO):
    def __enter__(self):
        return self


@pytest.fixture
def at(tmp_path, monkeypatch):
    """L'application sans réseau : Ollama simulé, journal et exports dans tmp_path."""
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Reply(json.dumps({"models": [{"name": "faux:1b"}]}).encode()))
    monkeypatch.setattr("sigmaforge.generate.ollama", lambda model, seed=1: lambda messages: f"```yaml\n{GOOD}\n```")
    monkeypatch.setattr(review, "JOURNAL", tmp_path / "audit.jsonl")
    monkeypatch.setattr(review, "EXPORTS", tmp_path / "exports")
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()


def button(at, label):
    return next(b for b in at.button if b.label == label)


def test_page_loads_and_ollama_down_does_not_break_it(at, monkeypatch):
    assert not at.exception
    assert at.selectbox[1].options == ["faux:1b"]

    def down(*a, **k):
        raise ConnectionRefusedError("arrêté")
    monkeypatch.setattr("urllib.request.urlopen", down)
    at.run()
    assert not at.exception and "Ollama ne répond pas" in at.warning[-1].value
    assert button(at, "Générer").disabled


def test_baseline_loads_and_is_perfect_on_the_learning_examples(at):
    button(at, "Charger la baseline").click().run()
    assert at.text_area[1].value == GOOD
    button(at, "Tester").click().run()
    scores = {m.label: m.value for m in at.metric}
    assert (scores["TP"], scores["FP"]) == ("16", "0")


def test_approval_is_impossible_without_a_test(at):
    button(at, "Charger la baseline").click().run()
    assert button(at, "Approuver et exporter").disabled and button(at, "Rejeter").disabled
    button(at, "Tester").click().run()
    assert not button(at, "Approuver et exporter").disabled
    at.text_area[1].set_value(GOOD + "\n# modifiée").run()  # plus testée telle quelle
    assert button(at, "Approuver et exporter").disabled


def test_invalid_rule_shows_its_error_and_can_only_be_rejected(at):
    at.text_area[1].set_value("title: [cassé").run()
    button(at, "Tester").click().run()
    assert "YAML illisible" in at.error[0].value
    assert button(at, "Approuver et exporter").disabled and not button(at, "Rejeter").disabled


def test_generation_adds_a_version_and_an_approved_rule_is_exported(at, tmp_path):
    button(at, "Générer").click().run()
    assert not at.exception and "SigmaForge AI" in at.text_area[1].value  # auteur fixé par clean_rule
    button(at, "Tester").click().run()
    at.text_input[0].set_value("Yasser").run()
    button(at, "Approuver et exporter").click().run()
    [exported] = (tmp_path / "exports").glob("*.yml")
    entries = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["action"] for e in entries] == ["generate", "test", "approve"]
    assert entries[-1]["sha256"] == hashlib.sha256(exported.read_bytes()).hexdigest()


def test_a_new_scenario_can_be_imported_and_tested(at):
    content = (ROOT / "exemples" / "nouveau_scenario.json").read_bytes()
    at.file_uploader[0].upload("nouveau.json", content, "application/json").run()
    assert not at.exception and at.selectbox[0].value.startswith("import_")
    assert button(at, "Charger la baseline").disabled
    assert at.text_area[0].value == ""  # la fiche décrit notre entreprise, pas celle du nouveau cas
    at.text_area[1].set_value(GOOD).run()
    button(at, "Tester").click().run()
    assert {m.label: m.value for m in at.metric}["FN"] == "3"


def test_original_sigmahq_rule_shows_the_false_alerts_to_fix(at):
    at.selectbox[0].set_value("t1003_003_ntds").run()
    button(at, "Charger la règle SigmaHQ").click().run()
    button(at, "Tester").click().run()
    assert not at.exception and int({m.label: m.value for m in at.metric}["FP"]) > 0
