"""Évaluation finale : note une seule fois sur le lot test3 les règles déjà écrites.

Aucun appel au LLM ici : les règles viennent des fichiers de `sigmaforge.compare`.

Usage : python -m sigmaforge.final ornith-1.5:9b
"""
import json
import sys
from pathlib import Path

from pydantic import BaseModel

from sigmaforge.compare import RESULTS_V2, RESULTS_V3, Run
from sigmaforge.dataset import ROOT, load_events, load_scenarios
from sigmaforge.engine import evaluate, validate
from sigmaforge.generate import best_of

RESULT = ROOT / "results" / "final_test3.json"
REPORT = ROOT / "docs" / "resultats_v3.md"
FIXED = {"Règle SigmaHQ": "reference", "Baseline V1": "baseline", "Baseline adaptée": "baseline_v3"}


class Row(BaseModel):
    method: str
    scenario_id: str
    seed: int
    valid: bool
    tp: int
    fp: int
    fn: int
    false_positives: list[str]
    false_negatives: list[str]


class Totals(BaseModel):
    valid: str
    precision: float | None
    recall: float
    f1: float
    fp: int


def _row(method: str, scenario_id: str, seed: int, text: str, split: str) -> Row:
    """Une règle refusée par le moteur compte comme toutes ses attaques ratées."""
    events = load_events(scenario_id, split)
    if validate(text).ok:
        e = evaluate(text, events)
        return Row(method=method, scenario_id=scenario_id, seed=seed, valid=True,
                   **e.model_dump(exclude={"tn"}))
    missed = [e.id for e in events if e.label]
    return Row(method=method, scenario_id=scenario_id, seed=seed, valid=False, tp=0, fp=0, fn=len(missed),
               false_positives=[], false_negatives=missed)


def measure(drafts: dict[str, list[Run]], split: str) -> list[Row]:
    rows = [_row(method, s.id, 1, (ROOT / "rules" / folder / f"{s.id}.yml").read_text(encoding="utf-8"), split)
            for method, folder in FIXED.items() for s in load_scenarios()]
    for method, runs in drafts.items():
        for r in runs:
            d = r.draft
            rows.append(_row(f"{method}, premier essai", d.scenario_id, r.seed, d.attempts[0].text, split))
            rows.append(_row(method, d.scenario_id, r.seed, d.best.text, split))
    return rows


def totals(rows: list[Row]) -> Totals:
    tp, fp, fn = (sum(getattr(r, k) for r in rows) for k in ("tp", "fp", "fn"))
    return Totals(valid=f"{sum(r.valid for r in rows)}/{len(rows)}", precision=tp / (tp + fp) if tp + fp else None,
                  recall=tp / (tp + fn), f1=2 * tp / (2 * tp + fp + fn), fp=fp)


def _percent(value: float | None) -> str:
    return "indéfinie" if value is None else f"{value:.0%}"


def report(rows: list[Row], split: str) -> str:
    scenarios, methods = load_scenarios(), list(dict.fromkeys(r.method for r in rows))
    out = [f"# Résultats sur le lot {split}", "", "Fichier écrit par `python -m sigmaforge.final`.", "",
           "## Comparaison des approches", "",
           "| Approche | Règles valides | Précision | Rappel | F1 | Fausses alertes par règle |",
           "|---|---|---|---|---|---|"]
    for m in methods:
        mine = [r for r in rows if r.method == m]
        t = totals(mine)
        out.append(f"| {m} | {t.valid} | {_percent(t.precision)} | {_percent(t.recall)} | {_percent(t.f1)} "
                   f"| {t.fp / len(mine):.1f} |")
    out += ["", "## Couverture ATT&CK", "", "Part des attaques détectées, par technique.", "",
            "| Technique | Scénario | " + " | ".join(methods) + " |", "|---|---|" + "---|" * len(methods)]
    for s in scenarios:
        cells = []
        for m in methods:
            mine = [r for r in rows if r.method == m and r.scenario_id == s.id]
            cells.append(_percent(totals(mine).recall) if mine else "non testé")
        out.append(f"| {s.technique} | {s.name} | " + " | ".join(cells) + " |")
    out += ["", "## Erreurs", "", "Nombre de règles qui se trompent sur chaque événement.", "",
            "| Événement | Erreur | Commande | " + " | ".join(methods) + " |", "|---|---|---|" + "---|" * len(methods)]
    for s in scenarios:
        for e in load_events(s.id, split):
            field = "false_negatives" if e.label else "false_positives"
            counts = [[e.id in getattr(r, field) for r in rows if r.method == m and r.scenario_id == s.id]
                      for m in methods]
            if any(map(any, counts)):
                command = e.CommandLine.replace("|", "\\|").replace("\n", " ")
                command = command if len(command) <= 160 else command[:160] + "…"
                out.append(f"| {e.id} | {'attaque ratée' if e.label else 'fausse alerte'} | `{command}` | "
                           + " | ".join(f"{sum(c)}/{len(c)}" for c in counts) + " |")
    return "\n".join(out) + "\n"


def _runs(path: Path) -> list[Run]:
    return [Run.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _selection(method: str, adaptation: list[Run], rag: list[Run], split: str) -> list[Row]:
    """Plusieurs générations, la meilleure est gardée : adaptation puis RAG, graine par graine."""
    rows = []
    for s in load_scenarios():
        candidates = sorted((r for r in adaptation + rag if r.draft.scenario_id == s.id), key=lambda r: r.seed)
        rows.append(_row(method, s.id, 1, best_of(r.draft for r in candidates).best.text, split))
    return rows


def main(model: str, result: Path = RESULT) -> None:
    """Note les versions 2 et 3 sur test3. Les mesures précédentes sont dans docs/resultats.md et docs/resultats_v2.md."""
    if result.exists():
        sys.exit(f"Le lot test3 a déjà servi : voir {result}")
    name = model.replace(":", "_")
    v2 = {mode: _runs(RESULTS_V2 / f"{name}_{mode}.jsonl") for mode in ("adaptation", "rag")}
    v3 = {mode: _runs(RESULTS_V3 / f"{name}_{mode}.jsonl") for mode in ("adaptation", "rag")}
    drafts = {"V2 LLM + RAG": v2["rag"], "V2 adaptation": v2["adaptation"],
              "V3 LLM + RAG": v3["rag"], "V3 adaptation": v3["adaptation"]}
    english = _runs(RESULTS_V3 / f"{name}_adaptation_anglais.jsonl")
    drafts["V3 adaptation, consignes en anglais"] = english
    drafts |= {f"V3 adaptation ({p.name.split('-')[0]})": _runs(p) for p in sorted(RESULTS_V3.glob("*_adaptation.jsonl"))
               if not p.name.startswith(name)}
    rows = measure(drafts, "test3")
    rows += _selection("V2 sélection", v2["adaptation"], v2["rag"], "test3")
    rows += _selection("V3 sélection, consignes en français", v3["adaptation"], v3["rag"], "test3")
    # Méthode principale, choisie avant la mesure : l'anglais faisait moins d'erreurs sur les exemples cachés (26 contre 36).
    rows += _selection("V3 sélection (méthode principale)", english, v3["rag"], "test3")
    result.write_text(json.dumps([r.model_dump() for r in rows], ensure_ascii=False, indent=1), encoding="utf-8")
    REPORT.write_text(report(rows, "test3"), encoding="utf-8", newline="\n")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
