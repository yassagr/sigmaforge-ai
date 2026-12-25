import json

import pytest
import yaml

from sigmaforge.dataset import COMPANY, ROOT, Event, learning_events, load_events, load_scenarios
from sigmaforge.generate import MAX_ATTEMPTS, best_of, clean_rule, common_pieces, first_prompt, generate, ollama, renamed, weak_filters, write_rule
from sigmaforge.langues import TEXTS
from sigmaforge.search import INDEX, search

CONDITION = TEXTS["fr"]["condition"]

SAM = "t1003_002_sam"
GOOD = (ROOT / "rules" / "baseline_v3" / f"{SAM}.yml").read_text(encoding="utf-8").replace(
    "    filter_config:\n", "    filter_config:\n        ParentImage|endswith: '\\cmd.exe'\n")  # le LLM doit mettre 2 champs par filtre
NOISY = (ROOT / "rules" / "reference" / f"{SAM}.yml").read_text(encoding="utf-8")


class FakeLLM:
    """Rejoue des réponses écrites d'avance et garde les messages reçus."""

    def __init__(self, *answers: str):
        self.answers, self.calls = list(answers), []

    def __call__(self, messages: list[dict]) -> str:
        self.calls.append([dict(m) for m in messages])
        return self.answers[min(len(self.calls), len(self.answers)) - 1]


def fenced(text: str) -> str:
    return f"Voici la règle :\n```yaml\n{text}\n```\nBonne journée"


def test_stops_as_soon_as_the_rule_is_perfect_on_dev():
    llm = FakeLLM(fenced(GOOD))
    draft = generate(SAM, llm, rag=False)
    assert len(draft.attempts) == len(llm.calls) == 1
    assert (draft.best.evaluation.fp, draft.best.evaluation.fn) == (0, 0)


def test_invalid_rule_is_sent_back_with_the_error():
    llm = FakeLLM("title: [cassé", fenced(GOOD))
    draft = generate(SAM, llm, rag=False)
    assert not draft.attempts[0].validation.ok
    assert draft.attempts[0].evaluation is None
    assert "YAML illisible" in llm.calls[1][-1]["content"]
    assert draft.best is draft.attempts[1]


def test_false_alert_is_sent_back_with_its_command():
    llm = FakeLLM(fenced(NOISY), fenced(GOOD))
    draft = generate(SAM, llm, rag=False)
    wrong = draft.attempts[0].evaluation.false_positives
    commands = [e.CommandLine for e in learning_events(SAM)[0] if e.id in wrong]
    assert commands and all(c in llm.calls[1][-1]["content"] for c in commands)


def test_never_more_than_the_allowed_attempts():
    llm = FakeLLM("n'importe quoi")
    draft = generate(SAM, llm, rag=False)
    assert len(llm.calls) == MAX_ATTEMPTS == 8
    assert not draft.best.validation.ok


def test_a_worse_correction_does_not_replace_a_better_rule():
    draft = generate(SAM, FakeLLM(fenced(NOISY), "cassé", "cassé"), rag=False)
    assert draft.best is draft.attempts[0]


def test_prompt_hides_labels_ids_and_the_test_split():
    scenario = next(s for s in load_scenarios() if s.id == SAM)
    prompt = first_prompt(scenario, load_events(SAM, "dev"), [])
    for e in load_events(SAM, "dev"):
        assert e.id not in prompt and e.note not in prompt
    dev = {e.CommandLine for e in load_events(SAM, "dev")}
    for e in load_events(SAM, "test"):
        assert e.CommandLine in dev or yaml.safe_dump(e.CommandLine).strip() not in prompt
        assert e.CommandLine in dev or e.CommandLine not in prompt


def test_program_sets_metadata_and_drops_invented_sources():
    rule = yaml.safe_load(GOOD)
    real, fake = "fd877b94-9bb5-4191-bb25-d79cbd93c167", "11111111-1111-4111-8111-111111111111"
    rule.update(id="pas-un-uuid", status="stable", tags=["t1003.002", "dump"], related=[{"id": real}, {"id": fake, "type": "similar"}])
    text, invented = clean_rule(fenced(yaml.safe_dump(rule)), {real}, "T1003.002")
    cleaned = yaml.safe_load(text)
    assert cleaned["status"] == "experimental"
    assert cleaned["tags"] == ["attack.t1003.002"]
    assert cleaned["id"] != "pas-un-uuid"
    assert cleaned["related"] == [{"id": real, "type": "similar"}]
    assert invented == [fake]
    assert clean_rule(fenced(yaml.safe_dump(rule)), {real}, "T1003.002")[0] == text


@pytest.mark.parametrize("related", ["texte", 3, [None, 4, {"type": "similar"}]])
def test_malformed_sources_do_not_crash(related):
    rule = yaml.safe_load(GOOD) | {"related": related}
    text, _ = clean_rule(yaml.safe_dump(rule), set(), "T1003.002")
    assert "related" not in yaml.safe_load(text)


@pytest.mark.skipif(not INDEX.exists(), reason="lancer python -m sigmaforge.search")
def test_rag_gives_the_visible_rules_but_not_the_answer():
    llm = FakeLLM(fenced(GOOD))
    draft = generate(SAM, llm, rag=True, evaluating=True)
    prompt = llm.calls[0][-1]["content"]
    assert draft.sources and all(h.id in prompt for h in draft.sources)
    assert yaml.safe_load(NOISY)["id"] not in prompt
    assert yaml.safe_load(NOISY)["id"] in [h.id for h in generate(SAM, llm, evaluating=False).sources]


@pytest.mark.parametrize("answer", [
    f"```YAML\n{GOOD}\n```",
    f"```sigma\n{GOOD}\n```",
    f"```yaml\n{GOOD}\n```".replace("\n", "\r\n"),
    f"<think>essai :\n```yaml\nbrouillon: 1\n```\n</think>\n```yaml\n{GOOD}\n```",
], ids=["majuscules", "sigma", "fins de ligne Windows", "brouillon avant la réponse"])
def test_rule_is_extracted_whatever_the_code_block_looks_like(answer):
    assert yaml.safe_load(clean_rule(answer, set(), "T1003.002")[0])["detection"] == yaml.safe_load(GOOD)["detection"]


def test_feedback_names_the_part_of_the_rule_that_matches_nothing():
    """« save » et « export » exigés ensemble : le LLM doit savoir quelle sélection bloque."""
    rule = yaml.safe_load(GOOD)
    rule["detection"] = {"selection_img": {"Image|endswith": r"\reg.exe"},
                         "selection_cli": {"CommandLine|contains|all": ["save", "export"]},
                         "condition": "all of selection_*"}
    llm = FakeLLM(fenced(yaml.safe_dump(rule)), fenced(GOOD))
    generate(SAM, llm, rag=False)
    feedback = llm.calls[1][-1]["content"]
    assert "selection_cli : 0 attaque sur 8" in feedback
    assert "selection_img : 8 attaques sur 8" in feedback
    # Le détail par valeur montre que les deux mots ne sont jamais dans la même commande.
    assert "    CommandLine|contains 'save' : " in feedback and "    CommandLine|contains 'export' : " in feedback


def test_refused_rule_comes_back_with_the_grammar_of_the_condition():
    rule = yaml.safe_load(GOOD)
    rule["detection"]["condition"] = "all of selection_img, selection_cli"
    llm = FakeLLM(fenced(yaml.safe_dump(rule)), fenced(GOOD))
    generate(SAM, llm, rag=False)
    assert CONDITION in llm.calls[0][0]["content"]
    assert CONDITION in llm.calls[1][-1]["content"]


IMAGE_ONLY = GOOD.replace("        - OriginalFileName: 'reg.exe'\n", "")


def test_renamed_copies_keep_only_the_original_name():
    events = load_events(SAM, "dev")
    copies = renamed(events)
    assert len(copies) == 4
    assert all("reg.exe" not in (c.Image + c.CommandLine).lower() and c.OriginalFileName == "reg.exe" for c in copies)
    assert copies[0].CommandLine == r"copie.exe save HKLM\sam sam"  # chemin entre guillemets


def test_rule_blind_to_a_renamed_tool_is_sent_back():
    assert IMAGE_ONLY != GOOD
    llm = FakeLLM(fenced(IMAGE_ONLY), fenced(GOOD))
    draft = generate(SAM, llm, rag=False)
    assert draft.attempts[0].evaluation.fn == 0 and len(draft.attempts[0].missed_renamed) == 8
    assert "copié sous un autre nom" in llm.calls[1][-1]["content"]
    assert draft.best is draft.attempts[1]


def test_colon_in_the_title_does_not_lose_the_rule():
    text = "title: Vol d'identifiants : SAM\n" + GOOD.split("\n", 1)[1]
    assert yaml.safe_load(clean_rule(fenced(text), set(), "T1003.002")[0])["title"] == "Vol d'identifiants : SAM"


def test_correction_restarts_from_the_best_attempt():
    llm = FakeLLM(fenced(NOISY), "cassé", fenced(GOOD))
    generate(SAM, llm, rag=False)
    assert llm.calls[2][-2]["content"] == fenced(NOISY)


@pytest.mark.skipif(not INDEX.exists(), reason="lancer python -m sigmaforge.search")
def test_adaptation_starts_from_the_best_rule_found():
    scenario = next(s for s in load_scenarios() if s.id == SAM)
    hits = [h for h in search("reg.exe sensitive hives SAM", k=10)]
    reference = yaml.safe_load(NOISY)["id"]
    assert reference in [h.id for h in hits]
    llm = FakeLLM(fenced(GOOD))
    draft = write_rule(scenario, load_events(SAM, "dev"), hits, llm, adapt=True)
    first = yaml.safe_load(draft.attempts[0].text)
    assert first["related"] == [{"id": reference, "type": "derived"}]
    assert len(draft.attempts) == 2 and len(llm.calls) == 1
    author = yaml.safe_load(NOISY)["author"]
    assert all(author in yaml.safe_load(a.text)["author"] for a in draft.attempts)  # licence SigmaHQ


def test_equal_score_restarts_from_the_latest_attempt():
    other = NOISY.replace("title: ", "title: Autre ", 1)
    llm = FakeLLM(fenced(NOISY), fenced(other), fenced(GOOD))
    generate(SAM, llm, rag=False)
    assert llm.calls[2][-2]["content"] == fenced(other)


def test_feedback_shows_what_sets_a_false_alert_apart_and_useless_filters():
    rule = yaml.safe_load(NOISY)
    rule["detection"]["filter_vide"] = {"ParentImage": r"C:\\absent.exe"}
    rule["detection"]["condition"] += " and not filter_vide"
    llm = FakeLLM(fenced(yaml.safe_dump(rule)), fenced(GOOD))
    generate(SAM, llm, rag=False)
    feedback = llm.calls[1][-1]["content"]
    assert "filter_vide : écarte 0 fausse alerte sur 1" in feedback
    assert r"ParentImage: C:\Program Files\Contoso Backup\agent.exe" in feedback.split("Aucune attaque n'a ces valeurs")[1]


def test_each_call_to_the_model_uses_another_seed(monkeypatch):
    bodies = []

    class Reply:
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def read(self, *_): return b'{"message": {"content": "ok"}}'

    monkeypatch.setattr("urllib.request.urlopen", lambda r, timeout: bodies.append(json.loads(r.data)) or Reply())
    ask = ollama("m", seed=2)
    ask([]), ask([])
    assert bodies[0]["options"]["seed"] != bodies[1]["options"]["seed"]


@pytest.mark.parametrize("level", [2, "info", None, ["high"]])
def test_unusable_level_does_not_lose_the_rule(level):
    text, _ = clean_rule(yaml.safe_dump(yaml.safe_load(GOOD) | {"level": level}), set(), "T1003.002")
    assert yaml.safe_load(text)["level"] == "medium"


def test_only_the_first_rule_is_kept():
    text, _ = clean_rule(fenced(GOOD + "\n---\n" + NOISY), set(), "T1003.002")
    assert yaml.safe_load(text)["detection"] == yaml.safe_load(GOOD)["detection"]


def test_best_of_keeps_the_fewest_mistakes_and_stops_when_perfect():
    made = []

    def drafts():
        for text in (NOISY, GOOD, "jamais demandé"):
            made.append(text)
            yield generate(SAM, FakeLLM(fenced(text)), rag=False)

    assert best_of(drafts()).best.mistakes == 0
    assert made == [NOISY, GOOD]


def test_the_model_never_sees_the_hidden_examples_but_gets_the_company_sheet():
    seen, hidden = learning_events(SAM)
    assert [sum(e.label for e in part) for part in (seen, hidden)] == [8, 8]
    assert not {e.id for e in seen} & {e.id for e in hidden}
    llm = FakeLLM(fenced(NOISY), fenced(GOOD))
    generate(SAM, llm, rag=False)
    sent = "\n".join(m["content"] for call in llm.calls for m in call)
    shown = {e.CommandLine for e in seen}
    assert all(e.CommandLine not in sent for e in hidden if e.CommandLine not in shown)
    assert COMPANY.read_text(encoding="utf-8") in sent


def test_hidden_examples_decide_which_attempt_is_kept():
    scenario = next(s for s in load_scenarios() if s.id == SAM)
    seen, hidden = learning_events(SAM)
    by_heart = yaml.safe_load(GOOD)  # parfaite sur ce que le LLM voit, aveugle au reste
    by_heart["detection"]["filter_x"] = {"CommandLine|contains": "save", "ParentImage|endswith": r"\wsmprovhost.exe"}
    general = yaml.safe_load(NOISY)
    draft = write_rule(scenario, seen, [], FakeLLM(fenced(yaml.safe_dump(general)), fenced(yaml.safe_dump(by_heart))), hidden=hidden)
    assert draft.attempts[1].mistakes == 0 < draft.attempts[0].mistakes
    assert draft.best is draft.attempts[0]


@pytest.mark.parametrize("block, condition, weak", [
    ({"User": "x"}, "selection_img and not filter_a", True),
    ({"CommandLine|contains": "x", "CommandLine|endswith": "y"}, "selection_img and not 1 of filter_*", False),
    ([{"User": "x", "ParentImage": "y"}, {"User": "x"}], "selection_img and not (filter_a or filter_b)", True),
    ({"User": "x", "ParentImage": "y"}, "selection_img and not filter_a", False),
    ({"User": "x"}, "selection_img and filter_a", False),
    ({"User": "x", "Image": "a"}, "selection_img and not filter_a", True),
    ({"CommandLine|contains|all": ["x", "y"]}, "selection_img and not filter_a", False),
    ({"CommandLine|contains|all": ["x"]}, "selection_img and not filter_a", True),
    ({"CommandLine|contains": ["x", "y"]}, "selection_img and not filter_a", True),
])
def test_a_filter_needs_two_clues(block, condition, weak):
    rule = {"detection": {"selection_img": {"Image": "a"}, "filter_a": block, "condition": condition}}
    assert weak_filters(yaml.safe_dump(rule)) == (["filter_a"] if weak else [])
    assert weak_filters(yaml.safe_dump(rule), origin=rule) == []  # déjà dans la règle SigmaHQ


def test_hidden_errors_are_counted_but_never_shown():
    scenario = next(s for s in load_scenarios() if s.id == SAM)
    seen, hidden = learning_events(SAM)
    seen = [e for e in seen if e.label]  # sans usage normal, la règle bruyante semble parfaite
    llm = FakeLLM(fenced(NOISY), fenced(GOOD))
    draft = write_rule(scenario, seen, [], llm, hidden=hidden)
    assert draft.attempts[0].mistakes == 0 < draft.attempts[0].hidden_alerts
    assert draft.best is draft.attempts[1] and draft.best.score == (0, 0)
    feedback = llm.calls[1][-1]["content"]
    assert "1 fausse alerte et 0 attaque ratée" in feedback
    assert not any(e.CommandLine in feedback for e in hidden)


def test_common_pieces_are_shared_by_the_errors_and_absent_from_the_other_side():
    def event(command, parent="p.exe"):
        return Event(id=command, kind="attack", source="synthetic", note="", Image="m.exe", CommandLine=command, ParentImage=parent)
    errors = [event(r'mshta.exe "C:\Program Files\A\a.hta"'), event(r'mshta "C:\program files\B\b.hta"'), event("mshta.exe autre")]
    others = [event(r"mshta.exe C:\Users\x.hta", "q.exe")]
    assert common_pieces(errors, others) == ["ParentImage contient 'p.exe' : 3 sur 3", "CommandLine contient 'Program Files' : 2 sur 3"]
    assert common_pieces(errors[:1], others) == []


def test_missed_attacks_are_shown_once_and_sent_to_the_selection():
    rule = yaml.safe_load(NOISY)
    rule["detection"] = {"selection_img": {"Image|endswith": r"\reg.exe"}, "selection_cli": {"CommandLine|contains": "introuvable"},
                         "condition": "all of selection_*"}
    llm = FakeLLM(fenced(yaml.safe_dump(rule)), fenced(GOOD))
    draft = generate(SAM, llm, rag=False)
    assert len(draft.attempts[0].missed_renamed) == 8
    feedback = llm.calls[1][-1]["content"]
    assert "Un filtre ne retrouve jamais une attaque" in feedback
    assert "copié sous un autre nom" not in feedback  # ratées aussi sous leur vrai nom : déjà listées


@pytest.mark.parametrize("word", ["        and\n        ", "        and "], ids=["seul sur sa ligne", "devant le champ"])
def test_and_written_between_two_fields_is_removed(word):
    """Les champs d'un bloc sont déjà reliés par « et » : ce mot casse le YAML sans rien changer au sens."""
    parent = "        ParentImage|endswith: '\\cmd.exe'\n"
    assert parent in GOOD
    broken = GOOD.replace(parent, parent + word + r"User: 'CORP\x'" + "\n")
    fixed = GOOD.replace(parent, parent + r"        User: 'CORP\x'" + "\n")
    assert yaml.safe_load(clean_rule(fenced(broken), set(), "T1003.002")[0])["detection"] == yaml.safe_load(fixed)["detection"]


def test_a_block_missing_from_the_condition_is_reported():
    """Vu avec ornith : cinq bons filtres écrits, un seul cité dans condition."""
    rule = yaml.safe_load(NOISY)
    rule["detection"]["filter_oublie"] = {"User": "x", "ParentImage": "y"}
    llm = FakeLLM(fenced(yaml.safe_dump(rule)), fenced(GOOD))
    generate(SAM, llm, rag=False)
    assert "Blocs absents de condition, donc sans effet : filter_oublie." in llm.calls[1][-1]["content"]


def test_a_weak_filter_is_sent_back():
    rule = yaml.safe_load(NOISY)
    rule["detection"]["filter_compte"] = {"User": r"CORP\svc_backup"}
    rule["detection"]["condition"] += " and not filter_compte"
    llm = FakeLLM(fenced(yaml.safe_dump(rule)), fenced(GOOD))
    draft = generate(SAM, llm, rag=False)
    assert draft.attempts[0].weak_filters == ["filter_compte"]
    assert "Filtres trop larges : filter_compte" in llm.calls[1][-1]["content"]
