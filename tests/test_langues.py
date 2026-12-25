import json

import pytest

from sigmaforge.dataset import ROOT, load_scenarios
from sigmaforge.generate import generate
from sigmaforge.langues import TEXTS
from tests.prompts_rejoues import RUNS, replay

GOLDEN = json.loads((ROOT / "tests" / "golden_prompts.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang, name, mode", RUNS)
def test_prompts_are_those_of_the_frozen_version_3(lang, name, mode):
    got = replay(lambda sid, ask, **kw: generate(sid, ask, lang=lang, **kw), lang, name, mode)
    assert got == {k: v for k, v in GOLDEN.items() if k.startswith(f"{lang} {name} ")}


def test_english_texts_translate_every_french_one():
    en = TEXTS["en"]
    assert "Tu es" not in en["system"] and en["company_file"].exists()
    assert set(en["scenarios"]) == {s.id for s in load_scenarios()}
