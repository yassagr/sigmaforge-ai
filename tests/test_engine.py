import pytest

from sigmaforge.dataset import Event
from sigmaforge.engine import evaluate, validate


def rule(detection: str, logsource: str = "category: process_creation, product: windows") -> str:
    return f"""title: Regle de test
id: 5c1f3b52-6c1e-4b8a-9a35-0f6d2f3f7a11
status: experimental
logsource: {{{logsource}}}
detection:
{detection}
"""


def event(id, kind, command, image="C:\\Windows\\System32\\reg.exe", **fields):
    return Event(id=id, kind=kind, source="synthetic", note="test", Image=image, CommandLine=command, **fields)


EVENTS = [
    event("attaque-1", "attack", "reg save HKLM\\SAM a"),
    event("attaque-2", "attack", "reg save HKEY_LOCAL_MACHINE\\SAM a"),
    event("normal-1", "hard_negative", "reg query HKLM\\Software"),
    event("normal-2", "background", "svchost.exe -k netsvcs", image="C:\\Windows\\System32\\svchost.exe"),
]
NAIVE = rule("  sel: {Image|endswith: '\\reg.exe'}\n  condition: sel")


@pytest.mark.parametrize("text, message", [
    ("a: [", "YAML"),
    ("juste du texte", "YAML"),
    ("", "YAML"),
    (rule("  sel: {Image|finishes: 'reg.exe'}\n  condition: sel"), "finishes"),
    (rule("  sel: {Image: 'reg.exe'}\n  condition: sel and filtre"), "filtre"),
    (rule("  sel: {ProcessCmd|contains: 'save'}\n  condition: sel"), "ProcessCmd"),
    (rule("  a: {Image: 'x'}\n  b:\n    - CommandLine: 'y'\n    - Hote: 'z'\n  condition: a or b"), "Hote"),
    (rule("  mots: ['mimikatz']\n  condition: mots"), "mot-clé"),
    (rule("  sel: {Image: 'reg.exe'}\n  condition: sel", "category: network_connection, product: windows"), "logsource"),
    (NAIVE + "---\n" + NAIVE, "une seule règle"),
    (rule("  sel: {Image: 'reg.exe'}\n  condition: 3"), "TypeError"),
])
def test_refuse_une_regle_invalide_avec_un_message_utile(text, message):
    result = validate(text)
    assert not result.ok
    assert message in " ".join(result.errors)


def test_accepte_une_regle_correcte():
    result = validate(NAIVE)
    assert result.ok and not result.errors


def test_compte_detections_fausses_alertes_et_oublis():
    r = evaluate(NAIVE, EVENTS)
    assert (r.tp, r.fp, r.fn, r.tn) == (2, 1, 0, 1)
    assert r.precision == pytest.approx(2 / 3) and r.recall == 1
    assert r.false_positives == ["normal-1"] and r.false_negatives == []

    strict = rule("  sel: {CommandLine|contains: 'hklm\\sam'}\n  condition: sel")
    r = evaluate(strict, EVENTS)
    assert (r.tp, r.fp, r.fn, r.tn) == (1, 0, 1, 2)
    assert r.false_negatives == ["attaque-2"]


def test_sans_alerte_la_precision_est_indefinie():
    r = evaluate(rule("  sel: {Image: 'rien.exe'}\n  condition: sel"), EVENTS)
    assert r.precision is None and r.recall == 0


def test_comparaison_insensible_a_la_casse_comme_dans_sigma():
    r = evaluate(rule("  sel: {OriginalFileName: 'mshta.exe'}\n  condition: sel"),
                 [event("a", "attack", "mshta x", OriginalFileName="MSHTA.EXE")])
    assert r.tp == 1


def test_un_filtre_sur_un_champ_absent_ne_cache_pas_l_attaque():
    text = rule("  sel: {Image|endswith: '\\reg.exe'}\n  filtre: {ParentImage|endswith: '\\agent.exe'}\n"
                "  condition: sel and not filtre")
    r = evaluate(text, [event("a", "attack", "reg save HKLM\\SAM a", ParentImage=None)])
    assert r.tp == 1


def test_les_expressions_regulieres_fonctionnent():
    r = evaluate(rule("  sel: {CommandLine|re|i: 'hk(lm|ey_local_machine)\\\\sam'}\n  condition: sel"), EVENTS)
    assert (r.tp, r.fp) == (2, 0)


def test_refuse_d_evaluer_une_regle_invalide():
    with pytest.raises(ValueError, match="ProcessCmd"):
        evaluate(rule("  sel: {ProcessCmd: 'x'}\n  condition: sel"), EVENTS)


def test_valider_deux_fois_la_meme_regle_ne_signale_pas_de_doublon():
    assert validate(NAIVE).warnings == validate(NAIVE).warnings == []
