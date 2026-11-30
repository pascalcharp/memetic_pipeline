# Synthese comparative des experimentations sur bench_2, bench_3 et bench_4

## 1. Objectif

Evaluer la transferabilite des parametrages de
l'algorithme memetique entre des instances de
complexite croissante.

Ce rapport complete synthese_bench2_bench3.md
avec les resultats de la campagne bench_4.

## 2. Campagne experimentale

| Instance | Executions de la campagne de parametrage |
|---|---:|
| bench_2 | 378 |
| bench_3 | 462 |
| bench_4 | 126 |
| Total | 966 |

Ce total exclut les series de reference externes
a ces campagnes et les temoins CP-SAT seul.

Le protocole de bench_4 est volontairement reduit
aux facteurs identifies comme dependants de
l'instance lors des campagnes precedentes.

Chaque configuration de bench_4 est evaluee
sur 21 graines, de 0 a 20.

## 3. Qualite des solutions

| Instance | Optimum connu | Meilleur cout observe dans les campagnes |
|---|---:|---:|
| bench_2 | 38 | 38 |
| bench_3 | 16 | 17 |
| bench_4 | 10 | 14 |

L'algorithme atteint regulierement l'optimum
sur bench_2.

Sur bench_3, aucune configuration etudiee dans
les campagnes initiales n'atteint l'optimum.

Sur bench_4, le meilleur cout observe dans la
campagne initiale est 22. La campagne complementaire
obtient ensuite un cout de 14 (voir section 16).
L'optimum prouve est 10 (docs/PROBLEME.md).
L'ecart relatif est de 120 % pour la campagne initiale
et de 40 % apres la campagne complementaire.

Les valeurs absolues des couts ne sont pas
directement comparables entre instances.

## 4. Population et nombre de generations

La population de 18 individus et la limite de
26 generations sont conservees sur bench_4.

Ces parametres constituent un protocole commun
et non un parametrage globalement optimal.

Sur bench_3, les ameliorations tardives suggerent
que la limite de generations est restrictive.

Sur bench_4, 73 executions sur 126 enregistrent
leur derniere amelioration a la generation 24
ou apres.

Une prolongation des executions constitue donc
une piste pertinente, sans garantie de gain.

## 5. Taille du voisinage et budget deterministe

### Bench_2

Le voisinage de taille 1 suffit pour atteindre
l'optimum dans les configurations retenues.

Augmenter la taille du voisinage augmente
fortement l'effort sans ameliorer le cout final.

### Bench_3

Le voisinage de taille 2 ameliore sensiblement
la qualite des solutions.

Les voisinages de taille 3 et 4 produisent
des resultats nettement moins satisfaisants
avec les budgets etudies.

### Bench_4

| Configuration | Voisinage | Budget | Moyenne propre | Temps deterministe moyen |
|---|---:|---:|---:|---:|
| Economique | 1 | 5 | 42.00 | 150.48 |
| Budget | 1 | 10 | 42.60 | 150.52 |
| Voisinage | 2 | 5 | 34.67 | 1978.95 |
| Candidate | 2 | 10 | 28.81 | 3158.21 |

Pour un voisinage de taille 1, augmenter le
budget de 5 a 10 n'apporte aucun avantage
statistiquement demontre sur les couts finaux.

Pour un voisinage de taille 2, cette augmentation
ameliore significativement les couts finaux
apres correction de Holm.

### Conclusion comparative

Le choix du voisinage et du budget deterministe
doit etre adapte conjointement a l'instance
et aux ressources disponibles.

Les resultats suggerent une interaction entre
ces deux parametres, sans constituer un test
statistique formel de cette interaction.

## 6. Ratio recombinaisons / mutations

Le ratio NR3/NM12 constitue un choix favorable
dans les campagnes bench_2 et bench_3.

Sur bench_4, il est compare au ratio NR6/NM6
avec un voisinage de taille 2 et un budget de 10.

| Indicateur | NR3/NM12 | NR6/NM6 |
|---|---:|---:|
| Solutions propres | 21/21 | 21/21 |
| Cout moyen | 28.81 | 32.05 |
| Ecart-type | 3.74 | 5.63 |
| Temps deterministe moyen | 3158.21 | 3622.29 |
| Propagations moyennes (millions) | 7083.65 | 8151.76 |

Le ratio NR3/NM12 obtient un meilleur compromis
descriptif entre qualite, dispersion et effort.

La difference finale n'est toutefois pas
statistiquement significative apres correction
de Holm (p = 0.128128).

Les comparaisons a effort egal renforcent
l'interet du ratio NR3/NM12.

Ce ratio est retenu comme configuration de
reference, sans conclusion d'optimalite generale.

La combinaison NR3/NM12, voisinage 2 et budget 10
est maintenant evaluee sur bench_4.

Elle demeure non evaluee conjointement dans
la campagne initiale de bench_3.

## 7. Recherche locale initiale

| Instance | Choix retenu |
|---|---|
| bench_2 | Desactivee |
| bench_3 | Activee |
| bench_4 | Activee |

Sur bench_2, la recherche locale initiale
n'est pas necessaire pour atteindre l'optimum.

Sur bench_3, elle favorise la robustesse
des solutions finales.

Sur bench_4, l'activation de la recherche locale
initiale dans la configuration economique
(voisinage 1, budget 5, NR3/NM12) ameliore
18 des 21 couts finaux apparies par graine.

Cet effet est mesure a 26 generations.
La recherche locale initiale n'a pas ete
evaluee separement avec la configuration candidate.

La difference demeure significative apres
correction de Holm (p = 0.005183).

L'effort moyen total reste comparable.

Cependant, les comparaisons a faible effort
ne demontrent pas un avantage systematique
de la recherche locale initiale.

Son activation doit donc etre consideree
en fonction du budget disponible.

## 8. Comparaisons a effort egal

Bench_4 permet de comparer les configurations
selon le temps deterministe et les propagations
cumules par generation.

Les comparaisons utilisent les memes graines,
sans extrapolation des trajectoires.

### Faible effort

A 100 unites de temps deterministe :

| Configuration | Generation mediane | Cout median | Faisables |
|---|---:|---:|---:|
| Economique | 8 | 3000068 | 7/21 |
| Voisinage | 0 | 45000152 | 0/21 |

Le voisinage de taille 1 progresse davantage
sous un faible budget.

### Effort intermediaire

A 1500 unites de temps deterministe :

| Configuration | Generation mediane | Cout median | Faisables |
|---|---:|---:|---:|
| Voisinage | 16 | 98 | 12/21 |
| Candidate | 7 | 4000070 | 6/21 |

Un budget de recherche locale de 5 peut etre
preferable a un budget de 10 lorsque l'effort
total est limite.

### Effort eleve

A 2800 unites de temps deterministe :

| Configuration | Cout median | Faisables |
|---|---:|---:|
| Candidate | 32 | 21/21 |
| Qualite | 39 | 21/21 |

Le ratio NR3/NM12 presente un compromis
favorable dans cette comparaison.

Les tests statistiques aux differents budgets
sont exploratoires et non corriges.

Les comparaisons par generation restent
approximatives : l'effort effectivement
consomme sous un meme plafond peut differer.

## 9. Diversite et convergence

Les mesures de diversite genotypique et
phenotypique sont completees sur bench_4
par le nombre de couts distincts.

Les configurations utilisant un voisinage
de taille 2 presentent une concentration
plus importante des couts en fin d'execution.

La diversite phenotypique demeure maximale
aux points initial et final observes.

Une diminution du nombre de couts distincts
ne signifie pas necessairement que les
horaires deviennent identiques.

## 10. Validation statistique

Six comparaisons principales sont realisees
sur bench_4 avec le test de Wilcoxon bilateral
apparie sur les graines.

Les couts incluent les penalites.

Quatre comparaisons demeurent significatives
apres correction de Holm :

- Economique vers Voisinage.
- Budget vers Candidate.
- Voisinage vers Candidate.
- Sans LS vers Economique.

Deux comparaisons ne sont pas significatives :

- Economique vers Budget.
- Qualite vers Candidate.

Ces resultats ne constituent pas une preuve
d'equivalence pour les comparaisons non
significatives.

Les campagnes initiales de bench_2 et bench_3
reposent principalement sur des analyses
descriptives.

## 11. Configurations de reference

### Parametres communs

| Parametre | Valeur |
|---|---|
| Population | 18 |
| Generations | 26 |
| Recombinaisons | 3 |
| Mutations | 12 |
| Stagnation | 10 |
| Tournoi | 2 |
| Elite | 1 |
| Croisement | uniform_gene |
| Mutation | shift_start |

Les parametres maintenus constants ne sont
pas revalides individuellement sur bench_4.

### Configurations economiques

| Parametre | bench_2 | bench_3 | bench_4 |
|---|---:|---:|---:|
| Voisinage | 1 | 1 | 1 |
| Budget deterministe | 5 | 5 | 5 |
| LS initiale | Non | Oui | Oui |
| Cout moyen propre | 38 | 37.67 | 42.00 |
| Solutions propres | 21/21 | 21/21 | 20/21 |

### Configurations orientees qualite

| Parametre | bench_3 | bench_4 |
|---|---:|---:|
| NR | 6 | 3 |
| NM | 6 | 12 |
| Voisinage | 2 | 2 |
| Budget deterministe | 10 | 10 |
| LS initiale | Oui | Oui |
| Cout moyen propre | 20.76 | 28.81 |
| Cout minimal | 17 | 22 |
| Solutions propres | 21/21 | 21/21 |

La configuration de qualite de bench_3 est
celle validee dans la campagne initiale.

Sur bench_4, la configuration candidate obtient
les meilleurs couts finaux moyens a 26 generations.

Cependant, elle consomme environ 21 fois plus
de temps deterministe median que l'economique.

Le voisinage 2 avec un budget de 5 est preferable
a la candidate au seuil de 1500 unites.

Les trajectoires economiques initiales s'arretent vers
148 unites de temps deterministe median.

Une serie economique arretee par effort_budget
vers 3000 unites a ete realisee pour completer
cette comparaison (voir section 16).

La configuration economique prolongee est preferable
aux budgets etudies de 250 a 2000 unites.
A 2500 et 2800 unites, aucune difference significative
n'est detectee apres correction de Holm.

## 12. Limites

- Trois instances seulement sont considerees.
- Les campagnes ne couvrent pas toutes les
  combinaisons possibles de parametres.
- L'optimum prouve de bench_4 n'est pas atteint.
- Les couts propres sont conditionnels a
  l'obtention d'une solution propre.
- Les comparaisons a effort egal utilisent
  une granularite par generation.
- La charge machine peut influencer les
  mesures temporelles.
- Les temoins CP-SAT de bench_4 restent
  a integrer.
- Bench_5 reste a etudier dans ce protocole.

## 13. Travaux complementaires

- Comparer bench_4 aux temoins CP-SAT seul
  monothread et portefeuille.
- Appliquer le protocole reduit a bench_5.
- Etendre l'etude des executions prolongees et
  de l'arret a l'effort aux autres configurations
  et instances pertinentes.
- Evaluer les ameliorations de la recherche
  locale prevues dans l'etape 10k.
- Explorer les autres croisements selon
  le protocole de l'etape 10i.

## 14. Reproductibilite

Les configurations, resultats et rapports
sont conserves dans le depot Git.

Rapports de reference :

- synthese_bench2_bench3.md
- bench4_validation.md
- bench4_neighborhood_budget.md
- bench4_ratio.md
- bench4_initial_ls.md
- bench4_convergence.md

Analyses de bench_4 :

    python -m experiments.analysis.analyze_bench4
    python -m experiments.analysis.analyze_bench4_effort

## 15. Conclusion generale

Les campagnes montrent que plusieurs choix
de parametrage restent pertinents lorsque
la taille des instances augmente.

Le ratio NR3/NM12 constitue notamment une
configuration de reference favorable.

En revanche, le voisinage, le budget
deterministe et la recherche locale initiale
doivent etre adaptes aux ressources et
aux objectifs.

La qualite finale a nombre de generations
fixe ne suffit pas pour juger l'efficacite
d'une configuration.

Les comparaisons a effort egal constituent
donc un complement essentiel.

La validation de la competitivite du
memetique face aux temoins CP-SAT sur
bench_4 reste a completer.

## 16. Campagne complementaire sur bench_4

La comparaison initiale a 26 generations a ete completee
par une campagne economique prolongee de 21 executions,
avec un budget global de 3000 unites de temps deterministe.

| Indicateur | Economique prolongee | Candidate |
|---|---:|---:|
| Solutions sans violations | 21/21 | 21/21 |
| Cout minimal | 14 | 22 |
| Cout moyen | 29,19 | 28,81 |
| Cout median | 30 | 28 |
| Effort deterministe moyen | 3005,78 | 3158,21 |
| Generations moyennes | 377,43 | 26 |

Le meilleur cout memetique observe sur bench_4
est desormais de 14. L'optimum connu est de 10.

### Comparaison a effort egal

La configuration economique prolongee obtient des couts
significativement inferieurs aux budgets etudies
de 250 a 2000 unites, apres correction de Holm.

A 2500 et 2800 unites, aucune difference significative
n'est detectee entre les deux configurations.

La configuration economique atteint egalement
la faisabilite plus rapidement en termes d'effort.

### Recommandation actualisee

Sur bench_4, la configuration economique prolongee
est a privilegier aux budgets faibles et intermediaires
etudies.

Aux budgets eleves etudies, aucune superiorite
statistique generale n'est demontree entre les
deux configurations.

Le choix du voisinage doit donc tenir compte
de l'effort global disponible, et non seulement
du nombre de generations.

Ces conclusions ne sont pas directement generalisables
a bench_2, bench_3 ou bench_5.

La comparaison avec les temoins CP-SAT reste a effectuer.

La provenance Git incomplete de la nouvelle campagne
et les anomalies de collecte des restarts terminaux
sont documentees dans le rapport dedie.

Voir [bench4_economique_effort.md](bench4_economique_effort.md).
