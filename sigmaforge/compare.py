"""Compare des LLM locaux sur les exemples d'apprentissage. Le lot test3 n'est jamais lu.

Usage : python -m sigmaforge.compare MODE qwen2.5-coder:7b ornith-1.5:9b [--anglais]
MODE : sans-rag, rag, ou adaptation (le LLM corrige la meilleure règle SigmaHQ trouvée)
--anglais : consignes, fiche et scénarios en anglais
"""
import sys
import time
from pathlib import Path
from statistics import mean

from pydantic import BaseModel

from sigmaforge.dataset import ROOT, learning_events, load_scenarios
from sigmaforge.generate import Draft, generate, ollama

RESULTS = ROOT / "results" / "models_dev"  # première version, notée sur le premier lot test
RESULTS_V2 = ROOT / "results" / "models_dev_v2"  # notée sur test2
RESULTS_V3 = ROOT / "results" / "models_v3"
MODES = {"sans-rag": {"rag": False}, "rag": {}, "adaptation": {"adapt": True, "evaluating": False}}
SEEDS = (1, 2, 3)


class Run(BaseModel):
    model: str
    seed: int
    seconds: float
    draft: Draft


def summary(runs: list[Run]) -> dict[str, str | int]:
    """Une règle finale inutilisable compte comme toutes ses attaques ratées."""
    n = len(runs)
    finals = [r.draft.best.evaluation for r in runs]
    attacks = sum(e.label for r in runs for e in learning_events(r.draft.scenario_id)[0])
    tp, fp = sum(e.tp for e in finals if e), sum(e.fp for e in finals if e)
    return {
        "premier essai valide": f"{sum(r.draft.attempts[0].validation.ok for r in runs)}/{n}",
        "règle finale valide": f"{sum(e is not None for e in finals)}/{n}",
        "règle finale parfaite": f"{sum(r.draft.best.mistakes == 0 for r in runs)}/{n}",
        "rappel": f"{tp / attacks:.0%}",
        "précision": f"{tp / (tp + fp):.0%}" if tp + fp else "indéfinie",
        "fausses alertes": fp,
        "erreurs sur exemples cachés": sum(r.draft.best.hidden for r in runs),
        "essais moyens": round(mean(len(r.draft.attempts) for r in runs), 1),
        "secondes par règle": round(mean(r.seconds for r in runs)),
    }


def results_path(model: str, rag: bool) -> Path:
    return RESULTS / f"{model.replace(':', '_')}{'' if rag else '_sans_rag'}.jsonl"


def main(mode: str, models: list[str], lang: str = "fr") -> None:
    RESULTS_V3.mkdir(parents=True, exist_ok=True)
    for model in models:
        ollama(model)([{"role": "user", "content": "Réponds OK."}])  # charge le modèle hors chronomètre
        runs = []
        with open(RESULTS_V3 / f"{model.replace(':', '_')}_{mode}{'_anglais' * (lang == 'en')}.jsonl", "w", encoding="utf-8", newline="\n") as out:
            for s in load_scenarios():
                for seed in SEEDS:
                    start = time.perf_counter()
                    draft = generate(s.id, ollama(model, seed), lang=lang, **MODES[mode])
                    runs.append(Run(model=model, seed=seed, seconds=time.perf_counter() - start, draft=draft))
                    out.write(runs[-1].model_dump_json() + "\n")
                    out.flush()
                    marks = [int(a.mistakes) if a.evaluation else "refusé" for a in draft.attempts]
                    print(f"{model} {mode} {s.id} graine {seed} : erreurs par essai {marks}, cachées {draft.best.hidden:.0f}, {runs[-1].seconds:.0f} s", flush=True)
        print(model, mode, summary(runs), flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in MODES:
        sys.exit(__doc__)
    main(sys.argv[1], [m for m in sys.argv[2:] if m != "--anglais"], "en" if "--anglais" in sys.argv else "fr")
