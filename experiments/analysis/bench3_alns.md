# ALNS sur bench_3 (étape 10k, stratégie hybride, étape 3)

**Question.** Le choix adaptatif des voisinages (`adaptive`, `src/memetic/adaptive.py`) fait-il mieux que la fenêtre temporelle seule (`bench3_fenetre_k24`, `bench3_fenetre.md`) sur bench_3, à effort égal ?

**Séries** : 21 graines chacune, recherche libre, configuration économique de Mély, arrêt à 330 unités de temps déterministe cumulé.

| Série | Réparation | Amélioration | Plafond |
|---|---|---|---|
| `bench3_fenetre_k24` (base) | 1 employé entier | fenêtre d'au plus 24 variables | 200 générations |
| `bench3_alns` | adaptative : fenêtres ciblées de cibles 8 et 16, 1 employé entier | adaptative : fenêtres de cibles 16 et 24 | 400 générations |

ALNS : plancher de probabilité 0,2, réaction 0,3, récompense = gain par unité d'effort, normalisée par le meilleur voisinage du contexte, poids mis à jour entre les générations.

**Conditions**
- Serveur `xavier-l.dev`, même image Docker (Python 3.13.18, MiniZinc 2.10.0), copies propres. Base au commit `d437c39`, ALNS au commit `2b1839d`, le 1ᵉʳ décembre 2026.
- Aucune exécution n'atteint son plafond de générations : l'arrêt vient du budget d'effort dans les deux séries.
- **Optimum prouvé** : 16.

**Outils**
- `python -m experiments.analysis.compare_at_budget bench3_fenetre_k24 bench3_alns --budgets 50 100 200 330` ;
- `python -m experiments.analysis.analyze_subproblem_sizes bench3_alns` ;
- les poids et les totaux par voisinage : clé `adaptive_weights` des résultats, agrégée à la main (script dans la section « Reproduire »).

## Conclusions

1. **L'ALNS converge environ 2,5 fois plus vite, pour le même coût final.**

   | Budget | `fenetre_k24` : médiane (min–max) | `bench3_alns` : médiane (min–max) | ALNS meilleur / égal / pire | Wilcoxon |
   |---:|---|---|---|---|
   | 50 | 22 (18–infaisable) | **17** (16–20) | 21 / 0 / 0 | p = 9,5·10⁻⁷ |
   | 100 | 18 (16–20) | **17** (16–18) | 12 / 8 / 1 | p = 0,0017 |
   | 200 | 17 (16–18) | 17 (16–18) | 6 / 11 / 4 | p = 0,75 |
   | 330 | 17 (16–17) | 17 (16–18) | 5 / 11 / 5 | p = 1 |

   Effort médian pour atteindre un coût (les 21 graines l'atteignent dans les deux séries) :

   | Coût visé | `fenetre_k24` | `bench3_alns` |
   |---:|---:|---:|
   | 30 | 39 | **13** |
   | 25 | 41 | **17** |
   | 20 | 59 | **23** |

   - À 50 unités, l'ALNS est déjà à 17 en médiane, le coût final de la fenêtre seule.
   - À 330 unités, **5 graines atteignent l'optimum** (graines 5, 11, 12, 13 et 16), contre 4 pour la fenêtre (4, 7, 14 et 17). Mais l'ALNS a aussi une graine à 18. Les deux séries plafonnent à 16–17 : le reste du budget ne sert presque plus.

2. **Le gain vient de la réparation.** Les fenêtres ciblées de cible 8 réparent pour 0,014 unité par appel, contre 0,16 pour 1 employé entier, si bien que l'ALNS fait **171 générations** médianes dans le budget, contre 75 pour la fenêtre seule.

   | Voisinage | Contexte | Appels | Effort par appel | Part de l'effort | Gain par unité d'effort | Probabilité finale (médiane) |
   |---|---|---:|---:|---:|---:|---:|
   | `repair_window_8` | réparation | 36 128 | 0,014 | 7 % | 4,8·10⁸ | 0,59 |
   | `repair_window_16` | réparation | 14 670 | 0,071 | 15 % | 1,3·10⁸ | 0,24 |
   | `repair_employees_1` | réparation | 8 960 | 0,160 | 21 % | 6,3·10⁷ | 0,15 |
   | `improve_window_16` | amélioration | 5 175 | 0,055 | 4 % | 24 | 0,45 |
   | `improve_window_24` | amélioration | 6 521 | 0,568 | **53 %** | 4,1 | 0,55 |

   (Effort total : 6 965 unités, soit 21 × 331. En réparation, le gain se compte surtout en cellules couvertes, à 10⁶ chacune.)

   En réparation, les poids suivent bien l'efficacité : la cible 8 domine, et le plancher garde les deux autres dans le jeu, comme prévu.

3. **En amélioration, l'apprentissage se trompe : la fenêtre de 24 garde la plus grande probabilité, alors qu'elle rapporte 6 fois moins par unité d'effort.** Elle consomme à elle seule la moitié de l'effort de la série.
   - Par appel, la fenêtre de 24 gagne un peu plus (2,9 contre 1,7 en moyenne), mais elle coûte 10 fois plus cher (0,57 unité contre 0,055).
   - **Cause : la récompense est normalisée génération par génération, et les appels d'amélioration y sont rares** (2 par génération en médiane ; aucun dans 1 091 générations sur 3 709). Dans une génération, le voisinage qui a gagné quelque chose reçoit la récompense maximale 1, et celui qui n'a rien gagné reçoit 0, quel que soit l'effort. La fenêtre de 24, qui améliore plus souvent, « gagne » sa génération 815 fois, contre 730 pour la fenêtre de 16. La récompense mesure donc qui a amélioré dans la génération, pas le gain par unité d'effort sur la durée.

   | Génération (au moins un appel d'amélioration) | Nombre |
   |---|---:|
   | les deux appelés, aucun gain | 477 |
   | 16 sans gain, 24 gagne | 437 |
   | 24 seul appelé, et gagne | 378 |
   | les deux gagnent | 361 |
   | 24 seul appelé, sans gain | 322 |
   | 16 seul appelé, sans gain | 274 |
   | 16 gagne, 24 sans gain | 189 |
   | 16 seul appelé, et gagne | 180 |

4. **La division du travail change par rapport à la fenêtre seule** (`analyze_subproblem_sizes`) : les libérations partielles (fenêtres ciblées et fenêtres d'amélioration) font 87 % des appels et 79 % de l'effort, contre 17 % et 42 % dans `bench3_fenetre_k24`. Les fenêtres ciblées libèrent surtout 6 à 8 variables (cible 8) et 14 à 16 variables (cible 16).

## Pistes

- **Corriger la récompense d'amélioration** : accumuler le gain et l'effort de chaque voisinage sur plusieurs générations (par exemple une moyenne exponentielle de chacun, puis leur rapport), plutôt que normaliser chaque génération. Si les poids suivaient le gain par unité d'effort, la fenêtre de 16 prendrait une bonne partie de l'effort de la fenêtre de 24 : jusqu'à la moitié du budget serait libérée. Ça ne changera sans doute pas le coût final sur bench_3, qui plafonne, mais ça compte sur bench_4 et bench_5, où les trajectoires descendent encore à la fin.
- Sur bench_3, la marge restante est faible : 16 ou 17 partout. La série ALNS utile est sur bench_4 (contre `bench4_fenetre_k24`) et sur bench_5 (contre `bench5_fenetre_k24_r1`), voir `bench45_fenetre.md`.

## Limites

- La base et l'ALNS n'ont pas le même plafond de générations (200 et 400), mais aucune exécution n'atteint le sien.
- Les deux séries ont été produites à deux commits différents ; le code de `time_window` utilisé par la base n'a pas changé entre les deux (valeurs par défaut conservées, trajectoire de `bench3_fenetre_k24` s00 vérifiée identique à l'étape 1 de l'hybride).
- Le gain par unité d'effort du tableau est un rapport de sommes sur toute la série. L'ALNS, lui, normalise génération par génération : c'est précisément l'écart décrit au point 3.

## Reproduire

Agrégation des poids (clé `adaptive_weights`, un enregistrement par génération, avec les totaux de la génération) :

```python
import glob, json
from collections import defaultdict

totals = defaultdict(lambda: [0, 0.0, 0.0])  # appels, gain, effort
for path in sorted(glob.glob("experiments/results/2026-12-01/bench3_alns_s*.json")):
    for record in json.load(open(path))["adaptive_weights"]:
        for name, operator in record["operators"].items():
            totals[name][0] += operator["calls"]
            totals[name][1] += operator["gain"]
            totals[name][2] += operator["effort"]
```

## Tableaux

### Par graine

| Graine | `fenetre_k24` / ALNS à 50 | à 100 | à 200 | à 330 |
|---:|---|---|---|---|
| 0 | 22 / 20 | 17 / 17 | 17 / 17 | 17 / 17 |
| 1 | 22 / 18 | 17 / 17 | 17 / 17 | 17 / 17 |
| 2 | 22 / 17 | 18 / 17 | 17 / 17 | 17 / 17 |
| 3 | 26 / 18 | 18 / 18 | 17 / 18 | 17 / 18 |
| 4 | 19 / 17 | 16 / 17 | 16 / 17 | 16 / 17 |
| 5 | 32 / 17 | 18 / 16 | 17 / 16 | 17 / 16 |
| 6 | 18 / 17 | 17 / 17 | 17 / 17 | 17 / 17 |
| 7 | 27 / 18 | 19 / 17 | 16 / 17 | 16 / 17 |
| 8 | 32 / 17 | 17 / 17 | 17 / 17 | 17 / 17 |
| 9 | 19 / 17 | 19 / 17 | 17 / 17 | 17 / 17 |
| 10 | 18 / 17 | 17 / 17 | 17 / 17 | 17 / 17 |
| 11 | 22 / 18 | 18 / 17 | 17 / 16 | 17 / 16 |
| 12 | 19 / 17 | 17 / 16 | 17 / 16 | 17 / 16 |
| 13 | 20 / 16 | 17 / 16 | 17 / 16 | 17 / 16 |
| 14 | infaisable / 19 | 20 / 17 | 17 / 17 | 16 / 17 |
| 15 | 21 / 17 | 19 / 17 | 17 / 17 | 17 / 17 |
| 16 | 22 / 18 | 20 / 16 | 17 / 16 | 17 / 16 |
| 17 | 26 / 18 | 17 / 17 | 16 / 17 | 16 / 17 |
| 18 | 37 / 17 | 20 / 17 | 17 / 17 | 17 / 17 |
| 19 | 20 / 17 | 17 / 17 | 17 / 17 | 17 / 17 |
| 20 | 25 / 18 | 18 / 17 | 18 / 17 | 17 / 17 |

### Générations dans le budget (médiane, min–max)

| Budget | `fenetre_k24` | `bench3_alns` |
|---:|---:|---:|
| 50 | 13 (12–15) | 28 (21–37) |
| 100 | 24 (17–29) | 56 (41–66) |
| 200 | 46 (35–52) | 104 (78–143) |
| 330 | 75 (59–85) | 171 (139–219) |

### Probabilité moyenne par phase

| Voisinage | Générations 0 à 19 | 20 à 99 | 100 et plus |
|---|---:|---:|---:|
| `repair_window_8` | 0,57 | 0,62 | 0,61 |
| `repair_window_16` | 0,26 | 0,24 | 0,25 |
| `repair_employees_1` | 0,17 | 0,14 | 0,14 |
| `improve_window_16` | 0,52 | 0,42 | 0,44 |
| `improve_window_24` | 0,48 | 0,58 | 0,56 |
