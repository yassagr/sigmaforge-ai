"""Cherche les règles SigmaHQ proches d'un scénario (la partie « retrieval » du RAG).

Usage : python -m sigmaforge.search    construit l'index, puis mesure la recherche sur dev
"""
import re
import sqlite3
import zipfile
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

import yaml
from pydantic import BaseModel

from sigmaforge.dataset import RAW, ROOT, SIGMAHQ_COMMIT, Scenario, download, load_events, load_scenarios
from sigmaforge.engine import evaluate

INDEX = RAW / "index.sqlite"
RULES = "rules/windows/process_creation/"


class Hit(BaseModel):
    id: str
    title: str
    path: str
    score: float
    text: str


def sigmahq_rules() -> list[tuple[str, str]]:
    download(("sigmahq_zip", SIGMAHQ_COMMIT))
    with zipfile.ZipFile(RAW / "sigmahq_zip" / SIGMAHQ_COMMIT) as z:
        files = [(name.split("/", 1)[1], name) for name in z.namelist() if name.endswith(".yml")]
        return [(path, z.read(name).decode("utf-8")) for path, name in files if path.startswith(RULES)]


def build_index(rules: Iterable[tuple[str, str]], index: Path = INDEX) -> int:
    """Indexe les règles que le moteur sait tester et renvoie leur nombre.

    Note aussi, par scénario, les règles qui attrapent déjà une attaque de dev. Pendant l'évaluation,
    elles sont cachées : le LLM recopierait sinon la réponse.
    """
    attacks = {e.id: (s.id, e) for s in load_scenarios() for e in load_events(s.id, "dev") if e.label}
    events = [e for _, e in attacks.values()]
    index.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with closing(sqlite3.connect(index)) as db, db:
        db.executescript("""
            DROP TABLE IF EXISTS rules; DROP TABLE IF EXISTS answers;
            CREATE VIRTUAL TABLE rules USING fts5(
                title, description, tags, detection, id UNINDEXED, path UNINDEXED, text UNINDEXED);
            CREATE TABLE answers (scenario, rule_id);
        """)
        for path, text in rules:
            try:
                missed = evaluate(text, events).false_negatives
            except ValueError:
                continue
            rule = yaml.safe_load(text)
            db.execute("INSERT INTO rules VALUES (?, ?, ?, ?, ?, ?, ?)", (
                rule["title"], rule.get("description", ""), " ".join(rule.get("tags") or []),
                yaml.safe_dump(rule["detection"]), str(rule["id"]), path, text))
            caught = {scenario for i, (scenario, _) in attacks.items() if i not in missed}
            db.executemany("INSERT INTO answers VALUES (?, ?)", [(s, str(rule["id"])) for s in caught])
            count += 1
    return count


def search(query: str, evaluating: str | None = None, k: int = 5, index: Path = INDEX) -> list[Hit]:
    """Renvoie les k règles les plus proches. `evaluating` cache les réponses de ce scénario."""
    if not index.exists():
        raise FileNotFoundError(f"{index} absent : lancez python -m sigmaforge.search")
    if evaluating is not None and evaluating not in {s.id for s in load_scenarios()}:
        raise ValueError(f"Scénario inconnu : {evaluating}")
    words = sorted(set(re.findall(r"[^\W_]+", query.lower())))
    if not words:
        return []
    with closing(sqlite3.connect(index)) as db:
        # Le titre compte 5 fois plus que le reste (réglé sur dev).
        rows = db.execute("""
            SELECT id, title, path, -bm25(rules, 5) AS score, text FROM rules
            WHERE rules MATCH ? AND id NOT IN (SELECT rule_id FROM answers WHERE scenario = ?)
            ORDER BY score DESC LIMIT ?
        """, (" OR ".join(f'"{w}"' for w in words), evaluating, k)).fetchall()
    return [Hit(**dict(zip(Hit.model_fields, row))) for row in rows]


def scenario_query(scenario: Scenario) -> str:
    """Sans les commandes des logs : sur dev, elles noient l'outil important et font baisser la référence."""
    return f"{scenario.technique} {scenario.name} {scenario.description}"


def main() -> None:
    print(build_index(sigmahq_rules()), "règles indexées")
    for s in load_scenarios():
        reference = yaml.safe_load((ROOT / "rules" / "reference" / f"{s.id}.yml").read_text(encoding="utf-8"))["id"]
        print(f"\n{s.id}")
        ids = [h.id for h in search(scenario_query(s), k=2000)]
        print(f"  rang de la référence : {ids.index(reference) + 1 if reference in ids else 'absente'}")
        print("  règles données au LLM pendant l'évaluation :")
        for h in search(scenario_query(s), evaluating=s.id):
            same = f"attack.{s.technique.lower()}" in h.text
            print(f"    {h.score:6.1f} {'même technique' if same else '              '} {h.title}")


if __name__ == "__main__":
    main()
