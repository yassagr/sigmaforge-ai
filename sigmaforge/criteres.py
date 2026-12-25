"""Critères en plus du F1 : temps, appels au LLM, hallucinations, robustesse, taille des règles.

Tout est lu dans les générations déjà enregistrées : aucun appel au LLM, aucune nouvelle note.
Le choix de la configuration se fait sur les exemples cachés de l'apprentissage. test3 n'est lu
que dans les notes de `results/final_test3.json`, pour la méthode principale et pour la configuration choisie.

Usage : python -m sigmaforge.criteres
"""
import json
import re
import zipfile
from functools import cache
from itertools import combinations
from typing import NamedTuple

import yaml
from pydantic import BaseModel

from sigmaforge.compare import RESULTS_V3, Run, summary
from sigmaforge.dataset import ROOT, learning_events, load_scenarios
from sigmaforge.final import RESULT, Row, Totals, totals
from sigmaforge.generate import renamed
from sigmaforge.search import RAW, SIGMAHQ_COMMIT

REPORT = ROOT / "docs" / "criteres_tableaux.md"
# Recharger un modèle sur la RTX 4060 (8 Go, un seul modèle à la fois) : 5 à 10 s, moyenne mesurée le 21/12/2026.
SWITCH_SECONDS = 8.4


class Source(NamedTuple):
    file: str
    method: str  # son nom dans results/final_test3.json
    adapt: bool  # le premier essai est une règle SigmaHQ, pas un appel au LLM


# Dans l'ordre où la sélection les essaie pour une même graine, comme `final._selection`.
SOURCES = {
    "ornith adaptation (en)": Source("ornith-1.5_9b_adaptation_anglais", "V3 adaptation, consignes en anglais", True),
    "ornith RAG (fr)": Source("ornith-1.5_9b_rag", "V3 LLM + RAG", False),
    "ornith adaptation (fr)": Source("ornith-1.5_9b_adaptation", "V3 adaptation", True),
    "mimo adaptation (fr)": Source("mimo-v2.6_9b_adaptation", "V3 adaptation (mimo)", True),
    "qwen adaptation (fr)": Source("qwen2.5-coder_7b_adaptation", "V3 adaptation (qwen2.5)", True),
}


class Config(NamedTuple):
    sources: tuple[str, ...]
    seeds: int  # graines 1 à `seeds`, donc jusqu'à sources × seeds générations par règle


MAIN = Config(("ornith adaptation (en)", "ornith RAG (fr)"), 3)


class Gen(BaseModel):
    run: Run
    adapt: bool
    method: str


@cache
def _runs(file: str) -> tuple[Run, ...]:
    return tuple(Run.model_validate_json(line) for line in (RESULTS_V3 / f"{file}.jsonl").read_text(encoding="utf-8").splitlines())


def candidates(config: Config, scenario_id: str) -> list[Gen]:
    out = []
    for seed in range(1, config.seeds + 1):
        for name in SOURCES:
            if name in config.sources:
                s = SOURCES[name]
                run = next(r for r in _runs(s.file) if r.seed == seed and r.draft.scenario_id == scenario_id)
                out.append(Gen(run=run, adapt=s.adapt, method=s.method))
    return out


def select(gens: list[Gen]) -> tuple[Gen, list[Gen]]:
    """Comme `best_of` : la meilleure génération, et celles qu'il a fallu lancer pour la trouver."""
    best, used = None, []
    for g in gens:
        used.append(g)
        if best is None or g.run.draft.best.score < best.run.draft.best.score:
            best = g
        if best.run.draft.best.score == (0, 0):
            break
    return best, used


@cache
def _sigmahq_ids() -> frozenset[str]:
    with zipfile.ZipFile(RAW / "sigmahq_zip" / SIGMAHQ_COMMIT) as z:
        return frozenset(i for n in z.namelist() if n.endswith(".yml")
                         for i in re.findall(r"^id: ([0-9a-f-]{36})", z.read(n).decode("utf-8", "ignore"), re.MULTILINE))


@cache
def _hidden_attacks(scenario_id: str) -> int:
    hidden = learning_events(scenario_id)[1]
    return sum(e.label for e in hidden) + len(renamed(hidden))


def _size(text: str) -> int:
    """Nombre de valeurs dans les blocs de détection : ce qu'un analyste doit relire."""
    detection = yaml.safe_load(text).get("detection", {}) if text.strip().startswith("title") else {}
    blocks = [b for n, v in detection.items() if n != "condition" for b in (v if isinstance(v, list) else [v])]
    return sum(len(v) if isinstance(v, list) else 1 for b in blocks if isinstance(b, dict) for v in b.values())


def measure(per_scenario: list[list[Gen]]) -> dict[str, float]:
    """Les qualités sont celles des règles gardées sur les exemples cachés ; les coûts, ceux de toutes les générations lancées."""
    tp = fp = fn = calls = valid = invented = weak = seconds = sizes = perfect = switches = 0
    for gens in per_scenario:
        chosen, used = select(gens)
        best = chosen.run.draft.best
        attacks = _hidden_attacks(chosen.run.draft.scenario_id)
        missed = best.hidden - best.hidden_alerts if best.evaluation else attacks
        tp, fp, fn = tp + attacks - missed, fp + (best.hidden_alerts if best.evaluation else 0), fn + missed
        perfect += best.score == (0, 0)
        sizes += _size(best.text) if best.evaluation else 0
        # Le premier chargement est hors chronomètre, comme dans `compare` ; chaque changement de modèle ensuite se paie.
        switches += sum(a.run.model != b.run.model for a, b in zip(used, used[1:]))
        for g in used:
            written = g.run.draft.attempts[1:] if g.adapt else g.run.draft.attempts
            calls += len(written)
            valid += sum(a.validation.ok for a in written)
            # Un id recopié du champ related d'une règle SigmaHQ existe : seul un id absent de SigmaHQ est une invention.
            invented += sum(i not in _sigmahq_ids() for a in written for i in a.invented_sources)
            weak += sum(bool(a.weak_filters) for a in written)
            seconds += g.run.seconds
    n = len(per_scenario)
    return {"F1": 2 * tp / (2 * tp + fp + fn), "précision": tp / (tp + fp) if tp + fp else 0, "rappel": tp / (tp + fn),
            "fausses alertes": fp / n, "règles parfaites": perfect / n, "secondes": (seconds + switches * SWITCH_SECONDS) / n, "changements de modèle": switches / n,
            "appels LLM": calls / n, "réponses valides": valid / calls if calls else 1,
            "sources inventées": invented / n, "filtres trop larges": weak / n, "taille": sizes / n}


def configs() -> list[Config]:
    return [Config(combo, seeds) for k in range(1, len(SOURCES) + 1) for combo in combinations(SOURCES, k)
            for seeds in (1, 2, 3)]


def balanced(rows: dict[Config, dict[str, float]]) -> Config:
    """Choix fixé avant de lire test3 : le meilleur F1 caché, à un point près, au moindre temps."""
    top = max(r["F1"] for r in rows.values())
    return min((c for c, r in rows.items() if r["F1"] >= top - 0.01), key=lambda c: rows[c]["secondes"])


def pareto(rows: dict[Config, dict[str, float]]) -> list[Config]:
    """Les configurations qu'aucune autre ne bat à la fois en F1 et en temps."""
    return sorted((c for c, r in rows.items() if not any(o["F1"] >= r["F1"] and o["secondes"] < r["secondes"]
                                                         or o["F1"] > r["F1"] and o["secondes"] <= r["secondes"]
                                                         for o in rows.values())), key=lambda c: rows[c]["secondes"])


def on_test3(config: Config) -> Totals:
    """Lit les notes déjà calculées sur test3 des règles que la configuration garderait. Rien n'est renoté."""
    recorded = [Row.model_validate(r) for r in json.loads(RESULT.read_text(encoding="utf-8"))]
    rows = []
    for s in load_scenarios():
        chosen, _ = select(candidates(config, s.id))
        rows.append(next(r for r in recorded if (r.method, r.scenario_id, r.seed) == (chosen.method, s.id, chosen.run.seed)))
    return totals(rows)


def label(c: Config) -> str:
    return " + ".join(c.sources) + f", {c.seeds} graine{'s' * (c.seeds > 1)}"


def _line(c: Config, r: dict[str, float]) -> str:
    return (f"| {label(c)} | {r['F1']:.1%} | {r['précision']:.1%} | {r['rappel']:.1%} | {r['fausses alertes']:.1f} "
            f"| {r['secondes']:.0f} | {r['appels LLM']:.1f} | {r['réponses valides']:.0%} | {r['sources inventées']:.1f} "
            f"| {r['changements de modèle']:.1f} "
            f"| {r['filtres trop larges']:.1f} | {r['taille']:.1f} |")


HEADER = ["| Configuration | F1 caché | Précision | Rappel | Fausses alertes par règle | Secondes par règle "
          "| Appels LLM par règle | Réponses valides | Id inventés par règle | Changements de modèle par règle | Filtres trop larges par règle "
          "| Valeurs dans la règle |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]


def main() -> None:
    scenarios = [s.id for s in load_scenarios()]
    rows = {c: measure([candidates(c, sid) for sid in scenarios]) for c in configs()}
    choice = balanced(rows)
    out = ["# Critères en plus du F1", "", "Fichier écrit par `python -m sigmaforge.criteres`, à partir des générations "
           "enregistrées dans `results/models_v3`. Qualité : règles gardées, notées sur les exemples cachés de "
           "l'apprentissage (8 attaques, leurs 8 copies renommées et 18 événements normaux par scénario). "
           "Coûts : toutes les générations lancées avant l'arrêt.", "",
           "## Chaque génération seule", "", "Moyenne sur les 15 générations (5 scénarios × 3 graines), sans sélection.", "",
           "| Source | " + " | ".join(summary(list(_runs(SOURCES[MAIN.sources[0]].file)))) + " | Id absents de SigmaHQ | Essais refusés pour filtre trop large |",
           "|---|" + "---|" * 11]
    for name, s in SOURCES.items():
        runs = list(_runs(s.file))
        attempts = [a for r in runs for a in (r.draft.attempts[1:] if s.adapt else r.draft.attempts)]  # écrits par le LLM
        out.append(f"| {name} | " + " | ".join(map(str, summary(runs).values()))
                   + f" | {sum(i not in _sigmahq_ids() for a in attempts for i in a.invented_sources)} | {sum(bool(a.weak_filters) for a in attempts)} |")
    out += ["", "## Méthode principale et configuration la plus équilibrée", "",
            "Règle de choix, fixée avant de lire test3 : le meilleur F1 caché à un point près, puis le moins de secondes.", ""]
    out += HEADER + [_line(MAIN, rows[MAIN]), _line(choice, rows[choice])]
    for name, c in (("Méthode principale", MAIN), ("Configuration choisie", choice)):
        t = on_test3(c)
        out.append(f"\n{name} sur test3 (notes déjà calculées) : F1 {t.f1:.1%}, précision {t.precision:.1%}, "
                   f"rappel {t.recall:.1%}, {t.fp} fausses alertes, règles valides {t.valid}.")
    out += ["", "## Front de Pareto", "", "Aucune autre configuration n'a à la fois un meilleur F1 caché et moins de secondes.", ""]
    out += HEADER + [_line(c, rows[c]) for c in pareto(rows)]
    out += ["", f"## Toutes les configurations ({len(rows)})", ""]
    out += HEADER + [_line(c, r) for c, r in sorted(rows.items(), key=lambda cr: (-cr[1]["F1"], cr[1]["secondes"]))]
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out[:40]))


if __name__ == "__main__":
    main()
