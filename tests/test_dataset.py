"""Le jeu de données est l'examen de toutes les règles : on teste l'examen lui-même."""
import json
import re
import zipfile

import pytest

from sigmaforge import dataset as ds
from sigmaforge.dataset import ROOT, load_case

SYSMON = "Microsoft-Windows-Sysmon"


def _trace(tmp_path, events):
    path = tmp_path / "t.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("t.json", "\n".join(json.dumps(e) for e in events))
    return path


def test_lit_seulement_les_creations_de_processus_sysmon(tmp_path):
    path = _trace(tmp_path, [
        {"EventID": 1, "SourceName": SYSMON, "Image": "a.exe", "CommandLine": "a"},
        {"EventID": 4688, "SourceName": "Microsoft-Windows-Security-Auditing", "Image": "a.exe", "CommandLine": "a"},
        {"EventID": 1, "SourceName": "Microsoft-Windows-Kernel-General", "Message": "heure changée"},
    ])
    assert [e["Image"] for e in ds.read_raw(path)] == ["a.exe"]


def test_lit_le_format_imbrique_de_sigmahq(tmp_path):
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"Event": {
        "System": {"EventID": 1, "Provider": {"#attributes": {"Name": SYSMON}}},
        "EventData": {"Image": "b.exe", "CommandLine": "b", "ParentImage": "-"}}}), encoding="utf-8")
    assert ds.read_raw(path)[0]["ParentImage"] is None


def test_extraction_refuse_un_evenement_introuvable_ou_ambigu():
    events = [{"Image": "a.exe", "CommandLine": "a 1"}, {"Image": "a.exe", "CommandLine": "a 2"}]
    assert ds.pick(events, "a 1")["CommandLine"] == "a 1"
    with pytest.raises(ValueError):
        ds.pick(events, "absent")
    with pytest.raises(ValueError):
        ds.pick(events, "a ")


def test_cinq_scenarios_de_techniques_differentes():
    assert len({s.technique for s in ds.load_scenarios()}) == 5


@pytest.mark.parametrize("split, n", [("dev", 4), ("test", 4), ("test2", 8)])
def test_chaque_lot_a_des_attaques_des_pieges_et_du_bruit(split, n):
    for s in ds.load_scenarios():
        kinds = [e.kind for e in ds.load_events(s.id, split)]
        assert kinds.count("attack") == n, s.id
        assert kinds.count("hard_negative") == n, s.id
        assert kinds.count("background") >= 8, s.id


def test_le_lot_test3_est_equilibre_et_sans_bruit():
    """Un événement mshta manque : les deux relecteurs ne l'ont pas jugé pareil, il a été retiré avant la mesure."""
    for s in ds.load_scenarios():
        kinds = [e.kind for e in ds.load_events(s.id, "test3")]
        assert (kinds.count("attack"), kinds.count("hard_negative")) == (9 if "mshta" in s.id else 10, 10), s.id
        assert len(kinds) == kinds.count("attack") + 10


def test_les_exemples_d_apprentissage_ne_viennent_jamais_de_test3():
    for s in ds.load_scenarios():
        seen, hidden = ds.learning_events(s.id)
        assert not {e.id for e in seen + hidden} & {e.id for e in ds.load_events(s.id, "test3")}


def test_aucune_commande_commune_entre_les_lots():
    def commands(split):
        return {" ".join(e.CommandLine.lower().split())
                for s in ds.load_scenarios() for e in ds.load_events(s.id, split)
                if split != "test2" or e.kind != "background"}  # test2 reprend le bruit de test
    assert not commands("dev") & commands("test")
    assert not commands("test2") & (commands("dev") | commands("test"))
    assert not commands("test3") & (commands("dev") | commands("test") | commands("test2"))


def test_seules_les_attaques_sont_positives_et_l_origine_est_tracee():
    for s in ds.load_scenarios():
        for split in ("dev", "test", "test2", "test3"):
            events = ds.load_events(s.id, split)
            assert len({e.id for e in events}) == len(events)
            for e in events:
                assert e.label == (e.kind == "attack")
                assert e.source in ("otrf", "sigmahq", "synthetic") and e.note


def test_aucun_champ_ne_trahit_l_origine_ni_ne_transporte_de_charge():
    """ParentCommandLine contenait la charge Empire (supprimée par Defender) et n'existait que dans les vrais logs."""
    assert set(ds.LogFields.model_fields) == {
        "Image", "CommandLine", "OriginalFileName", "ParentImage", "User", "IntegrityLevel"}


def test_a_new_case_is_read_from_json():
    text = (ROOT / "exemples" / "nouveau_scenario.json").read_text(encoding="utf-8")
    scenario, events = load_case(text)
    assert scenario.technique == "T1490" and re.fullmatch(r"import_[0-9a-f]{8}", scenario.id)
    assert (sum(e.label for e in events), len(events)) == (3, 8)
    assert len({e.id for e in events}) == 8


@pytest.mark.parametrize("change, message", [
    ({"technique": "../T1490"}, "technique"),
    ({"events": []}, "attaque"),
    ({"events": [{"label": False, "Image": "a", "CommandLine": "b"}]}, "attaque"),
    ({"events": [{"Image": "a", "CommandLine": "b"}]}, "label"),
    ({"events": [{"label": True, "Image": "a", "CommandLine": "b", "Autre": "c"}]}, "Autre"),
])
def test_a_bad_case_is_refused_with_a_reason(change, message):
    case = json.loads((ROOT / "exemples" / "nouveau_scenario.json").read_text(encoding="utf-8")) | change
    with pytest.raises(ValueError, match=message):
        load_case(json.dumps(case))


def test_text_that_is_not_json_is_refused():
    with pytest.raises(ValueError):
        load_case("bonjour")
