# Étape 10j — CP-SAT avec son portefeuille

## 1. Objectif

Le témoin CP-SAT monothread utilisé à l'étape 10g ne
bénéficie pas de l'ensemble des stratégies du portefeuille.
L'objectif est d'établir un témoin plus fort avant d'évaluer
les améliorations apportées au mémétique.

## 2. Protocole expérimental

Trois témoins sont considérés :

- CP-SAT classique, un thread ;
- CP-SAT avec portefeuille déterministe, un thread ;
- CP-SAT avec portefeuille, huit threads.

Le driver run_cpsat_alone.py accepte désormais les paramètres
facultatifs threads et interleave_search. Les anciennes
configurations demeurent compatibles.

Le temps CPU est mesuré avec resource.getrusage(RUSAGE_CHILDREN),
en additionnant les temps utilisateur et système.

Les expériences utilisent MiniZinc 2.10.0 dans Docker.

Le portefeuille à huit threads est évalué sur cinq graines
par instance, avec une limite de 3000 unités déterministes.
Toutes les exécutions ont terminé avec une preuve d'optimalité.

Le portefeuille monothread est évalué sur trois graines
par instance, avec une limite de 30 unités déterministes.

Des témoins classiques supplémentaires sont également évalués
sur bench_2, bench_4 et bench_5, avec trois graines par modèle
et une limite de 30 unités déterministes.

Les résultats historiques de bench_3 sont conservés.

## 3. Validation du portefeuille monothread

La combinaison suivante permet d'activer le portefeuille
déterministe avec un seul worker :

    num_workers:1,interleave_search:true

Une calibration sur bench_3 montre que plusieurs sous-solveurs
participent à la recherche, malgré l'utilisation d'un seul worker.

Trois répétitions avec la même graine et une limite de
10 unités déterministes donnent des traces identiques.

| Répétition | CPU (s) | Temps réel (s) | CPU/réel |
|---|---:|---:|---:|
| 1 | 8.498 | 8.538 | 0.995 |
| 2 | 8.416 | 8.448 | 0.996 |
| 3 | 8.472 | 8.504 | 0.996 |

Ces observations confirment expérimentalement le caractère
monothread et reproductible de cette configuration.

## 4. Mesure de l'effort

Les calibrations montrent que les propagations intermédiaires
rapportées par CP-SAT avec portefeuille ne sont pas nécessairement
croissantes. Elles ne peuvent donc pas être interprétées comme
un compteur cumulatif global de tous les workers.

La portée exacte de ces compteurs reste à confirmer dans
l'implémentation de CP-SAT.

Le temps CPU total constitue une mesure plus pertinente
pour comparer les différents niveaux de parallélisme.

## 5. Résultats du portefeuille à huit threads

| Instance | Optimum | Preuves | CPU min (s) | CPU médian (s) | CPU max (s) |
|---|---:|---:|---:|---:|---:|
| bench_2 | 38 | 5/5 | 5.377 | 8.518 | 8.926 |
| bench_3 | 16 | 5/5 | 6.055 | 6.880 | 11.786 |
| bench_4 | 10 | 5/5 | 8.308 | 10.070 | 12.388 |
| bench_5 | 267 | 5/5 | 237.240 | 425.092 | 481.733 |

Les vingt exécutions atteignent et prouvent l'optimum.

La preuve d'optimalité est particulièrement rapide sur
bench_2, bench_3 et bench_4. Bench_5 demande davantage
d'effort et présente une variabilité plus importante.

## 6. Résultats du portefeuille monothread

| Instance | Coûts par graine | Médiane | Optimum atteint | Preuves | CPU médian (s) |
|---|---|---:|---:|---:|---:|
| bench_2 | 38, 38, 38 | 38 | 3/3 | 3/3 | 7.813 |
| bench_3 | 17, 17, 16 | 17 | 1/3 | 0/3 | 26.732 |
| bench_4 | 10, 10, 10 | 10 | 3/3 | 0/3 | 29.777 |
| bench_5 | 277, 280, 275 | 277 | 0/3 | 0/3 | 30.942 |

Le portefeuille améliore les résultats même sans
parallélisation.

Sur bench_4, il atteint systématiquement l'optimum,
alors que le témoin classique de référence ne trouve
aucune solution dans les trois exécutions supplémentaires.

Les budgets déterministes identiques ne correspondent
cependant pas nécessairement à des budgets CPU identiques.

## 7. Comparaison avec le mémétique

Les résultats locaux sont complétés par ceux des branches :

- origin/etape-10h-experimentations-bench4 ;
- origin/etape-10k-resultats-bench45-alns.

Les configurations sont regroupées selon leurs paramètres
et stratégies, en excluant la graine.

Une seule exécution par graine et configuration est retenue.

Les configurations suivantes illustrent les meilleurs
résultats médians observés pour chaque instance.

| Instance | Configuration mémétique | N | Min | Médiane | Optimum atteint | Effort médian (s) | CPU médian CP-SAT 8 threads (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| bench_2 | initial_ls_false | 21 | 38 | 38 | 21/21 | 3.344 | 8.518 |
| bench_3 | alns | 21 | 16 | 17 | 5/21 | 335.423 | 6.880 |
| bench_4 | fenetre_k24 | 7 | 10 | 11 | 2/7 | 1178.601 | 10.070 |
| bench_5 | fenetre_k24_r1 | 7 | 269 | 271 | 0/7 | 812.367 | 425.092 |

Sur bench_2, le mémétique demeure compétitif selon
l'effort de résolution mesuré.

Sur bench_3 et bench_4, le portefeuille à huit threads
prouve l'optimum avec un effort total nettement inférieur
à l'effort médian des configurations mémétiques présentées.

Sur bench_5, le mémétique s'approche de l'optimum, mais
le portefeuille à huit threads le prouve systématiquement.

## 8. Généralisation de l'analyse

Le script analyze_bench3_cpsat_alone.py accepte maintenant
les paramètres suivants :

- --instance ;
- --optimum ;
- --temoin : classique, monothread ou multithread ;
- --branche : branche Git supplémentaire, répétable.

Douze analyses sont produites, couvrant les quatre instances
et les trois témoins.

L'analyse historique par propagations est conservée
pour le témoin classique uniquement.

Pour les portefeuilles, une borne conservatrice est utilisée :
si une exécution termine dans le budget CPU considéré,
son meilleur coût final a nécessairement été atteint dans
ce budget. Dans le cas contraire, le coût au budget est
indéterminé.

## 9. Limites méthodologiques

Le CPU mesuré par le driver inclut le lancement et la
compilation MiniZinc, tandis que l'effort du mémétique
correspond au solveTime cumulé des sous-problèmes.

Ces mesures ne sont donc pas strictement équivalentes.

Les séries historiques peuvent également avoir été
exécutées sur des machines différentes.

Le CPU intermédiaire de chaque solution n'est pas mesuré.
Il est impossible de reconstruire exactement les trajectoires
à budget CPU égal à partir des résultats actuels.

Les comparaisons fournies sont des comparaisons finales
et des bornes conservatrices, et non des courbes exactes
à effort CPU égal.

Les anciens résultats dont les stratégies ne sont pas
renseignées sont exclus des groupes comparatifs.

Les limites expérimentales choisies diffèrent du protocole
initial de dix heures sur bench_4 et bench_5.
Les exécutions multithreads ayant toutes prouvé l'optimum,
aucune prolongation n'a été nécessaire pour ces exécutions.

La provenance Git automatique n'a pas été enregistrée
correctement dans Docker. Les métadonnées originales
sont conservées sans reconstruction rétroactive.

## 10. Conclusion

Le témoin CP-SAT classique sous-estime les capacités
de CP-SAT lorsqu'il dispose de son portefeuille.

L'ajout du portefeuille monothread permet de distinguer
l'effet de la diversification des stratégies de celui
de la parallélisation.

Le portefeuille à huit threads constitue désormais
un témoin fort pour les quatre instances.

Les améliorations du mémétique doivent être évaluées
par rapport à ce témoin, en tenant compte des différences
de mesure de l'effort et des limites expérimentales.
