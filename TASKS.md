# TASKS — Expériences et amélioration de l'algorithme

Le cœur est écrit : modèle, algorithme génétique, recherche locale, moteur mémétique, observabilité et driver d'expériences. Le plan qui a servi à le concevoir et à le programmer, avec les décisions de conception D1 à D14, est archivé dans [`docs/archive/TODO.md`](docs/archive/TODO.md). Ce fichier-ci porte le travail qui reste à faire, **rangé par ordre de priorité**.

Légende :
- `[ ]` à faire · `[~]` en cours · `[x]` validé (tests verts)
- **(C)** Claude écrit · **(P)** le membre responsable écrit, Claude vérifie · **(C→P)** Claude scaffolde, le membre responsable implémente

Règles : celles de [`CLAUDE.md`](CLAUDE.md) et de [`TEAM.md`](TEAM.md).
- **Une tâche à la fois**, par personne et par branche.
- **Branches :** chaque tâche a sa branche `etape-<identifiant>-<sujet>`.
- **Fusion :** on fusionne par *pull request* quand la suite complète est verte.
- **Journaux :** une entrée dans `DEVLOG.md` par tâche. Chaque exécution d'expérience a son entrée dans `experiments/EXPLOG.md` ; on ne lance pas une série avec une copie de travail modifiée.
- **Identifiants :** les tâches gardent leur identifiant d'origine (10h, 10j…), cité dans les branches, le DEVLOG, l'EXPLOG et les rapports.

Objectifs (Pascal, 2026-11-21) : montrer, sur au moins quelques instances, que le mémétique (1) bat une marche aléatoire, et (2) réduit la charge du solveur par rapport à CP-SAT seul. L'effort se mesure en propagations ou en temps de résolution, jamais en temps réel.

---

## Où on en est (2026-11-27)

- **bench_2** : le mémétique trouve l'optimum (38).
  - Il bat nettement les individus aléatoires réparés par la recherche locale (10d : 21 graines sur 21 contre 1 sur 21).
  - Il bat aussi la recherche locale itérée (10e, sur la branche `etape-10e-temoin-fort` : 21 sur 21 contre 5 sur 21).
  - Il bat CP-SAT seul.
- **bench_3** : le mémétique ne trouve jamais l'optimum (16). Il bat CP-SAT seul à 1 thread (10g), mais ce témoin est faible.
  - CP-SAT avec son portefeuille de stratégies (8 threads, un seul essai) trouve 16 vers 31 s et consomme 318 s de CPU en tout ; la configuration économique du mémétique dépense environ 140 s et finit à 38.
  - La recherche locale est le goulot, et les exécutions sont tronquées à 26 générations (voir DEVLOG du 2026-11-27).
- **Rapports :**
  - réglages de Mély sur bench_2 et bench_3 : [`experiments/analysis/synthese_bench2_bench3.md`](experiments/analysis/synthese_bench2_bench3.md) ;
  - témoin aléatoire : [`bench2_temoin_aleatoire.md`](experiments/analysis/bench2_temoin_aleatoire.md) ;
  - CP-SAT seul : [`bench3_cpsat_alone.md`](experiments/analysis/bench3_cpsat_alone.md).

Récit visé pour le rapport : sur bench_2, le croisement fait la différence (le croisement est un compromis entre la distance aux parents et la réparabilité). Sur bench_3, la limite devient la recherche locale : on montre de combien la renforcer comble l'écart avec le portefeuille de CP-SAT.

---

## Priorité 1a — 10h : protocole de Mély sur bench_4 et bench_5 **(C)** — Pascal et Claude
Décision de Pascal (2026-11-26) : Mély prend une pause, on termine son protocole. Mené en parallèle de 10j, avec qui il partage la calibration et le script d'analyse.

Référence : `experiments/analysis/synthese_bench2_bench3.md` (sections 15 et 17).

Coût : une exécution de bench_3 avec le voisinage 1 prend environ 400 s de temps réel (médiane), et le protocole complet de Mély compte environ 460 exécutions par instance. bench_4 (8 × 4 × 44) et bench_5 (8 × 5 × 48) sont plus gros : le protocole complet coûterait plusieurs centaines d'heures de calcul. On le **réduit** aux facteurs qui ont changé d'une instance à l'autre. On ne refait les autres que si les résultats contredisent bench_2 et bench_3.
- [x] **Lanceur de séries** (`experiments/drivers/`) :
  - exécuter un répertoire de configurations en parallèle, avec le nombre de processus en paramètre. Par défaut 4, un par cœur performant, pour ne pas fausser `solveTime` ;
  - une entrée d'EXPLOG.md par exécution, sans écritures concurrentes ;
  - reprise possible : sauter les configurations qui ont déjà un résultat ;
  - générateur des configurations d'une série (instance × réglage × graines) ;
  - tests.
- [x] **Calibration :**
  - la configuration économique, graine 0, sur bench_4 et bench_5 : temps réel, `solveTime`, propagations, coût ;
  - les témoins CP-SAT seul sur les deux instances : 1 thread (10g : deux modèles, 3 graines) et portefeuille (10j) ;
  - estimer le coût de chaque série et fixer le nombre de graines : 21 si c'est abordable, sinon 11, noté dans EXPLOG.md.
- [x] **Configurations recommandées**, sur les deux instances :
  - économique : population 18, 26 générations, NR/NM 3/12, voisinage 1, budget 5, stagnation 10, `shift_start`, recherche locale initiale ;
  - qualité : NR/NM 6/6, voisinage 2, budget 10 ;
  - la candidate jamais testée : NR/NM 3/12, voisinage 2, budget 10 (section 17).
- [x] **Facteurs dépendants de l'instance** (section 15) :
  - voisinage {1, 2} × budget {5, 10} ;
  - recherche locale initiale {vraie, fausse}, avec la configuration économique.
- [x] **Facteurs stables sur bench_2 et bench_3** (ratio NR/NM, stagnation, mutation, population) : non refaits, sauf contradiction ci-dessus.
- [~] **Comparaison avec CP-SAT seul à effort égal :** elle utilise le script d'analyse généralisé en 10j, et compare aux deux témoins (1 thread et portefeuille).
- [x] **Rapports :** `experiments/analysis/bench4_*.md` et `bench5_*.md`, et la synthèse mise à jour (bench_2 à bench_5). EXPLOG.md, DEVLOG.

### Avancement bench_4 — Mély (2026-11-29)

- [x] Générateur de configurations et lanceur parallèle.
- [x] Tests unitaires des deux drivers (30 tests).
- [x] Calibration économique et candidate.
- [x] Campagne de 126 exécutions, six séries de 21 graines.
- [x] Validation de l'intégrité des résultats.
- [x] Comparaison des configurations recommandées.
- [x] Étude du voisinage et du budget déterministe.
- [x] Étude de la recherche locale initiale.
- [x] Comparaison des ratios NR/NM 3/12 et 6/6.
- [x] Analyses statistiques et correction de Holm.
- [x] Comparaisons entre configurations à effort égal.
- [x] Analyse de la convergence et de la diversité.
- [x] Tests unitaires des analyses (27 tests).
- [x] Cinq rapports bench4 et synthèse bench_2 à bench_4.
- [~] Comparaison aux témoins CP-SAT monothread et portefeuille.

La campagne mémétique de bench_4 est terminée.
Le meilleur coût observé est 22, sans preuve d'optimalité.

Rapport principal :
[`bench4_validation.md`](experiments/analysis/bench4_validation.md).

Synthèse :
[`synthese_bench2_bench3_bench4.md`](experiments/analysis/synthese_bench2_bench3_bench4.md).

La tâche 10h globale reste ouverte pour bench_5 et les témoins.

## Priorité 1b — 10j : témoin fort, CP-SAT avec son portefeuille **(C)** — Pascal et Claude
Décision de Pascal (2026-11-27). Le témoin de 10g (CP-SAT 1 thread) est faible, parce qu'il est privé du portefeuille, dont la recherche à grand voisinage. Il faut mesurer la vraie barre avant de juger une amélioration.
- [~] **Driver `run_cpsat_alone.py` :**
  - clé facultative `threads`, 1 par défaut ;
  - effort mesuré en **temps CPU total** du processus enfant (`resource.getrusage(RUSAGE_CHILDREN)`, utilisateur + système), à côté des propagations et du `solveTime` ;
  - vérifier d'abord si les propagations rapportées couvrent tous les workers ou un seul ;
  - tests.
- [x] **Portefeuille monothread :** vérifier s'il en existe un, vraiment monothread et déterministe, par MiniZinc. `interleave_search:true` a encore utilisé environ 4 cœurs, parce que `num_workers:8` l'emporte sur `-p 1`. Si on en trouve un, l'ajouter comme troisième témoin.
- [x] **Configurations :**
  - bench_2 et bench_3, modèle de référence, 8 threads ;
  - 5 répétitions, parce que le portefeuille n'est pas déterministe ;
  - limite en temps assez large pour la preuve ;
  - bench_4 et bench_5 avec 10h.
- [~] **Analyse :** comparer au mémétique à effort CPU égal.
  - L'effort du mémétique est le `solveTime` cumulé de sous-problèmes monothread, donc environ son temps CPU de solveur. Le temps hors solveur (lancement, compilation) est exclu des deux côtés.
  - Généraliser `analyze_bench3_cpsat_alone.py`, avec l'instance, l'optimum et le témoin en paramètres.
- [x] **Rapport :** `experiments/analysis/temoin_portefeuille.md`. EXPLOG.md, DEVLOG.


**Avancement du 2026-12-01 :**
- 20 exécutions multithreads : toutes optimales et prouvées.
- 12 exécutions avec portefeuille monothread.
- 18 exécutions classiques supplémentaires.
- Analyse généralisée aux quatre instances et trois témoins.
- Rapport : experiments/analysis/temoin_portefeuille.md.
- Restent à valider : portée exacte des propagations,
  mesure CPU hors compilation, CPU intermédiaire et
  provenance Git dans Docker.
- Comparaison CPU conservatrice disponible ; comparaison
  exacte à effort CPU égal non encore satisfaite.


## Priorité 2 — 10k : recherche locale renforcée sur bench_3 **(C)** — Pascal et Claude ; après 10j
**Constats :**
- La recherche locale est le facteur le plus fort des séries de Mély : passer du voisinage 1 au voisinage 2 fait baisser le coût de 41 à 23.
- Les voisinages 3 et 4 s'effondrent, parce que CP-SAT monothread ne résout plus les sous-problèmes dans le budget.
- Les exécutions sont **tronquées** : la dernière amélioration arrive en médiane aux générations 21 à 24 sur 26.

**Protocole :**
- On part de la configuration économique, avec 21 graines.
- On teste **un levier à la fois** et on le compare à la base par un test de Wilcoxon apparié sur les graines (coût final, effort pour atteindre un coût).
- On situe chaque résultat par rapport à la barre de 10j.
- Chaque levier comprend ses tests, son entrée au catalogue s'il est configurable, sa série et son rapport.

**Leviers, dans l'ordre :**
- [x] **Base prolongée :** la configuration économique avec 80 générations, et l'effort par génération enregistré. Ça donne la courbe coût / effort au-delà de 26 générations et tranche la question de la troncature.
  - Fait le 2026-11-28 (série `bench3_base_prolongee`, rapport [`bench3_base_prolongee.md`](experiments/analysis/bench3_base_prolongee.md)). La troncature est réelle : 16 graines sur 21 s'améliorent après la génération 26 (p = 3 × 10⁻⁵), coût médian de 38 à 30, pour 3,3 fois plus d'effort ; jamais 16.
  - Constats pour la suite : les restarts prennent 38 % de l'effort après la génération 26 ; avec le voisinage 1, les sous-problèmes consomment environ 0,1 unité sur le budget de 5 par appel.
- [x] **Arrêt à l'effort :** un `TerminationCriterion` sur l'effort cumulé (propagations ou temps déterministe) au lieu de `GenerationLimit`. Les budgets s'expriment comme ceux des témoins.
  - Fait le 2026-11-28 : `EffortBudget`, rôle `termination` au catalogue (`effort_budget`), `ObservationHub.subscribe`. Validé sur les graines 17 à 20 (série `bench3_arret_effort`, rapport [`bench3_arret_effort.md`](experiments/analysis/bench3_arret_effort.md)) : arrêt et coût exactement ceux prédits par la base. Pas de série complète : à graine égale, la trajectoire est celle de la base prolongée.
  - Les leviers suivants se comparent à budget de temps déterministe égal (environ 100 et 330 unités), base et levier sur la même machine.
- [x] **Modèle dur sur les individus faisables :**
  - `LocalSolver` choisit le `ModelVariant` de référence quand l'individu n'a aucune violation de couverture ;
  - le sous-problème reste satisfiable, puisque l'individu courant en est une solution ;
  - le modèle assoupli ne sert plus qu'à la réparation des enfants infaisables ;
  - mesurer la part des appels faits sur des individus faisables.
  - Fait le 2026-11-29 (séries `bench3_base_budget` et `bench3_modele_dur`, rapport [`bench3_modele_dur.md`](experiments/analysis/bench3_modele_dur.md)) : aucun effet significatif sur le coût à budget égal (p = 0,18 à 100 unités, 0,50 à 330) ; environ 5 % d'effort en moins. 36 % des appels portent sur des entrées faisables. La recherche locale perd surtout sur la réparation : 40 à 45 % des enfants restent infaisables après elle.
- [ ] **Voisinages structurés**, dans l'ordre :
  - [x] **Rôle `neighborhood` au catalogue**, avec `random_employees` (`RandomEmployeesNeighborhood`) comme base et comme défaut. La taille vient de `settings.neighborhood_size`.
    - Fait le 2026-11-29 : trajectoires identiques à celles de `main`, vérifiées sur deux exécutions courtes (bench_2 et bench_3).
  - [x] **Coût par période** (fait le 2026-11-29, PR #27) : `CostEvaluator.cell_costs` (sous-couverture, surcouverture et pénalité de couverture, par cellule) et `period_costs` (par période, pénalités de couverture comprises).
  - [x] **`Release`** (fait le 2026-11-29) : `Neighborhood.select` rend les variables libérées (employés entiers, jalons, activités) ; `RandomEmployeesNeighborhood` produit exactement le texte MiniZinc d'avant (trajectoires identiques à `main`).
    - Constat pour la fenêtre : sur un horaire de bench_3 (coût 30), libérer les pauses et le dîner de tous les employés, avec les activités des blocs 2 et 3 (30 variables), ne donne aucune solution sous 5 unités. Avec 50 unités, l'optimum du sous-problème est prouvé en environ 22 unités, et le coût passe à 22. La calibration de `w` doit regarder la limite par appel en même temps que la largeur ; le `warm_start` (petites idées) devient plus intéressant.
  - [x] **`warm_start` : impossible** (vérifié le 2026-11-29). L'annotation arrive dans le FlatZinc, mais `fzn-cp-sat` 9.15 l'ignore : son journal ne mentionne aucun indice reçu, et le sous-problème reste sans solution.
  - [x] **Recherche libre, option** (fait le 2026-11-29) : `SolverOptions.free_search` et `AssemblySettings.free_search`, fausse par défaut, trajectoires identiques à `main`. Découverte en vérifiant `warm_start` : avec un seul thread, `fzn-cp-sat` suit une recherche fixe (`FIXED_SEARCH`). Micro-banc sur 10 optimums locaux de bench_3, à 5 unités par appel :
    - même résultat pour k = 1 et 2 ;
    - k = 3 : gain moyen de 3,6 contre 1,4 ;
    - libération partielle de 30 variables : 9 réussites sur 10 contre 5, gain moyen de 8,0 contre 3,1.
  - [x] **Recherche libre, séries** (faites le 2026-11-30, rapport `experiments/analysis/bench3_fenetre.md`) : seule, avec k = 1, elle aide peu (médiane 29 contre 30 à 330 unités, p = 0,28) ; avec k = 3, médiane 18, mais en 4 générations seulement. Plan d'origine : k = 3 avec recherche libre contre `bench3_base_budget`, au budget 330 (21 graines). Peut-être aussi k = 2.
    - Configurations prêtes, sur le serveur, à comparer avec `compare_at_budget` :
      - `bench3_libre_k1` : recherche libre seule, k = 1 ;
      - `bench3_libre_k3` : recherche libre et k = 3.
    - Essai de la graine 0 au Mac :
      - k = 1 : environ 3 unités par génération (la base : 4 à 16), coût 49 à la génération 12 ;
      - k = 3 : environ 65 unités par génération (initialisation 75 unités, appels près du plafond de 5), coût 23 après 2 générations (environ 200 unités ; la base s00 finit à 30 avec 330 unités). Il faut donc s'attendre à 4 ou 5 générations seulement.
  - [x] **Taille des sous-problèmes** (fait le 2026-11-29) : l'événement `LocalSearchDone` portait déjà la taille (`result.release.freed_variable_count`). Le nouveau `SubproblemSizeCollector` regroupe les appels par origine et par taille. Résultats : clé `subproblem_sizes`, avec appels, solutions, améliorations, faisables et effort.
  - [ ] **Fenêtre temporelle, `TimeWindowNeighborhood` :** design revu le 2026-11-29 (décisions de Pascal). **Voisinage écrit le 2026-11-29** (`time_window` au catalogue) ; il reste la série.
    - Constat : sur bench_3, tous les quarts couvrent les périodes 14 à 36. Libérer les employés qui chevauchent la fenêtre (design de l'archive, 5b) reviendrait à tout libérer.
    - On libère donc des **variables**, pas des employés. Pour une fenêtre `W = [t, t+w)`, chez tous les employés : les jalons qui tombent dans `W` et les activités des blocs qui chevauchent `W` ; tout le reste est fixé. Les employés structurellement infaisables restent libérés en entier (D11).
    - Placement : `t` tiré uniformément dans `[first − w + 1, last]`, et `W` coupée à la plage utile, pour que chaque période soit couverte par autant de fenêtres.
    - [x] **Calibration** (faite le 2026-11-29, `experiments/analysis/bench3_calibration_fenetre.md`) : 882 appels en recherche libre, à 5 unités par appel, sur les 21 meilleurs horaires de `bench3_base_budget`, leurs mutants et des enfants de croisement ; fenêtres de 2 à 30 périodes, et employés entiers comme témoins.
      - Une fenêtre est bien moins chère que des employés entiers de même taille. Jusqu'à 28 variables, elle est toujours prouvée optimale avant le plafond : temps médian de 0,08 unité à 17-20 variables, de 1,1 à 25-28. Avec 3 employés entiers (27 variables), le temps médian est de 5,0 et 62 % des appels atteignent le plafond. Au-delà de 28 variables, 24 % des fenêtres atteignent le plafond.
      - Sur les horaires sans cellule découverte, le gain moyen par appel est de 1,3 pour une fenêtre de 10 à 12 variables (0,01 unité), de 7,1 pour une fenêtre de 25 à 28 (1,6 unité), et de 3,6 pour 3 employés entiers (3,4 unités).
      - Une fenêtre ne répare presque pas : elle ne couvre que les cellules qui tombent dedans (6 horaires sans cellule découverte sur 362). Les employés entiers réparent : 24 sur 33 avec k = 3.
      - Le chiffre de 22 unités pour 30 variables venait d'une recherche fixe, sur une libération éparse.
    - **Taille contrôlée** (stratégie hybride proposée par Pascal) : une cible d'au plus **K = 24 variables** au départ, d'après la calibration. Sur bench_3, il y a 54 variables : un employé entier en libère 9 (17 %), 3 employés 27.
      - Tant que la fenêtre dépasse la cible, on la rétrécit autour de son centre.
      - Repli sur `RandomEmployeesNeighborhood` si même la plus petite fenêtre dépasse la cible, par exemple quand des employés infaisables sont libérés d'office.
    - **Repli par la couverture** (issu de la calibration, confirmé par Pascal le 2026-11-29) : si l'horaire a des cellules découvertes (personne alors que la demande est non nulle, ou un sous-coût quasi dur), on libère des employés entiers (réparation) ; sinon une fenêtre (amélioration). Sans ce repli, la série « fenêtre seule » perdrait les réparations de l'initialisation et des enfants : ils ont en moyenne 22 cellules découvertes.
    - [x] **Voisinage** (fait le 2026-11-29) : `TimeWindowNeighborhood`, nom `time_window`, paramètre `target_variables`, réparation par `settings.neighborhood_size` employés entiers.
      - Écart au design : le centre de la fenêtre est tiré uniformément dans la plage utile, et la fenêtre est la plus grande, centrée sur lui, qui respecte la cible. La largeur varie avec le centre, donc le début ne peut plus être tiré dans `[first − w + 1, last]`.
      - Le repli pour les employés infaisables est compris dans la réparation : une violation structurelle déclenche aussi la libération d'employés entiers.
    - [x] **Série `bench3_fenetre_k24`** (faite le 2026-11-30, rapport `experiments/analysis/bench3_fenetre.md`) : 21 graines gagnées sur 21 contre `bench3_libre_k1` à 100, 200 et 330 unités (p = 9,5·10⁻⁷) ; médiane 17 à 330 unités, toutes les graines à 16 ou 17, 4 à l'optimum. Fenêtres : 17 % des appels, 42 % de l'effort. Plan d'origine (configurations prêtes, serveur) : 21 graines au budget 330, avec la fenêtre (K = 24), la réparation par 1 employé et la recherche libre. Bases : `bench3_libre_k1` (même chose sans la fenêtre) et `bench3_base_budget`. Si le budget le permet, aussi K = 16 et K = 28.
      - Essai de la graine 0 au Mac, au budget 60 : coût **21** avec la fenêtre, contre 40 pour `bench3_libre_k1` au même budget (l'optimum est 16 ; la base s00 finit à 30 avec 330 unités). Sur 324 appels, seulement 26 sont des fenêtres : les enfants et les mutants ont presque toujours des cellules découvertes, donc on les répare. Une fenêtre améliore presque toujours (24 sur 26), pour 0,2 à 0,6 unité.
  - [ ] **Fenêtre sur bench_4 et bench_5, essai exploratoire** (plan du 2026-11-30, après la série de bench_3) :
    - Intérêt : sur bench_4, l'optimum prouvé est 10, alors que la meilleure exécution de la campagne de Mély atteint 22 (configuration candidate, environ 3 200 unités ; configuration qualité, environ 3 600 unités, médiane 31). bench_5 (optimum 267) n'a encore aucun résultat mémétique.
    - [x] **Fumée au Mac** (2026-11-30, graine 0, `fenetre_k24` et `libre_k1`) :
      - au budget 60, aucune fenêtre : tous les individus ont encore des cellules découvertes, et les deux trajectoires sont identiques ;
      - au budget 300, sur **bench_4** : la population est réparée à la génération 15, puis 226 fenêtres de 19 à 24 variables (0,21 unité par appel). La fenêtre atteint **10, l'optimum prouvé**, alors que `libre_k1` reste bloqué à 44 (Mély : au mieux 22 avec environ 3 200 unités) ;
      - au budget 300, sur **bench_5** : le meilleur garde une cellule sans personne pendant 30 générations. La réparation par 1 employé ne la couvre pas, donc la fenêtre ne s'active jamais. C'est le goulot que la calibration annonçait (k = 1 répare 2 horaires sur 33, k = 3 en répare 24).
    - [x] **Série exploratoire sur le serveur** (faite le 2026-12-01, rapport `experiments/analysis/bench45_fenetre.md`) :
      - **bench_4** : `fenetre_k24` gagne les 7 graines contre `libre_k1` à chaque budget ; médiane **11** à 1 000 unités (témoin : 36), **2 graines à l'optimum 10**. Mély : au mieux 22, médiane 28, avec environ 3 200 unités ;
      - **bench_5** : la réparation par 1 employé l'emporte (médiane **271** à 1 000 unités, meilleure 269 pour un optimum de 267 ; `r2` et `r3` : 277). Les réparations par 2 ou 3 employés coûtent 2,7 et 4,9 unités par appel : 22 et 11 générations seulement. Avec 1 000 unités, `r1` trouve un horaire faisable vers 155 unités : la fumée de 300 unités était trop courte ;
      - plan d'origine (image Docker `memetic-pipeline-pascal-10k-exp`), 7 graines par configuration, arrêt à 1 000 unités (plafond 400 générations), lue aussi à 300 avec `compare_at_budget` :
      - bench_4 : `bench4_fenetre_k24` et le témoin apparié `bench4_libre_k1` ;
      - bench_5 : `bench5_fenetre_k24_r1`, `_r2` et `_r3`, avec une réparation par 1, 2 ou 3 employés. Le témoin `libre_k1` y serait identique à `_r1` tant que la population n'est pas réparée ; les variantes de réparation préparent l'hybride (escalade de la réparation).
      - 35 exécutions, environ 4 à 5 heures sur 8 processus. On compare aussi, sans appariement, aux configurations de Mély sur bench_4, qui ont dépensé environ trois fois plus.
    - [ ] Selon les résultats : 21 graines sur l'instance la plus intéressante, puis comparaison au témoin fort de 10j (CP-SAT avec son portefeuille).
  - [ ] **Stratégie hybride** (plan du 2026-11-30, accepté par Pascal). Elle part de trois constats des séries :
    - **La réparation est le goulot.** Sur bench_3, réparer en libérant 1 employé suffit (83 % des appels de `fenetre_k24`, 0,16 unité par appel). Sur bench_5, une cellule sans personne résiste pendant 30 générations : un employé tiré au hasard n'est presque jamais celui qui pourrait la couvrir. Tant qu'elle persiste, la fenêtre ne s'active jamais.
    - **Les fenêtres sont efficaces, mais tirées au hasard** : elles améliorent l'horaire 30 % du temps, pour 0,58 unité par appel.
    - **Les gros voisinages paient, mais tuent l'évolution** : `libre_k3` ne fait que 4 générations.
    - [x] **Étape 1 : réparation guidée par la couverture, sans état** (faite le 2026-11-30) : `time_window` gagne `repair = "targeted_window"` et `window_choice = "cost_weighted"` ; les valeurs par défaut gardent le comportement d'origine (trajectoire de `bench3_fenetre_k24` s00 identique). Fumée au Mac, bench_5, graine 0, 300 unités :
      - réparation guidée : population réparée à la génération 6, coût 290 (optimum 267), contre 1 000 322 (une cellule sans personne pendant 30 générations) avec la réparation par 1 employé. 140 appels de réparation sur 144 améliorent, aucun repli sur les employés ;
      - mais les fenêtres de réparation coûtent 2,3 unités par appel : seulement 7 générations ;
      - [x] **Cible de réparation calibrée** (2026-11-30, `experiments/analysis/bench34_calibration_reparation.md`, bench_3 et bench_4) : paramètre `repair_target_variables`, **16 par défaut**. 16 couvre plus de 80 % des cellules d'une cible de 24, pour 7 à 15 % de son effort. Mais une réparation complète en un seul appel demande des employés entiers (3 employés : 78 horaires réparés sur 98 sur bench_3 ; fenêtre de 24 : 24). Ce compromis revient à l'ALNS, avec un plancher de probabilité par voisinage pour que les petites fenêtres, très rentables par unité d'effort, ne prennent pas toute la place ;
      - [x] calibration de la réparation sur bench_5 (2026-12-01, section de `experiments/analysis/bench45_fenetre.md`) : la cible 8 reste la plus rentable (158 cellules par unité, contre 21 pour 1 employé) ; la cible 16 coûte 0,67 unité par appel, plus qu'un employé entier, pour autant de cellules. Variante à essayer sur bench_5 : réparation par la cible 8 et 1 employé seulement ;
      - le centre pondéré n'a pas encore joué : la population n'est réparée qu'à la génération 6, juste avant la fin du budget. Il faudra un budget plus long.
      - Plan d'origine :
      - Si l'horaire a des cellules découvertes, on choisit la pire avec `CostEvaluator.cell_costs`, et on libère une **fenêtre centrée sur cette cellule**, chez tous les employés, avec la même cible de K variables (24 au départ). On se replie sur des employés entiers si aucune fenêtre ne convient, ou pour les employés structurellement infaisables (D11).
      - Pourquoi centrée : une fenêtre placée au hasard ne couvre que les cellules qui tombent dedans (6 horaires réparés sur 362 dans la calibration). Centrée sur la cellule, elle libère précisément les variables des employés qui peuvent la couvrir.
      - Même mécanique pour l'amélioration (ancien item « guidé par la couverture », `window_choice = cost_weighted`) : choisir le centre de la fenêtre avec une probabilité proportionnelle au coût de la période (`period_costs`), plus un plancher, plutôt qu'uniformément.
      - Le voisinage reste sans état, donc compatible avec D7 (tâches indépendantes, exécution parallèle possible).
      - Test décisif : la fumée de bench_5, où la réparation par employés aléatoires échoue. Puis comparaison à `fenetre_k24` sur bench_3.
      - La calibration ne mesure pas les fenêtres centrées sur une cellule : recalibrer K pour la réparation si les appels plafonnent.
    - [x] **Étape 2 : choix adaptatif des voisinages (ALNS)** (fait le 2026-11-30) : `AdaptiveNeighborhood` (`src/memetic/adaptive.py`), nom `adaptive` au catalogue ; `Release.operator` ; enregistrement `adaptive_weights` par génération. Fumées au Mac, graine 0 :
      - reproductible : deux exécutions identiques, poids compris ;
      - bench_3, 330 unités : **16 (l'optimum) dès 100 unités**, en 180 générations, avec le portefeuille par défaut. `fenetre_k24` finit à 17. Avec aussi 2 et 3 employés dans la réparation : 17, en 49 générations, parce que l'exploration coûte cher ;
      - bench_5, 300 unités : **277** (optimum 267) en 55 générations, contre 290 pour la réparation ciblée seule et 284 avec 2 et 3 employés ;
      - **portefeuille de réparation par défaut** : fenêtres ciblées 8 et 16, et 1 employé entier. Les poids finissent par favoriser la fenêtre de réparation de cible 8 (probabilité de 0,56 à 0,70).
      - Plan d'origine :
      - Un portefeuille de voisinages : réparation guidée (cibles 8 et 16), réparation par 1, 2 ou 3 employés, fenêtres d'amélioration de plusieurs tailles. **Plancher de probabilité** par voisinage (calibration de la réparation). Chacun a un poids, mis à jour selon le **gain par unité d'effort** (décision de Pascal), plutôt que le taux de succès. Une fenêtre qui améliore 3 fois sur 10 mais gagne gros doit compter plus qu'une réparation qui réussit presque toujours mais gagne peu.
      - Deux jeux de poids : un pour les horaires à réparer, un pour ceux à améliorer.
      - **Reproductibilité (D7)** : les poids ne changent qu'entre les lots. Le voisinage s'abonne au hub, comme `EffortBudget`, et apprend des événements `LocalSearchDone`, que le moteur émet dans un ordre déterministe. Pendant un lot, les poids sont figés : deux exécutions de même graine restent identiques, et un exécuteur parallèle restera possible.
      - L'événement doit dire quel voisinage du portefeuille a servi : à ajouter à `Release` ou à `LocalSearchResult`.
      - La taille adaptative (ancien item : augmenter k en cas de stagnation, le ramener en cas d'amélioration) devient un cas particulier : des voisinages de plusieurs tailles dans le portefeuille.
    - [ ] **Étape 3 : séries** sur bench_3 (`adaptive` contre `fenetre_k24`, 21 graines, 330 unités), puis sur bench_4 et bench_5 (contre l'essai exploratoire en cours).
      - [x] **bench_3** (faite le 2026-12-01, rapport `experiments/analysis/bench3_alns.md`) : l'ALNS converge **environ 2,5 fois plus vite** (médiane 17 dès 50 unités, contre 22 ; coût 20 en 23 unités contre 59 ; 21 graines gagnées sur 21 à 50 unités, p = 9,5·10⁻⁷), pour le même coût final (17, p = 1 à 330 unités ; 5 graines à l'optimum contre 4). Le gain vient des fenêtres de réparation de cible 8 (0,014 unité par appel) : 171 générations contre 75.
      - **Défaut constaté** : en amélioration, la fenêtre de 24 garde la plus grande probabilité (0,55) et la moitié de l'effort, alors qu'elle rapporte 6 fois moins par unité d'effort que la fenêtre de 16. La récompense est normalisée génération par génération, et les appels d'amélioration y sont rares (2 en médiane) : elle mesure qui a amélioré dans la génération. Piste : accumuler gain et effort sur plusieurs générations (moyennes exponentielles), puis prendre leur rapport.
      - [x] **Mémoire de la récompense** (2026-12-01) : paramètre `reward_memory` (λ) ; gain et effort cumulés avec escompte d'une génération à l'autre, score = leur rapport ; λ = 0 garde le comportement d'origine ; **λ = 0,9 par défaut** depuis la série λ. Fumée au Mac, bench_3, graines 0 à 3, 330 unités, λ = 0,9 contre 0 : la fenêtre d'amélioration de 16 passe de 0,51 à 0,76 de probabilité moyenne, la fenêtre de 24 de 50 % à 34 % de l'effort, environ 25 % de générations en plus ; coût inchangé (bench_3 plafonne).
      - [x] **Série λ sur bench_4 et bench_5** (serveur, faite le 2026-12-01, rapport `experiments/analysis/bench45_alns_lambda.md`) : `bench4_alns_m00`, `bench4_alns_m09`, `bench5_alns_m00`, `bench5_alns_m09` ; 7 graines, 1 000 unités, plafond 800 générations ; références `bench4_fenetre_k24` et `bench5_fenetre_k24_r1`.
        - λ = 0,9 corrige l'allocation : la fenêtre d'amélioration de 16 passe d'environ 45 % à 72 % des appels d'amélioration ; 6 à 30 % de générations en plus. Descente plus rapide (bench_4 : coût 20 en 35 unités contre 57 ; bench_5 : coût 275 en 226 contre 280), même coût final ; aucun écart significatif sur 7 graines (bench_4 à 1 000 unités : médiane 12 contre 11, p = 0,44).
        - Contre la fenêtre seule : convergence 2 à 3 fois plus rapide (bench_4 : coût 20 en 35 à 57 unités contre 119 ; bench_5 : faisable à 100 unités sur 7 graines contre 0), même coût final.
        - **Décision de Pascal : λ = 0,9 par défaut** (`AdaptiveDefaults.REWARD_MEMORY`), et base de l'étude des croisements (10i).
      - Constat (2026-12-01) : le portefeuille entrelacé du témoin de 10j (`interleave_search`) est déjà actif dans nos sous-problèmes, parce que `fzn-cp-sat` le pose de lui-même en recherche libre avec un seul thread. Option essayée puis retirée : trajectoires identiques au bit près. Le témoin monothread de 10j tourne sans `-f` (recherche fixe plus LNS) : une variante avec `-f` serait le vrai témoin fort monothread.
      - Configurations `bench3_alns` prêtes (serveur) : celles de `bench3_fenetre_k24`, avec `adaptive` par défaut et un plafond de 400 générations. L'ALNS fait environ 180 générations dans 330 unités, alors que `fenetre_k24` n'a jamais dépassé 85 générations sous son plafond de 200. L'essai en cours sur bench_5 (réparation par 1, 2 ou 3 employés) sert de référence pour la réparation.
- [ ] **Portefeuille dans les sous-problèmes :**
  - `threads` > 1 dans `SolverAdapter`, avec l'effort compté en CPU ;
  - ça rendrait peut-être les voisinages 3 et 4 utilisables ;
  - reproductibilité à vérifier, sinon la noter dans le rapport.
- [ ] **Petites idées**, si le temps le permet :
  - briser la symétrie entre les employés libérés, qui sont interchangeables ;
  - partir de la solution courante avec `warm_start` (prise en charge par `fzn-cp-sat` à vérifier).
- [ ] **Synthèse :** `experiments/analysis/bench3_recherche_locale.md`. Reprendre ensuite la meilleure combinaison sur bench_2, pour vérifier qu'elle ne dégrade rien.

## Priorité 3 — 10i : explorer d'autres croisements **(C)** — proposition de Pascal, 2026-11-26 ; après 10k
**Intuition de Pascal :** c'est le croisement qui reste à exploiter pour tirer plus de l'algorithme.

**Cadre :** la thèse de 10f, selon laquelle le croisement est un compromis entre la **distance** aux parents et la **réparabilité**.
- Un seul croisement existe (`uniform_gene`), et il ignore la permutation des employés (limite D3).
- Chaque nouveau croisement entre au catalogue et se compare à `uniform_gene` ~~sur bench_2 et bench_3, avec la configuration économique (21 graines)~~.
- Critères de comparaison : coût, effort cumulé, et distance et réparabilité des enfants.
- **Révision du 2026-12-01** (décisions de Pascal) :
  - **base des comparaisons : l'ALNS de 10k, avec λ = 0,9** (`reward_memory`, défaut depuis la série λ, `bench45_alns_lambda.md`) ;
  - **instances : bench_3 et bench_4**, à effort égal (`compare_at_budget`). bench_2 est saturé (21 graines sur 21 à l'optimum) ;
  - pourquoi le croisement compte maintenant : le témoin de 10j (`temoin_portefeuille.md`) montre que CP-SAT seul, qui fait déjà de la LNS, est très fort. Le croisement est ce que l'algorithme génétique ajoute à une LNS ;
  - le témoin fort (1+1) de 10e n'est pas prioritaire : on le roulera pendant la rédaction du rapport, si la question « mieux qu'une marche aléatoire ? » n'est pas réglée de façon convaincante.

**Travail, dans l'ordre :**
- [ ] **Mesure d'abord :** distance des enfants à leurs parents, et faisabilité avant et après la recherche locale, par opérateur. C'est la deuxième expérience de 10f, et le critère qui permet de comparer les croisements autrement que par le coût final. Branche `etape-10i-mesure-croisement`, plan du 2026-12-01 :
  - [x] **Distance entre horaires** (`src/model/distance.py`, fait le 2026-12-01 ; 0,035 ms pour deux grilles 8 × 48) :
    - les employés sont interchangeables : la distance de deux horaires est le nombre minimal de cellules employé × période qui diffèrent, sur le meilleur appariement des employés ;
    - l'appariement est un problème d'affectation, résolu par l'**algorithme hongrois** (Kuhn-Munkres, en E³), écrit dans le projet plutôt que d'ajouter scipy (pas de changement de l'image Docker) ;
    - distance normalisée par le nombre de cellules, dans [0, 1] ;
    - tests : comparaison à la force brute sur des petites matrices aléatoires ; distance nulle entre un horaire et une permutation de ses employés ; symétrie ; cas limites (un employé, horaires identiques) ;
    - l'appariement servira aussi au croisement avec alignement des employés.
  - [x] **Parents dans les événements** (fait le 2026-12-01) : un événement `OffspringCreated` (génération, origine, opérateur, parents, enfant avant la recherche locale), émis depuis le fil principal juste avant `LocalSearchDone`, pour rester compatible avec D7. Les mutants ont un seul parent.
  - [x] **Collecteur `OffspringDistanceCollector`** et clé de résultats (fait le 2026-12-01 ; script `analyze_offspring_distances` ; ajouts de Pascal : distance entre les parents et équilibre de l'enfant entre eux, pour séparer l'opérateur de la diversité de la population, et survie à la sélection, critère d'utilité) :
    - par opérateur (croisement, mutation) : distance de l'enfant au parent le plus proche et au plus éloigné, avant et après la recherche locale ;
    - croisée avec la faisabilité avant et après la recherche locale ;
    - totaux et histogrammes cumulés par génération, comme `SubproblemSizeCollector` ;
    - script d'analyse et tests.
  - [x] **Témoin sans croisement** (configurations prêtes le 2026-12-01) : NR = 0, NM = 18, soit 18 enfants par génération comme NR = 3 (2 enfants par croisement) plus NM = 12 ; base ALNS à λ = 0,9 : il situe les mutants sur l'axe distance–réparabilité.
  - [x] **Série de mesure** (faite le 2026-12-02, rapport `experiments/analysis/bench34_croisement_mesure.md`) : `bench3_croisement_uniforme`, `bench3_sans_croisement` (330 unités), `bench4_croisement_uniforme`, `bench4_sans_croisement` (1 000 unités) ; 21 graines, ALNS à λ = 0,9.
    - bench_3 : le croisement n'apporte rien (p ≥ 0,42 à tous les budgets ; optimum 4 graines contre 5).
    - **bench_4 : sans croisement fait mieux** : médiane 12 contre 14 à 300 unités (p = 0,046), 11 contre 13 à 600 (p = 0,035), 11 contre 12 à 1 000 (p = 0,082) ; optimum 10 graines sur 21 contre 4 (Fisher p = 0,10).
    - Courbe distance–réparabilité (bench_4) : 35 % des enfants du croisement à moins de 0,05 d'un parent (70 % faisables après la recherche locale), 16 % entre 0,05 et 0,10 (33 %), **49 % à 0,10 et plus (2,5 %)** ; ces derniers coûtent autant par appel, soit environ 15 % de l'effort de la série.
    - Défaut d'alignement visible : plus proche + plus éloigné = 0,330 > distance des parents 0,302 ; 38 % des enfants à plus de 0,15, hors d'atteinte d'un enfant « entre » ses parents. Prédiction : `aligned_uniform` reporte cette masse sous 0,15.
    - **Référence de 10i : `bench4_sans_croisement`**, la barre à franchir.
- [ ] **Croisement avec alignement des employés (D3) :**
  - apparier les employés des deux parents avant l'échange uniforme, par une affectation de coût minimal sur la distance des grilles employé × période (l'algorithme hongrois de la mesure) ;
  - les enfants restent plus près de leurs deux parents ;
  - c'est le croisement le plus simple qui corrige un défaut connu.
  - [x] **Implantation** (branche `etape-10i-croisement-alignement`, 2026-12-01) : `AlignedUniformCrossover`, nom `aligned_uniform` au catalogue. Chaque enfant est « entre » ses parents (`d(enfant, p1) + d(enfant, p2) = d(p1, p2)`) ; sans alignement, 84 à 97 % des enfants de génomes aléatoires dépassent la distance des parents. Même aléa que `uniform_gene` ; 0,1 ms par croisement. Tests écrits par Claude.
  - [ ] **Série allégée** (branche `etape-10i-serie-alignement`, 2026-12-02) : `bench4_croisement_aligne`, 21 graines, ALNS à λ = 0,9, arrêtée à 400 unités (plafond 600 générations).
    - Le but est de tenir en une heure environ ; une exécution de bench_4 à 1 000 unités prend environ 2 h sur le serveur.
    - Comparaison à 300 et 400 unités avec `bench4_sans_croisement` et `bench4_croisement_uniforme` tronqués, sur les mêmes graines ; à 300 unités, l'écart entre ces deux séries était déjà significatif (p = 0,046).
    - bench_3 est reporté : le croisement y était neutre. À compléter (bench_3, 1 000 unités) si le résultat le justifie.
    - [x] **Exécutée** (rapport `experiments/analysis/bench4_croisement_aligne.md`) : prédiction réfutée. Médiane 17 à 400 unités, contre 12 sans croisement (p = 0,0011) et 14 avec `uniform_gene` (p = 0,066). L'alignement corrige le défaut, mais la masse au-delà de 0,15 ne passe que de 38 % à 31 %, et la réparabilité par classe de distance ne change pas. La cause principale est la distance des parents (0,30) face au rayon de réparation (environ 0,05). Pas de complément sur bench_3.
- [ ] **Croisement glouton guidé par la couverture :**
  - les employés sont interchangeables, donc on dispose de 2E gènes chez les deux parents ;
  - on en choisit E, un à un, en minimisant le coût de couverture ;
  - ce croisement exploite la structure du problème.
  - [x] **Implantation** (branche `etape-10i-croisement-glouton`, 2026-12-02) : `GreedyCoverageCrossover`, nom `greedy_coverage` au catalogue. Le quart ajouté est tiré parmi les `candidate_count` meilleurs (défaut 2, pour que les deux enfants diffèrent). Environ 2 ms par croisement. Tests écrits par Claude.
  - [x] **Série** : `bench4_croisement_glouton`, sur le protocole allégé de `aligned_uniform` (21 graines, 400 unités, plafond 600 générations, `candidate_count` = 2 par défaut) ; configurations prêtes (branche `etape-10i-serie-glouton`, 2026-12-02).
    - Exécutée (rapport `experiments/analysis/bench4_croisement_glouton.md`) : premier croisement qui égale la série sans croisement (médiane 12 à 300 et 400 unités, p ≥ 0,18) ; nettement meilleur que `aligned_uniform` (p = 0,004). Descente plus rapide (coût 20 en 33 unités contre 42). À distance égale, ses enfants se réparent deux à dix fois plus souvent (30 % contre 8 à 10 % entre 0,10 et 0,15) : la réparabilité dépend aussi de la qualité de départ de l'enfant.
- [ ] **Croisement temporel :**
  - pour chaque employé, une coupe dans le temps : le début du quart vient d'un parent, la fin de l'autre ;
  - la recherche locale répare ensuite ;
  - c'est plus fin que l'échange de gènes entiers.
  - [x] **Implantation** (branche `etape-10i-croisement-temporel`, 2026-12-02) : `TemporalCutCrossover`, nom `temporal_cut` au catalogue. Parents alignés, une coupe commune à tout l'horaire. Tests écrits par Claude.
    - Constat au premier essai : un enfant coûte 3,2 unités de recherche locale (27 variables libérées), contre 0,07 pour un mutant, parce que les quarts cassés à la coupe sont tous libérés (D11). Réparation réussie pour 14 enfants sur 18.
  - [x] **Série** : `bench4_croisement_temporel`, protocole allégé (21 graines, 400 unités, plafond 600 générations) ; option (a) de Pascal : le croisement tel quel, malgré sa réparation coûteuse. Configurations prêtes (branche `etape-10i-serie-temporel`, 2026-12-02).
    - Exécutée (rapport `experiments/analysis/bench4_croisement_temporel.md`) : premier croisement qui bat nettement la série sans croisement. Médiane 10 (l'optimum) dès 200 unités, contre 12 à 13 (p = 0,008 à 0,024) ; 16 graines sur 21 à l'optimum à 300 unités, contre 5. Il bat aussi tous les autres croisements. Départ plus lent (coût 20 en 82 unités contre 42). 78 % des enfants sont réparés, 57 % même entre 0,15 et 0,25 de leur parent le plus proche : les quarts cassés à la coupe donnent à la recherche locale un grand sous-problème bien placé.
    - [x] **Témoin `cut_break`** (décision de Pascal, branche `etape-10i-temoin-coupe-cassante`, 2026-12-02) : sépare l'effet de la recombinaison de celui des grands sous-problèmes.
      - [x] Implantation : `CutBreakCrossover`, nom `cut_break`, paramètre `break_count` (défaut 1, calibré sur la série temporelle). Chaque enfant copie son parent et casse un quart qui chevauche une coupe tirée comme dans `temporal_cut`. Tests écrits par Claude.
      - [x] Série : `bench4_temoin_coupe_cassante` (rapport `experiments/analysis/bench4_temoin_coupe_cassante.md`) : le témoin = la mutation seule (médiane 12 à 400 unités, p = 0,99 contre la série sans croisement), nettement derrière `temporal_cut` (10, p = 0,0004 à 0,019). Même taille de sous-problème (18 contre 19,6 variables), mais la recherche locale ramène l'enfant chez son parent (0,026 contre 0,117 après). Le gain du croisement temporel vient de la recombinaison et du grand sous-problème réunis.
- [ ] **Croisement temporel à deux points** (idée de Pascal, 2026-12-02) : la généralisation naturelle du croisement temporel. Deux coupes `t1 < t2` ; le milieu de la journée vient du second parent.
  - [x] **Implantation** (branche `etape-10i-croisement-deux-points`, 2026-12-02) : paramètre `cut_count` (1 ou 2) de `TemporalCutCrossover`, sans nouveau nom au catalogue. Avec une coupe, enfants et tirages identiques à avant (vérifié sur 300 paires). Tests écrits par Claude.
  - [x] **Série sur bench_5** (décision de Pascal, branche `etape-10i-serie-deux-points`, 2026-12-02) : bench_4 est déjà à l'optimum avec une coupe. bench_5 n'a pas de références au protocole allégé : trois séries de 7 graines (0 à 6), 400 unités, en une vague de 21 exécutions (environ une heure). `bench5_croisement_deux_points`, `bench5_croisement_temporel` (une coupe), `bench5_sans_croisement` ; `bench5_alns_m09` (`uniform_gene`, mêmes réglages, 7 graines) tronqué à 400 unités sert de référence uniforme. À compléter à 21 graines si le résultat le justifie.
    - Exécutée (rapport `experiments/analysis/bench5_croisement_temporel.md`) : aucun écart significatif sur 7 graines. Le croisement temporel démarre lentement (317 contre 289 à 100 unités), puis passe devant la série sans croisement à 400 unités (275 contre 277, 6 graines sur 7, p = 0,078) ; il est encore dans sa première époque (27 générations, aucun restart). Deux coupes : derrière la coupe unique (277 contre 275, p = 0,19), à mettre de côté. `uniform_gene` est le meilleur à 400 unités sur bench_5 (273).
    - [x] **Complément à 1 000 unités** (décision de Pascal, branche `etape-10i-serie-bench5-1000`, 2026-12-02) : `bench5_croisement_temporel_1000` et `bench5_sans_croisement_1000`, 7 graines (0 à 6), plafond 800 générations, mêmes réglages que `bench5_alns_m09` (`uniform_gene`), qui sert de référence.
      - Exécuté (rapport `experiments/analysis/bench5_croisement_temporel_1000.md`) : le croisement temporel ne craque pas bench_5 (meilleure graine 268, optimum 267). Il bat nettement la série sans croisement (médiane 270 contre 274 à 1 000 unités, 7 graines sur 7, p = 0,016) et passe devant `uniform_gene` en médiane (273, p = 0,25). Départ lent : 66 générations en 1 000 unités.
- [x] **Croisement temporel à raccord propre** (décision de Pascal, 2026-12-02) : attaquer le départ lent de `temporal_cut` (chaque enfant coûte cher en réparation).
  - [x] **Implantation** (branche `etape-10i-croisement-raccord-propre`) : paramètre `junction` (`free` par défaut, ou `clean`) de `TemporalCutCrossover`. Un raccord libre infaisable devient le découpage faisable le plus proche. Raccord libre identique à avant (600 paires). Tests écrits par Claude.
  - Prédiction (d'après le témoin `cut_break` et l'interpolation) : départ plus rapide, mais sans grand sous-problème autour de la coupe, le croisement risque de retomber au niveau du croisement uniforme.
  - [x] **Séries** (décision de Pascal, branche `etape-10i-serie-raccord-propre`) : `bench4_croisement_raccord_propre` (21 graines, 400 unités) et `bench5_croisement_raccord_propre_1000` (7 graines, 1 000 unités), en même temps ; réglages des séries à raccord libre, sauf `junction`.
    - Exécutées (rapport `experiments/analysis/croisement_raccord_propre.md`) : prédiction confirmée. Un enfant coûte autant qu'un mutant (13 variables, 0,08 unité sur bench_4) et le départ est plus rapide (bench_5 : 277 contre 285 à 200 unités, 7 graines sur 7, p = 0,016). Mais l'avantage disparaît. Sur bench_4, médiane 12 à 400 unités, comme la mutation seule (p = 0,69), nettement derrière le raccord libre (10, p = 0,005). Sur bench_5, 272 à 1 000 unités, au niveau de `uniform_gene` (273), derrière le raccord libre (270, 5 graines sur 7, p = 0,25). La réparation coûteuse du raccord libre est le mécanisme du gain, pas un défaut.
- [ ] **Croisement par extrapolation du consensus** (décision de Pascal, 2026-12-02, d'après EDX de Sakuma et Kobayashi, GECCO 2000) : explorer ce que la population a figé.
  - Constat du papier : les croisements par interpolation (JOX) gardent plus de 99 % des enfants entre les parents, et la population converge. EDX part d'un parent et marche dans son voisinage en s'éloignant de l'autre parent (probabilité `p_ex` = 0,66 à 0,75), guidé par le coût ; il est appliqué à 10 à 25 % des paires, JOX au reste.
  - Transposition (option (a)) : l'enfant est une copie du parent A ; sa recherche locale libère une fenêtre de temps limitée aux variables où A et B **s'accordent**, et doit en changer au moins une. Dans le consensus, s'éloigner de A, c'est s'éloigner de B. Sans borne de coût, comme l'acceptation de Metropolis d'EDX ; modèle assoupli, pour que le sous-problème reste satisfiable.
  - [x] **Implantation** (branche `etape-10i-croisement-consensus`) :
    - le moteur laisse un croisement fournir, pour chaque enfant, le voisinage de sa recherche locale (`FocusedChild`) et le nom de l'opérateur qui l'a produit ; les croisements existants ne changent pas ;
    - `LocalSolver.improve_focused` : voisinage imposé, contrainte « au moins une variable libérée change », sans borne de coût ;
    - `ConsensusCrossover` (`consensus`) : parents alignés, fenêtre centrée sur une variable du consensus, au plus `target_variables` variables ;
    - `MixedCrossover` (`mixed`) : tire un croisement parmi plusieurs selon leurs poids, pour mélanger le consensus au croisement temporel comme EDX à JOX ;
    - tests écrits par Claude ; essai au Mac (bench_4, 60 unités) : les enfants du consensus, copies exactes, finissent à 0,087 de leur parent après la recherche locale.
  - [x] **Série** : `bench4_croisement_consensus`, protocole allégé (21 graines, 400 unités, plafond 600 générations), mélange `temporal_cut` 0,75 / `consensus` 0,25 (2026-12-03). Départ plus rapide (médiane 13 contre 18 à 100 unités, p = 0,024), même fin (17 graines à l'optimum contre 16, p = 0,77). Rapport : `experiments/analysis/croisement_consensus.md`.
  - [x] **Série** : `bench5_croisement_consensus_1000`, 7 graines, 1 000 unités, plafond 800 générations, même mélange, à comparer à `bench5_croisement_temporel_1000` (le départ y est lent) ; configurations prêtes (branche `etape-10i-serie-consensus-bench5`, 2026-12-03), lancée sur le serveur. Fait (2026-12-03) : pas d'effet (270 contre 270 à 1 000 unités, p = 0,88).
  - [x] **Série** : `bench4_croisement_consensus_moitie`, protocole allégé (21 graines, 400 unités), mélange `temporal_cut` 0,5 / `consensus` 0,5 (davantage de brassage, demande de Pascal), à comparer à `bench4_croisement_temporel` et au mélange 0,75 / 0,25 ; même branche, lancée sur le serveur en parallèle de bench_5. Fait (2026-12-03) : optimum plus tard (13 graines contre 16 à 400 unités, p = 0,74). Rapport : `experiments/analysis/croisement_consensus.md`.
- [x] **Croisement temporel sans appariement** (demande de Pascal, 2026-12-04) : témoin de l'appariement des employés.
  - [x] **Implantation** (branche `etape-10i-croisement-sans-appariement`) : paramètre `align` (`true` par défaut) de `TemporalCutCrossover`. Avec `align = false`, l'employé `i` prend le début du quart de l'employé `i` d'un parent et la fin de celui de l'employé `i` de l'autre ; mêmes tirages des coupes. Tests écrits par Claude.
  - [x] **Série** : `bench4_croisement_sans_appariement`, 21 graines, 400 unités, réglages de `bench4_croisement_temporel` sauf `align`, sur le serveur. Fait (2026-12-04) : **mieux sans appariement**. Départ plus rapide (médiane 11 contre 18 à 100 unités, p = 0,014), 19 graines à l'optimum contre 16 à 400 unités (p = 0,45). Rapport : `experiments/analysis/bench4_croisement_sans_appariement.md`.
- [x] **Interdiction de l'inceste** (demande de Pascal, 2026-12-04) : ne pas croiser deux parents trop proches, qui donneraient une quasi-copie. Avec appariement, quand la population converge, 57 % des enfants sont à moins de 0,05 de leur parent le plus proche (37 % sans appariement) : leur réparation est perdue. Un enfant « entre » ses parents est au plus à la moitié de leur distance de son parent le plus proche : un seuil de 0,10 sur la distance des parents vise ces quasi-copies.
  - [x] **Implantation** (branche `etape-10i-parents-distants`) : `DistantPairSelector` (`distant_pairs`), qui enveloppe le tournoi. Second parent retiré jusqu'à ce que la distance au premier atteigne `min_distance` (seuil fixe, 0,10 par défaut), au plus `max_tries` fois ; sinon repli sur le candidat le plus éloigné. Distance avec ou sans appariement des employés (`align`), à accorder avec celui du croisement. Le sélecteur de parents devient un rôle du catalogue (`parent_selector`, `tournament` par défaut). Code et tests écrits par Claude (règle pédagogique suspendue par Pascal, 2026-12-04).
  - [x] **Séries** (décision de Pascal, 2026-12-04 : les deux distances) : 21 graines, 400 unités, réglages de `bench4_croisement_sans_appariement` plus `distant_pairs` (`min_distance` 0,10), configurations prêtes ; à comparer à `bench4_croisement_sans_appariement`. Suivre la classe de distance des enfants (`OffspringDistanceCollector`), les refus et les replis (`parent_pairing`).
    - `bench4_parents_distants` : `align = false`, comme le croisement. Essai au Mac : sans appariement, les parents sont à 0,6-0,7, donc le seuil n'écarte presque que les clones.
    - `bench4_parents_distants_apparies` : `align = true`. Les parents des quasi-copies sont à 0,18 en moyenne en distance appariée, contre 0,34 à 0,48 pour les autres enfants.
    - Fait (2026-12-04) : **21 graines sur 21 à l'optimum** à 400 unités dans les deux séries, contre 19 pour la base (p = 0,5). Effort médian 129 unités contre 152. Le seuil n'écarte presque que les couples d'un individu avec lui-même (0,2 refus par couple, aucun repli) ; les deux distances donnent presque les mêmes séries. Rapport : `experiments/analysis/bench4_parents_distants.md`.
  - Plus tard : seuil adaptatif à la CHC (Eshelman, 1991), qui baisse quand plus aucun couple ne passe, et plafond de distance (bande) si les enfants deviennent irréparables.
- [x] **Croisement LOX** (demande de Pascal, 2026-12-04 ; Falkenauer et Bouffouix, 1991) : transposition choisie par Pascal, sur les employés.
  - [x] **Implantation** (branche `etape-10i-croisement-lox`) : `LinearOrderCrossover`, nom `linear_order` au catalogue. Segment du premier parent en place ; le reste vient du second parent, dans son ordre, en sautant les quarts appariés au segment (algorithme hongrois). À la position des employés près, c'est `aligned_uniform` avec un masque contigu : la loi du masque est la seule différence. Tests écrits par Claude.
  - [x] **Série courte** : `bench4_croisement_lox`, 7 graines (0 à 6), 400 unités, réglages de `bench4_croisement_temporel` sauf le croisement ; à comparer à `bench4_croisement_aligne`, `bench4_croisement_temporel` et `bench4_sans_croisement` sur les mêmes graines. Prédiction : comme `aligned_uniform`, qui perd contre la série sans croisement.
    - Fait (2026-12-04) : prédiction confirmée. Médiane 14 à 400 unités, 1 graine sur 7 à l'optimum, comme les croisements uniformes (`aligned_uniform` 15, sans croisement 12 ; temporel 10, 5 sur 7). Rapport : `experiments/analysis/bench4_croisement_lox.md`.
- [x] **Croisement temporel à coupe guidée par le coût** (proposition de Claude, choisie par Pascal le 2026-12-05) : la coupe de chaque enfant prend le meilleur début et la meilleure fin des deux parents, selon leur coût par période.
  - [x] **Implantation** (branche `etape-10i-coupe-guidee`) : `GuidedCutCrossover`, nom `guided_cut` au catalogue ; tirage parmi les `candidate_count` (4) meilleures coupes, égalités gardées. Tests écrits par Claude.
  - [x] **Séries courtes** (7 graines, 0 à 6) : `bench4_coupe_guidee` (400 unités) contre `bench4_parents_distants` ; `bench5_coupe_guidee_1000` contre `bench5_parents_distants_1000`, la configuration retenue sur bench_4 (sans appariement, parents distants) portée sur bench_5. Critères : effort pour atteindre l'optimum de bench_4, coût de bench_5 à 1 000 unités.
    - Fait (2026-12-05) : pas de gain. bench_4 : optimum sur 7 graines dans les deux séries, effort médian 184 contre 114 (p = 0,81). bench_5 : 273 contre 273 à 1 000 unités. Les enfants sont plus proches du meilleur parent. Constat à part : sur bench_5, la configuration de bench_4 (sans appariement, parents distants) fait moins bien que le croisement temporel apparié (273 contre 270, p ≈ 0,03 de 400 à 800 unités). Rapport : `experiments/analysis/croisement_coupe_guidee.md`.
- [x] **Croisement en un point classique sur la suite de blocs** (demande de Pascal, 2026-12-05) : au moins une mention du croisement en un point de manuel dans le rapport.
  - [x] **Implantation** (branche `etape-10i-croisement-un-point`) : `OnePointBlockCrossover`, nom `one_point` au catalogue, sans appariement. Tests écrits par Claude.
  - [x] **Série courte** : `bench4_croisement_un_point`, 7 graines (0 à 6), 400 unités, réglages de `bench4_croisement_temporel` sauf le croisement. Prédiction (écrite avant la série) : comme `uniform_gene` (médiane d'environ 14, au plus 1 graine sur 7 à l'optimum). La linéarisation « employé d'abord » regroupe les gènes par employé, alors que le coût lie les employés à une même période.
    - Fait (2026-12-05) : prédiction confirmée. Médiane 16 à 400 unités, 1 graine sur 7 à l'optimum ; moins bien que le croisement temporel sur 5 graines, mieux sur aucune (p = 0,063). Rapport : `experiments/analysis/bench4_croisement_un_point.md`.
- [x] **Témoin « GA seul »** (demande de Pascal, 2026-12-05) : ce que l'algorithme génétique fait sans aucun appel au solveur. Idéalement, montrer que le coût minimum et moyen s'approchent de l'optimum.
  - [x] **Implantation** (branche `etape-10i-temoin-genetique-seul`) : `IdentityLocalSolver` et le réglage `local_search` de l'assemblage (`false` : aucun appel au solveur, même à l'initialisation). Tests écrits par Claude.
  - [x] **Pilote** (graine 0, population 100, NR = 50, NM = 50, restart après 100 générations) : 94 sur bench_1 (optimum) et 39 sur bench_2 (optimum 38) en 3 000 générations ; bench_4 reste infaisable (1 violation avec `temporal_cut`, 2 à 4 avec `uniform_gene`).
  - [x] **Séries** : `bench{1..5}_ga_seul_uniforme` et `bench{1..5}_ga_seul_temporel` (`temporal_cut` sans appariement), 7 graines, 3 000 générations (450 000 individus évalués). Pas d'axe d'effort commun avec le mémétique (aucun temps déterministe) : le témoin montre où le GA seul plafonne, en générations et en individus évalués.
    - Fait (2026-12-05) : bench_1 et bench_2 à l'optimum ou tout près (10 exécutions sur 28 à l'optimum, toutes à 1 à 3 près) ; bench_3 à bench_5 jamais faisables en 3 000 générations. Rapport : `experiments/analysis/temoin_ga_seul.md`. Résultats bruts hors du dépôt (186 Mo, décision de Pascal).
  - [x] **Figure de convergence** (demande de Pascal) : coût minimum et coût moyen superposés, en fonction des générations, bench_1 à bench_5 (`rapport/figure_ga_seul.tex`, données `rapport/data/`).
  - [x] **Pourquoi le GA seul plafonne sur bench_3 à bench_5** (question de Pascal, 2026-12-05 : manque de diversité, en particulier de la population initiale ?). Constat : avec `temporal_cut`, la population n'a plus que 1 à 4 coûts distincts à la fin ; mais les ~27 redémarrages par exécution renouvellent la population sans effet, et `shift_start` ne peut changer ni les activités ni les durées. Deux séries de 7 graines sur bench_3 à bench_5 (branche `etape-10i-mutation-melangee`) :
    - pas manquants : `bench{3..5}_ga_seul_mutations`, mutation mélangée (`MixedMutation` : `shift_start`, `activity`, `block_boundary`, poids égaux) ;
    - diversité : `bench{3..5}_ga_seul_pop500`, population 500 et 600 générations (mêmes 450 000 individus évalués), restart après 20 générations.
    - Fait (2026-12-05) : ni l'un ni l'autre ne lève le plateau (chacun mieux sur 5 graines sur 7 par instance, non significatif ; aucune exécution faisable). La population de 500 garde 30 à 180 coûts distincts et plafonne quand même. Cause : une barrière de faisabilité. Les violations restantes sont surtout des quarts de durée hors bornes, qu'aucune mutation ne répare, et le coût pénalisé rend ces compromis stables. Rapport : section 5 de `experiments/analysis/temoin_ga_seul.md`.
  - [x] **Biais du tirage des quarts** (question de Pascal, 2026-12-05) : `random_gene` distribue le surplus des durées période par période (loi multinomiale). Sur bench_4, 35 % des structures valides ne sont jamais tirées en 200 000 quarts ; les quarts des solutions optimales (blocs déséquilibrés) y sont 10 à 100 fois moins probables qu'en tirage uniforme. Option `duration_sampling = "uniform"` (branche `etape-10i-tirage-uniforme`) ; séries `bench{3..5}_ga_seul_{uniforme,temporel}_quarts_uniformes`, 7 graines. Prédiction : plateau plus bas, surtout avec `uniform_gene` ; les quarts cassés de `temporal_cut` restent.
    - Fait (2026-12-05) : aide `uniform_gene` (mieux sur 5, 5 et 7 graines sur 7 ; bench_5 p = 0,016 ; une graine faisable sur bench_3), sans effet sur `temporal_cut`. Section 6 de `experiments/analysis/temoin_ga_seul.md`.
  - [x] **Raccord propre dans le GA seul** (question de Pascal, 2026-12-05 : compenser la casse du croisement temporel). `bench{3..5}_ga_seul_raccord_propre`, 7 graines : `temporal_cut` sans appariement, `junction = "clean"`, sinon réglages de `ga_seul_temporel`. Sans recherche locale, la casse ne sert à rien et bloque ; le raccord propre garde la recherche dans la région structurellement faisable. Prédiction : plus aucune violation structurelle, plateau de cellules découvertes plus bas ; faisabilité possible sur bench_3, douteuse sur bench_4 et bench_5. Contraste attendu avec le mémétique, où le raccord propre perdait (bench_4 : 12 contre 10).
    - Fait (2026-12-05) : lève la barrière sur bench_3 (5 graines faisables sur 7, coûts 45 à 54) et bench_4 (4 sur 7, 53 à 86) ; bench_5 à 1 à 6 violations. Plus aucune violation structurelle. Contraste avec le mémétique, où il perdait. Section 6 de `experiments/analysis/temoin_ga_seul.md`.
  - [x] **Courbe du raccord propre dans la figure de convergence** (demande de Pascal, 2026-12-06) : colonnes `*_raccord_propre` des CSV `rapport/data/ga_seul_convergence_bench{3..5}.csv`, seconde courbe (orange) sur bench_3 à bench_5 dans `rapport/figure_ga_seul.tex`.
- [x] **Ratio croisements/mutations avec `temporal_cut`** (décision de Pascal, 2026-12-06). Le rejeu des graines du GA seul montre que le croisement produit le premier horaire faisable 8 fois sur 9. Or le ratio NR/NM = 3/12 de toutes les séries `temporal_cut` vient des essais de Mély, faits avec `uniform_gene`, un croisement qui nuisait (battu par `bench4_sans_croisement`) : jamais validé pour le croisement temporel.
  - Séries : `bench4_ratio_temporel_{6_6,8_2}` (400 unités) et `bench5_ratio_temporel_{6_6,8_2}_1000` (1 000 unités), 7 graines (0 à 6), 2·NR + NM = 18, sinon réglages de `bench4_croisement_temporel` et `bench5_croisement_temporel_1000`, les références 3/12.
  - Mesures : effort jusqu'à l'optimum sur bench_4, coût au budget sur bench_5 ; Wilcoxon apparié contre 3/12. Un enfant de `temporal_cut` coûte plus cher à réparer qu'un mutant : la comparaison se fait à effort égal (temps déterministe).
  - Fait (2026-12-06) : plus de croisements, c'est plus lent, et jamais mieux. 3/12 mène sur les deux instances (bench_4 à 200 unités : médiane 10 contre 15 et 19 ; bench_5 à 500 unités : 273 contre 276 et 279, 7 graines sur 7, p = 0,016) ; les autres ratios rattrapent en partie en fin de budget. Un enfant de `temporal_cut` coûte environ 6 fois plus d'effort qu'un mutant. Rapport : `experiments/analysis/ratio_temporel.md`.
- [x] **Nombre d'enfants par génération avec `temporal_cut`** (décision de Pascal, 2026-12-06 : « plus d'enfants, plus de diversité »). Second levier, indépendant du ratio : à part de croisements constante (un tiers), plus d'enfants par génération pour la même population de 18.
  - Séries : `bench4_lambda_temporel_{6_24,12_48}` (400 unités) et `bench5_lambda_temporel_{6_24,12_48}_1000` (1 000 unités), 7 graines (0 à 6) ; 36 et 72 enfants par génération ; sinon réglages des références 3/12 (18 enfants).
  - À effort égal, plus d'enfants par génération veut dire moins de générations : chaque génération explore plus largement, mais sélectionne 18 survivants parmi plus de candidats (pression de sélection plus forte). La stagnation reste de 10 générations, donc plus d'effort avant un restart : effet confondu, à garder en tête dans la lecture.
  - Fait (2026-12-06) : plus d'enfants, c'est pire, et moins de diversité, pas plus. bench_4 à 200 unités : médiane 10 (18 enfants) contre 17 (36) et 19 (72) ; bench_5 : 12/48 pire sur 7 graines sur 7 jusqu'à 500 unités. Coûts distincts dans la population : 8 contre 5 à 6 ; restarts : 3 contre 0 ou 1. Rapport : `experiments/analysis/enfants_par_generation_temporel.md`.
- [x] **Accouplement complémentaire dans le GA seul** (question de Pascal, 2026-12-06). Mesure préalable dans le mémétique (bench_4, 7 rejeux) : les paires complémentaires abondent (39 à 45 % des paires, au moins une par génération), le tournoi en tire déjà 56 à 67 % ; la jonction coûte plus que le gain prédit (environ 3 cellules non couvertes en médiane). Dans le GA seul, les coûts sont dominés par les cellules non couvertes : la complémentarité y porte sur les trous que le croisement comble.
  - [x] Implantation : `ComplementaryPairSelector` (`src/memetic/complementary.py`), catalogue `complementary_pairs` (`candidate_count`, 4 par défaut). Tests écrits par Claude (15).
  - [x] Séries : `bench{3..5}_ga_seul_complementaire`, 7 graines, réglages de `bench{3..5}_ga_seul_raccord_propre` (la référence) sauf le sélecteur de parents.
    - Fait (2026-12-06) : aucun effet significatif (bench_3 : 4 graines mieux, 3 pire, p = 0,94 ; bench_4 : 1 / 6, p = 0,27 ; bench_5 : 3 / 4, p = 0,69), bien que 88 à 98 % des couples soient complémentaires ; une graine de bench_5 devient faisable (328), la première du GA seul. Section 7 de `experiments/analysis/temoin_ga_seul.md`.
- [x] **Restart continu dans le GA seul** (décision de Pascal, 2026-12-06 : répartir l'effort des restarts sur toutes les générations). Structure par âge d'après ALPS (Hornby, 2006).
  - [x] Implantation : `Individu.birth` (lignée), immigrants du moteur (`immigrant_count`), `AgeLayeredSurvivorSelector` (`young_slots`, `young_max_age`), sélecteur de parents `age_layered_tournament`. Exécutions passées inchangées (vérifié sur 300 générations du GA seul). Tests écrits par Claude (27).
  - [x] Séries : `bench{3..5}_ga_seul_alps`, 7 graines : 5 immigrants par génération, 30 places jeunes, âge 20, 30 % des couples jeunes, sans restart ; réglages de `bench{3..5}_ga_seul_raccord_propre` sinon. Pilote (bench_4, 3 graines, 600 générations) défavorable : 2 à 5 violations contre 0 à 3 pour la référence.
    - Fait (2026-12-06) : nettement pire que les restarts brutaux (bench_4 et bench_5 : 7 graines sur 7 pires, p = 0,016 ; bench_3 : 1 graine faisable sur 7 contre 5), alors que la population est deux fois plus diverse (25 à 29 coûts distincts contre 10 à 15). La diversité seule n'est pas le levier ; le brassage concentré élite + population neuve l'est. Section 8 de `experiments/analysis/temoin_ga_seul.md`.
- [ ] **Recombinaison optimale par CP :**
  - fixer ce que les parents alignés ont en commun, et laisser CP-SAT choisir le reste parmi les valeurs des parents ;
  - le croisement et la recherche locale fusionnent : comparer à effort cumulé égal, pas par appel ;
  - en dernier, parce que c'est le plus coûteux à écrire.
- [ ] **Croisement par interpolation :**
  - c'est un bouton de réglage de la distance ;
  - le design est dans l'archive (7c) et dans 10f.
  - [x] **Implantation** (branche `etape-10i-croisement-interpolation`, 2026-12-02) : `LinearInterpolationCrossover`, nom `linear_interpolation` au catalogue, paramètre `max_weight` (défaut 0,5). Parents alignés, un poids `d` commun, jalons arrondis par `floor(x + 1/2)`, activités interpolées de façon probabiliste (celle du second parent avec la probabilité de son poids). Enfants toujours structurellement faisables. Tests écrits par Claude. La variante à `d` biaisé par les coûts (7c) reste à faire.
  - [x] **Série** : `bench4_croisement_interpolation`, protocole allégé (21 graines, 400 unités, plafond 600 générations, `max_weight` = 0,5) ; configurations prêtes (branche `etape-10i-serie-interpolation`, 2026-12-02). Lancée avant la fusion de la PR #48 (décision de Pascal, panne de GitHub Actions) : la branche part du commit de la PR.
    - Exécutée (rapport `experiments/analysis/bench4_croisement_interpolation.md`) : prédiction confirmée. Médiane 15 à 400 unités, moins bonne que la série sans croisement (p = 0,033), comme `uniform_gene` (p = 0,82). Ses enfants faisables reçoivent un sous-problème de mutant (11,5 variables) : à distance égale, réparabilité des croisements uniformes (1,6 % entre 0,15 et 0,20, contre 57 % pour `temporal_cut`).
- [ ] Pour chaque croisement : tests, catalogue, AVAILABLE_STRATEGIES.md, série, rapport.

---

## Priorité 4 — Rapport final (LaTeX, `rapport/`) **(C)** — Pascal et Claude ; fin des expériences le 2026-12-03

- [x] **Description du modèle** (`rapport/description_modele.tex`) : table de notation (paramètres, ensembles, variables de décision, expression dérivée $n$), contraintes $\chi_1$ à $\chi_7$ (couverture dure, modèle de référence), fonction de coût $Z$.
- [x] **Description des stratégies** (`rapport/description_strategies.tex`) : stratégies retenues pour le meilleur résultat sur bench_4 (série `bench4_croisement_temporel`) et pseudocode de chacune.
- [ ] Justification du modèle assoupli (Pascal).
- [x] **Tableau du résultat principal** (`rapport/results.tex`, branche `etape-10i-serie-temporel-bench123`, 2026-12-04) : la stratégie retenue (croisement temporel + ALNS) sur bench_1 à bench_5 contre le témoin CP-SAT portefeuille monothread par paliers de temps déterministe (0,05 à 400 unités, 1 000 sur bench_5). Script `experiments/analysis/analyze_resultats_principaux.py`.
    - Optimum atteint sur bench_1 à bench_4, 268 sur bench_5 (optimum 267).
    - **Pas de réduction de l'effort face à ce témoin** : CP-SAT monothread atteint le même coût avec un effort médian inférieur ou du même ordre sur les cinq instances (par exemple bench_4 : ≤ 10 unités contre 156).
- [ ] Rédiger la discussion du résultat principal (cadrage à décider avec Pascal).

## En attente (décision de Pascal)

- **10e et 10f**, sur la branche `etape-10e-temoin-fort`.
  - 10e, le témoin « recherche locale itérée (1+1) », est exécutée.
  - 10f, le croisement comme compromis entre distance et réparabilité, est planifiée.
  - Pas de PR pour l'instant (2026-11-27). À sa fusion, ses sections iront ici, et le TODO de la branche ira à l'archive.
- **Série « population » de Xavier** (`experiments/config/xavier_bench_c*.json`, 500 configurations dont 100 exécutées) : Pascal en discute avec Xavier.

## Plus tard (reporté depuis l'archive)

Le détail de chaque tâche est dans [`docs/archive/TODO.md`](docs/archive/TODO.md).
- [ ] Consigner les versions de MiniZinc et de CP-SAT dans le fichier de résultats (suite de 12-0).
- [ ] README : construction Docker, lancement des tests, lancement des expériences (ancienne étape 11).
- [ ] 10b : `CostDistributionCollector`, qui donne la distribution des coûts de la population par génération.
- [ ] Variantes d'encodage (D1, D3) : `DirectEncoding`, `SortedBlockEncoding`.
- [ ] `BlockBoundaryMutation` : une amplitude calculée à partir des contraintes du quart (7b).
- [ ] Pénalité (étape 4) contre peine de mort (étape 8), sur les mesures de faisabilité.
- [ ] Si l'aplatissement par MiniZinc domine le temps : `CpSatApiAdapter`, qui parle directement à OR-Tools (ancienne étape 10a).
- [ ] Décisions ouvertes :
  - D13, la redondance entre `horaire.mzn` et le pipeline ;
  - D14, les exceptions qui construisent leur propre message ;
  - D9, MongoDB, reportée.
