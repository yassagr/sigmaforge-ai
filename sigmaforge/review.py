"""Relecture humaine : approuver ou rejeter une règle, et garder une trace de tout.

Aucune règle n'est exportée sans un nom de relecteur et sans avoir passé `validate`.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from sigmaforge.dataset import ROOT, Event, load_events, load_scenarios
from sigmaforge.engine import evaluate, validate

EXPORTS = ROOT / "exports"
JOURNAL = ROOT / "logs" / "audit.jsonl"


def log(action: str, journal: Path | None = None, **details) -> None:
    """Ajoute une ligne au journal. Le fichier n'est jamais réécrit."""
    journal = journal or JOURNAL  # lu à l'appel : les tests peuvent changer JOURNAL
    journal.parent.mkdir(parents=True, exist_ok=True)
    line = {"date": datetime.now(timezone.utc).isoformat(), "action": action, **details}
    with journal.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def _check(scenario_id: str, reviewer: str, events: list[Event] | None) -> None:
    if not reviewer.strip():
        raise ValueError("Le nom du relecteur est obligatoire")
    if events is None and scenario_id not in {s.id for s in load_scenarios()}:
        raise ValueError(f"Scénario inconnu : {scenario_id}")


def approve(scenario_id: str, text: str, reviewer: str, events: list[Event] | None = None,
            folder: Path | None = None, journal: Path | None = None) -> Path:
    """`events` est donné pour un scénario importé ; sinon le lot dev est lu."""
    _check(scenario_id, reviewer, events)
    validation = validate(text)
    if not validation.ok:
        raise ValueError("Règle refusée : " + "; ".join(validation.errors))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    result = evaluate(text, load_events(scenario_id, "dev") if events is None else events)
    folder = folder or EXPORTS
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{scenario_id}_{digest[:8]}.yml"
    path.write_bytes(text.encode("utf-8"))  # mêmes octets que l'empreinte du journal
    log("approve", journal, scenario=scenario_id, reviewer=reviewer.strip(), sha256=digest,
        tp=result.tp, fp=result.fp, fn=result.fn)
    return path


def reject(scenario_id: str, text: str, reviewer: str, reason: str, events: list[Event] | None = None,
           journal: Path | None = None) -> None:
    _check(scenario_id, reviewer, events)
    if not reason.strip():
        raise ValueError("La raison du rejet est obligatoire")
    log("reject", journal, scenario=scenario_id, reviewer=reviewer.strip(), reason=reason.strip(),
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())
