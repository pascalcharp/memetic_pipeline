# bench_4 : croisement LOX transposé aux employés (étape 10i)

## 1. Question

LOX (*linear order crossover*, Falkenauer et Bouffouix, 1991), transposé aux employés (`linear_order`) : un segment du premier parent reste en place, et le reste vient du second parent, dans son ordre, en sautant les quarts appariés au segment (algorithme hongrois). Fait-il mieux que les croisements déjà essayés ?

Demande de Pascal, 2026-12-04, avec la transposition sur les employés.

Prédiction : à la position des employés près, sans effet sur l'horaire (D3), chaque enfant est celui du croisement uniforme apparié (`aligned_uniform`) avec pour masque les employés du segment. Seule la loi du masque diffère. LOX devrait donc faire comme `aligned_uniform`, qui perd contre la série sans croisement.

## 2. Protocole

Série courte `bench4_croisement_lox` : 7 graines (0 à 6), serveur, commit `25904e3`. Réglages de `bench4_croisement_temporel` sauf le croisement (400 unités, plafond 600 générations, ALNS à mémoire 0,9). Elle est comparée aux graines 0 à 6 des séries de même protocole.

## 3. Résultats

Meilleur coût dans le budget (médiane sur les graines 0 à 6) :

| Série | 50 | 100 | 150 | 200 | 300 | 400 | Graines à l'optimum à 400 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `bench4_sans_croisement` | 20 | 17 | 16 | 14 | 12 | 12 | 1 |
| `bench4_croisement_aligne` (`aligned_uniform`) | 20 | 17 | 15 | 15 | 15 | 15 | 0 |
| `bench4_croisement_uniforme` (`uniform_gene`) | 17 | 16 | 14 | 14 | 14 | 14 | 1 |
| **`bench4_croisement_lox`** | 19 | 16 | 16 | 16 | 16 | **14** | 1 |
| `bench4_croisement_temporel` | 21 | 17 | 12 | 10 | 10 | 10 | 5 |

Graine par graine, à 400 unités (coûts de LOX : 13, 16, 14, 18, 10, 11, 17) :
- contre `aligned_uniform` : LOX fait mieux sur 4 graines, moins bien sur 3 (p = 0,48) ;
- contre la série sans croisement : mieux sur 2, moins bien sur 5 (p = 0,48) ;
- contre le croisement temporel : mieux sur 1, moins bien sur 5 (p = 0,22).

Ses enfants ressemblent à ceux d'`aligned_uniform` :

| | `aligned_uniform` | LOX |
|---|---:|---:|
| Distance au parent le plus proche, avant la recherche locale | 0,102 | 0,077 |
| Faisables avant la recherche locale | 18 % | 20 % |
| Faisables après | 32 % | 37 % |
| Gardés par la sélection | 35 % | 39 % |

## 4. Interprétation

Prédiction confirmée. LOX sur les employés est le croisement uniforme apparié avec un masque contigu, et il en a les résultats : médiane 14 à 400 unités, une graine sur 7 à l'optimum, aucune différence avec `aligned_uniform` ni avec la série sans croisement sur 7 graines. Son masque, un segment, garde un peu plus de quarts d'un même parent (enfants plus proches, 0,077 contre 0,102), sans effet mesurable.

Comme pour les autres croisements par employés, l'enfant mélange des quarts entiers. Ses défauts de couverture sont dispersés dans toute la journée, et il ne donne pas à la recherche locale le grand sous-problème localisé du croisement temporel. Pour le rapport, LOX s'ajoute aux contre-exemples de la thèse : un croisement qui ne casse pas localement n'apporte rien sur bench_4.

Série courte (7 graines) : elle suffit à montrer que LOX ne rivalise pas avec le croisement temporel, pas à le départager des croisements uniformes.

## 5. Données

7 résultats dans `experiments/results/2026-12-04/` (`bench4_croisement_lox_s*`), entrées dans l'EXPLOG. Commande des distances :

    python -m experiments.analysis.analyze_offspring_distances bench4_croisement_aligne bench4_croisement_lox
