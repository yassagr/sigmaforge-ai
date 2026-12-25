# Critères en plus du F1

Le F1 sur des exemples cachés dit si une règle Sigma détecte bien les attaques. Il ne dit ni combien de temps la génération a pris, ni combien d'appels au modèle elle a demandés, ni si les réponses du modèle étaient utilisables. Ce document ajoute ces critères et cherche la configuration qui donne le meilleur équilibre entre qualité et coût.

## Méthode

Tout est calculé à partir des 75 générations déjà enregistrées dans `results/models_v3` (5 sources, 5 scénarios, 3 graines). Aucun nouvel appel au LLM n'a été fait et rien n'a été noté de nouveau.

La qualité est celle de la règle gardée, notée sur les exemples cachés de l'apprentissage. Pour chaque scénario, il y a 8 attaques, leurs 8 copies renommées et 18 événements normaux. Le LLM ne les a jamais vus. Les coûts comptent toutes les générations réellement lancées avant l'arrêt de la sélection, qui garde la meilleure génération et s'arrête à la première règle parfaite.

Le GPU (RTX 4060, 8 Go) ne contient qu'un modèle à la fois. Recharger un modèle prend de 5 à 10 s, 8,4 s en moyenne selon la mesure du 21/12/2026. Ce temps est ajouté au temps de chaque configuration qui change de modèle.

Les 93 configurations testées sont tous les sous-ensembles des 5 sources (ornith adaptation en, ornith RAG fr, ornith adaptation fr, mimo adaptation fr, qwen adaptation fr), avec 1, 2 ou 3 graines.

## Les critères

| Critère | Ce qu'il mesure |
|---|---|
| F1, précision, rappel cachés | La qualité de la règle sur des exemples jamais vus |
| Fausses alertes par règle | Les événements normaux que la règle signale à tort |
| Secondes par règle | Le temps total, rechargements de modèle compris |
| Appels LLM par règle | Le nombre de réponses demandées au LLM avant l'arrêt |
| Réponses valides | La part des réponses du LLM acceptées par pySigma |
| Id SigmaHQ inventés | Les identifiants que le LLM aurait créés |
| Changements de modèle | Le nombre de rechargements sur le GPU |
| Filtres trop larges refusés | Les essais rejetés parce qu'une exception de la règle ne repose que sur un indice |
| Valeurs dans la règle | La taille de la règle, ce qu'un analyste doit relire |

Sur les 75 générations, le LLM n'a inventé aucun id SigmaHQ. Les ids signalés plus tôt par le code étaient de vrais ids, recopiés depuis le champ `related:` de la règle adaptée. Ils ont été vérifiés dans les 4544 ids de SigmaHQ.

## Le meilleur équilibre

La règle de choix a été fixée avant de lire test3 : le meilleur F1 caché à un point près (environ 3 erreurs sur 170 événements), puis le moins de secondes.

| | Méthode principale | Configuration la plus équilibrée |
|---|---|---|
| Sources, 3 graines | ornith adaptation en + ornith RAG fr | ornith adaptation fr + qwen adaptation fr |
| F1 caché | 96,2 % | 96,9 % |
| Précision | 97,4 % | 96,3 % |
| Rappel | 95,0 % | 97,5 % |
| Fausses alertes par règle | 0,4 | 0,6 |
| Secondes par règle | 522 | 490 (avec 3 rechargements) |
| Appels LLM par règle | 28,2 | 25,4 |
| Réponses valides | 90 % | 80 % |
| Refus de filtre trop large par règle | 5,2 | 3,0 |
| Valeurs dans la règle | 22 | 19,6 |

La seconde configuration gagne sur le F1, le rappel, le temps, les appels, les refus de filtre large et la taille de la règle. Elle perd sur la précision cachée et sur les réponses valides, et elle demande deux modèles.

Sur test3, on a seulement lu les notes déjà calculées dans `results/final_test3.json`, pour ces deux configurations. La méthode principale obtient F1 91,8 %, précision 91,8 %, rappel 91,8 % avec 4 fausses alertes. La configuration choisie obtient F1 92,8 %, précision 93,8 %, rappel 91,8 % avec 3 fausses alertes. L'écart est d'une fausse alerte, trop petit pour dire qu'une configuration est meilleure que l'autre.

La méthode principale reste donc le résultat officiel, car elle a été choisie avant la mesure sur test3. La configuration équilibrée est une piste à confirmer.

## Ce que montre le front de Pareto

Le front de Pareto garde les configurations pour lesquelles aucune autre n'a à la fois un meilleur F1 caché et moins de secondes. Voici quelques points.

| Configuration | F1 caché | Secondes par règle |
|---|---|---|
| qwen adaptation, 1 graine | 92,7 % | 79 |
| ornith adaptation en, 1 graine | 94,4 % | 143 |
| qwen adaptation, 3 graines | 95,0 % | 204 |
| ornith adaptation en, 3 graines | 95,6 % | 322 |
| ornith fr + qwen, 3 graines | 96,9 % | 490 |
| ornith RAG fr + ornith adaptation fr, 3 graines | 97,5 % | 544 |

La dernière ligne a le meilleur F1 caché des 93 configurations.

Pour la soutenance, retenir ce compromis : ornith adaptation en avec 1 graine atteint 94,4 % en 143 s. La méthode principale gagne 1,8 point pour 3,6 fois plus de temps. Le réglage par défaut de l'application (2 tours : adaptation en puis RAG fr, graine 1) donne 94,4 % en 210 s. La génération RAG fr ajoutée coûte 67 s et ne rapporte aucun point.

Source par source, sur les générations seules (15 chacune, sans sélection), ornith RAG fr a 100 % de précision sur les exemples vus mais seulement 78 % de rappel et 73 erreurs cachées. qwen est le plus rapide (77 s par règle), mais il écrit le moins de réponses valides parmi les sources d'adaptation en sélection (54 % avec 1 graine). ornith adaptation en a le moins d'erreurs cachées (26) et 12 règles parfaites sur 15.

## Limites

Les exemples cachés servent aussi à choisir la règle gardée. Le F1 caché est donc optimiste, et plus encore pour les configurations qui lancent beaucoup de générations. Les deux configurations comparées en lancent jusqu'à 6. Les données sont synthétiques et les temps ont été mesurés sur un seul PC.

Les tableaux complets sont dans [`criteres_tableaux.md`](criteres_tableaux.md), générés par `python -m sigmaforge.criteres`.
