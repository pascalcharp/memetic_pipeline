# Bench_4 - Taille du voisinage et budget deterministe

## Objectif

Evaluer conjointement l'effet de la taille du voisinage et du
budget deterministe de la recherche locale sur la qualite des
solutions et l'effort du solveur.

## Protocole

Quatre configurations sont comparees sur les memes 21 graines
(0 a 20).

Les parametres communs sont :

- Population : 18 individus.
- Nombre de generations : 26.
- Recombinaisons : 3.
- Mutations : 12.
- Stagnation : 10 generations.
- Recherche locale initiale activee.
- Croisement : uniform_gene.
- Mutation : shift_start.
- Tournoi : 2.
- Elite : 1.

| Configuration | Voisinage | Budget deterministe |
|---|---:|---:|
| Economique | 1 | 5 |
| Budget | 1 | 10 |
| Voisinage | 2 | 5 |
| Candidate | 2 | 10 |

Une solution propre est une solution faisable ne contenant
aucune violation quasi dure.

## Resultats finaux

| Configuration | Propres | Minimum | Mediane globale | Moyenne propre | SolveTime moyen (s) |
|---|---:|---:|---:|---:|---:|
| Economique | 20/21 | 26 | 44 | 42.00 | 153.51 |
| Budget | 20/21 | 30 | 43 | 42.60 | 154.45 |
| Voisinage | 21/21 | 22 | 33 | 34.67 | 1868.76 |
| Candidate | 21/21 | 22 | 28 | 28.81 | 2919.19 |

Les moyennes propres excluent les solutions non propres.
Les mesures d'effort incluent toutes les executions.

La graine 9 produit une solution non faisable dans les
configurations economique et budget.

## Comparaisons appariees

Les tests de Wilcoxon sont bilateraux et portent sur les
couts finaux incluant les penalites.

La correction de Holm est appliquee aux six comparaisons
principales de la campagne bench_4.

| Comparaison | Ameliorations | Egalites | Degradations | p brute | p Holm |
|---|---:|---:|---:|---:|---:|
| Economique vers Budget | 2 | 17 | 2 | 0.500000 | 0.500000 |
| Economique vers Voisinage | 17 | 0 | 4 | 0.001652 | 0.006607 |
| Budget vers Candidate | 21 | 0 | 0 | 0.000000954 | 0.000005722 |
| Voisinage vers Candidate | 14 | 2 | 5 | 0.014462 | 0.043385 |

### Effet du budget deterministe

Pour un voisinage de taille 1, augmenter le budget de 5 a 10
ne procure aucun avantage statistiquement demontre.

Dix-sept graines sur 21 produisent exactement le meme cout
final. L'effort moyen reste pratiquement identique.

Pour un voisinage de taille 2, augmenter le budget de 5 a 10
reduit le cout moyen de 34.67 a 28.81, soit environ 16.9 %,
mais augmente le SolveTime moyen de 56.2 %.

La difference reste significative apres correction de Holm.

### Effet de la taille du voisinage

Le voisinage de taille 2 ameliore la qualite finale et la
robustesse des solutions, au prix d'un effort beaucoup
plus important.

Avec un budget deterministe de 10, les 21 graines sont
ameliorees lors du passage du voisinage 1 au voisinage 2.

Sur les 20 paires propres, la reduction moyenne du cout
est de 13.45.

Ces resultats suggerent une interaction entre le budget
deterministe et la taille du voisinage. Aucun test
statistique formel de cette interaction n'a ete effectue.

## Comparaison a effort egal

L'effort est cumule depuis la generation 0.

Pour chaque budget, le meilleur cout observe jusqu'a la
derniere generation terminee dans ce budget est retenu.

Seules les comparaisons disposant de 21 paires observables
et dont les trajectoires couvrent le budget sont analysees.

Aucune extrapolation n'est effectuee.

### Temps deterministe cumule

| Budget | Configuration A | Mediane A | Configuration B | Mediane B | p brute |
|---|---|---:|---|---:|---:|
| 100 | Economique | 3000068 | Voisinage | 45000152 | 0.000000954 |
| 1000 | Voisinage | 9000106 | Candidate | 13000123 | 0.021571 |
| 1500 | Voisinage | 98 | Candidate | 4000070 | 0.000134 |

A un budget de 100, la configuration economique atteint
une generation mediane de 8, contre 0 pour le voisinage.

A un budget de 1500, le voisinage atteint une generation
mediane de 16, contre 7 pour la candidate.

### Propagations cumulees

| Budget | Configuration A | Mediane A | Configuration B | Mediane B | p brute |
|---|---|---:|---|---:|---:|
| 250000000 | Economique | 3000130 | Voisinage | 45000152 | 0.000000954 |
| 4000000000 | Voisinage | 53 | Candidate | 90 | 0.000154 |

Les comparaisons a effort egal montrent que les
configurations les plus couteuses ne sont pas
necessairement les plus efficaces sous un budget limite.

Les tests effectues aux differents budgets sont
exploratoires et leurs valeurs p ne sont pas corrigees
pour les comparaisons multiples.

La granularite par generation limite la precision des
comparaisons. Les efforts effectivement consommes peuvent
differer sous un meme plafond.

## Recommandations

Trois configurations sont retenues selon les ressources
disponibles :

- Economique : voisinage 1, budget 5.
- Intermediaire : voisinage 2, budget 5.
- Qualite : voisinage 2, budget 10.

Le voisinage 1 est preferable lorsque l'effort disponible
est faible.

Le voisinage 2 avec un budget de 5 constitue un compromis
intermediaire.

Le voisinage 2 avec un budget de 10 obtient les meilleurs
resultats moyens apres 26 generations parmi les quatre
configurations comparees.

Ces recommandations sont propres au protocole et a
l'instance bench_4.

## Reproductibilite

Depuis la racine du depot :

    python -m experiments.analysis.analyze_bench4
    python -m experiments.analysis.analyze_bench4_effort

Les resultats JSON sont conserves dans experiments/results/.
Les configurations sont conservees dans experiments/config/.

