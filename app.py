"""Interface de SigmaForge AI : le LLM propose, le moteur teste, l'humain décide.

Usage : streamlit run app.py
Le lot test3 n'apparaît nulle part ici : seuls les exemples d'apprentissage sont utilisés.
"""
import hashlib
import json
import urllib.request

import pandas as pd
import streamlit as st

from sigmaforge import review
from sigmaforge.dataset import COMPANY, ROOT, learning_events, load_case, load_scenarios
from sigmaforge.engine import evaluate, validate
from sigmaforge.generate import best_of, ollama, write_rule
from sigmaforge.langues import TEXTS
from sigmaforge.search import scenario_query, search

MODEL = "ornith-1.5:9b"  # retenu dans docs/modeles.md
TAGS = "http://127.0.0.1:11434/api/tags"

st.set_page_config(page_title="SigmaForge AI", layout="wide")
st.title("SigmaForge AI")
state = st.session_state
state.setdefault("versions", {})  # scénario -> versions de la règle
state.setdefault("tested", {})  # scénario -> dernier texte testé tel quel
state.setdefault("exported", {})  # scénario -> (texte, nom du fichier) du dernier export


def installed_models() -> list[str] | None:
    try:
        with urllib.request.urlopen(TAGS, timeout=2) as r:
            return [m["name"] for m in json.load(r)["models"]]
    except (OSError, ValueError, KeyError):
        return None


def check(text, events):
    validation = validate(text)
    return validation, evaluate(text, events) if validation.ok else None


def add_version(sid, origin, text, validation, evaluation, invented=()):
    versions = state.versions.setdefault(sid, [])
    versions.append({"Version": f"V{len(versions) + 1}", "Origine": origin, "Statut": "valide" if validation.ok else "refusée",
                     "TP": evaluation and evaluation.tp, "FP": evaluation and evaluation.fp, "FN": evaluation and evaluation.fn,
                     "Sources inventées": len(invented), "text": text, "errors": validation.errors})


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# 1. Scénario
scenarios = {s.id: s for s in load_scenarios()}
case_events = None
if upload := st.file_uploader("Nouveau scénario (JSON, modèle dans exemples/nouveau_scenario.json)", type="json"):
    try:
        case, case_events = load_case(upload.getvalue().decode("utf-8"))
        scenarios = {case.id: case}
    except ValueError as e:
        st.error(f"Scénario refusé : {e}")
sid = st.selectbox("Scénario", list(scenarios), format_func=lambda i: f"{scenarios[i].name} ({scenarios[i].technique})")
st.write(scenarios[sid].description)
seen, hidden = (case_events, []) if case_events else learning_events(sid)
events = seen + hidden
key = f"rule_{sid}"

company = st.text_area("Fiche de l'entreprise (ce qui est normal ici, donnée au LLM)", height=150, key=f"company_{sid}",
                       value="" if case_events else COMPANY.read_text(encoding="utf-8"))

# 2. Règles proches
st.subheader("Règles SigmaHQ proches")
hide = st.checkbox("Cacher les réponses (mode évaluation)", value=not case_events, disabled=bool(case_events))
hide = hide and not case_events  # rien à cacher pour un scénario nouveau
try:
    hits = search(scenario_query(scenarios[sid]), evaluating=sid if hide else None)
except FileNotFoundError as e:
    hits = []
    st.warning(str(e))
for h in hits:
    with st.expander(f"{h.title} (score {h.score:.1f})"):
        st.text(h.path)
        st.code(h.text, language="yaml")

# 3. Génération
st.subheader("Génération")
models = installed_models()
if models is None:
    st.warning("Ollama ne répond pas sur 127.0.0.1:11434. Lancez-le pour générer ; le reste de l'interface fonctionne sans lui.")
model = st.selectbox("Modèle", models or [], index=models.index(MODEL) if MODEL in (models or []) else 0, disabled=not models)
adapt = st.checkbox("Partir de la meilleure règle trouvée, puis la corriger", value=True, disabled=not hits)
rounds = st.slider("Générations au plus (la meilleure est gardée, arrêt dès qu'une règle est sans erreur)", 1, 6, 2)


def generation(n: int):
    """Comme la méthode principale mesurée : une génération sur deux adapte en anglais, l'autre écrit de zéro en français."""
    lang = "en" if adapt and n % 2 == 0 else "fr"
    scenario = scenarios[sid].model_copy(update=TEXTS[lang]["scenarios"].get(sid, {}))
    # La fiche anglaise remplace la française seulement si l'utilisateur ne l'a pas modifiée.
    sheet = TEXTS[lang]["company_file"].read_text(encoding="utf-8") if company == COMPANY.read_text(encoding="utf-8") else company
    return write_rule(scenario, seen, hits, ollama(model, n // 2 + 1), adapt and n % 2 == 0, hidden, sheet, lang)


if st.button("Générer", disabled=not models):
    try:
        with st.spinner("Le modèle écrit la règle..."):
            draft = best_of(generation(n) for n in range(rounds))
    except (OSError, ValueError, KeyError) as e:  # réseau, JSON invalide ou réponse inattendue du LLM
        st.error(f"La génération a échoué : {type(e).__name__} : {e}")
    else:
        for a in draft.attempts:
            add_version(sid, "générée", a.text, a.validation, a.evaluation, a.invented_sources)
        state[key] = draft.best.text
        review.log("generate", scenario=sid, model=model, evaluating=hide,
                   results=[a.evaluation and [a.evaluation.tp, a.evaluation.fp, a.evaluation.fn] for a in draft.attempts])
if versions := state.versions.get(sid):
    st.dataframe(pd.DataFrame(versions).drop(columns=["text", "errors"]), hide_index=True)
    for v in versions:
        with st.expander(f"{v['Version']} : {v['Statut']}"):
            st.text("\n".join(v["errors"]))
            st.code(v["text"], language="yaml")

# 4. Correction et test
st.subheader("Règle à relire")
for label, folder in (("Charger la règle SigmaHQ", "reference"), ("Charger la baseline", "baseline_v3")):
    path = ROOT / "rules" / folder / f"{sid}.yml"
    st.button(label, disabled=not path.exists(), on_click=lambda p=path: state.__setitem__(key, p.read_text(encoding="utf-8")))
text = st.text_area("Règle Sigma (YAML)", key=key, height=350)
clicked = st.button("Tester")
if clicked:
    state.tested[sid] = text
validation = evaluation = None
if state.tested.get(sid) == text:
    validation, evaluation = check(text, events)
    if clicked:
        add_version(sid, "manuelle", text, validation, evaluation)
        review.log("test", scenario=sid, sha256=sha(text), valid=validation.ok,
                   **({"tp": evaluation.tp, "fp": evaluation.fp, "fn": evaluation.fn} if evaluation else {}))
    for message in validation.errors:
        st.error(message)
    for message in validation.warnings:
        st.warning(message)
    if evaluation:
        columns = st.columns(6)
        for column, (name, value) in zip(columns, [("TP", evaluation.tp), ("FP", evaluation.fp), ("FN", evaluation.fn), ("TN", evaluation.tn),
                                                   ("Précision", evaluation.precision), ("Rappel", evaluation.recall)]):
            column.metric(name, "indéfinie" if value is None else f"{value:.0%}" if isinstance(value, float) else value)
        by_id = {e.id: e for e in events}
        for title, ids in (("Fausses alertes", evaluation.false_positives), ("Attaques ratées", evaluation.false_negatives)):
            if ids:
                st.markdown(f"**{title}**")
                st.dataframe(pd.DataFrame([{"Commande": by_id[i].CommandLine, "Parent": by_id[i].ParentImage, "Utilisateur": by_id[i].User}
                                           for i in ids]), hide_index=True)

# 5. Décision humaine
st.subheader("Décision")
reviewer = st.text_input("Nom du relecteur")
reason = st.text_input("Raison du rejet")
tested = state.tested.get(sid) == text
if not tested:
    st.info("Testez la règle telle qu'elle est affichée pour pouvoir la juger.")
approve_column, reject_column = st.columns(2)
try:
    if approve_column.button("Approuver et exporter", disabled=not (tested and validation.ok)):
        path = review.approve(sid, text, reviewer, events)
        state.exported[sid] = (text, path.name)
        st.success(f"Règle exportée : {path.name}")
    if reject_column.button("Rejeter", disabled=not tested):
        review.reject(sid, text, reviewer, reason, events)
        st.success("Règle rejetée et journalisée.")
except ValueError as e:
    st.error(str(e))
if state.exported.get(sid, (None,))[0] == text:
    st.download_button("Télécharger la règle", text, file_name=state.exported[sid][1], mime="text/yaml")

# 6. Journal
st.subheader("Journal")
if review.JOURNAL.exists():
    st.code("\n".join(review.JOURNAL.read_text(encoding="utf-8").splitlines()[-20:]), language="json")
