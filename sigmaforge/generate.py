"""Fait écrire une règle Sigma par un LLM local, puis la corrige avec le moteur de tests.

Le LLM ne fait que proposer du texte : rien de ce qu'il écrit n'est exécuté sans passer par `validate`.

Usage : python -m sigmaforge.generate t1003_002_sam qwen2.5-coder:7b
"""
import json
import re
import sys
import urllib.request
import uuid
from collections.abc import Callable, Iterable
from datetime import date
from fnmatch import fnmatch
from itertools import count

import yaml
from pydantic import BaseModel

from sigmaforge.dataset import Event, LogFields, Scenario, learning_events, load_scenarios
from sigmaforge.engine import Evaluation, Validation, evaluate, validate
from sigmaforge.langues import TEXTS
from sigmaforge.search import Hit, scenario_query, search

OLLAMA = "http://127.0.0.1:11434/api/chat"
MAX_ATTEMPTS = 8
LEVELS = ("informational", "low", "medium", "high", "critical")

Ask = Callable[[list[dict]], str]


class Attempt(BaseModel):
    text: str
    invented_sources: list[str]
    validation: Validation
    evaluation: Evaluation | None = None
    missed_renamed: list[str] = []  # attaques ratées quand l'outil est copié sous un autre nom
    weak_filters: list[str] = []  # exceptions ajoutées par le LLM qui ne reposent que sur un indice
    hidden: float = 0  # erreurs sur les exemples que le LLM n'a pas vus
    hidden_alerts: int = 0  # dont les fausses alertes

    @property
    def mistakes(self) -> float:
        e = self.evaluation
        return e.fp + e.fn + len(self.missed_renamed) + len(self.weak_filters) if e else float("inf")

    @property
    def score(self) -> tuple[float, float]:
        """Le plus petit gagne. Les exemples cachés passent d'abord : le LLM n'a pas pu les apprendre par cœur."""
        return (self.hidden if self.evaluation else float("inf")), self.mistakes


class Draft(BaseModel):
    scenario_id: str
    sources: list[Hit]
    attempts: list[Attempt]

    @property
    def best(self) -> Attempt:
        return min(self.attempts, key=lambda a: a.score)


def ollama(model: str, seed: int = 1) -> Ask:
    seeds = count(seed * 100)  # une graine par appel : avec la même, une même question redonne la même règle

    def ask(messages: list[dict]) -> str:
        # Sans raisonnement : ornith a atteint 6000 tokens en 4 minutes sans écrire de règle.
        # Une correction est plus variée que le premier essai, sinon le modèle renvoie souvent la même règle.
        body = {"model": model, "messages": messages, "stream": False, "think": False,
                "options": {"temperature": 0.2 if len(messages) < 3 else 0.6, "seed": next(seeds), "num_ctx": 12288, "num_predict": 1500}}
        request = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=600) as r:
            return json.load(r)["message"]["content"]
    return ask


def renamed(events: list[Event]) -> list[Event]:
    """Rejoue chaque attaque avec l'outil copié sous un autre nom. Seul OriginalFileName le trahit encore."""
    return [e.model_copy(update={"Image": r"C:\Users\Public\copie.exe",
                                 "CommandLine": re.sub(r'^\s*("[^"]*"|\S+)', "copie.exe", e.CommandLine)})
            for e in events if e.label and e.OriginalFileName]


def _logs(events: list[Event]) -> str:
    # En YAML et pas en JSON : le JSON double les antislashs, et le LLM les recopierait dans la règle.
    return yaml.safe_dump([e.model_dump(include=set(LogFields.model_fields)) for e in events],
                          sort_keys=False, allow_unicode=True, width=10**6)


def _clues(block: object) -> int:
    """Nombre de conditions exigées ensemble. Le nom de l'outil ne compte pas : la sélection l'exige déjà."""
    if not isinstance(block, dict):
        return 0
    return sum(len(v) if "|all" in f and isinstance(v, list) else 1
               for f, v in block.items() if f.split("|")[0] not in ("Image", "OriginalFileName"))


def weak_filters(text: str, origin: dict | None = None) -> list[str]:
    """Les blocs exclus par la condition qui acceptent un seul indice, sauf ceux de la règle SigmaHQ de départ."""
    detection = yaml.safe_load(text)["detection"]
    known = (origin or {}).get("detection", {})
    excluded = re.findall(r"\bnot\s+(?:(?:all|any|\d+)\s+of\s+)?(\([^)]*\)|[\w*]+)", str(detection["condition"]))
    names = {w for part in excluded for w in re.findall(r"[\w*]+", part)}
    return [n for n, block in detection.items() if n != "condition" and known.get(n) != block
            and any(fnmatch(n, w) for w in names)
            and any(_clues(b) < 2 for b in (block if isinstance(block, list) else [block]))]


def first_prompt(scenario: Scenario, events: list[Event], sources: list[Hit], company: str = "", lang: str = "fr") -> str:
    t = TEXTS[lang]
    events = [e for e in events if e.kind != "background"]  # le bruit de fond prend de la place et n'apprend rien
    parts = [t["scenario"].format(technique=scenario.technique, name=scenario.name, description=scenario.description),
             *([t["company"].format(company=company)] if company else []),
             t["attacks"] + _logs([e for e in events if e.label]),
             t["normal"] + _logs([e for e in events if not e.label])]
    if sources:
        rules = []
        for h in sources:
            rule = yaml.safe_load(h.text)
            rules.append(yaml.safe_dump({k: rule[k] for k in ("title", "id", "tags", "logsource", "detection") if k in rule},
                                        sort_keys=False, allow_unicode=True))
        parts.append(t["sources"] + "\n---\n".join(rules))
    return "\n\n".join(parts)


def clean_rule(answer: str, known_ids: set[str], technique: str, origin: dict | None = None) -> tuple[str, list[str]]:
    """Extrait le YAML et fixe les métadonnées. Renvoie aussi les sources inventées, qui sont retirées.

    `origin` : la règle SigmaHQ adaptée. Sa licence demande de garder son auteur.
    """
    answer = answer.replace("\r\n", "\n")
    blocks = re.findall(r"```[^\n`]*\n(.*?)(?:```|\Z)", answer, re.DOTALL)
    text = (blocks[-1] if blocks else answer).strip()  # le dernier bloc est la réponse, les autres des brouillons
    # « title: Vol : SAM » casse le YAML. On protège seulement ces textes libres.
    text = re.sub(r"^(title|description): (?!['\"|>])(.*: .*)$",
                  lambda m: f"{m[1]}: '{m[2].replace(chr(39), chr(39) * 2)}'", text, flags=re.MULTILINE)
    # « and » entre deux champs d'un bloc : le mot casse le YAML, et les champs sont déjà reliés par « et ».
    text = re.sub(r"^([ \t]+)and(?:[ \t]*\n[ \t]+|[ \t]+)(?=[A-Z]\w*(?:\|\w+)*:)", r"\1", text, flags=re.MULTILINE)
    try:
        # Certains modèles écrivent plusieurs règles malgré la consigne : on garde la première.
        rule = next((d for d in yaml.safe_load_all(text) if d is not None), None)
    except yaml.YAMLError:
        return text, []
    if not isinstance(rule, dict):
        return text, []
    related = rule.pop("related", None)
    cited = [str(r["id"]) for r in related if isinstance(r, dict) and "id" in r] if isinstance(related, list) else []
    if real := [i for i in cited if i in known_ids]:
        rule["related"] = [{"id": i, "type": "similar"} for i in real]
    rule |= {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, text)), "status": "experimental",
             "author": "SigmaForge AI", "date": date.today().isoformat(), "tags": [f"attack.{technique.lower()}"]}
    if rule.get("level") not in LEVELS:
        rule["level"] = "medium"  # une note d'urgence, sans effet sur la détection : le relecteur la fixe
    if origin:
        rule |= {"related": [{"id": str(origin["id"]), "type": "derived"}],
                 "author": f"{origin.get('author', 'SigmaHQ')}, adaptée par SigmaForge AI"}
    return yaml.safe_dump(rule, sort_keys=False, allow_unicode=True), [i for i in cited if i not in known_ids]


def _parts(text: str, attacks: list[Event], lang: str = "fr") -> str:
    """Compte les attaques vues par chaque sélection, et par chaque valeur de celles qui en ratent."""
    rule = yaml.safe_load(text)

    def seen(block: object) -> str:
        n = evaluate(yaml.safe_dump(rule | {"detection": {"bloc": block, "condition": "bloc"}}), attacks).tp
        return TEXTS[lang]["seen"].format(n=n, s="s" * (n > 1), total=len(attacks))

    lines = []
    for name, block in rule["detection"].items():
        if name == "condition":
            continue
        lines.append(f"- {name} : {seen(block)}")
        if name.startswith("filter") or lines[-1].endswith(" " + TEXTS[lang]["seen"].format(n=len(attacks), s="s", total=len(attacks))):
            continue
        for part in block if isinstance(block, list) else [block]:
            for field, values in part.items():
                field = field.replace("|all", "")
                for value in values if isinstance(values, list) else [values]:
                    lines.append(f"    {field} {value!r} : {seen({field: value})}".replace("\\\\", "\\"))
    return "\n".join(lines)


def common_pieces(errors: list[Event], others: list[Event], lang: str = "fr") -> list[str]:
    """Morceaux présents dans au moins 2 erreurs et dans aucun événement de l'autre camp, du plus au moins fréquent."""
    found = {}
    for field in ("CommandLine", "ParentImage"):  # un nom de compte apprendrait l'exemple par cœur
        values, avoid = ([(getattr(e, field) or "").lower() for e in side] for side in (errors, others))
        pieces = {p.strip().lower(): p.strip() for e in reversed(errors) for p in re.split(r"[\\/\"':,]+", getattr(e, field) or "")}
        for low, piece in sorted(pieces.items()):
            n = sum(low in v for v in values)
            if len(low) > 2 and n > 1 and not any(low in v for v in avoid):
                found[field, piece] = n
    return [TEXTS[lang]["piece"].format(field=field, piece=piece, n=n, total=len(errors)) for (field, piece), n in sorted(found.items(), key=lambda i: -i[1])[:8]]


def _false_alerts(text: str, events: list[Event], wrong: list[str], lang: str = "fr") -> str:
    """Montre ce qui distingue chaque fausse alerte des attaques, et les filtres qui ne servent à rien."""
    rule = yaml.safe_load(text)
    alerts, attacks = [e for e in events if e.id in wrong], [e for e in events if e.label]
    out = _logs(alerts)
    for name, block in rule["detection"].items():
        if name.startswith("filter"):
            missed = evaluate(yaml.safe_dump(rule | {"detection": {"bloc": block, "condition": "bloc"}}), alerts)
            out += TEXTS[lang]["filter_removes"].format(name=name, n=missed.fp, total=len(alerts))
    for e in alerts:
        own = {f: v for f in LogFields.model_fields if (v := getattr(e, f)) and v not in [getattr(a, f) for a in attacks]}
        out += TEXTS[lang]["own"] + yaml.safe_dump(own, allow_unicode=True, width=10**6)
    if shared := common_pieces(alerts, attacks, lang):
        out += TEXTS[lang]["shared_alerts"] + "\n".join(shared)
    return out


def _feedback(attempt: Attempt, events: list[Event], lang: str = "fr") -> str:
    t = TEXTS[lang]
    if not attempt.validation.ok:
        problem = t["rejected"] + "\n".join(attempt.validation.errors) + "\n" + t["condition"]
    else:
        missed, wrong = attempt.evaluation.false_negatives, attempt.evaluation.false_positives
        problem = t["wrong"]
        if attempt.hidden:
            problem += t["hidden"].format(alerts=attempt.hidden_alerts, misses=int(attempt.hidden - attempt.hidden_alerts))
        if missed:
            problem += t["missed"] + _logs([e for e in events if e.id in missed])
            problem += t["parts"] + _parts(attempt.text, [e for e in events if e.label], lang)
            if shared := common_pieces([e for e in events if e.id in missed], [e for e in events if not e.label], lang):
                problem += t["shared_missed"] + "\n".join(shared)
            problem += t["filter_never"]
        if wrong:
            problem += t["false_alerts"] + _false_alerts(attempt.text, events, wrong, lang)
        if copies := [i for i in attempt.missed_renamed if i not in missed]:
            problem += t["renamed"] + _logs([e for e in renamed(events) if e.id in copies]) + t["renamed_hint"]
        if attempt.weak_filters:
            problem += t["weak"].format(names=", ".join(attempt.weak_filters))
        detection = yaml.safe_load(attempt.text)["detection"]
        used = re.findall(r"[\w*]+", str(detection["condition"]))
        if unused := [n for n in detection if n != "condition" and "them" not in used and not any(fnmatch(n, w) for w in used)]:
            problem += t["unused"].format(names=", ".join(unused))
    return problem + t["resend"]


def generate(scenario_id: str, ask: Ask, rag: bool = True, evaluating: bool = True, adapt: bool = False, lang: str = "fr") -> Draft:
    """Demande une règle, puis des corrections. Les lots de test finaux ne sont jamais lus.

    `lang` : langue des consignes, de la fiche et du scénario. La recherche RAG reste la même.
    """
    scenario = next(s for s in load_scenarios() if s.id == scenario_id)
    sources = search(scenario_query(scenario), evaluating=scenario_id if evaluating else None) if rag else []
    seen, hidden = learning_events(scenario_id)
    t = TEXTS[lang]
    scenario = scenario.model_copy(update=t["scenarios"].get(scenario_id, {}))
    return write_rule(scenario, seen, sources, ask, adapt, hidden, t["company_file"].read_text(encoding="utf-8"), lang)
def best_of(drafts: Iterable[Draft]) -> Draft:
    """Garde la meilleure génération, et s'arrête à la première sans erreur. À égalité, la première gagne."""
    best = None
    for draft in drafts:
        if best is None or draft.best.score < best.best.score:
            best = draft
        if best.best.score == (0, 0):
            break
    return best


def _attempt(text: str, invented: list[str], events: list[Event], hidden: list[Event] = [], origin: dict | None = None) -> Attempt:
    validation = validate(text)
    if not validation.ok:
        return Attempt(text=text, invented_sources=invented, validation=validation)
    unseen = [evaluate(text, hidden), evaluate(text, renamed(hidden))] if hidden else []
    return Attempt(text=text, invented_sources=invented, validation=validation, evaluation=evaluate(text, events),
                   missed_renamed=evaluate(text, renamed(events)).false_negatives, weak_filters=weak_filters(text, origin),
                   hidden=sum(e.fp + e.fn for e in unseen), hidden_alerts=sum(e.fp for e in unseen))


def write_rule(scenario: Scenario, events: list[Event], sources: list[Hit], ask: Ask, adapt: bool = False,
               hidden: list[Event] = [], company: str = "", lang: str = "fr") -> Draft:
    """`adapt` : le premier essai est la meilleure règle trouvée, et le LLM ne fait que la corriger.

    `hidden` : exemples qui servent à choisir l'essai gardé. Le LLM en connaît le nombre d'erreurs, jamais le contenu.
    """
    start = [{"role": "system", "content": TEXTS[lang]["system"]},
             {"role": "user", "content": first_prompt(scenario, events, sources, company, lang)}]
    attempts, answers, origin = [], [], None
    while True:
        if adapt and sources and not attempts:
            found = [(h, _attempt(h.text, [], events)) for h in sources]
            hit, _ = min(found, key=lambda f: f[1].mistakes)  # à égalité, la plus proche du scénario
            origin = yaml.safe_load(hit.text)
            answer = f"```yaml\n{hit.text}\n```"
        else:
            # On repart du meilleur essai : une mauvaise correction ne doit pas faire perdre le travail.
            best = min(range(len(attempts)), key=lambda i: (attempts[i].mistakes + attempts[i].hidden, -i), default=None)
            answer = ask(start if best is None else start + [
                {"role": "assistant", "content": answers[best]},
                {"role": "user", "content": _feedback(attempts[best], events, lang)}])
        text, invented = clean_rule(answer, {h.id for h in sources}, scenario.technique, origin)
        answers.append(answer)
        attempts.append(_attempt(text, invented, events, hidden, origin))
        if attempts[-1].score == (0, 0) or len(attempts) == MAX_ATTEMPTS:
            return Draft(scenario_id=scenario.id, sources=sources, attempts=attempts)


def main(scenario_id: str, model: str) -> None:
    draft = generate(scenario_id, ollama(model))
    for n, a in enumerate(draft.attempts, 1):
        e = a.evaluation
        print(f"Essai {n} :", f"TP {e.tp} FP {e.fp} FN {e.fn}" if e else f"refusé, {a.validation.errors}")
    print("Règles fournies :", *(f"\n- {h.title} ({h.path})" for h in draft.sources))
    print("\n" + draft.best.text)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
