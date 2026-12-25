# SigmaForge AI

Projet 11, module Intelligence Artificielle pour la Cybersécurité (EMSI, 5ème CIRA G3, 2026-2027).

Réalisé par Yasser Aguezzar et Mohammed Rajeb. Encadré par Pr. Idriss Moumen.

[Rapport](rapport/Rapport_SigmaForge_Aguezzar_Rajeb.pdf) · [Présentation](rapport/Presentation_SigmaForge_Aguezzar_Rajeb.pdf)

L'assistant propose une règle Sigma à partir d'un scénario de menace et de journaux Windows. La règle est ensuite validée, testée sur des logs étiquetés, puis approuvée par un humain.

## Résultats

Trois versions de la méthode ont été comparées aux règles de référence sur le lot neuf `test3` (49 attaques, 50 usages normaux). La mesure a été faite une seule fois, après le gel du code et des règles.

| Approche | Règles valides | Précision | Rappel | F1 |
|---|---|---|---|---|
| Règle SigmaHQ | 5/5 | 78 % | 88 % | 83 % |
| Baseline adaptée | 5/5 | 94 % | 100 % | 97 % |
| LLM + RAG, version 2 (sélection) | 5/5 | 74 % | 98 % | 84 % |
| LLM + RAG, version 3 (sélection) | 5/5 | 92 % | 92 % | 92 % |

La version 3 réduit les fausses alertes : 0,8 par règle au lieu de 3,4 pour la version 2. Elle rate en échange quelques attaques `bitsadmin` et `mshta`. La baseline adaptée reste devant. Le LLM local produit donc un brouillon solide, que le moteur teste et qu'un humain termine.

Détails : `docs/resultats_v3.md` (tableaux complets), `docs/analyse.md` (causes, améliorations et limites), `docs/modeles.md` (choix du modèle), `docs/baseline.md` (règles adaptées). `docs/resultats.md` et `docs/resultats_v2.md` gardent les mesures précédentes, faites sur `test` et `test2`.

## Contenu du dépôt

| Dossier | Contenu |
|---|---|
| `sigmaforge/` | recherche, génération, moteur de test, évaluation |
| `app.py` | interface Streamlit |
| `data/` | scénarios, lots étiquetés, fiche de l'entreprise |
| `rules/` | règles SigmaHQ de référence et règles adaptées |
| `results/` | toutes les règles générées et leurs scores |
| `tests/` | tests automatiques |
| `exemples/` | scénario à importer pour la démonstration |
| `docs/` | résultats détaillés, analyse, relecture des étiquettes |
| `rapport/` | rapport et présentation |

## Installation (Windows, Python 3.13)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m sigmaforge.dataset
.venv\Scripts\python -m sigmaforge.search
.venv\Scripts\python -m pytest
```

La troisième commande télécharge environ 2 Mo de traces dans `data/raw/`, puis écrit les lots dans `data/processed/`. La quatrième télécharge SigmaHQ (13 Mo) et construit l'index de recherche.

## Tester une règle

```powershell
.venv\Scripts\python -m sigmaforge.engine ma_regle.yml t1003_002_sam
```

Le moteur refuse une règle mal écrite et explique pourquoi. Sinon, il la convertit en SQL avec pySigma et l'applique au lot `dev`. Il affiche ensuite les scores, les fausses alertes et les attaques ratées. Cette commande ne lit jamais les lots de test.

## Chercher des règles proches

`sigmaforge/search.py` indexe les règles SigmaHQ de création de processus Windows. Il en garde 1003 sur 1193 : les autres utilisent des champs absents de nos logs, ou une syntaxe que le moteur refuse. La recherche est textuelle (BM25, dans SQLite) et renvoie le titre, le score et le chemin de chaque règle.

La requête contient la technique, le nom et la description du scénario. Le titre d'une règle compte 5 fois plus que le reste. Ces deux choix ont été réglés sur les 5 scénarios, donc les rangs ci-dessous sont optimistes.

| Scénario | Rang de la règle de référence | Même technique dans les 5 règles données au LLM |
|---|---|---|
| LSASS | 1 | 3 |
| SAM | 1 | 3 |
| NTDS | 2 | 5 |
| `bitsadmin` | 2 | 0 |
| `mshta` | 3 | 1 |

Pendant l'évaluation, la recherche cache toute règle qui attrape déjà une attaque de dev du scénario. La référence et ses variantes disparaissent donc, et le LLM ne peut pas recopier la réponse. La dernière colonne est mesurée dans cette situation.

Nos descriptions sont en français et les règles en anglais. Nous avons refait la recherche avec des requêtes en anglais : la référence remonte pour `mshta` (de 3 à 2), descend pour NTDS (de 2 à 7) et `bitsadmin` (de 2 à 3), et ne bouge pas pour les deux autres. Pour `bitsadmin`, aucune des 20 premières règles ne porte sur la même technique, dans les deux langues. La langue n'explique donc pas ce résultat.

## Générer une règle

Il faut [Ollama](https://ollama.com) et un modèle local. Rien ne part sur Internet pendant la génération.

```powershell
ollama pull ornith-1.5:9b
.venv\Scripts\python -m sigmaforge.generate t1003_002_sam ornith-1.5:9b
```

1. Le LLM reçoit le scénario, les logs de dev et 5 règles SigmaHQ proches.
2. Il répond par une règle en YAML. Le programme fixe lui-même l'identifiant, la date, l'auteur, le tag ATT&CK et le statut `experimental`.
3. Le moteur valide la règle, puis la teste sur dev. Il rejoue aussi chaque attaque avec l'outil renommé.
4. En cas d'erreur, de fausse alerte ou d'attaque ratée, le LLM reçoit le problème et corrige. Il a 8 essais au total (3 dans la version 1, 5 dans la version 2), et la meilleure règle est gardée.

La version 3 donne aussi au LLM une fiche de l'entreprise (`data/entreprise.md`), qui décrit les serveurs, comptes et dossiers normaux. Elle refuse les filtres qui ne reposent que sur un indice, car un attaquant peut l'imiter. Une partie des exemples d'apprentissage reste cachée au LLM : il en connaît seulement le nombre d'erreurs, et ce nombre décide quelle règle est gardée. Les consignes de la version 3 existent aussi en anglais (`sigmaforge/langues.py`, lancées par `python -m sigmaforge.compare adaptation ornith-1.5:9b --anglais`), et c'est cette variante qui a été retenue pour la mesure.

La version 2 ajoute un deuxième point de départ, appelé adaptation. Le moteur choisit la règle SigmaHQ proche qui fait le moins d'erreurs sur dev, et le LLM la corrige au lieu de partir d'une page blanche. L'auteur d'origine reste cité dans la règle. Le programme alterne adaptation et génération, garde la meilleure règle et s'arrête dès qu'une règle est sans erreur sur dev.

Le LLM peut citer les règles dont il s'inspire. Une source qui ne figure pas dans la liste fournie est retirée et notée comme inventée. Sa réponse reste du texte : elle est lue avec `yaml.safe_load`, jamais exécutée.

`python -m sigmaforge.compare <mode> <modèle> <modèle>` compare plusieurs modèles sur dev, avec 3 passages par scénario. Le mode est `sans-rag`, `rag` ou `adaptation`. Chaque essai est enregistré dans `results/models_v3/`. Ceux des versions 1 et 2 restent dans `results/models_dev/` et `results/models_dev_v2/`.

`python -m sigmaforge.final <modèle>` a noté une seule fois les règles enregistrées sur le lot `test3`. La commande refuse de recommencer tant que `results/final_test3.json` existe.

## Interface

```powershell
.venv\Scripts\python -m streamlit run app.py
```

L'interface montre les règles proches, lance la génération, affiche les fausses alertes et les attaques ratées, puis laisse le relecteur approuver ou rejeter. Une règle non testée ne peut pas être approuvée. Les règles approuvées vont dans `exports/` et chaque action est ajoutée à `logs/audit.jsonl`. Sans Ollama, tout fonctionne sauf la génération.

### Essayer un nouveau scénario

Le champ « Nouveau scénario (JSON) », en haut de l'interface, accepte un cas qui n'est pas dans le jeu de données. Le fichier contient `technique`, `name`, `description` et `events`. Chaque événement reprend les champs du log décrits dans « Schéma », plus `label` (`true` pour une attaque). Il faut au moins une attaque. Un fichier mal formé est refusé avec la raison.

`exemples/nouveau_scenario.json` donne un exemple complet : la suppression des copies de sauvegarde avec `vssadmin` (T1490), avec 3 attaques et 5 usages normaux. Pour un scénario importé, la recherche montre toutes les règles SigmaHQ, car il n'y a pas de réponse à cacher. Ce cas sert à la démonstration et ne compte pas dans les résultats.

Avec la version 1 et `ornith-1.5:9b`, la règle générée ratait les 3 attaques. La version 2 part de la règle SigmaHQ sur les copies de sauvegarde et obtient 3 attaques sur 3 sans fausse alerte. Le relecteur doit quand même lire le filtre ajouté : il repose sur le chemin et le compte du logiciel de sauvegarde de l'exemple, à remplacer par ceux de l'entreprise.

## Données

| Scénario | Technique | Outil Windows détourné |
|---|---|---|
| `t1218_005_mshta` | T1218.005 | `mshta.exe` |
| `t1197_bitsadmin` | T1197 | `bitsadmin.exe` |
| `t1003_001_lsass` | T1003.001 | `rundll32.exe` et `comsvcs.dll` |
| `t1003_002_sam` | T1003.002 | `reg.exe` |
| `t1003_003_ntds` | T1003.003 | `ntdsutil.exe` |

Dans `dev` et `test`, chaque scénario a 4 attaques et 4 pièges. Dans `test2`, il en a 8 de chaque, et 10 dans `test3` (9 attaques pour `mshta`). Un piège est un usage normal du même outil, ou une commande qui ressemble à l'attaque. Les 10 événements de bruit de chaque lot sont communs aux 5 scénarios. Le lot `test2` reprend le bruit de `test`, et `test3` n'a pas de bruit. Au total, il y a 279 événements uniques.

| Lot | Attaques réelles | Attaques écrites | Pièges réels | Pièges écrits | Bruit réel |
|---|---|---|---|---|---|
| dev | 5 | 15 | 0 | 20 | 10 |
| test | 7 | 13 | 0 | 20 | 10 |
| test2 | 3 | 37 | 3 | 37 | repris de test |
| test3 | 0 | 49 | 0 | 50 | aucun |

Le lot `dev` sert à écrire et à corriger les règles. Le lot `test` a servi une fois, pour noter la version 1. Ses erreurs ont ensuite guidé la version 2, donc il ne pouvait plus la juger. Le lot `test2` a été écrit pour cela, sans tenir compte du code ni des règles. Un second étiquetage, fait sans la réponse, donne 80 accords sur 80, dont 11 cas notés peu sûrs. Pour la version 3, les lots `dev`, `test` et `test2`, déjà utilisés, sont devenus des exemples d'apprentissage. Le lot `test3` a été écrit de la même façon, d'après les scénarios et la fiche de l'entreprise. Le second étiquetage donne 99 étiquettes identiques sur 100, et l'événement en désaccord a été retiré avant la mesure. Les étiquettes se relisent dans `docs/relecture_dev.md`, `docs/relecture_test.md`, `docs/relecture_test2.md` et `docs/relecture_test3.md`.

### Schéma

Un fichier par scénario et par lot, un événement JSON par ligne.

- Champs du log (Sysmon, EventID 1) : `Image`, `CommandLine`, `OriginalFileName`, `ParentImage`, `User`, `IntegrityLevel`.
- Champs d'annotation : `id`, `kind` (`attack`, `hard_negative`, `background`), `label`, `source`, `note`.

### Sources et licences

| Source | Usage | Licence |
|---|---|---|
| [OTRF Security Datasets](https://github.com/OTRF/Security-Datasets) | Attaques et bruit réels | MIT |
| [SigmaHQ](https://github.com/SigmaHQ/sigma), dossier `regression_data` | Attaques réelles des lots test (4) et test2 (3), pièges réels de test2 (3) | Detection Rule License 1.1 |
| SigmaHQ, dossier `rules` | 5 règles de référence et leurs adaptations dans `rules/`, index de recherche | Detection Rule License 1.1 |
| Exemples `synthetic` | Variantes et pièges écrits pour le projet | Projet |

Les versions des deux dépôts sont figées par leur commit dans `sigmaforge/dataset.py`.

### Limites connues

- Le jeu est petit, et 241 événements sur 279 sont écrits pour le projet. Tout le lot `test3` est écrit.
- Dans le lot test, les attaques LSASS et NTDS sont toutes écrites.
- Deux événements SigmaHQ n'ont pas de processus parent.
- Deux pièges dans `dev` et `test` (sauvegarde de ruche et IFM légitimes) ne diffèrent de l'attaque que par le contexte.

`ParentCommandLine` est exclu : dans une trace réelle, ce champ contenait une charge PowerShell encodée, que Microsoft Defender supprimait. `CurrentDirectory` est exclu aussi, car seuls les vrais événements le remplissaient.
