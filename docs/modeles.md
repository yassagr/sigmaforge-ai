# Choix du modèle

Les quatre premières parties décrivent la version 1. Les versions 2 et 3 sont à la fin.

Comparaison faite sur le lot dev, avec RAG, 5 scénarios et 3 passages chacun (15 règles par modèle). PC de test : RTX 4060 portable, 8 Go de mémoire graphique. Tous les modèles ont reçu le même prompt final.

| Modèle | Taille | Premier essai valide | Règle finale valide | Règle parfaite | Rappel | Précision | Fausses alertes | Secondes par règle |
|---|---|---|---|---|---|---|---|---|
| `ornith-1.5:9b` (retenu) | 6,6 Go | 10/15 | 15/15 | 5/15 | 77 % | 88 % | 6 | 27 |
| `qwen2.5-coder:7b` | 4,7 Go | 13/15 | 14/15 | 0/15 | 53 % | 78 % | 9 | 16 |
| `mimo-v2.6:9b` | 6,6 Go | 4/15 | 11/15 | 3/15 | 50 % | 88 % | 4 | 72 |

Une règle refusée compte comme toutes ses attaques ratées. Une règle parfaite trouve les 4 attaques de dev sans fausse alerte.

`ornith-1.5:9b` est retenu : toutes ses règles finales passent le moteur et il trouve le plus d'attaques. `qwen2.5-coder:7b` est le plus rapide, mais aucune de ses règles n'est parfaite. `mimo-v2.6:9b` écrit souvent plusieurs règles au lieu d'une, ce qui cause 17 de ses 20 refus. En gardant seulement la première règle de chaque réponse, son rappel monterait à 72 % et sa précision à 90 %, avec 4 règles parfaites. Il reste derrière `ornith` en rappel, et presque 3 fois plus lent.

## Avec ou sans RAG, sur dev

| `ornith-1.5:9b` | Premier essai valide | Règle finale valide | Règle parfaite | Rappel | Précision |
|---|---|---|---|---|---|
| Avec RAG | 10/15 | 15/15 | 5/15 | 77 % | 88 % |
| Sans RAG | 5/15 | 11/15 | 8/15 | 72 % | 96 % |

Les règles proches aident à respecter la syntaxe. Sur dev, elles ne donnent pas plus de règles parfaites.

## Ce que les pilotes ont changé

Les essais de réglage sont dans `results/pilote/`.

| Pilote | Rappel | Règles valides | Ce qui a été changé ensuite |
|---|---|---|---|
| qwen, prompt 1 | 22 % | 9/15 | Ajout d'un rappel de la logique Sigma et du détail des attaques vues par chaque bloc |
| qwen, prompt 2 | 15 % | 10/15 | Détail par valeur, rappel de la syntaxe de `condition` après un refus |
| ornith, prompt 3 | 53 % | 11/15 | Trois exemples de `condition` valides, et plus de variété à la correction |
| ornith sans RAG, prompt final | 13 % | 2/15 | Voir ci-dessous |

Le dernier pilote donnait un avantage énorme au RAG. La cause était un défaut de notre programme : le format des tags ATT&CK n'était pas expliqué, et seuls les exemples du RAG le montraient. Ces tags viennent maintenant du scénario et sont écrits par le programme. La mesure sans RAG a été refaite. Les mesures avec RAG n'ont pas été relancées, car aucun refus n'y venait des tags.

## Limites

- Le prompt a été réglé avec les erreurs de qwen et d'ornith, jamais avec celles de mimo. Cela peut désavantager mimo.
- 15 règles par modèle, c'est peu. Les écarts entre ornith et mimo sont petits si on corrige le défaut des règles multiples.
- Le premier essai utilise une température de 0,2 et les corrections 0,6.

## Version 2

Mêmes modèles et même PC, avec la méthode décrite dans `docs/analyse.md`. Les 75 règles finales sont valides.

| Modèle et mode, sur dev | Règle parfaite | Rappel | Précision | Secondes par règle |
|---|---|---|---|---|
| `ornith-1.5:9b`, adaptation | 10/15 | 90 % | 95 % | 36 |
| `mimo-v2.6:9b`, adaptation | 11/15 | 97 % | 89 % | 42 |
| `qwen2.5-coder:7b`, adaptation | 8/15 | 85 % | 89 % | 32 |
| `ornith-1.5:9b`, RAG | 7/15 | 85 % | 91 % | 45 |
| `ornith-1.5:9b`, sans RAG | 9/15 | 90 % | 93 % | 33 |

En adaptation sur `test2`, les trois modèles se tiennent : 83 % de F1 pour ornith, 84 % pour mimo et 83 % pour qwen. Ils se distinguent par le type d'erreur. Ornith trouve 95 % des attaques avec plus de fausses alertes, alors que qwen garde presque la règle de départ. Changer de modèle parmi ces trois n'améliore donc pas le score. Ornith reste le modèle par défaut, parce qu'il rate le moins d'attaques.

Un modèle nettement plus grand ne tient pas dans les 8 Go de mémoire graphique ni dans l'espace disque restant. Le mode réflexion d'ornith a aussi été essayé : il a réfléchi pendant 253 secondes, atteint la limite de 6000 tokens et n'a écrit aucune règle. Il reste désactivé.

## Version 3

Sur les exemples d'apprentissage, avec 8 essais au plus. Les erreurs cachées portent sur des exemples que le LLM ne voit pas.

| Modèle et mode | Règle parfaite | Rappel | Précision | Erreurs cachées | Secondes par règle |
|---|---|---|---|---|---|
| `ornith-1.5:9b`, adaptation, consignes en anglais | 12/15 | 100 % | 98 % | 26 | 126 |
| `ornith-1.5:9b`, adaptation | 8/15 | 98 % | 94 % | 36 | 121 |
| `mimo-v2.6:9b`, adaptation | 6/15 | 95 % | 89 % | 36 | 121 |
| `qwen2.5-coder:7b`, adaptation | 8/15 | 98 % | 87 % | 31 | 77 |
| `ornith-1.5:9b`, RAG | 5/15 | 78 % | 100 % | 73 | 100 |

Sur `test3`, en adaptation et en français, ornith obtient 89 % de F1, qwen 89 % et mimo 87 %. Ornith reste le modèle par défaut, car il fait le moins de fausses alertes. Qwen est presque deux fois plus rapide pour un score égal.
