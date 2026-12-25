# Analyse des résultats

Ce document a trois parties : la version 1, mesurée sur le lot `test`, la version 2, mesurée sur le lot neuf `test2`, et la version 3, mesurée sur le lot neuf `test3`. Les scores de deux lots différents ne se comparent pas. Chaque lot note donc aussi les versions précédentes.

# Version 1

Les tableaux complets sont dans `docs/resultats.md`. Le lot test a servi une seule fois, après le gel du prompt, de la baseline et du modèle.

## Réponse à la question du projet

La baseline adaptée gagne : F1 de 91 %, contre 84 % pour la règle SigmaHQ brute, 63 % pour le LLM seul et 60 % pour le LLM avec RAG. Avec ce modèle local et ces données, le LLM ne remplace pas une règle adaptée. Il donne un brouillon que le moteur corrige en partie et qu'un humain doit finir.

## Ce que la boucle de correction apporte

| | Rappel au premier essai | Rappel après correction | Règles valides |
|---|---|---|---|
| LLM seul | 23 % | 50 % | de 5/15 à 11/15 |
| LLM + RAG | 13 % | 50 % | de 10/15 à 15/15 |

Sur dev, avec RAG, aucune règle n'était parfaite au premier essai. 13 sur 15 se sont améliorées en 3 essais au plus, et 5 sont devenues parfaites. Les 5 règles refusées au départ sont toutes devenues valides. Sans RAG, 6 règles sur les 11 imparfaites se sont améliorées, dont 4 jusqu'au score parfait.

C'est le retour précis du moteur qui fait la plus grosse différence dans ce projet.

## Ce que le RAG apporte

Avec RAG, toutes les règles finales sont valides (15/15 contre 11/15). Le rappel sur le test est le même (50 %), et la précision baisse de 86 % à 75 %. Les règles proches enseignent donc la syntaxe, sans rendre la détection meilleure.

Une raison possible, non vérifiée : les vraies réponses sont cachées pendant l'évaluation. Nous pensions aussi que nos descriptions françaises gênaient la recherche dans des règles anglaises. Un essai avec des requêtes en anglais ne l'a pas confirmé : deux scénarios baissent, un monte, deux ne changent pas. Pour `bitsadmin`, aucune des 5 règles données ne porte sur la même technique, et le rappel avec RAG n'est que de 17 %.

## Pourquoi le LLM rate des attaques

**L'outil renommé.** Quatre attaques du lot test utilisent une copie renommée, par exemple `r.exe` à la place de `reg.exe`. Aucune règle finale du LLM ne vérifie `OriginalFileName`, le nom d'origine du programme, alors que ce champ figure dans les logs fournis. Ces 4 attaques sur 20 sont ratées à chaque passage. Les règles SigmaHQ et la baseline regardent ce champ et les trouvent. Le lot dev ne contenait aucun outil renommé : le LLM n'a donc reçu aucun retour sur cet oubli.

**Le surapprentissage.** Une règle `mshta`, parfaite sur dev après 3 essais, exclut le dossier `Startup`. Or une attaque réelle du test lance un fichier placé dans ce dossier. Elle contient 13 exclusions, dont plusieurs dossiers que les attaquants utilisent.

**Les règles refusées.** Sans RAG, 4 règles sur 15 restent invalides. Elles comptent comme 16 attaques ratées sur les 60 mesurées.

## Pourquoi la baseline se trompe encore

Elle trouve les 20 attaques, avec 4 fausses alertes : une analyse sémantique de la base NTDS, une copie IFM légitime vers `E:\IFM\`, un envoi de fichier par `bitsadmin` et un HTA de déploiement sur un partage interne. Dans les quatre cas, seule une connaissance du réseau de l'entreprise permettrait de trancher. La baseline ne connaissait que les usages normaux du lot dev.

## Limites

- 5 scénarios et 20 attaques de test. Un événement change le rappel d'une règle de 25 points, et le rappel du LLM avec RAG varie de 40 % à 60 % selon la graine.
- 13 attaques de test sur 20 sont écrites pour le projet.
- Les étiquettes et la baseline n'ont pas été validées par un expert de la détection.
- L'assistant qui a écrit les premières règles de la baseline avait aussi écrit une partie du lot test. La relecture à l'aveugle réduit ce biais, sans le supprimer.
- Un seul modèle a été évalué sur le test.
- Les logs sont des créations de processus seulement.

# Version 2

## Pourquoi le score était faible

| Cause trouvée dans les essais de la version 1 | Changement |
|---|---|
| Le LLM ne savait jamais qu'un outil renommé lui échappait | Le moteur rejoue chaque attaque de dev avec l'outil renommé et signale les échecs |
| À score égal, la correction repartait du même essai avec la même graine et rendait la même réponse | Elle repart du dernier essai, avec une graine différente à chaque appel |
| Des réponses correctes étaient refusées pour un détail de format | Le programme répare les deux-points dans un titre, un niveau inconnu et les réponses à plusieurs règles |
| Le retour sur une fausse alerte ne disait pas quoi changer | Il montre ce qui distingue la fausse alerte des attaques, et les filtres inutiles |
| Le LLM réécrivait tout depuis zéro alors qu'une règle proche existait | Le mode adaptation part de la meilleure règle trouvée |
| Trois essais ne suffisaient pas toujours | Cinq essais, puis choix de la meilleure règle entre plusieurs générations |

Tous ces réglages ont été faits sur `dev`. Le code a été figé avant la mesure.

## Résultats sur test2

| Approche | Règles valides | Précision | Rappel | F1 |
|---|---|---|---|---|
| Règle SigmaHQ | 5/5 | 80 % | 88 % | 83 % |
| Baseline adaptée | 5/5 | 80 % | 100 % | 89 % |
| V1, LLM seul | 11/15 | 87 % | 66 % | 75 % |
| V1, LLM + RAG | 15/15 | 79 % | 67 % | 72 % |
| V2, LLM seul | 15/15 | 85 % | 76 % | 80 % |
| V2, LLM + RAG | 15/15 | 76 % | 81 % | 78 % |
| V2, adaptation, avant correction par le LLM | 15/15 | 82 % | 82 % | 82 % |
| V2, adaptation | 15/15 | 74 % | 95 % | 83 % |
| V2, sélection (méthode principale, choisie avant la mesure) | 5/5 | 75 % | 95 % | 84 % |

Le rappel du LLM avec RAG passe de 67 % à 95 % et son F1 de 72 % à 84 %. La baseline garde 5 points d'avance.

Une bonne part du gain vient de la règle SigmaHQ de départ. Choisie par le moteur et laissée telle quelle, elle atteint déjà 82 % de F1. La correction par le LLM ajoute 13 points de rappel et en retire 8 à la précision, donc le F1 bouge peu. Le gain de rappel vient de `mshta`, où il passe de 25 % à 88 %.

Pour un SOC, ce choix se discute : moins d'attaques ratées, plus d'alertes à trier.

## Outils renommés

Le lot `test2` ne contient aucun outil renommé. Après la mesure, ses 40 attaques ont été rejouées avec un nom d'outil différent, sans rien changer aux règles.

| Approche | Attaques renommées trouvées |
|---|---|
| Règle SigmaHQ | 88 % |
| Baseline adaptée | 100 % |
| V1, LLM seul | 1 % |
| V1, LLM + RAG | 0 % |
| V2, LLM seul | 76 % |
| V2, LLM + RAG | 81 % |
| V2, sélection | 95 % |

C'est un contrôle fait après coup, avec la même transformation que celle utilisée pour corriger les règles. Il prouve que l'oubli est réparé. Il ne dit rien des autres façons de cacher un outil.

## Ce qui reste faux

La règle `mshta` choisie alerte sur la plupart des usages normaux de `test2`, car elle vise tout fichier `.hta`. Elle n'avait aucune erreur sur `dev` : huit exemples par scénario ne suffisent pas pour apprendre ce qui est normal. Les usages légitimes de `ntdsutil` déclenchent aussi des alertes, et seul le contexte de l'entreprise permettrait de les écarter. Enfin, une attaque `bitsadmin` vers le dossier Téléchargements échappe à toutes les règles produites par le mode adaptation, alors que la baseline la trouve.

## Limites de la version 2

- 37 des 40 attaques de `test2` sont écrites, et aucun expert humain n'a validé les étiquettes.
- Les cinq techniques sont les mêmes que dans `dev`. Le score ne dit pas ce que vaut la méthode sur une autre technique.
- La sélection donne 5 règles, donc une seule règle peut changer le résultat.
- Le mode adaptation dépend de SigmaHQ. Sans règle proche, il reste la génération simple.

## Suite possible

1. Ajouter des usages normaux réels au lot `dev`, surtout pour `mshta` et `ntdsutil`. C'est la piste la plus utile contre les fausses alertes.
2. Comparer la recherche BM25 à des embeddings multilingues.
3. Tester un modèle plus grand sur une autre machine.

# Version 3

## Objectif

La version 2 trouvait 95 % des attaques, mais avec 3,4 fausses alertes par règle, surtout pour `mshta` et `ntdsutil`. La version 3 vise ces fausses alertes.

| Cause | Changement |
|---|---|
| Huit exemples par scénario ne montrent pas ce qui est normal | Les lots `dev`, `test` et `test2` deviennent des exemples d'apprentissage : 16 attaques et 16 usages normaux par scénario |
| Seul le contexte de l'entreprise distingue un usage normal | Une fiche de l'entreprise est donnée au LLM et à la baseline |
| Des filtres trop larges, un attaquant pouvait les imiter | Chaque filtre doit exiger au moins deux indices, sinon le moteur le signale |
| La règle gardée était celle qui collait le mieux aux exemples vus | La moitié des exemples est cachée au LLM, et c'est elle qui décide quelle règle est gardée |
| Le LLM ne voyait pas le point commun de plusieurs fausses alertes | Le moteur calcule ces points communs et dit s'ils vont dans un filtre ou dans la sélection |
| Des filtres écrits mais oubliés dans la condition | Le moteur les signale |

Tous ces réglages ont été faits sur les exemples d'apprentissage. Le lot `test3` n'a été lu qu'une fois, après le gel du code.

## Français ou anglais

Les consignes, la fiche et les scénarios ont été traduits en anglais, sans rien changer d'autre. Sur les exemples cachés, la variante anglaise faisait 26 erreurs contre 36, avec 12 règles parfaites sur 15 contre 8. Elle a donc été choisie comme méthode principale avant la mesure. Sur `test3`, le choix se confirme pour le mode adaptation (F1 de 91 % contre 89 %). Une fois la meilleure génération choisie, les deux langues se valent : 92 % pour l'anglais, 93 % pour le français. Avec 5 règles, un point d'écart ne veut rien dire.

## Résultats sur test3

| Approche | Précision | Rappel | F1 | Fausses alertes par règle |
|---|---|---|---|---|
| Règle SigmaHQ | 78 % | 88 % | 83 % | 2,4 |
| Baseline de la version 1 | 84 % | 100 % | 92 % | 1,8 |
| Baseline adaptée avec la fiche | 94 % | 100 % | 97 % | 0,6 |
| V2, sélection | 74 % | 98 % | 84 % | 3,4 |
| V3, LLM + RAG | 93 % | 76 % | 84 % | 0,5 |
| V3, adaptation, consignes en anglais | 87 % | 96 % | 91 % | 1,5 |
| V3, adaptation avec mimo | 83 % | 93 % | 87 % | 1,9 |
| V3, adaptation avec qwen | 82 % | 96 % | 89 % | 2,0 |
| V3, sélection (méthode principale) | 92 % | 92 % | 92 % | 0,8 |

Le F1 de la méthode principale passe de 84 % à 92 %, et ses fausses alertes sont divisées par quatre. La baseline adaptée garde 5 points d'avance. Elle a reçu la même fiche, et elle aussi progresse : de 92 % à 97 %.

Le premier essai de l'adaptation, c'est-à-dire la règle SigmaHQ choisie par le moteur, donne 83 %. La correction par le LLM ajoute donc 8 points de F1 dans la version 3 avec les consignes anglaises (6 en français), contre 2 dans la version 2.

## Ce qui reste faux

- `ntdsutil` : 2 fausses alertes, les mêmes que la baseline. Aucune des deux règles ne les écarte.
- `bitsadmin` : 2 fausses alertes et 2 attaques ratées. La règle choisie cherche un dossier de destination dans la commande, et une attaque peut s'en passer.
- `mshta` : 2 attaques ratées sur 9.

## Limites de la version 3

- Le lot `test3` est entièrement écrit pour le projet, à partir de la fiche de l'entreprise. Une vraie entreprise aurait des usages que la fiche ne décrit pas.
- Un événement a été retiré du lot avant la mesure, car les deux étiquetages ne concordaient pas.
- La méthode a reçu plus d'aide : 8 essais au lieu de 5, des exemples cachés et une fiche. Une part du gain vient de ces données, pas seulement du LLM.
- Les consignes anglaises ont été testées seulement en mode adaptation et avec ornith. L'interface utilise toujours les consignes françaises.
- Une génération prend environ 2 minutes par règle, contre 40 secondes en version 2.
