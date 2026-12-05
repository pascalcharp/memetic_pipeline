# bench_4 : croisement en un point classique sur la suite de blocs (étape 10i)

## 1. Question

Le croisement en un point de manuel, appliqué au génome lu comme une suite de blocs, employé après employé (`t1, b11, b12, b13, b14, t2, b21, …`), que vaut-il ? Demande de Pascal, 2026-12-05 : le rapport doit au moins mentionner le croisement en un point classique.

`one_point` : une coupe `k` tirée uniformément dans `[1, 5E − 1]` ; le premier enfant prend les `k` premières positions du premier parent et le reste du second. Sans appariement.

## 2. Protocole

- Série `bench4_croisement_un_point` : 7 graines (0 à 6), serveur, commit `9856b46`, 400 unités.
- Réglages de `bench4_croisement_temporel` sauf le croisement (population 18, NR = 3, NM = 12, `shift_start`, ALNS à mémoire 0,9, recherche libre).
- Comparée, sur les mêmes graines, aux séries des autres croisements.
- **Prédiction écrite avant la série** (TASKS) : comme `uniform_gene`, médiane d'environ 14, au plus une graine sur 7 à l'optimum. La linéarisation « employé d'abord » regroupe les gènes par employé, alors que le coût lie les employés d'une même période.

## 3. Résultats

Meilleur coût dans le budget (médiane sur les graines 0 à 6) :

| Série | 50 | 100 | 150 | 200 | 300 | 400 | Graines à l'optimum à 400 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `bench4_sans_croisement` | 20 | 17 | 16 | 14 | 12 | 12 | 1 |
| `bench4_croisement_uniforme` (`uniform_gene`) | 17 | 16 | 14 | 14 | 14 | 14 | 1 |
| `bench4_croisement_aligne` (`aligned_uniform`) | 20 | 17 | 15 | 15 | 15 | 15 | 0 |
| `bench4_croisement_lox` | 19 | 16 | 16 | 16 | 16 | 14 | 1 |
| **`bench4_croisement_un_point`** | 26 | 18 | 17 | 16 | 16 | **16** | 1 |
| `bench4_croisement_temporel` | 21 | 17 | 12 | 10 | 10 | 10 | 5 |

Graine par graine, à 400 unités (coûts : 10, 18, 14, 17, 16, 17, 11) :
- contre le croisement temporel : moins bien sur 5 graines, mieux sur aucune (p = 0,063) ;
- contre `uniform_gene` : mieux sur 2, moins bien sur 4 (p = 0,34) ;
- contre la série sans croisement : mieux sur 2, moins bien sur 4 (p = 0,13) ;
- contre LOX : 3 et 3 (p = 0,81).

| Enfants de croisement | `uniform_gene` | En un point | Temporel |
|---|---:|---:|---:|
| Distance au parent le plus proche, avant la recherche locale | 0,119 | 0,092 | 0,061 |
| Faisables avant la recherche locale | 18 % | 22 % | 47 % |
| Faisables après | 31 % | 38 % | 78 % |
| Gardés par la sélection | 34 % | 35 % | 49 % |

## 4. Interprétation

Prédiction confirmée : le croisement en un point classique se comporte comme les croisements uniformes, et reste loin derrière le croisement temporel. Ses enfants ne sont pourtant pas plus loin de leurs parents que ceux du croisement temporel (0,092). Ils sont réparés deux fois moins souvent (38 % contre 78 %).

Le croisement temporel et le croisement en un point sont le même opérateur, appliqué à deux linéarisations de la grille « employés × périodes ». Linéarisée « temps d'abord », la coupe sépare le début et la fin de la journée : l'enfant a, à chaque période, la couverture d'un seul parent, sauf près de la coupe. Linéarisée « employé d'abord », la coupe sépare des employés : l'enfant a, à chaque période, une couverture faite en partie de chaque parent, et ses défauts sont dispersés sur toute la journée. Le coût lie les employés d'une même période ; seule la première linéarisation garde ces gènes ensemble. C'est l'argument classique de la théorie des schémas : un croisement en un point n'est bon que si les gènes qui interagissent sont proches dans le chromosome.

Une variante à 9 positions par gène (activité et durée séparées) a été écartée sans série. L'activité n'a pas de règle structurelle, et les jalons ne dépendent que du début et des durées. Elle ne change que la part des coupes qui tombent dans un gène (8/9 au lieu de 4/5).

## 5. Données

7 résultats dans `experiments/results/2026-12-05/` (`bench4_croisement_un_point_s*`), entrées dans l'EXPLOG. Commandes :

    python -m experiments.analysis.analyze_offspring_distances bench4_croisement_uniforme bench4_croisement_un_point bench4_croisement_temporel
    python -m experiments.analysis.analyze_subproblem_sizes bench4_croisement_un_point
