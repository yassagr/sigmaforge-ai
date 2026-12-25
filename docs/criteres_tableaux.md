# Critères en plus du F1

Fichier écrit par `python -m sigmaforge.criteres`, à partir des générations enregistrées dans `results/models_v3`. Qualité : règles gardées, notées sur les exemples cachés de l'apprentissage (8 attaques, leurs 8 copies renommées et 18 événements normaux par scénario). Coûts : toutes les générations lancées avant l'arrêt.

## Chaque génération seule

Moyenne sur les 15 générations (5 scénarios × 3 graines), sans sélection.

| Source | premier essai valide | règle finale valide | règle finale parfaite | rappel | précision | fausses alertes | erreurs sur exemples cachés | essais moyens | secondes par règle | Id absents de SigmaHQ | Essais refusés pour filtre trop large |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ornith adaptation (en) | 15/15 | 15/15 | 12/15 | 100% | 98% | 2 | 26.0 | 6.2 | 126 | 0 | 14 |
| ornith RAG (fr) | 12/15 | 15/15 | 5/15 | 78% | 100% | 0 | 73.0 | 7.7 | 100 | 0 | 15 |
| ornith adaptation (fr) | 15/15 | 15/15 | 8/15 | 98% | 94% | 8 | 36.0 | 5.9 | 121 | 0 | 5 |
| mimo adaptation (fr) | 15/15 | 15/15 | 6/15 | 95% | 89% | 14 | 36.0 | 6 | 121 | 0 | 17 |
| qwen adaptation (fr) | 15/15 | 15/15 | 8/15 | 98% | 87% | 18 | 31.0 | 6.5 | 77 | 0 | 11 |

## Méthode principale et configuration la plus équilibrée

Règle de choix, fixée avant de lire test3 : le meilleur F1 caché à un point près, puis le moins de secondes.

| Configuration | F1 caché | Précision | Rappel | Fausses alertes par règle | Secondes par règle | Appels LLM par règle | Réponses valides | Id inventés par règle | Changements de modèle par règle | Filtres trop larges par règle | Valeurs dans la règle |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ornith adaptation (en) + ornith RAG (fr), 3 graines | 96.2% | 97.4% | 95.0% | 0.4 | 522 | 28.2 | 90% | 0.0 | 0.0 | 5.2 | 22.0 |
| ornith adaptation (fr) + qwen adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 490 | 25.4 | 80% | 0.0 | 3.0 | 3.0 | 19.6 |

Méthode principale sur test3 (notes déjà calculées) : F1 91.8%, précision 91.8%, rappel 91.8%, 4 fausses alertes, règles valides 5/5.

Configuration choisie sur test3 (notes déjà calculées) : F1 92.8%, précision 93.8%, rappel 91.8%, 3 fausses alertes, règles valides 5/5.

## Front de Pareto

Aucune autre configuration n'a à la fois un meilleur F1 caché et moins de secondes.

| Configuration | F1 caché | Précision | Rappel | Fausses alertes par règle | Secondes par règle | Appels LLM par règle | Réponses valides | Id inventés par règle | Changements de modèle par règle | Filtres trop larges par règle | Valeurs dans la règle |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen adaptation (fr), 1 graine | 92.7% | 90.5% | 95.0% | 1.6 | 79 | 5.6 | 54% | 0.0 | 0.0 | 0.2 | 15.2 |
| mimo adaptation (fr), 1 graine | 93.3% | 91.6% | 95.0% | 1.4 | 140 | 5.6 | 86% | 0.0 | 0.0 | 0.6 | 20.2 |
| ornith adaptation (en), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 143 | 5.4 | 96% | 0.0 | 0.0 | 1.6 | 27.0 |
| qwen adaptation (fr), 3 graines | 95.0% | 95.0% | 95.0% | 0.8 | 204 | 15.0 | 60% | 0.0 | 0.0 | 2.2 | 16.2 |
| ornith adaptation (en), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 322 | 13.8 | 91% | 0.0 | 0.0 | 2.6 | 30.0 |
| ornith adaptation (fr) + qwen adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 490 | 25.4 | 80% | 0.0 | 3.0 | 3.0 | 19.6 |
| ornith RAG (fr) + ornith adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 544 | 30.4 | 93% | 0.0 | 0.0 | 3.4 | 19.6 |

## Toutes les configurations (93)

| Configuration | F1 caché | Précision | Rappel | Fausses alertes par règle | Secondes par règle | Appels LLM par règle | Réponses valides | Id inventés par règle | Changements de modèle par règle | Filtres trop larges par règle | Valeurs dans la règle |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ornith RAG (fr) + ornith adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 544 | 30.4 | 93% | 0.0 | 0.0 | 3.4 | 19.6 |
| ornith RAG (fr) + ornith adaptation (fr) + qwen adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 729 | 43.0 | 85% | 0.0 | 3.0 | 5.6 | 19.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 821 | 40.8 | 92% | 0.0 | 0.0 | 6.0 | 19.6 |
| ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 858 | 43.0 | 92% | 0.0 | 3.0 | 6.4 | 19.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + qwen adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 1006 | 53.4 | 85% | 0.0 | 3.0 | 8.2 | 19.6 |
| ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 1033 | 55.6 | 86% | 0.0 | 4.8 | 8.6 | 19.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 1135 | 53.4 | 91% | 0.0 | 3.0 | 9.0 | 19.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 97.5% | 97.5% | 97.5% | 0.4 | 1310 | 66.0 | 86% | 0.0 | 4.8 | 11.2 | 19.6 |
| ornith adaptation (fr) + qwen adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 490 | 25.4 | 80% | 0.0 | 3.0 | 3.0 | 19.6 |
| ornith adaptation (fr) + mimo adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 619 | 25.4 | 93% | 0.0 | 3.0 | 3.8 | 22.6 |
| ornith adaptation (en) + ornith adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 621 | 26.4 | 94% | 0.0 | 0.0 | 3.4 | 27.6 |
| ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 794 | 38.0 | 83% | 0.0 | 4.8 | 6.0 | 19.6 |
| ornith adaptation (en) + ornith adaptation (fr) + qwen adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 806 | 39.0 | 84% | 0.0 | 3.0 | 5.6 | 27.6 |
| ornith adaptation (en) + ornith adaptation (fr) + mimo adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 935 | 39.0 | 92% | 0.0 | 3.0 | 6.4 | 27.6 |
| ornith adaptation (en) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 96.9% | 96.3% | 97.5% | 0.6 | 1110 | 51.6 | 85% | 0.0 | 4.8 | 8.6 | 27.6 |
| ornith adaptation (en) + ornith RAG (fr), 3 graines | 96.2% | 97.4% | 95.0% | 0.4 | 522 | 28.2 | 90% | 0.0 | 0.0 | 5.2 | 22.0 |
| ornith RAG (fr) + mimo adaptation (fr), 3 graines | 96.2% | 97.4% | 95.0% | 0.4 | 629 | 33.4 | 90% | 0.0 | 3.8 | 5.8 | 22.2 |
| ornith adaptation (en) + ornith RAG (fr) + qwen adaptation (fr), 3 graines | 96.2% | 97.4% | 95.0% | 0.4 | 707 | 40.8 | 82% | 0.0 | 3.0 | 7.4 | 22.0 |
| ornith RAG (fr) + mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 96.2% | 97.4% | 95.0% | 0.4 | 831 | 47.4 | 82% | 0.0 | 5.8 | 8.0 | 22.2 |
| ornith adaptation (en) + ornith RAG (fr) + mimo adaptation (fr), 3 graines | 96.2% | 97.4% | 95.0% | 0.4 | 836 | 40.8 | 90% | 0.0 | 3.0 | 8.2 | 20.6 |
| ornith adaptation (en) + ornith RAG (fr) + mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 96.2% | 97.4% | 95.0% | 0.4 | 1011 | 53.4 | 84% | 0.0 | 4.8 | 10.4 | 20.6 |
| ornith adaptation (en), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 322 | 13.8 | 91% | 0.0 | 0.0 | 2.6 | 30.0 |
| ornith adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 326 | 17.0 | 80% | 0.0 | 1.8 | 1.4 | 17.6 |
| mimo adaptation (fr), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 340 | 14.2 | 89% | 0.0 | 0.0 | 3.0 | 25.2 |
| ornith RAG (fr) + ornith adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 380 | 21.4 | 97% | 0.0 | 0.0 | 2.8 | 18.8 |
| ornith adaptation (fr) + mimo adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 415 | 17.0 | 93% | 0.0 | 1.8 | 2.2 | 20.6 |
| ornith adaptation (en) + ornith adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 430 | 18.0 | 94% | 0.0 | 0.0 | 2.8 | 25.6 |
| ornith RAG (fr) + qwen adaptation (fr), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 493 | 34.2 | 78% | 0.0 | 3.8 | 5.0 | 16.2 |
| ornith RAG (fr) + ornith adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 498 | 29.8 | 88% | 0.0 | 1.8 | 3.4 | 18.8 |
| ornith adaptation (en) + qwen adaptation (fr), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 507 | 26.4 | 78% | 0.0 | 3.0 | 4.8 | 30.0 |
| ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 528 | 25.4 | 83% | 0.0 | 3.0 | 2.8 | 17.6 |
| ornith adaptation (en) + ornith adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 548 | 26.4 | 85% | 0.0 | 1.8 | 3.4 | 25.6 |
| mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 553 | 28.2 | 75% | 0.0 | 3.4 | 5.2 | 22.2 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 564 | 27.6 | 96% | 0.0 | 0.0 | 4.8 | 25.6 |
| ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 587 | 29.8 | 95% | 0.0 | 1.8 | 4.2 | 18.8 |
| ornith adaptation (en) + mimo adaptation (fr), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 636 | 26.4 | 90% | 0.0 | 3.0 | 5.6 | 28.6 |
| ornith adaptation (en) + ornith adaptation (fr) + mimo adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 637 | 26.4 | 93% | 0.0 | 1.8 | 4.2 | 25.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 682 | 36.0 | 88% | 0.0 | 1.8 | 5.4 | 25.6 |
| ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 700 | 38.2 | 88% | 0.0 | 3.0 | 4.8 | 18.8 |
| ornith adaptation (en) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 750 | 34.8 | 86% | 0.0 | 3.0 | 4.8 | 25.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 771 | 36.0 | 94% | 0.0 | 1.8 | 6.2 | 25.6 |
| ornith adaptation (en) + mimo adaptation (fr) + qwen adaptation (fr), 3 graines | 95.6% | 96.2% | 95.0% | 0.6 | 810 | 39.0 | 82% | 0.0 | 4.8 | 7.8 | 28.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 95.6% | 96.2% | 95.0% | 0.6 | 883 | 44.4 | 89% | 0.0 | 3.0 | 6.8 | 25.6 |
| qwen adaptation (fr), 3 graines | 95.0% | 95.0% | 95.0% | 0.8 | 204 | 15.0 | 60% | 0.0 | 0.0 | 2.2 | 16.2 |
| ornith adaptation (en), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 228 | 9.6 | 94% | 0.0 | 0.0 | 2.0 | 28.6 |
| ornith adaptation (en) + ornith adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 238 | 9.6 | 98% | 0.0 | 0.0 | 1.8 | 26.8 |
| ornith adaptation (en) + ornith adaptation (fr) + qwen adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 298 | 13.8 | 86% | 0.0 | 0.6 | 2.0 | 26.8 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 305 | 14.4 | 97% | 0.0 | 0.0 | 2.8 | 26.8 |
| ornith adaptation (en) + ornith adaptation (fr) + mimo adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 338 | 13.8 | 94% | 0.0 | 0.6 | 2.4 | 26.8 |
| ornith adaptation (en) + qwen adaptation (fr), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 346 | 18.0 | 80% | 0.0 | 1.8 | 2.6 | 28.6 |
| ornith adaptation (en) + ornith RAG (fr), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 361 | 19.2 | 96% | 0.0 | 0.0 | 4.0 | 28.6 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + qwen adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 365 | 18.6 | 88% | 0.0 | 0.6 | 3.0 | 26.8 |
| ornith adaptation (en) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 397 | 18.0 | 86% | 0.0 | 1.2 | 2.6 | 26.8 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 405 | 18.6 | 95% | 0.0 | 0.6 | 3.4 | 26.8 |
| ornith adaptation (en) + mimo adaptation (fr), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 435 | 18.0 | 92% | 0.0 | 1.8 | 3.4 | 27.2 |
| ornith adaptation (en) + ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 95.0% | 95.0% | 95.0% | 0.8 | 464 | 22.8 | 88% | 0.0 | 1.2 | 3.6 | 26.8 |
| ornith adaptation (en) + ornith RAG (fr) + qwen adaptation (fr), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 479 | 27.6 | 86% | 0.0 | 1.8 | 4.6 | 28.6 |
| ornith adaptation (en) + mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 548 | 26.4 | 83% | 0.0 | 3.0 | 4.0 | 27.2 |
| ornith adaptation (en) + ornith RAG (fr) + mimo adaptation (fr), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 568 | 27.6 | 94% | 0.0 | 1.8 | 5.4 | 27.2 |
| ornith adaptation (en) + ornith RAG (fr) + mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 95.0% | 95.0% | 95.0% | 0.8 | 681 | 36.0 | 87% | 0.0 | 3.0 | 6.0 | 27.2 |
| ornith adaptation (en), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 143 | 5.4 | 96% | 0.0 | 0.0 | 1.6 | 27.0 |
| ornith adaptation (en) + qwen adaptation (fr), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 203 | 9.6 | 79% | 0.0 | 0.6 | 1.8 | 27.0 |
| ornith adaptation (en) + ornith RAG (fr), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 210 | 10.2 | 96% | 0.0 | 0.0 | 2.6 | 27.0 |
| mimo adaptation (fr), 2 graines | 94.4% | 93.8% | 95.0% | 1.0 | 243 | 10.0 | 90% | 0.0 | 0.0 | 1.4 | 23.0 |
| ornith adaptation (en) + mimo adaptation (fr), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 243 | 9.6 | 92% | 0.0 | 0.6 | 2.2 | 27.0 |
| ornith adaptation (en) + ornith RAG (fr) + qwen adaptation (fr), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 270 | 14.4 | 85% | 0.0 | 0.6 | 2.8 | 27.0 |
| ornith adaptation (en) + mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 303 | 13.8 | 81% | 0.0 | 1.2 | 2.4 | 27.0 |
| ornith adaptation (en) + ornith RAG (fr) + mimo adaptation (fr), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 310 | 14.4 | 93% | 0.0 | 0.6 | 3.2 | 27.0 |
| ornith adaptation (en) + ornith RAG (fr) + mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 94.4% | 93.8% | 95.0% | 1.0 | 370 | 18.6 | 85% | 0.0 | 1.2 | 3.4 | 27.0 |
| mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 94.4% | 93.8% | 95.0% | 1.0 | 389 | 19.8 | 76% | 0.0 | 2.2 | 2.0 | 20.0 |
| ornith adaptation (fr), 3 graines | 94.3% | 96.1% | 92.5% | 0.6 | 305 | 12.8 | 97% | 0.0 | 0.0 | 0.8 | 19.8 |
| ornith RAG (fr) + ornith adaptation (fr), 1 graine | 94.1% | 98.6% | 90.0% | 0.2 | 206 | 12.4 | 98% | 0.0 | 0.0 | 1.2 | 19.8 |
| ornith RAG (fr) + ornith adaptation (fr) + qwen adaptation (fr), 1 graine | 94.1% | 98.6% | 90.0% | 0.2 | 265 | 16.6 | 88% | 0.0 | 0.6 | 1.4 | 19.8 |
| ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr), 1 graine | 94.1% | 98.6% | 90.0% | 0.2 | 306 | 16.6 | 95% | 0.0 | 0.6 | 1.8 | 19.8 |
| ornith RAG (fr) + ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 94.1% | 98.6% | 90.0% | 0.2 | 365 | 20.8 | 88% | 0.0 | 1.2 | 2.0 | 19.8 |
| ornith RAG (fr) + mimo adaptation (fr), 2 graines | 94.1% | 98.6% | 90.0% | 0.2 | 455 | 24.4 | 95% | 0.0 | 2.6 | 3.6 | 23.2 |
| ornith RAG (fr) + mimo adaptation (fr) + qwen adaptation (fr), 2 graines | 94.1% | 98.6% | 90.0% | 0.2 | 594 | 34.2 | 85% | 0.0 | 4.0 | 4.2 | 23.2 |
| qwen adaptation (fr), 2 graines | 93.8% | 92.7% | 95.0% | 1.2 | 147 | 10.8 | 59% | 0.0 | 0.0 | 0.6 | 16.0 |
| ornith adaptation (fr) + qwen adaptation (fr), 1 graine | 93.8% | 92.7% | 95.0% | 1.2 | 160 | 8.6 | 79% | 0.0 | 0.6 | 0.4 | 16.4 |
| ornith adaptation (fr) + mimo adaptation (fr), 1 graine | 93.8% | 92.7% | 95.0% | 1.2 | 201 | 8.6 | 93% | 0.0 | 0.6 | 0.8 | 19.4 |
| ornith adaptation (fr) + mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 93.8% | 92.7% | 95.0% | 1.2 | 260 | 12.8 | 81% | 0.0 | 1.2 | 1.0 | 16.4 |
| ornith RAG (fr) + mimo adaptation (fr), 1 graine | 93.5% | 97.3% | 90.0% | 0.4 | 253 | 13.6 | 93% | 0.0 | 1.0 | 1.6 | 20.6 |
| ornith RAG (fr) + mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 93.5% | 97.3% | 90.0% | 0.4 | 339 | 19.2 | 81% | 0.0 | 1.8 | 1.8 | 20.6 |
| ornith RAG (fr) + qwen adaptation (fr), 2 graines | 93.5% | 97.3% | 90.0% | 0.4 | 359 | 25.2 | 82% | 0.0 | 2.6 | 2.8 | 19.0 |
| mimo adaptation (fr), 1 graine | 93.3% | 91.6% | 95.0% | 1.4 | 140 | 5.6 | 86% | 0.0 | 0.0 | 0.6 | 20.2 |
| mimo adaptation (fr) + qwen adaptation (fr), 1 graine | 93.3% | 91.6% | 95.0% | 1.4 | 226 | 11.2 | 70% | 0.0 | 0.8 | 0.8 | 17.2 |
| ornith RAG (fr) + qwen adaptation (fr), 1 graine | 92.9% | 96.0% | 90.0% | 0.6 | 193 | 13.6 | 79% | 0.0 | 1.0 | 1.2 | 18.6 |
| ornith adaptation (fr), 2 graines | 92.9% | 96.0% | 90.0% | 0.6 | 208 | 8.6 | 95% | 0.0 | 0.0 | 0.8 | 19.6 |
| qwen adaptation (fr), 1 graine | 92.7% | 90.5% | 95.0% | 1.6 | 79 | 5.6 | 54% | 0.0 | 0.0 | 0.2 | 15.2 |
| ornith adaptation (fr), 1 graine | 91.1% | 92.3% | 90.0% | 1.2 | 101 | 4.4 | 100% | 0.0 | 0.0 | 0.2 | 15.6 |
| ornith RAG (fr), 3 graines | 90.4% | 100.0% | 82.5% | 0.0 | 301 | 23.0 | 91% | 0.0 | 0.0 | 3.0 | 15.0 |
| ornith RAG (fr), 2 graines | 87.5% | 98.4% | 78.8% | 0.2 | 208 | 16.0 | 99% | 0.0 | 0.0 | 2.2 | 15.2 |
| ornith RAG (fr), 1 graine | 85.1% | 92.6% | 78.8% | 1.0 | 105 | 8.0 | 98% | 0.0 | 0.0 | 1.0 | 18.4 |
