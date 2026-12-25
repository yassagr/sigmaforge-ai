# Baseline adaptée

La baseline est le point de comparaison de l'IA. Pour chaque scénario, on prend une règle officielle SigmaHQ et on l'adapte en regardant seulement le lot `dev`.

- Règles d'origine : `rules/reference/`
- Règles adaptées : `rules/baseline/`

Les deux dossiers contiennent du contenu SigmaHQ, sous Detection Rule License 1.1. Les auteurs d'origine restent cités dans chaque règle.

## Résultats sur le lot dev

Chaque scénario compte 4 attaques et 14 événements normaux.

| Scénario | Règle d'origine | Attaques trouvées avant | Fausses alertes avant | Attaques trouvées après | Fausses alertes après |
|---|---|---|---|---|---|
| `bitsadmin` | File Download Via Bitsadmin | 4 | 1 | 4 | 0 |
| `mshta` | Remotely Hosted HTA File Executed Via Mshta.EXE | 1 | 0 | 4 | 0 |
| LSASS | Process Memory Dump Via Comsvcs.DLL | 4 | 0 | 4 | 0 |
| SAM | Dumping of Sensitive Hives Via Reg.EXE | 4 | 1 | 4 | 0 |
| NTDS | Suspicious Usage Of Active Directory Diagnostic Tool | 4 | 2 | 4 | 0 |

Ces scores parfaits ne prouvent rien : les règles ont été corrigées avec ces mêmes événements. Seul le lot `test` donnera le vrai niveau.

## Changements et raisons

| Scénario | Changement | Raison | Risque accepté |
|---|---|---|---|
| `bitsadmin` | Exclure le serveur `deploy.corp.local`, s'il est la seule source de la commande | C'est une source connue | Si ce serveur est piraté, l'attaque passe |
| `bitsadmin` | Retirer les espaces exigés autour des options | L'outil accepte les guillemets et les tabulations | |
| `mshta` | Ajouter `vbscript:`, `javascript:`, `about:`, les partages réseau et les dossiers `Users`, `ProgramData`, `Temp` | La règle d'origine ne voit que les fichiers venant du web | Un HTA légitime ouvert depuis un de ces endroits déclenche une alerte |
| LSASS | Reconnaître aussi la DLL renommée et les autres numéros équivalents à 24 | Contournements connus de la règle d'origine | Une copie mémoire d'un autre processus déclenche aussi une alerte |
| SAM | Exclure le compte `CORP\svc_backup` quand il passe par `agent.exe` | La commande de sauvegarde est la même que celle de l'attaque | Si l'agent de sauvegarde est détourné, l'attaque passe |
| SAM | Exclure l'export d'une sous-clé de `SYSTEM` | Usage courant en administration | |
| NTDS | Exclure une seule copie, vers un sous-dossier direct de `D:\IFM\` | Les administrateurs y préparent les contrôleurs | Un administrateur compromis peut y écrire |
| NTDS | Exclure la lecture seule de la base | Aucune copie n'est faite | |

Pour `mshta`, la règle « Wscript Shell Run In CommandLine » trouvait 2 attaques au lieu de 1. Elle n'a pas été retenue, car elle ne vérifie pas que le programme est `mshta.exe`.

## Méthode d'adaptation

1. Une première version a été écrite avec la connaissance d'une partie des lots dev et test.
2. Les 5 règles ont ensuite été contrôlées sans accès au lot test.
3. Ses corrections ont été adoptées en bloc, sans tri, pour que la connaissance du lot test n'influence pas le choix.

La première version avait 100 % sur dev et contenait pourtant deux erreurs. Pour `bitsadmin` et NTDS, il suffisait d'ajouter le nom du serveur ou du dossier autorisé dans la commande pour devenir invisible. NTDS exigeait aussi `ifm`, alors que la base se copie par d'autres fonctions. Cinq tests dans `tests/test_baseline.py` gardent la trace de ces contournements.

Les règles sont maintenant figées. Elles ne changeront plus avant l'évaluation finale.

## Contournements restants

- Guillemets placés au milieu d'un mot de la commande.
- `bitsadmin` : adresses lues dans un fichier texte (`/addfileset`).
- `mshta` : chemin relatif, clé USB ou image ISO.
- `ntdsutil` : mode interactif, car les ordres tapés ensuite ne sont pas dans la commande.

`ntdsutil` est absent du PC de test. Ses abréviations viennent des connaissances du modèle et n'ont pas été essayées.

## Version 3 de la baseline

Pour la mesure sur `test3`, le LLM reçoit une fiche de l'entreprise (`data/entreprise.md`) et tous les anciens exemples. La baseline a reçu les mêmes informations, sinon la comparaison serait faussée. Les nouvelles règles sont dans `rules/baseline_v3/`. Les anciennes restent dans `rules/baseline/` et sont notées aussi.

| Scénario | Changement |
|---|---|
| `bitsadmin` | Exclure les serveurs internes et les fournisseurs de la fiche, et les envois vers un serveur interne |
| `mshta` | Exclure les pages des serveurs internes, celles lancées par l'outil de déploiement, et un simple message affiché par le support |
| NTDS | Exclure l'analyse sémantique, les copies IFM vers `E:\IFM\`, la copie du compte de sauvegarde et la liste des instantanés |
| LSASS, SAM | Aucun |

Ces règles ne font aucune erreur sur les 80 attaques et les 80 usages normaux d'apprentissage. Elles ont été écrites avec ces mêmes exemples, donc ce score ne dit rien de leur vrai niveau.
