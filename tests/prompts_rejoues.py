"""Rejoue les règles enregistrées de la V3 et résume chaque message envoyé au LLM par une empreinte.

Sert à prouver que les prompts restent identiques à ceux du code gelé, qui a donné les chiffres de test3.
"""
import hashlib
import json

from sigmaforge.compare import MODES, RESULTS_V3

RUNS = [("fr", "ornith-1.5_9b_adaptation.jsonl", "adaptation"), ("fr", "ornith-1.5_9b_rag.jsonl", "rag"),
        ("en", "ornith-1.5_9b_adaptation_anglais.jsonl", "adaptation"), ("en", "ornith-1.5_9b_rag.jsonl", "rag")]


def replay(generate, lang: str, name: str, mode: str) -> dict[str, str]:
    """`generate(scenario_id, ask, **options)` : la génération à tester, dans la langue `lang`."""
    adapt = MODES[mode].get("adapt", False)
    out = {}
    for line in (RESULTS_V3 / name).read_text(encoding="utf-8").splitlines():
        run = json.loads(line)
        answers = iter(a["text"] for a in run["draft"]["attempts"][1 if adapt else 0:])
        sent = []

        def ask(messages):
            sent.append(messages)
            return f"```yaml\n{next(answers, 'rien')}\n```"
        generate(run["draft"]["scenario_id"], ask, **MODES[mode])
        key = f"{lang} {name} {run['draft']['scenario_id']} {run['seed']}"
        out[key] = hashlib.sha256(json.dumps(sent, ensure_ascii=False).encode()).hexdigest()
    return out
