# Nombre d'enfants par génération avec le croisement temporel (étape 10i)

## 1. Question

Second levier, indépendant du ratio croisements/mutations (`ratio_temporel.md`) : à part de croisements constante
(un tiers des enfants), produire plus d'enfants par génération pour la même population de 18. Hypothèse de Pascal :
« plus d'enfants, plus de diversité ».

## 2. Protocole

- Séries : `bench4_lambda_temporel_{6_24,12_48}` (400 unités) et `bench5_lambda_temporel_{6_24,12_48}_1000`
  (1 000 unités), 7 graines (0 à 6), serveur, commit `a227ad7`.
- Références, mêmes graines et réglages : `bench4_croisement_temporel` et `bench5_croisement_temporel_1000`
  (NR = 3, NM = 12, 18 enfants par génération).
- 6/24 : 36 enfants par génération ; 12/48 : 72. Sélection (μ + λ) : 18 survivants parmi 54 ou 90 candidats,
  au lieu de 36.
- Comparaison à effort égal (temps déterministe cumulé) ; Wilcoxon apparié exact, bilatéral.
- Effet confondu : la stagnation reste de 10 générations, donc le restart arrive après plus d'effort quand les
  générations sont plus grosses.

## 3. Résultats

### bench_4 (optimum 10), meilleur coût, médiane sur 7 graines

| NR/NM (enfants) | 100 unités | 200 | 300 | 400 | Graines à l'optimum | Générations |
|---|---:|---:|---:|---:|---:|---:|
| 3/12 (18, référence) | **17** | **10** | **10** | **10** | **5/7** | 36 à 66 |
| 6/24 (36) | 27 | 17 | 13 | 10 | 4/7 | 21 à 42 |
| 12/48 (72) | 49 | 19 | 12 | 11 | 2/7 | 8 à 21 |

- 6/24 contre 3/12 : pire sur 6 graines à 100 et à 200 unités (p = 0,031 chaque fois) ; non significatif ensuite.
- 12/48 contre 3/12 : pire sur 7 graines sur 7 à 100 unités (p = 0,016), sur 6 à 200 unités (p = 0,031) ; non
  significatif ensuite, mais pire sur 5 graines sur 6 encore à 400 unités.
- Effort jusqu'à l'optimum : 3/12 l'atteint en 68 à 181 unités ; 6/24 en 230 à 399 ; 12/48 en 280 et 395.

### bench_5 (optimum 267), meilleur coût, médiane sur 7 graines

| NR/NM (enfants) | 250 unités | 500 | 750 | 1 000 | Générations |
|---|---:|---:|---:|---:|---:|
| 3/12 (18, référence) | **278** | **273** | 271 | **270** | 64 à 71 |
| 6/24 (36) | 285 | 274 | 271 | 271 | 27 à 40 |
| 12/48 (72) | 306 | 280 | 275 | 272 | 14 à 19 |

- 6/24 : aucun écart significatif (p de 0,22 à 1,0) ; jamais mieux en médiane.
- 12/48 : pire sur 7 graines sur 7 à 250 et 500 unités (p = 0,016), sur 6 sur 7 à 750 unités (p = 0,047).

### Diversité et restarts (médianes sur les graines, moyennes sur les générations)

| Série | Coûts distincts dans la population | Diversité génotypique | Restarts |
|---|---:|---:|---:|
| bench_4, 3/12 | **8,0** | 0,965 | **3** |
| bench_4, 6/24 | 5,2 | 0,937 | 1 |
| bench_4, 12/48 | 5,7 | 0,964 | 0 |
| bench_5, 3/12 | **8,5** | 0,955 | **3** |
| bench_5, 6/24 | 6,5 | 0,909 | 1 |
| bench_5, 12/48 | 6,1 | 0,937 | 0 |

La diversité génotypique (part des paires de génomes distincts) reste proche de 1 partout et discrimine peu ; le
nombre de coûts distincts, plus parlant, baisse avec le nombre d'enfants.

## 4. Lecture

- **Plus d'enfants par génération ne donne pas plus de diversité, mais moins.** Chaque génération explore plus
  largement, mais la sélection garde 18 survivants parmi 54 ou 90 candidats : la pression de sélection monte, et la
  population se resserre autour des meilleurs (8 coûts distincts sur 18 à la référence, 5 à 6 avec plus d'enfants).
- **Les restarts disparaissent.** À effort égal, les générations plus grosses sont moins nombreuses, et la
  stagnation de 10 générations n'est presque jamais atteinte (3 restarts à la référence, 0 ou 1 ici). Or le rejeu
  du GA seul montre que l'apport de matière neuve après un restart déclenche les progrès du croisement.
- **Moins de générations, donc moins de sélections.** À 12/48, bench_4 ne fait que 8 à 21 générations en
  400 unités.
- **Avec les deux leviers, la référence 3/12 avec 18 enfants reste le meilleur réglage testé.** Le réglage hérité
  de Mély tient donc pour `temporal_cut`, pour des raisons propres à ce croisement : il coûte cher (ratio), et une
  sélection plus sévère ou des restarts plus rares nuisent (nombre d'enfants).

## 5. Données

28 résultats dans `experiments/results/2026-12-06/` (versionnés), entrées dans l'EXPLOG.
