import hashlib
import json

import pytest

from sigmaforge.dataset import ROOT, load_events
from sigmaforge.review import approve, log, reject

SAM = "t1003_002_sam"
GOOD = (ROOT / "rules" / "baseline" / f"{SAM}.yml").read_text(encoding="utf-8")


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_log_appends_and_never_overwrites(tmp_path):
    journal = tmp_path / "logs" / "audit.jsonl"
    log("a", journal=journal, x=1)
    log("b", journal=journal)
    first, second = lines(journal)
    assert (first["action"], first["x"], second["action"]) == ("a", 1, "b")
    assert first["date"].endswith("+00:00")


def test_approve_and_reject_work_for_an_imported_scenario(tmp_path):
    journal, events = tmp_path / "audit.jsonl", load_events(SAM, "dev")
    path = approve("import_0123abcd", GOOD, "Yasser", events, folder=tmp_path, journal=journal)
    reject("import_0123abcd", GOOD, "Yasser", "trop large", events, journal=journal)
    assert path.exists() and [e["action"] for e in lines(journal)] == ["approve", "reject"]


def test_approve_writes_the_rule_and_logs_it(tmp_path):
    journal = tmp_path / "audit.jsonl"
    path = approve(SAM, GOOD, "Yasser", folder=tmp_path / "exports", journal=journal)
    digest = hashlib.sha256(GOOD.encode("utf-8")).hexdigest()
    assert path.name == f"{SAM}_{digest[:8]}.yml"
    assert path.read_text(encoding="utf-8") == GOOD
    entry = lines(journal)[0]
    assert (entry["action"], entry["reviewer"], entry["sha256"]) == ("approve", "Yasser", digest)
    assert (entry["tp"], entry["fp"], entry["fn"]) == (4, 0, 0)


@pytest.mark.parametrize("scenario, text, reviewer, message", [
    (SAM, GOOD, "  ", "nom"),
    (SAM, "title: [cassé", "Yasser", "refusée"),
    ("inconnu", GOOD, "Yasser", "inconnu"),
])
def test_approve_refuses_and_writes_nothing(tmp_path, scenario, text, reviewer, message):
    with pytest.raises(ValueError, match=message):
        approve(scenario, text, reviewer, folder=tmp_path / "exports", journal=tmp_path / "audit.jsonl")
    assert not (tmp_path / "exports").exists() and not (tmp_path / "audit.jsonl").exists()


def test_reject_needs_a_name_and_a_reason(tmp_path):
    journal = tmp_path / "audit.jsonl"
    with pytest.raises(ValueError, match="nom"):
        reject(SAM, GOOD, "", "trop large", journal=journal)
    with pytest.raises(ValueError, match="raison"):
        reject(SAM, GOOD, "Yasser", " ", journal=journal)
    reject(SAM, GOOD, "Yasser", "trop large", journal=journal)
    entry = lines(journal)[0]
    assert (entry["action"], entry["reason"], entry["reviewer"]) == ("reject", "trop large", "Yasser")
