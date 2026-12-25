"""Valide une règle Sigma, puis la teste sur des événements étiquetés. Aucune IA ici.

Usage : python -m sigmaforge.engine regle.yml t1003_002_sam
"""
import re
import sqlite3
import sys
from functools import cache
from pathlib import Path

import yaml
from pydantic import BaseModel
from sigma.backends.sqlite import sqliteBackend
from sigma.collection import SigmaCollection
from sigma.plugins import InstalledSigmaPlugins
from sigma.rule import SigmaDetection, SigmaRule
from sigma.validation import SigmaValidator

from sigmaforge.dataset import Event, LogFields, load_events

FIELDS = list(LogFields.model_fields)


class Validation(BaseModel):
    errors: list[str] = []
    warnings: list[str] = []
    queries: list[str] = []

    @property
    def ok(self) -> bool:
        return not self.errors


class Evaluation(BaseModel):
    tp: int
    fp: int
    fn: int
    tn: int
    false_positives: list[str]
    false_negatives: list[str]

    @property
    def precision(self) -> float | None:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else None

    @property
    def recall(self) -> float | None:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else None


@cache
def _validator_classes() -> list:
    return list(InstalledSigmaPlugins.autodiscover().validators.values())


def _used_fields(detection: SigmaDetection) -> set[str | None]:
    fields = set()
    for item in detection.detection_items:
        fields |= _used_fields(item) if isinstance(item, SigmaDetection) else {item.field}
    return fields


def _database(events: list[Event]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    # shortcut: une regex très lente n'est pas interrompue, ajouter un délai si le LLM en produit.
    db.create_function("REGEXP", 2, lambda pattern, value: re.search(pattern, value) is not None)
    # Sigma ignore la casse, d'où NOCASE.
    db.execute(f"CREATE TABLE logs (id, {', '.join(f'{f} TEXT COLLATE NOCASE' for f in FIELDS)})")
    # Sysmon écrit « - » quand une valeur manque. Un NULL ferait échouer « not filtre » en SQL.
    db.executemany(f"INSERT INTO logs VALUES ({', '.join('?' * (len(FIELDS) + 1))})",
                   [(e.id, *(getattr(e, f) or "-" for f in FIELDS)) for e in events])
    return db


def validate(text: str) -> Validation:
    """Vérifie YAML, schéma Sigma, source de logs, champs et conversion en SQL."""
    try:
        documents = [d for d in yaml.safe_load_all(text) if d is not None]
    except yaml.YAMLError as e:
        return Validation(errors=[f"YAML illisible : {e}"])
    if not documents or not all(isinstance(d, dict) for d in documents):
        return Validation(errors=["YAML sans règle Sigma"])
    if len(documents) != 1:
        return Validation(errors=["Il faut une seule règle par fichier"])
    try:
        collection = SigmaCollection.from_yaml(text)
        rule = collection.rules[0]
        if not isinstance(rule, SigmaRule):
            return Validation(errors=["Les règles de corrélation ne sont pas prises en charge"])
        errors = []
        if (rule.logsource.category, rule.logsource.product) != ("process_creation", "windows"):
            errors.append("logsource doit être category: process_creation et product: windows")
        used = set().union(*(_used_fields(d) for d in rule.detection.detections.values()))
        if None in used:
            errors.append("Recherche par mot-clé interdite : précisez un champ")
        if unknown := sorted(used - {None, *FIELDS}):
            errors.append(f"Champs inconnus : {', '.join(unknown)}. Champs autorisés : {', '.join(FIELDS)}")
        if errors:
            return Validation(errors=errors)
        # Un validateur neuf à chaque fois : il mémorise les règles vues et signalerait de faux doublons.
        issues = SigmaValidator(_validator_classes()).validate_rules(iter([rule]))
        warnings = [f"{i.severity.name} : {i.description}" for i in issues]
        queries = sqliteBackend(table="logs").convert(collection)
        db = _database([])
        for query in queries:
            db.execute(query)
    except Exception as e:  # texte du LLM : pySigma lève aussi des TypeError sur un type inattendu
        return Validation(errors=[f"{type(e).__name__} : {e}"])
    return Validation(warnings=warnings, queries=queries)


def evaluate(text: str, events: list[Event]) -> Evaluation:
    """Applique la règle aux événements et compare les alertes aux étiquettes."""
    validation = validate(text)
    if not validation.ok:
        raise ValueError("; ".join(validation.errors))
    db = _database(events)
    alerts = {row[0] for query in validation.queries for row in db.execute(query)}
    false_positives = [e.id for e in events if e.id in alerts and not e.label]
    false_negatives = [e.id for e in events if e.id not in alerts and e.label]
    attacks = sum(e.label for e in events)
    tp = attacks - len(false_negatives)
    return Evaluation(tp=tp, fp=len(false_positives), fn=len(false_negatives),
                      tn=len(events) - attacks - len(false_positives),
                      false_positives=false_positives, false_negatives=false_negatives)


def main(rule_path: str, scenario_id: str) -> None:
    """Le lot test est volontairement absent de cette commande : il sert seulement à l'évaluation finale."""
    text = Path(rule_path).read_text(encoding="utf-8")
    validation = validate(text)
    for message in validation.errors + validation.warnings:
        print("-", message)
    if not validation.ok:
        sys.exit("Règle refusée")
    events = load_events(scenario_id, "dev")
    result = evaluate(text, events)
    precision = "indéfinie" if result.precision is None else f"{result.precision:.0%}"
    print(f"TP {result.tp}  FP {result.fp}  FN {result.fn}  TN {result.tn}  precision {precision}  recall {result.recall:.0%}")
    commands = {e.id: e.CommandLine for e in events}
    for title, ids in (("Fausse alerte", result.false_positives), ("Attaque ratée", result.false_negatives)):
        for i in ids:
            print(f"{title} : {i} : {commands[i]}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
