"""Construit les lots dev et test à partir des scénarios annotés.

Usage : python -m sigmaforge.dataset
"""
import hashlib
import json
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, computed_field

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SCENARIOS = ROOT / "data" / "scenarios"
PROCESSED = ROOT / "data" / "processed"
SPLITS = ("dev", "test", "test2", "test3")  # test2 a jugé la version 2, test3 juge la version 3
COMPANY = ROOT / "data" / "entreprise.md"  # ce qui est normal dans l'entreprise

SIGMAHQ_COMMIT = "5ba74f214919cf937f1f1c37ea0044940913eca0"
# Versions figées : tout le monde reconstruit exactement les mêmes données.
SOURCES = {
    "otrf": "https://raw.githubusercontent.com/OTRF/Security-Datasets/"
            "d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/atomic/windows/",
    "sigmahq": f"https://raw.githubusercontent.com/SigmaHQ/sigma/{SIGMAHQ_COMMIT}"
               "/regression_data/rules/windows/process_creation/",
    "sigmahq_zip": "https://codeload.github.com/SigmaHQ/sigma/zip/",
}

Kind = Literal["attack", "hard_negative", "background"]
Source = Literal["otrf", "sigmahq", "synthetic"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LogFields(Strict):
    """Champs Sysmon (EventID 1) qu'une règle a le droit d'utiliser."""
    Image: str
    CommandLine: str
    OriginalFileName: str | None = None
    ParentImage: str | None = None
    User: str | None = None
    IntegrityLevel: str | None = None


class Example(Strict):
    """Une ligne annotée : un vrai événement (file + match) ou un événement écrit (event)."""
    id: str
    split: Literal["dev", "test", "test2", "test3"]
    kind: Kind
    source: Source
    note: str
    file: str | None = None
    match: str | None = None
    event: LogFields | None = None


class Scenario(Strict):
    id: str
    technique: str
    name: str
    description: str
    examples: list[Example]


class Event(LogFields):
    id: str
    kind: Kind
    source: Source
    note: str

    @computed_field
    @property
    def label(self) -> bool:
        return self.kind == "attack"


def read_raw(path: Path) -> list[dict]:
    """Renvoie les créations de processus Sysmon d'une trace OTRF (.zip) ou SigmaHQ (.json)."""
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            rows = [json.loads(line) for name in z.namelist() if name.endswith(".json")
                    for line in z.read(name).splitlines() if line.strip()]
    else:
        event = json.loads(path.read_text(encoding="utf-8", errors="replace"))["Event"]
        system = event["System"]
        rows = [{**event["EventData"], "EventID": system["EventID"],
                 "SourceName": system["Provider"]["#attributes"]["Name"]}]
    return [{k: None if v == "-" else v for k, v in r.items()} for r in rows
            if r.get("EventID") == 1 and r.get("SourceName") == "Microsoft-Windows-Sysmon"]


def pick(events: list[dict], match: str) -> dict:
    """Trouve l'unique événement dont la commande contient `match`."""
    found = {(e["Image"], e["CommandLine"]): e for e in events if match in (e.get("CommandLine") or "")}
    if len(found) != 1:
        raise ValueError(f"{len(found)} événements différents pour {match!r}, il en faut exactement 1")
    return next(iter(found.values()))


def _read_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_scenarios() -> list[Scenario]:
    return [Scenario(**_read_yaml(p)) for p in sorted(SCENARIOS.glob("t*.yml"))]


def load_background() -> list[Example]:
    return [Example(**e) for e in _read_yaml(SCENARIOS / "background.yml")]


def load_events(scenario_id: str, split: str) -> list[Event]:
    lines = (PROCESSED / split / f"{scenario_id}.jsonl").read_text(encoding="utf-8").splitlines()
    return [Event(**{k: v for k, v in json.loads(line).items() if k != "label"}) for line in lines]


def learning_events(scenario_id: str) -> tuple[list[Event], list[Event]]:
    """Les lots qui ont déjà servi, en deux moitiés : celle que le LLM voit, et celle qui choisit la règle.

    Chaque moitié a 8 attaques et 8 usages normaux. test3 n'est jamais lu ici.
    """
    half = len([e for e in load_events(scenario_id, "test2") if e.kind != "background"]) // 4
    parts = {"attack": [], "hard_negative": []}
    for e in load_events(scenario_id, "test2"):
        if e.kind in parts:  # le bruit de test2 est celui de test
            parts[e.kind].append(e)
    first, second = ([e for events in parts.values() for e in events[part]] for part in (slice(half), slice(half, None)))
    return load_events(scenario_id, "dev") + first, load_events(scenario_id, "test") + second


class CaseEvent(LogFields):
    label: bool


class Case(Strict):
    technique: str = Field(pattern=r"^T\d{4}(\.\d{3})?$")
    name: str
    description: str
    events: list[CaseEvent]


def load_case(text: str) -> tuple[Scenario, list[Event]]:
    """Lit un nouveau scénario en JSON, avec ses événements étiquetés. Lève ValueError s'il est mal formé."""
    case = Case.model_validate_json(text)
    if not any(e.label for e in case.events):
        raise ValueError("Il faut au moins une attaque (label: true) dans events")
    sid = "import_" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    events = [Event(id=f"{sid}-{n}", kind="attack" if e.label else "hard_negative", source="synthetic", note="",
                    **e.model_dump(exclude={"label"})) for n, e in enumerate(case.events, 1)]
    return Scenario(id=sid, technique=case.technique, name=case.name, description=case.description, examples=[]), events


def download(item: tuple[str, str]) -> None:
    source, file = item
    path = RAW / source / file
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(SOURCES[source] + urllib.parse.quote(file), timeout=60) as r:
        data = r.read()
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def _to_event(example: Example, raw: dict[tuple[str, str], list[dict]]) -> Event:
    if example.event:
        fields = example.event.model_dump()
    else:
        found = pick(raw[example.source, example.file], example.match)
        fields = {k: found.get(k) for k in LogFields.model_fields}
    return Event(id=example.id, kind=example.kind, source=example.source, note=example.note, **fields)


def _review_table(split: str, groups: list[tuple[str, list[Event]]]) -> str:
    out = [f"# Relecture des étiquettes : lot {split}", "",
           "Si une étiquette est fausse, corrigez le fichier dans `data/scenarios/` puis relancez "
           "`python -m sigmaforge.dataset`.", ""]
    if split == "test":
        out += ["**À relire par la personne qui n'écrit pas les règles adaptées.**", ""]
    for title, events in groups:
        out += [f"## {title}", "", "| Étiquette | Source | Commande | Parent | Utilisateur | Pourquoi |",
                "|---|---|---|---|---|---|"]
        for e in events:
            cells = (e.CommandLine, e.ParentImage or "?", e.User or "?", e.note)
            cmd, parent, user, note = (c.replace("|", "\\|").replace("\n", " ") for c in cells)
            out.append(f"| {'ATTAQUE' if e.label else 'normal'} | {e.source} | `{cmd}` | `{parent}` | `{user}` | {note} |")
        out.append("")
    return "\n".join(out)


def build() -> None:
    scenarios, background = load_scenarios(), load_background()
    for s in scenarios:
        for split in ("test2", "test3"):
            s.examples += [Example(**e) for e in _read_yaml(SCENARIOS / split / f"{s.id}.yml")]
    # Le bruit de fond n'a jamais causé d'erreur : test2 reprend celui de test, et test3 n'en a pas.
    background += [e.model_copy(update={"split": "test2", "id": e.id.replace("-test-", "-test2-")})
                   for e in background if e.split == "test"]
    examples = background + [e for s in scenarios for e in s.examples]
    wanted = sorted({(e.source, e.file) for e in examples if e.file})
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(download, wanted))
    raw = {(source, file): read_raw(RAW / source / file) for source, file in wanted}
    for split in SPLITS:
        (PROCESSED / split).mkdir(parents=True, exist_ok=True)
        noise = [_to_event(e, raw) for e in background if e.split == split]
        groups = []
        for s in scenarios:
            own = [_to_event(e, raw) for e in s.examples if e.split == split]
            groups.append((f"{s.technique} : {s.name}", own))
            text = "\n".join(e.model_dump_json() for e in own + noise) + "\n"
            (PROCESSED / split / f"{s.id}.jsonl").write_text(text, encoding="utf-8", newline="\n")
            attacks = sum(e.label for e in own)
            print(f"{split:5} {s.id:18} {attacks} attaques, {len(own) - attacks} pièges, {len(noise)} bruit")
        if noise:
            groups.append(("Bruit de fond commun aux 5 scénarios", noise))
        (ROOT / "docs" / f"relecture_{split}.md").write_text(
            _review_table(split, groups), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
