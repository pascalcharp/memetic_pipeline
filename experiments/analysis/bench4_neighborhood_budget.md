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

| Configuration | Propres | Minimum | Mediane globale | Moyenne propre | Temps deterministe moyen |
|---|---:|---:|---:|---:|---:|
| Economique | 20/21 | 26 | 44 | 42.00 | 150.48 |
| Budget | 20/21 | 30 | 43 | 42.60 | 150.52 |
| Voisinage | 21/21 | 22 | 33 | 34.67 | 1978.95 |
| Candidate | 21/21 | 22 | 28 | 28.81 | 3158.21 |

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
Avec un voisinage de taille 1, un appel consomme
environ 0.3 unite de temps deterministe. La limite
de 5 est donc rarement atteinte. La serie budget
apporte peu d'information supplementaire.

Pour un voisinage de taille 2, augmenter le budget de 5 a 10
reduit le cout moyen de 34.67 a 28.81, soit environ 16.9 %,
mais augmente le temps deterministe moyen d'environ 60 %.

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

| Budget | Configuration A | Mediane A | Faisables A | Configuration B | Mediane B | Faisables B | p brute |
|---|---|---:|---:|---|---:|---:|---:|
| 100 | Economique | 3000068 | 7/21 | Voisinage | 45000152 | 0/21 | 0.000000954 |
| 1000 | Voisinage | 9000106 | 2/21 | Candidate | 13000123 | 1/21 | 0.021571 |
| 1500 | Voisinage | 98 | 12/21 | Candidate | 4000070 | 6/21 | 0.000134 |

A un budget de 100, la configuration economique atteint
une generation mediane de 8, contre 0 pour le voisinage.

A un budget de 1500, le voisinage atteint une generation
mediane de 16, contre 7 pour la candidate.

### Propagations cumulees

| Budget | Configuration A | Mediane A | Faisables A | Configuration B | Mediane B | Faisables B | p brute |
|---|---|---:|---:|---|---:|---:|---:|
| 250000000 | Economique | 3000130 | 5/21 | Voisinage | 45000152 | 0/21 | 0.000000954 |
| 4000000000 | Voisinage | 53 | 21/21 | Candidate | 90 | 14/21 | 0.000154 |

Les comparaisons a effort egal montrent que les
configurations les plus couteuses ne sont pas
necessairement les plus efficaces sous un budget limite.

Les tests effectues aux differents budgets sont
exploratoires et leurs valeurs p ne sont pas corrigees
pour les comparaisons multiples.

La granularite par generation limite la precision des
comparaisons. Les efforts effectivement consommes peuvent
differer sous un meme plafond.

## Conclusions

A faible effort, la configuration economique est
preferable au voisinage de taille 2 dans les
comparaisons disponibles.

A 1500 unites de temps deterministe, le voisinage
de taille 2 avec un budget de 5 obtient de meilleurs
resultats que la candidate.

La candidate obtient les meilleurs couts finaux
parmi les quatre configurations apres 26 generations,
mais consomme environ 21 fois plus de temps
deterministe median que la configuration economique.

La campagne economique s'arrete vers 148 unites
de temps deterministe median. Sa trajectoire ne
permet donc pas une comparaison aux budgets eleves.

Aucun meilleur compromis global a effort egal
ne peut etre etabli avec les donnees actuelles.

Une serie economique prolongee jusqu'a environ
3000 unites de temps deterministe a ete realisee.
Ses resultats sont presentes ci-dessous.

Les proportions de graines faisables indiquent
les executions ayant atteint au moins une solution
faisable avant le budget considere.

## Reproductibilite

Depuis la racine du depot :

    python -m experiments.analysis.analyze_bench4
    python -m experiments.analysis.analyze_bench4_effort

Les resultats JSON sont conserves dans experiments/results/.
Les configurations sont conservees dans experiments/config/.

## Complement : comparaison apres prolongation

La campagne economique prolongee a ete realisee
sur 21 graines, avec un budget global de 3000 unites
de temps deterministe.

A effort egal, elle obtient des couts significativement
inferieurs a ceux de la candidate aux budgets etudies
de 250 a 2000 unites, apres correction de Holm.

A 2500 et 2800 unites, aucune difference significative
n'est detectee.

A 500 unites, les 21 graines economiques ont atteint
la faisabilite dans les populations observees, contre
aucune pour la candidate.

Un petit voisinage avec davantage de generations
constitue donc une alternative pertinente a un
voisinage plus grand et plus couteux.

Voir [bench4_economique_effort.md](bench4_economique_effort.md).
