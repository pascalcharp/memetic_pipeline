# DEVLOG

## 2026-10-23 — Planification initiale

**Fait**
- Lecture de CLAUDE.md, `docs/ALGO.md`, `src/model/horaire.mzn` et des instances `data/bench_1..5.json`.
- Rédaction du `TODO.md` : 12 étapes (0 à 11), du conteneur jusqu'aux expériences, avec répartition des rôles (Claude / Pascal).

**Constats**
- Instances : de 3 employés × 1 activité × 32 périodes (`bench_1`) à 8 employés × 5 activités × 48 périodes (`bench_5`).
- MiniZinc 2.10.0 est installé localement (`/Applications/MiniZincIDE.app/Contents/Resources/minizinc`), mais il n'est pas dans le `PATH`, ni dans celui de PyCharm. CP-SAT 9.15 est disponible et c'est le solveur par défaut. Pas encore de Dockerfile.

**Décision D2** : `SolveurLocal` = recherche locale d'amélioration avec CP-SAT par défaut, derrière une classe d'indirection pour pouvoir changer de solveur.
- Écarts avec la structure de CLAUDE.md : modèle nommé `horaire.mzn` (et non `schedule_model.mzn`), instances `bench_*.json`.
- `requirements.txt` existe, mais les paquets ne sont pas installés dans `.venv`.

**Décisions en suspens** : D1, D3, D4 (voir `TODO.md`).

## 2026-10-25 — Architecture polymorphe du moteur génétique

**Besoin** : comparer en expérience des variantes d'opérateurs (crossover A vs B, taux et type de mutation, …) sans toucher au moteur. Même principe que pour les solveurs (D2).

**Décision D5** : patron Stratégie.
- Une interface abstraite par rôle du pseudo-code. Le moteur `Memetic` ne dépend que de ces interfaces.
- `MemeticConfig` assemble les stratégies et les paramètres scalaires. Un registre par nom permet de décrire une expérience dans un fichier de configuration.
- Un `random.Random` est injecté dans chaque opérateur pour la reproductibilité.
- Le taux de mutation (paramètre) et le type de mutation (implémentation) sont deux axes distincts.

**Génotype / phénotype** : l'encodage dépend du type de crossover, donc il est polymorphe lui aussi.
- Le phénotype canonique `Horaire` est unique. Faisabilité, coût, grille et MiniZinc l'utilisent et sont écrits une seule fois.
- Le génotype passe par `Encoding[G]`. `Crossover[G]` et `Mutation[G]` sont liés à un encodage, alors que les sélecteurs, qui ne regardent que le coût, n'en dépendent pas.
- La compatibilité opérateur / encodage est vérifiée à l'assemblage (`IncompatibleOperatorError`).
- Garde-fou POC : un seul encodage (direct) tant que la boucle complète ne tourne pas.

**Décision D6** : `encode` / `decode` sont une traduction pure, sans aucune autre responsabilité. Leur confier la validation ou la réparation violerait la responsabilité unique. `decode` peut donc rendre un `Horaire` infaisable. La faisabilité est vérifiée par un composant distinct et la réparation relève du `LocalSolver`.

**D1 reformulée** : il reste à trancher la forme de l'interface `Encoding[G]` et le premier encodage implémenté.

**Impact sur le TODO** : l'étape 3 est scindée en 3a (phénotype) et 3b (génotype). Des scaffolds d'interfaces sont ajoutés aux étapes 7 et 8. Les étapes 9 et 10 intègrent `MemeticConfig` et les expériences pilotées par configuration.

## 2026-10-25 — Préparation au parallélisme (D7)

**Besoin** : le parallélisme est une force des AG, mais il est exclu du POC parce que le débogage est trop coûteux. L'architecture doit cependant permettre de l'ajouter plus tard sans réécrire le moteur.

**Analyse** : presque tout le temps de calcul passera dans le `LocalSolver` (MiniZinc). MiniZinc tourne dans un sous-processus, donc des threads ou de l'async suffiront plus tard, sans le multiprocessing et ses problèmes de sérialisation.

**Décision D7** : quatre règles à respecter dès la version séquentielle.
1. **Boucles par lot.** Dans le pseudo-code, `P = P + Enfants` s'exécute à chaque itération (*steady-state*), ce qui est séquentiel par nature. On tire donc tous les parents dans P, on produit tous les enfants, puis on les ajoute. Ce choix modifie le comportement de l'algorithme : il est donc fixé avant d'avoir des résultats.
2. **Individus immuables** (`frozen dataclass`). `Mute(i)` retourne un nouvel individu. Sans état partagé modifiable, la plupart des bogues de concurrence disparaissent par construction.
3. **RNG dérivé par tâche.** Une graine déterministe par tâche, dérivée de la graine maître, rend le résultat indépendant de l'ordre d'exécution : le séquentiel et le futur parallèle donneront les mêmes résultats, ce qui fournira un test de non-régression.
4. **Interface `Executor`** (patron Stratégie). Le moteur appelle `executor.map(tâche, lot)`. Pour l'instant, la seule implémentation est `SequentialExecutor`.

**À garder en tête** :
- N appels parallèles à CP-SAT, chacun multi-thread, peuvent saturer la machine : cet arbitrage deviendra un paramètre d'expérience.
- Une limite en temps rend le solveur non déterministe même en séquentiel : pour les tests reproductibles, il faudra limiter l'effort (nœuds, conflits).
- Le modèle en îles reste possible plus tard (plusieurs moteurs + `MigrationPolicy`).

**Impact sur le TODO** : D7 est ajoutée. L'étape 9 intègre `Executor`, la dérivation des graines et de nouveaux tests (reproductibilité, entrées des opérateurs jamais modifiées).

## 2026-10-26 — Étape 0 : localisation de MiniZinc, dépendances, squelette de tests

**Fait**
- `minizinc.Driver.find()` trouve MiniZinc même avec un `PATH` vide (cas PyCharm), parce qu'il cherche aussi dans `/Applications/MiniZincIDE.app`. La constante de repli prévue au TODO est donc inutile : le TODO est aligné sur le code.
- Dépendances déjà présentes dans `.venv` : minizinc 0.10.0, numpy 2.5.4 (Python 3.13.3).
- Squelette `tests/` (unittest) et `tests/test_minizinc_env.py`, qui compte 15 tests : hiérarchie des exceptions, recherche par défaut (y compris avec un `PATH` vide), priorité de `MINIZINC_PATH`, valeurs invalides de la variable, solveur par défaut disponible, solveur inconnu.
- `.gitignore` : ajout de `__pycache__/`.

**Défaut trouvé et corrigé** (correction écrite par Pascal)
- Quand `MINIZINC_PATH` désignait un fichier existant mais inutilisable, `minizinc.Driver(...)` laissait remonter une exception brute au lieu de `MiniZincNotFoundError` :
  - fichier non exécutable : `PermissionError` ;
  - exécutable sans format reconnu : `OSError` (Exec format error) ;
  - exécutable étranger : `AssertionError` (assert interne de la bibliothèque), qui devient un `AttributeError` sous `python -O`.
- Une première correction (`except (PermissionError, AssertionError)` autour de toute la fonction) laissait encore passer les deux derniers cas et donnait un message trompeur aux erreurs de `find()`.
- Correction retenue : `try` limité au seul appel `minizinc.Driver(executable)`, `except Exception` converti en `MiniZincNotFoundError ... from error`. Une capture large est acceptable ici parce qu'elle est confinée à une ligne, à la frontière avec une bibliothèque externe dont les exceptions ne font pas partie du contrat.
- Leçon : énumérer les exceptions « devinées » d'une bibliothèque est fragile, puisque la liste dépend de son code interne et même des options de l'interpréteur.

**Convention ajoutée à CLAUDE.md** : les messages d'erreur sont des constantes.
- Chaque module qui définit des exceptions regroupe ses gabarits dans une classe `...Messages` placée à côté d'elles (ici `MiniZincEnvironmentMessages`).
- Les gabarits utilisent des espaces réservés nommés et `.format`, jamais de f-strings.
- Les tests vérifient que le message contient l'information utile au diagnostic (variable, chemin, identifiant de solveur), pas son texte exact.

## 2026-10-26 — Étape 0 : test de fumée MiniZinc

**Fait**
- `tests/test_smoke_minizinc.py` : la chaîne Python → MiniZinc 2.10 → CP-SAT 9.15 résout `horaire.mzn` sur `bench_1.json`.
- Vérifications : le fichier modèle existe, le statut est `OPTIMAL_SOLUTION`, le coût vaut 94 et chaque variable de décision a une valeur par employé.
- CP-SAT prouve l'optimum en environ 0,4 s. Toute la suite (19 tests) passe, même quand les `DeprecationWarning` sont traités comme des erreurs.

**Constats**
- L'optimum de `bench_1` (94) est enregistré comme valeur de référence. Il servira à la validation croisée de la fonction de coût (étape 4).
- `minizinc-python` 0.10 déprécie le paramètre `timeout` au profit de `time_limit`. Seul `time_limit` sera utilisé.
- On peut passer une instance `.json` directement par `Model.add_file`, sans conversion en `.dzn`.

## 2026-10-26 — Étape 0 : harmonisation de la documentation

**Fait** : l'arborescence de CLAUDE.md et de `docs/PROJECT_STRUCT.md` a été alignée sur le dépôt réel. On a corrigé la documentation au lieu de renommer les fichiers.
- Racine `memetic_pipeline/`, modèle `horaire.mzn`, instances `bench_1..5.json`.
- Ajout de `config.py`, `utils/minizinc_env.py`, `tests/`, `docs/`, `TODO.md` et `DEVLOG.md`.
- Les fichiers prévus mais pas encore créés sont marqués « (à venir) ».
- Les descriptions suivent les décisions D5 et D6 : `chromosome.py` contient le génotype (`Encoding[G]`). `local_search.py` fait la recherche locale et la réparation, mais plus le décodage, qui revient à l'encodage.

**À noter** : l'arborescence existe en deux exemplaires (CLAUDE.md et `docs/PROJECT_STRUCT.md`), qu'il faudra garder synchronisés.

## 2026-10-26 — Étape 0 : Dockerfile

**Fait**
- `Dockerfile` en deux étapes (multi-stage). MiniZinc 2.10.0 est copié depuis l'image officielle `minizinc/minizinc:2.10.0-noble` dans `python:3.13-slim-trixie` : le pilote, `fzn-cp-sat`, `fzn-gecode`, `fzn-chuffed`, `libhighs.so` et `share/minizinc`.
- `ENV MINIZINC_PATH=/usr/local/bin/minizinc`, lu par `minizinc_env`.
- `.dockerignore` : `.git`, `.idea`, `.venv`, caches Python.
- Commande par défaut : la suite de tests. Elle passe en arm64 (Mac) et en amd64 (émulation, la même architecture que GitHub Actions) : 18 tests OK, 1 ignoré. L'image fait environ 373 Mo.

**Choix** : on copie les binaires au lieu de compiler MiniZinc ou de partir de l'image MiniZinc.
- L'image MiniZinc est basée sur Ubuntu noble, qui fournit Python 3.12 et non 3.13.
- Les binaires ne dépendent que de libc, libstdc++, libgcc, libm et libz. Ils sont compatibles entre noble (glibc 2.39) et trixie (glibc 2.41).
- CP-SAT 9.15 est inclus dans l'image officielle, la même version qu'en local.

**Blocage et correctif** : `test_default_search_does_not_need_path` échouait dans le conteneur.
- Sans `PATH`, `Driver.find()` ne trouve MiniZinc que sous macOS (`/Applications/MiniZincIDE.app`). Sous Linux, l'échec est le comportement attendu.
- Le test est donc limité à macOS (`skipUnless(sys.platform == "darwin")`).

## 2026-10-26 — Étape 0 : intégration continue (GitHub Actions) — étape 0 terminée

**Fait**
- `.github/workflows/tests.yml` : à chaque push sur `main`, le workflow construit l'image Docker et lance la suite de tests dans le conteneur, avec les `DeprecationWarning` traités comme des erreurs. Limite de temps : 20 minutes.
- Premier run (commit `5dd6d78`) vert : https://github.com/pascalcharp/memetic_pipeline/actions/runs/40331236691. Toutes les étapes ont réussi et le job a duré environ 16 s.

**Choix** : les tests tournent dans l'image du projet plutôt que dans un Python installé par l'action. La CI exerce ainsi exactement l'environnement de développement (Python 3.13, MiniZinc 2.10, CP-SAT 9.15).

**Étape 0 terminée** : toutes ses tâches sont validées.

## 2026-10-28 — Étape 1 : constantes du domaine

**Fait** : `src/model/shift_rules.py`, placé à côté de `horaire.mzn` (lien logique avec le modèle). Il contient quatre classes.
- `ModelIndexing` : indexation à partir de 1 et valeur 0 (« aucune activité ») de la grille.
- `ShiftStructure` : constantes de base. Périodes par heure (4), 4 activités par quart, pause 1, dîner 4, activité minimale 4, heures rémunérées 6 à 8.
- `ShiftGaps` : écarts minimaux entre jalons consécutifs (4, 5, 8, 4), **dérivés** des durées.
- `WindowOffsets` : décalages des fenêtres (0/27, 4/17, 9/12, 17/4, 27/0), **dérivés** des écarts.

**Décision** : on garde le moins possible de constantes de base et on dérive tout le reste. Chaque nombre de `horaire.mzn` s'explique alors par une règle. Par exemple, `MAX_P1 = MAX_PERIODES - 17` parce que 17 = 5 + 8 + 4, soit les trois écarts qui suivent la première pause.

**Interprétation confirmée par Pascal** : l'écart `fin - debut` de 27 à 35 est lu comme 6 à 8 heures rémunérées (dîner non rémunéré, pauses rémunérées) : 6 × 4 + 4 - 1 = 27 et 8 × 4 + 4 - 1 = 35, où le - 1 vient des bornes incluses (commentaire de `horaire.mzn`).

**Tests** (`tests/test_shift_rules.py`, 12 tests, environ 7 s)
- Valeurs attendues lues dans `horaire.mzn`, et cohérence interne des règles.
- **Sondes MiniZinc** (`MiniZincModelProbe`), qui vérifient la cohérence avec le modèle lui-même plutôt qu'avec une copie des nombres :
  - les fenêtres sont lues dans MiniZinc grâce à une variable `::add_to_output` qui expose `MIN_P1`, `MAX_DINER`, … ; vérifié sur `bench_1` (32 périodes) et `bench_3` (48) ;
  - pour les écarts minimaux et la durée du quart, on fixe le premier employé exactement à la borne (faisable), puis une période au-delà (UNSAT) ;
  - la résolution s'arrête à la première solution intermédiaire, puisqu'il est inutile d'attendre l'optimum.
- Vérification par mutation : en faussant `BREAK_DURATION` ou `MAX_PAID_HOURS`, les sondes échouent bien (7 et 1 échecs).
- Suite complète : 31 tests verts en local et dans Docker (1 ignoré).

**Constat important pour la suite** : sur `bench_5` (8 employés × 5 activités × 48 périodes), CP-SAT ne trouve **aucune solution réalisable en 30 s**, même sans contrainte ajoutée.
- Pascal confirme que l'instance est **satisfaisable**. Avec CP-SAT, 8 workers et des graines de 1 à 20, la première solution arrive en environ 1 minute (médiane).
- L'instance est donc difficile, pas infaisable : la contrainte « au moins 1 employé si demande > 0 » la rend très serrée.
- Ça touchera l'étape 4 (contrainte dure ou pénalité) et l'étape 6 (générer des individus initiaux faisables). Pour les tests, il faut garder `bench_1` et `bench_3`, et réserver `bench_5` aux expériences.

## 2026-10-28 — Documentation : principe et structure du projet

**Principe** : toute la documentation est dans `docs/`, et chaque document est accessible depuis le `README.md` à la racine. Objectif : un coéquipier entre dans le projet sans difficulté. Une section transversale « Documentation » est ajoutée au TODO.

**Fait** : `docs/PROJECT_STRUCT.md` est réécrit pour refléter **exactement** le dépôt actuel.
- Ajouts : `.github/`, `Dockerfile`, `.dockerignore`, `.gitignore`, les 5 instances avec leurs dimensions, et chaque fichier de test avec son rôle.
- Retraits : les fichiers prévus (renvoyés au TODO). Les répertoires encore vides sont marqués comme tels.
- Vérifié par script : chaque fichier de `git ls-files` figure dans l'arbre, et rien d'autre.

**Décision** : on garde deux arbres, qui répondent à deux questions différentes.
- CLAUDE.md : **architecture cible** (« où l'on va »). Elle reste dans le contexte de Claude à chaque session.
- `docs/PROJECT_STRUCT.md` : **structure actuelle** (« où l'on est »).
- CLAUDE.md renvoie vers `docs/PROJECT_STRUCT.md`.

## 2026-10-28 — Documentation : README

**Fait** : `README.md`, le point d'entrée de la documentation. Sa structure, proposée par Pascal et complétée :
1. **Description du projet** : le problème (court résumé, puis lien vers `docs/PROBLEME.md`, à venir), l'algorithme (`docs/ALGO.md`), la structure (`docs/PROJECT_STRUCT.md`).
2. **Je viens de cloner le dépôt** : l'environnement (Docker ou local, localisation de MiniZinc), les tests (Docker en premier puisque c'est la voie préférée, puis local), les expériences (à venir, étape 10).
3. **Contribuer** : la méthode de travail, l'état d'avancement (`TODO.md`), les décisions de conception (`DEVLOG.md`), les conventions de code (`CLAUDE.md`).

En plus : un badge CI en tête de fichier. Toutes les commandes Docker documentées ont été vérifiées, y compris le montage `-v "$PWD":/app` pour tester sans reconstruire l'image. Grâce à `PYTHONDONTWRITEBYTECODE`, ce montage ne laisse aucun cache dans le dépôt.

**Choix** : `TODO.md`, `DEVLOG.md` et `CLAUDE.md` restent à la racine (CLAUDE.md doit y être, et le TODO aussi selon nos règles). Ce sont des exceptions assumées au principe « toute la doc dans `docs/` ». Le README y donne accès comme au reste.

**Planifié** : `docs/PROBLEME.md` (description du problème pour un nouveau venu).

## 2026-10-28 — Documentation : PROBLEME.md

**Fait** : `docs/PROBLEME.md`, la description du problème pour un nouveau venu.
- Contenu : données et format JSON (avec le piège de l'indexation 0/1), plage utile, variables de décision et périodes couvertes par chaque bloc, règles d'un quart (durées, durée du quart, écarts, fenêtres, avec renvois aux constantes de `shift_rules.py`), couverture et contrainte dure, coût, exemple commenté, instances, particularités.
- Le README pointe maintenant vers ce document (sans la mention « à venir »), et `PROJECT_STRUCT.md` le liste.

**Vérifications**
- Exemple : la solution optimale de `bench_1` est recalculée à la main avec la formule documentée, et on retrouve bien un coût de 94 (entièrement de la sur-couverture).
- Tous les liens relatifs du document pointent vers des fichiers existants.

**Constats sur les données**, analysées pour la documentation :
- Les sous-coûts valent 1 000 000 seulement là où la demande est positive : c'est une pénalité quasi dure. Les autres sous-coûts sont petits (0 à 3) et les sur-coûts vont de 0 à 10.
- Dans les 5 instances, la plage utile couvre toute la journée.
- La contrainte de bris de symétrie de `horaire.mzn` est en commentaire, donc désactivée.

## 2026-10-28 — Décision D8 : observabilité (journal de diagnostic et données d'expérience)

**Besoin** : le projet est expérimental. On veut des statistiques complètes sur les chromosomes, leur diversité, leur coût en contraintes et leur évolution au fil des itérations, envoyées vers la console ou vers des fichiers selon ce que demande le concepteur de l'expérience.

**Décision D8**
1. **Deux flux séparés.**
   - *Journal de diagnostic* (« que s'est-il passé ? ») : texte avec des niveaux, module `logging`.
   - *Données d'expérience* (« comment l'algorithme se comporte-t-il ? ») : enregistrements structurés, relus par des scripts d'analyse.
   - Les mélanger produit des journaux inexploitables.
2. **Patron Observateur**, dans l'esprit de D5.
   - Le moteur ne calcule ni n'écrit aucune statistique : il émet des événements.
   - Des `MetricCollector` calculent, des `RecordSink` écrivent.
   - Le choix se fait par configuration, comme pour les opérateurs.
3. **Destinations** :
   - `ConsoleSink` : résumé lisible toutes les *k* générations ;
   - `JsonlSink` : écrit au fil de l'eau, résiste à un plantage, relu directement par pandas ;
   - `CsvSink` : résumé par génération ;
   - `MemorySink` : pour les tests ;
   - `NullSink` : par défaut.
4. **Statistiques** :
   - coût de la population ;
   - **coût décomposé** ;
   - diversité génotypique (distance insensible à la permutation des employés, lien avec D3), phénotypique et des coûts ; une diversité par paires coûte O(n²), d'où une fréquence configurable ou un échantillonnage ;
   - efficacité de chaque opérateur ;
   - apport de la recherche locale, qui justifie le volet mémétique par rapport à un GA pur.
5. **Une exécution = un répertoire** `results/<expérience>/<run_id>/`. Il contient `config.json` (configuration, graine, commit Git, versions), de quoi rejouer l'exécution.
6. **Principes** :
   - enregistrer assez de données brutes pour recalculer les statistiques plus tard ;
   - un schéma versionné ;
   - mesurer ne perturbe pas l'algorithme : un collecteur ne consomme jamais le générateur aléatoire du moteur, donc la même graine donne la même évolution, avec ou sans mesure ;
   - événements émis par le thread principal (compatible avec D7) ;
   - temps marqués comme non déterministes ;
   - pas de dépendance lourde (MLflow ou TensorBoard pourront devenir une destination de plus).

**Impact sur le TODO**
- Étape 4 : l'évaluation retourne un `CostBreakdown`. C'est le seul impact immédiat : sans lui, le coût décomposé serait impossible à obtenir plus tard.
- Nouvelle **étape 8b** (`src/observability/`), avant la boucle : interfaces, destinations, configuration de `logging`, répertoire d'exécution, collecteurs.
- Étape 9 : émission des événements, et un test de reproductibilité avec ou sans collecteurs.
- Étape 10 : analyse qui relit `results/`.

## 2026-10-28 — Étape 2 : lecture des instances

**Fait** : `src/utils/io.py`.
- `load_instance(path)` lit un fichier. `parse_instance(data, name)` valide des données déjà décodées, ce qui permet de tester sans fichier.
- `ProblemInstance` : dataclass figée. Ses matrices `demand`, `over_cost` et `under_cost` sont des tableaux numpy en lecture seule. Elle porte aussi la plage utile (`first_useful_period`, `last_useful_period`) et les fenêtres des jalons (`ShiftWindows`, `MilestoneWindow`).
- Exceptions, toutes sous `InstanceError` :
  - `InstanceFileNotFoundError` ;
  - `InstanceFormatError` : JSON invalide, champ manquant, mauvais type (y compris `true`/`false`, que Python traite comme des `int`) ;
  - `InstanceDimensionError` ;
  - `InstanceValueError` : compte < 1, valeur négative, demande > nombre d'employés, le domaine de `demande` dans le modèle ;
  - `NoShiftFitsError` : plage utile vide, ou trop courte pour un quart.
- Messages dans `InstanceMessages`, champs JSON dans `InstanceFields`, domaine des valeurs dans `InstanceDomain`.
- `shift_rules.py` reçoit `ModelVariableNames`, les noms des variables MiniZinc (`debut`, `pause1`, …), pour ne pas les écrire en dur.

**Décisions**
- **Nom `ProblemInstance`** plutôt que `Instance`, pour éviter la confusion avec `minizinc.Instance`, utilisé dans les mêmes modules.
- **Convention de numérotation**, validée par Pascal (elle conditionne les étapes 3 et 4) :
  - les **numéros** de période (plage utile, fenêtres et, plus tard, jalons du phénotype) suivent MiniZinc et commencent à 1. La validation croisée avec le modèle reste ainsi directe ;
  - les **tableaux** sont indexés à partir de 0 (numpy) : la période p se lit à l'indice `p - 1`.
- Les champs inconnus du JSON sont ignorés.

**Tests** (`tests/test_io.py`, 32 tests)
- Les 5 bench se chargent. Les matrices sont conformes au JSON, en lecture seule, et l'instance est figée.
- Plage utile : rognage des périodes vides aux deux bouts. Une période qui n'a qu'un coût compte comme utile.
- `bench_2` (28 périodes) est la journée la plus courte possible : un seul début, une seule fin. Une période de moins, ou une plage utile trop courte dans une longue journée, donne `NoShiftFitsError`. Une instance entièrement nulle est rejetée.
- **Cohérence avec MiniZinc** : sur une instance de `bench_1` complétée par 3 périodes vides au début et 2 à la fin (MiniZinc donne une plage de 4 à 35), et sur `bench_2`, la plage utile et les 5 fenêtres sont identiques à celles de `horaire.mzn`.
- Tous les cas d'erreur, avec vérification du contenu des messages (nom de l'instance, champ, ligne, colonne, période).
- Vérification par mutation : un décalage de 1 dans la plage utile, et `>=` à la place de `>` pour la demande, sont tous deux détectés.

**Refactorisation** : la sonde MiniZinc est extraite de `test_shift_rules.py` vers `tests/minizinc_probe.py`, qui n'est pas un module de test, pour être partagée. Elle prend maintenant un chemin d'instance quelconque.

Suite complète : 63 tests verts en local et dans Docker (1 ignoré sous Linux).

## 2026-10-28 — Étape 2 (complément) : affichage de `ProblemInstance`

**Fait**, à la demande de Pascal :
- `__repr__` : une seule ligne avec le nom, les dimensions et la plage utile, par exemple `ProblemInstance(name='bench_1', employee_count=3, activity_count=1, period_count=32, useful_range=1..32)`. Le repr généré par `dataclass` est désactivé (`repr=False`), parce qu'il afficherait les matrices numpy en entier, ce qui rend les journaux illisibles.
- `__str__` : un résumé sur plusieurs lignes, avec les dimensions, la plage utile, les fenêtres des 5 jalons alignées, la demande totale et la demande maximale.
- `MilestoneWindow.__str__` : `début..fin`, réutilisé par les deux.
- Gabarits dans `InstanceDisplay`, selon la convention sur les constantes textuelles.

**Tests** : 5 tests de plus dans `tests/test_io.py` (`TestDisplay`), dont un qui vérifie que le repr n'affiche pas les matrices et un autre qui vérifie que l'affichage suit le rognage de la plage utile.

## 2026-10-28 — Décisions D1 (encodage par blocs) et D3 (symétrie)

**D1** (validée par Pascal) :
- L'interface `Encoding[G]` se limite à `encode(Horaire) -> G` et `decode(G) -> Horaire`. C'est une traduction pure (D6) : ni vérification de faisabilité, ni réparation.
- D1 a d'abord été tranchée pour l'encodage direct (5 jalons + 4 activités par employé). Pascal a ensuite proposé un encodage moins fragile, retenu comme **premier encodage** : `BlockEncoding`, un gène par employé, `debut, a1, d1, a2, d2, a3, d3, a4, d4` (activité et durée de chacun des 4 blocs).
- Les jalons s'en déduisent : `pause1 = debut + d1`, `diner = pause1 + 1 + d2`, `pause2 = diner + 4 + d3`, `fin = pause2 + d4`. C'est une bijection avec les jalons du phénotype, donc `encode` / `decode` restent une traduction pure. Exemple, employé 1 de l'optimum de `bench_1` (1, 5, 10, 20, 28) : d = 4, 4, 6, 8.
- Ce que l'encodage garantit par construction : l'ordre des jalons. Les 4 écarts minimaux deviennent des domaines par gène (`d_i ≥ 4`), qu'une mutation respecte en tirant dans le domaine.
- Ce qui reste : deux contraintes de couplage linéaires. D'une part `22 ≤ Σd ≤ 30`, puisque `fin - debut = Σd + 5` et qu'on veut 6 à 8 h rémunérées. D'autre part, le quart doit rentrer dans la plage utile. Un croisement qui mélange des durées peut les violer, mais la réparation est triviale.
- L'encodage invite à des opérateurs naturels : décaler `debut` déplace le quart en gardant sa forme ; transférer une période d'un bloc à l'autre déplace une pause sans changer la durée.
- La contrainte de couverture est la vraie difficulté, mais elle est la même pour tous les encodages : elle relève de l'évaluation (étape 4) et du `LocalSolver` (étape 5).
- L'encodage direct (`DirectEncoding`) devient une variante de comparaison, après la boucle complète.

**D3** (validée par Pascal) :
- La contrainte de bris de symétrie du modèle MiniZinc avait été retirée parce qu'elle nuisait : CP-SAT gère les symétries mieux que nous. On n'en ajoute **aucune** au modèle envoyé au `LocalSolver`.
- Dans l'AG, le problème est différent : c'est un problème de représentation. Deux parents équivalents mais permutés donnent, par croisement employé par employé, un enfant incohérent.
- Premier temps : pas de normalisation. On mesure l'effet (D8) avant de compliquer.
- Variante 1 : ordre lexicographique sur le gène complet, dans un encodage distinct (`SortedBlockEncoding`, dont le génome est défini comme la liste triée des gènes ; ce qui respecte D6). C'est une vraie forme canonique : deux horaires égaux à une permutation près donnent le même génome. Mais elle est fragile aux quasi-permutations, parce que `debut`, première clé, domine l'ordre. Le tri est un invariant du génome, à rétablir après chaque opérateur et après le `LocalSolver`. Bonus pour D8 : une diversité génotypique calculée sur génomes triés est insensible à la permutation.
- Variante 2, en réserve : alignement des employés au moment du croisement, par affectation minimisant la distance entre quarts (au plus 8 employés). Responsabilité de l'opérateur, sans modifier les génomes.

**Impact sur le TODO** : l'étape 3b porte sur `BlockEncoding` ; les tests de décodage infaisable visent Σd hors de 22..30 et un quart qui déborde ; l'étape 10 reçoit une tâche de comparaison des variantes (`DirectEncoding`, `SortedBlockEncoding`, croisement avec alignement).

**Décision en suspens** : D4.

## 2026-10-29 — Étape 3a : phénotype `Horaire` (scaffold)

**Fait (C)**
- `src/model/horaire.py` :
  - `HoraireEmploye` : 5 jalons et 4 activités ;
  - `Horaire` : un tuple de `HoraireEmploye` ;
  - les deux sont des dataclasses figées, donc comparables par valeur et hachables, ce que demandent l'aller-retour `decode(encode(h)) == h` et D7 ;
  - noms des champs en anglais (`start`, `break1`, `lunch`, `break2`, `end`, `activities`), comme `ShiftWindows`. Les noms de classes restent ceux de D5.
- `Horaire.from_model_variables` : construction à partir des variables de `horaire.mzn` (forme des résultats de minizinc-python). Les activités sont converties en tuples.
- `MalformedHoraireError` (sous `HoraireError`) signale une **forme** invalide : nombre d'activités différent de 4, aucun employé, variable absente ou de mauvaise longueur. Un horaire **infaisable** n'est pas une erreur (D6) : jalons dans le désordre ou quart trop court restent représentables.
- `HoraireEmploye.activity_at(p)` et `Horaire.to_grid(period_count)` : grille numpy (employés × périodes), indexée à partir de 0. Elle reprend la cascade de conditions de la 2ᵉ sortie du modèle, dans le même ordre. Les périodes hors de `1..period_count` sont ignorées.
- `src/model/feasibility.py` (scaffold, corps à écrire par Pascal) :
  - `StructuralRule` : 11 règles. Fenêtre de chacun des 5 jalons, 4 écarts minimaux, durée du quart, domaine des activités ;
  - `Violation(employee, rule, found)`, figée, avec un `__str__` diagnostique ;
  - `FeasibilityChecker(instance)` : `violations`, `employee_violations` (à écrire) et `is_feasible` (écrite, déléguée à `violations`) ;
  - `EmployeeCountMismatchError` (sous `FeasibilityError`) quand l'horaire et l'instance n'ont pas le même nombre d'employés : c'est une erreur de programmation, pas une infaisabilité.
- `tests/minizinc_probe.py` : nouvelle méthode publique `first_solution()`.

**Décisions**
- **Retourner la liste des violations** plutôt qu'un booléen ou une exception. On peut ainsi tester chaque contrainte isolément, nourrir les diagnostics et collecteurs (D8) et, plus tard, guider la réparation.
- **Couverture hors du périmètre** : « au moins 1 employé si demande > 0 » dépend de tous les employés à la fois. Elle relève de l'étape 4 (évaluation), où se décidera son traitement (infaisabilité ou pénalité).
- **Grille et `total` peuvent diverger** pour un horaire infaisable. Si des blocs se chevauchent, `total` compte l'employé deux fois alors que la grille, dont chaque case contient une seule activité, ne le peut pas. Pour un horaire faisable, les deux coïncident. Conséquence pour l'étape 4 : le coût doit reproduire `total`, pas s'appuyer sur la grille.
- **Contraintes redondantes** : les fenêtres de `pause1`, `diner` et `pause2` découlent des écarts, de la durée et des fenêtres de `debut` et `fin`. On les vérifie quand même, par fidélité au modèle. Elles ne peuvent pas être violées seules : les tests le documentent.

**Tests**
- `tests/test_horaire.py`, 20 tests verts :
  - forme et égalité par valeur ;
  - `activity_at` aux bornes de chaque bloc, avec des activités distinctes par bloc ;
  - grille de l'optimum documenté dans `PROBLEME.md` ;
  - quarts qui débordent de la journée ;
  - **validation croisée** : sur bench_1 à bench_3, la grille Python est identique à la 2ᵉ sortie de MiniZinc.
- `tests/test_feasibility.py`, 16 tests, en attente de l'implémentation :
  - instance synthétique à demande nulle, plage utile 4..43 ;
  - 7 quarts faisables, dont toutes les fenêtres à leur borne inférieure, toutes à leur borne supérieure, et les durées 27 et 35 ;
  - 10 quarts qui violent une seule contrainte, d'un cran au-delà de la borne ;
  - fenêtres redondantes, cumul de violations et numérotation des employés ;
  - incohérence du nombre d'employés ;
  - **validation croisée** : solutions MiniZinc de bench_1 à bench_3 jugées faisables. Et pour les 17 cas, verdict Python = verdict de `horaire.mzn` avec l'horaire fixé (demande nulle, donc MiniZinc ne juge que la structure).
- Les tests ont été validés contre une implémentation de référence jetable, hors du dépôt : 16/16 verts.

**En attente** : implémentation de `violations` et `employee_violations` par Pascal, puis vérification par Claude.

## 2026-10-30 — Étape 3a validée : vérification de faisabilité (Pascal)

**Fait (P)**
- `FeasibilityChecker.violations` et `employee_violations` sont implémentées.
- `employee_violations` délègue à trois méthodes :
  - `time_violations_for_employee` : durée du quart et 4 écarts, seuils lus dans `ShiftGaps` ;
  - `activity_domain_violations_for_employee` ;
  - `window_violations_for_employee` : liste explicite de triplets (règle, jalon, fenêtre).
- `MilestoneWindow.contains(period)` est ajoutée dans `io.py`.

**Revue (C), en trois passes**
- **Bogues corrigés** :
  - parcours du dict des fenêtres sans `.items()` ;
  - noms MiniZinc confondus avec les champs anglais de `HoraireEmploye` ;
  - mauvaise règle et valeur fautive de type texte pour les fenêtres ;
  - **seuil pause1 → diner à 3 au lieu de 5**, l'écart re-dérivé à la main avec un signe faux. La validation croisée MiniZinc l'a détecté. Leçon : lire les seuils dans `ShiftGaps` plutôt que les re-dériver ;
  - exception relancée sans message dans `is_feasible` ;
  - membre d'enum dont la valeur était un dict, puis membres renommés hors de l'interface convenue ;
  - **virgules finales dans l'enum**, qui faisaient des descriptions des tuples ;
  - `in` sur un objet qui n'a pas de `__contains__`.
- **Nettoyage** : import `minizinc` inutile retiré, nombres magiques remplacés par `ModelIndexing.FIRST_INDEX`, méthode `get_milestone_by_name` supprimée (elle reposait sur `assert False` et une f-string).
- **Tests ajoutés pendant la revue**, chacun parce qu'un défaut était passé inaperçu :
  - `test_is_feasible_raises_too` vérifie maintenant le message de l'exception, pas seulement son type ;
  - `test_every_rule_description_is_text` attrape les virgules finales ;
  - `TestMilestoneWindowContains` (3 tests dans `test_io.py`) : bornes incluses, fenêtre d'une seule période, fenêtre vide.

**Tests** : suite complète, 108 tests verts en local.

## 2026-10-30 — Étape 3b : génotype `Encoding[G]` et `BlockEncoding` (scaffold)

**Fait (C)**
- `src/ga/chromosome.py` :
  - `Encoding[G]` : classe abstraite générique (syntaxe PEP 695), réduite à `encode` et `decode` (D1, D6) ;
  - `ActivityBlock(activity, duration)` et `BlockGene(start, blocks)`, des dataclasses figées. `MalformedGenomeError` (sous `GenomeError`) si un gène n'a pas 4 blocs ;
  - `BlockGenome = tuple[BlockGene, ...]` ;
  - `BlockEncoding` en scaffold : `encode`, `decode`, `encode_shift`, `decode_gene` sont à écrire (P). Les formules de D1 sont dans la docstring du module.
- `src/ga/individual.py` : `Individu[G]`, dataclass figée.
  - `from_genome(genome, encoding)` décode une seule fois, à la construction ;
  - `cost` vaut `None` tant que l'individu n'est pas évalué ;
  - `with_cost` retourne une copie, sans modifier l'original (D7).

**Décisions**
- **Représentation du génome** (laissée ouverte par D1) : des dataclasses figées nommées plutôt qu'un tableau numpy. Elles sont lisibles (`gene.blocks[2].duration` plutôt que `g[6]`), immuables (D7) et hachables, ce qui sera utile pour mesurer la diversité (D8). La performance n'est pas un enjeu à ce stade : au plus 8 employés.
- **`Individu` dans son propre module** (`individual.py`), plutôt que dans `chromosome.py`, qui reste consacré aux encodages. L'arbre cible de CLAUDE.md est mis à jour en conséquence.
- **`cost: int | None`** pour l'instant. Il deviendra probablement `CostBreakdown` à l'étape 4 (D8).

**Blocage corrigé (dans les tests)** : j'avais d'abord écrit `fin - debut = Σd + 2 pauses + dîner` (Σd + 6). Or les bornes du quart sont incluses : c'est Σd + 5, comme dans D1. La correction de bornes incluses (`INCLUSIVE_BOUNDS_CORRECTION`) s'applique ici comme dans `ShiftStructure`. C'est l'implémentation de référence qui l'a révélé.

**Tests**
- `tests/test_chromosome.py` : 17 tests, en attente de l'implémentation.
  - forme du gène, interface abstraite ;
  - exemple de D1 : d = 4, 4, 6, 8 ;
  - chaque durée est la longueur de son bloc dans la grille ;
  - génome de l'optimum de bench_1 calculé à la main ;
  - ordre des employés conservé ;
  - allers-retours dans les deux sens, y compris pour des horaires et génomes absurdes (200 génomes aléatoires) ;
  - 5 génomes infaisables qui se décodent sans exception ;
  - **propriété de D1** sur 3000 gènes aléatoires (graine fixe) : l'horaire décodé est faisable si et seulement si chaque `d_i ≥ 4`, `22 ≤ Σd ≤ 30`, le quart est dans la plage utile et les activités dans leur domaine. Au moins 50 cas de chaque verdict sont exigés ;
  - **validation croisée** : aller-retour et conditions de D1 sur les solutions MiniZinc de bench_1 à bench_3.
- `tests/test_individual.py` : 9 tests verts, avec un encodage factice qui compte les appels à `decode`.
- Les tests ont été validés contre une implémentation de référence jetable, hors du dépôt : 17/17 verts. Un mutant (dîner décalé de 3 au lieu de 4) est détecté par 10 tests distincts.

**En attente** : implémentation de `BlockEncoding` par Pascal, puis vérification par Claude.

## 2026-11-07 — Étape 3b validée : `BlockEncoding` (Pascal)

**Fait (P)** : `BlockEncoding.encode_shift`, `decode_gene`, `encode`, `decode` dans `src/ga/chromosome.py`.
- `encode_shift` : `d1 = pause1 - debut`, `d2 = diner - pause1 - BREAK_DURATION`, `d3 = pause2 - diner - LUNCH_DURATION`, `d4 = fin - pause2` ;
- `decode_gene` : formules de D1 dans l'autre sens ;
- aucune vérification ni troncature : une durée négative survit à l'aller-retour (D6) ;
- les durées de pause et de dîner viennent de `ShiftStructure`, sans nombre magique.

**Revue (C)** : le fond était correct dès la première version. Retouches de forme appliquées par Pascal :
- dépaquetage des blocs et des activités (`block1, …, block4 = gene.blocks`) plutôt que des indices `[0]` à `[3]` : plus lisible, échoue bruyamment si la forme change, et ramène les lignes sous 120 caractères ;
- noms explicites dans les générateurs (dont `shift` dans `encode`, qui masquait le paramètre `horaire`) ;
- restes du scaffold retirés (commentaires `# À écrire (P).`, lignes vides superflues).

**Tests** : suite complète, 134 tests verts en local, dont les 17 de `test_chromosome.py` : propriété de D1 sur 3000 gènes, 200 allers-retours aléatoires et validation croisée sur les solutions MiniZinc de bench_1 à bench_3.

**Suite** : étape 4, évaluation (fonction de coût).

## 2026-11-07 — Étape 4 : évaluation (scaffold)

**Décision (Pascal)** : les violations sont **pénalisées**, ni infaisables ni exceptions. L'évaluation est définie pour tout horaire décodé (D6).
- « au moins 1 employé si demande > 0 » : contrainte dure dans `horaire.mzn`, absente de `cout_total`. Une violation par cellule (période, activité) de la plage utile où la demande est positive et personne ne travaille ;
- violations structurelles : celles de `FeasibilityChecker`, comptées une à une. La couverture est calculée quand même, à partir de la grille ;
- motif : un individu qui viole une contrainte reste comparable aux autres, ce qui garde un gradient pour l'AG. L'option « infaisable » le perdait, et « compter seulement » misait tout sur la réparation par le `LocalSolver`.

**Fait (C)**
- `src/model/evaluation.py` :
  - `EvaluationDefaults` : poids par défaut (1 000 000 par violation, même ordre que le sous-coût quasi dur) et seuil des cellules quasi dures ;
  - `PenaltyWeights` : dataclass figée, injectable pour les expériences ;
  - `CostBreakdown` (D8) : sous-couverture, sur-couverture, cellules quasi dures sous-couvertes (informatif), violations de couverture, violations structurelles, coût des pénalités ; propriétés `coverage_cost` (= `cout_total`), `total` (fitness), `is_feasible` ;
  - `CostEvaluator` en scaffold : `coverage_totals` et `evaluate` sont à écrire (P).
- `Individu.cost` devient `CostBreakdown | None` ; `tests/test_individual.py` adapté.
- Arbres de `CLAUDE.md` et `docs/PROJECT_STRUCT.md` mis à jour.

**Décisions de forme**
- `evaluation.py` dans `src/model/` : l'évaluation porte sur le phénotype `Horaire` et l'instance, pas sur le génome.
- `coverage_totals` rend un tableau de la forme de `instance.demand`, à 0 hors de la plage utile, plutôt qu'un tableau restreint à la plage utile : un seul système d'indices (`[p - 1, a - 1]`).
- Une activité hors domaine (horaire infaisable) n'est comptée dans aucune colonne. Piège noté dans la docstring et testé : une activité négative retomberait dans une colonne par l'indexation négative de numpy.
- Pas de nouvelle exception : le nombre d'employés différent de l'instance lève déjà `EmployeeCountMismatchError` dans `FeasibilityChecker`, qu'on laisse se propager.

**Tests** : `tests/test_evaluation.py`, 29 tests, en attente de l'implémentation.
- `CostBreakdown` et `PenaltyWeights` : propriétés, valeurs par défaut, immuabilité ;
- `coverage_totals` : cellule par cellule, employés cumulés, périodes hors plage utile ignorées, activités hors domaine (au-delà du nombre d'activités, 0, négative) ;
- cas à la main avec des coûts distincts (sur-coût 3, sous-coût 5) : couverture parfaite, sur-couverture seule, sous-couverture sans violation, colonne d'activité respectée, violation de couverture, cellule quasi dure (découverte, sous-couverte sans violation, couverte), violations structurelles, poids personnalisés, nombre d'employés incorrect ;
- optimum de bench_1 : coût 94, entièrement en sur-couverture ;
- **validation croisée** : `coverage_cost` égal à l'objectif MiniZinc sur bench_1 à bench_3, sans violation.
- Validés contre une implémentation de référence jetable, hors du dépôt : tous verts. Les 7 mutants essayés sont tous détectés : indexation négative non bornée, toutes les périodes au lieu de la plage utile, coûts permutés, quasi dur sans condition de manque, violation confondue avec sous-couverture, pénalité structurelle ignorée, mauvais poids.

**En attente** : implémentation de `coverage_totals` et `evaluate` par Pascal, puis vérification par Claude.

## 2026-11-08 — Étape 4 : évaluation (implémentation et validation)

**Fait (P)** : `CostEvaluator.coverage_totals` et `CostEvaluator.evaluate` dans `src/model/evaluation.py`.

**Blocage : critère des cellules quasi dures.** Deux tests échouaient, `test_uncovered_quasi_hard_cell` et `test_under_covered_quasi_hard_cell_without_violation`. La première version comparait le coût *payé* par la cellule (`manque × sous-coût`) au seuil, avec `>` :
- avec un manque de 1, le coût payé vaut exactement 1 000 000, et `1 000 000 > 1 000 000` est faux : aucune cellule n'était comptée ;
- le produit confond deux choses : une cellule à petit sous-coût, mais très sous-couverte, pourrait franchir le seuil.

**Critère retenu** : une cellule de la plage utile est quasi dure si elle est sous-couverte (`manque > 0`) **et** si son sous-coût *unitaire* dans l'instance atteint le seuil (`under_cost ≥ 1 000 000`). On compte des cellules, une fois chacune, quel que soit le manque. C'est une propriété de l'instance, filtrée par l'horaire.

**Clarification : quasi dure ≠ violation de couverture.** Les deux compteurs sont indépendants :
- cellule quasi dure : une donnée de l'instance (un sous-coût énorme, mais une contrainte molle). Elle n'ajoute rien au coût, déjà compté dans `under_coverage_cost`, et ne touche pas `is_feasible` ;
- violation de couverture : la contrainte dure « au moins 1 employé si demande > 0 », transformée en pénalité. Elle ajoute au `penalty_cost` et rend l'horaire infaisable.
- Dans les instances fournies, le sous-coût vaut 1 000 000 partout où la demande est positive : toute violation y est aussi une cellule quasi dure, et une cellule vide coûte environ 2 000 000. L'indépendance ne se voit que sur l'instance synthétique des tests.

**Correctifs après revue (C)**
- Un import `from tests.test_feasibility import FIRST_USEFUL_PERIOD` (inutilisé) avait été laissé dans le code de production : supprimé. Le code de `src/` ne dépend jamais de `tests/`.
- `coverage_totals` utilisait des `elif` : pour un quart dont les blocs se chevauchent, l'employé n'était compté qu'une fois, alors que le `total` de `horaire.mzn` additionne quatre `sum` et le compterait deux fois. Les quatre blocs sont maintenant testés par des `if` indépendants : `coverage_cost` est identique à `cout_total` pour **tout** horaire, faisable ou non (D6). Docstring mise à jour.
- La fin de pause est écrite `pause + BREAK_DURATION <= p`, au lieu du `p > pause` du modèle, qui supposait implicitement une pause d'une période.
- Lisibilité : tranches de la plage utile nommées (`useful_demand`, `useful_coverage`, `useful_under_cost`), noms explicites (`coverage` au lieu de `underlying_coverage`, `useful_range` au lieu de `plage`).

**Tests** : un 30ᵉ test, `test_overlapping_blocks_count_the_employee_once_per_block` (pause1 après le dîner : les périodes 23 et 24 sont dans les blocs 1 et 3, donc comptées 2). Mutant vérifié sur une copie du dépôt : le retour aux `elif` est détecté par ce test, et par lui seul. Suite complète : 164 tests verts.

**Reporté** : `coverage_totals` est une double boucle Python (employés × périodes). C'est négligeable sur bench_5 ; on la vectorisera si le profilage du GA la désigne.

**Suite** : étape 5, interface MiniZinc (`SolverAdapter`, `LocalSolver`).

## 2026-11-08 — Étape 5 : décisions D10 et D11 (planification)

**Mesures préalables** (MiniZinc 2.10, CP-SAT 9.15, en local) :
- `--fzn-flags "--params max_deterministic_time:X,random_seed:S"` avec `-p 1` : objectif, `failures` et `propagations` identiques sur deux exécutions (bench_4) ; seul `solveTime` varie. Le temps déterministe consommé n'est pas exposé dans les statistiques.
- Avec minizinc-python, l'option s'écrit `**{"fzn-flags": "..."}` : le mot-clé `fzn_flags` est transmis tel quel (`--fzn_flags`) et refusé par MiniZinc.
- Un budget trop faible ne rend aucune solution, même si la statistique `objective` est renseignée : bench_3 n'a aucune solution avec 1 unité déterministe ni en 1 s de temps mural ; il en faut environ 5 unités. bench_5 : aucune solution avec 30 unités (16 s).
- Voisinage « libérer k employés » sur une solution de bench_3 (12 000 075), budget de 2 unités : k = 1 donne 8 000 056 (optimum du sous-problème prouvé, 0,4 s) ; k = 2 et k = 3 font moins bien (11 000 052 et 11 000 071), faute d'effort. Le compromis entre k et le budget sera un paramètre d'expérience.
- Limites d'effort des autres solveurs installés : Gecode a `--node` et `--fail` ; Chuffed et HiGHS n'ont que le temps mural.

**Décision (Pascal) — D10** : limite d'effort **configurable et typée**. Pascal a relevé que `max_deterministic_time` est propre à CP-SAT. Les unités d'effort ne sont pas comparables d'un solveur à l'autre : pas de limite générique, mais des types explicites (`WallTimeLimit`, `DeterministicTimeLimit`, plus tard `FailureLimit`), que chaque `SolverAdapter` déclare comprendre ou non (`UnsupportedLimitError` à la construction). Défaut de `CpSatAdapter` : déterministe, 1 thread. La charge est mesurée avec les statistiques standard de MiniZinc, en champs optionnels ; D10 compare le mémétique et MiniZinc seul avec le même solveur.

**Décision (Pascal) — D11** :
- voisinage : k employés libérés au hasard (RNG injecté), plus toujours les employés structurellement infaisables ;
- borne `cout_total ≤ coût de l'entrée` seulement si l'entrée est faisable ; sinon le `LocalSolver` répare ;
- aucune solution : on rend l'entrée inchangée, avec le statut ; pas d'exception.

**Décision de forme** : l'étape 5 se découpe en 5a (`src/memetic/solver.py` : adaptateur, limites, statistiques, issues) et 5b (`src/memetic/local_search.py` : voisinage et `LocalSolver`). L'arbre cible de CLAUDE.md, qui mettait tout dans `local_search.py`, sera mis à jour au scaffold.

**Suite** : 5a.

## 2026-11-08 — Étape 5a : `SolverAdapter` (validée)

**Fait (C)** : `src/memetic/solver.py`.
- Limites d'effort typées, figées et validées (strictement positives) : `EffortLimit`, `WallTimeLimit`, `DeterministicTimeLimit` ; `SolverOptions(limit, seed, threads)`, déterministe par défaut, 1 thread.
- `SolverAdapter` (patron Méthode modèle) : `solve(instance, extra_constraints)` est commun à tous les solveurs. Une sous-classe ne fournit que `solver_id()`, `supported_limits()` et `solver_arguments()`. La limite est vérifiée à la construction (`UnsupportedLimitError`).
- `CpSatAdapter` : `DeterministicTimeLimit` ⇒ `--params max_deterministic_time:…,random_seed:…` ; `WallTimeLimit` ⇒ `time_limit`, graine transmise dans les deux cas.
- `SolverRun(outcome, variables, objective, statistics)` : `variables` a la forme attendue par `Horaire.from_model_variables` ; `None` sans solution.
- `SolveOutcome` : `OPTIMAL`, `FEASIBLE`, `UNSATISFIABLE`, `NO_SOLUTION`. `ERROR` et `UNBOUNDED` lèvent `SolverFailureError`, tout comme une `minizinc.MiniZincError` (par exemple une contrainte ajoutée mal formée).
- `SolverStatistics` : `nodes`, `failures`, `propagations`, `solve_time`, chacun `None` s'il n'est pas rapporté (CP-SAT ne rapporte pas `nodes`).

**Décisions de forme**
- Les données sont transmises à MiniZinc depuis `ProblemInstance` (affectation des paramètres), sans fichier : l'adaptateur accepte aussi les instances synthétiques des tests.
- Solutions intermédiaires demandées systématiquement, et on garde la dernière : la meilleure solution est récupérée quelle que soit la façon dont le solveur s'arrête (limite déterministe ou temps mural).
- Un `minizinc.Model` est reconstruit à chaque appel (aplatissement à chaque fois, de l'ordre de 0,1 à 0,4 s) : simple et sans état partagé (D7). À optimiser seulement si le profilage le désigne.
- `MiniZincNotFoundError` et `SolverNotAvailableError` sont propagées telles quelles depuis `minizinc_env` : ce sont des erreurs d'environnement, pas des pannes de résolution.
- La reproductibilité sous limite déterministe suppose un seul thread : avec plusieurs threads, CP-SAT ne l'est plus. C'est documenté, pas imposé.

**Tests** : `tests/test_solver.py`, 23 tests verts.
- sans solveur : validation des limites et des options, traduction des options pour les deux limites, limite non supportée, adaptateur abstrait, traduction de chaque `minizinc.Status`, extraction des statistiques ;
- avec CP-SAT : optimum 94 de bench_1 prouvé, sous les deux limites ; variables ⇒ `Horaire` de même coût et faisable (validation croisée avec `CostEvaluator`) ; statistiques présentes ; reproductibilité (même solution, mêmes `failures` et `propagations`) ; contrainte ajoutée respectée ; contrainte impossible ⇒ `UNSATISFIABLE` ; contrainte mal formée ⇒ `SolverFailureError` ; budget de 0,5 unité sur bench_5 ⇒ `NO_SOLUTION`.
- Mutants vérifiés sur une copie du dépôt, tous détectés : première solution au lieu de la dernière, contraintes ajoutées ignorées, `UNKNOWN` traduit en `FEASIBLE`, graine non transmise, `MiniZincError` non enveloppée.
- Suite complète : 187 tests verts.

**Suite** : 5b, scaffold du `LocalSolver`.

## 2026-11-09 — Discussion : parler directement à CP-SAT ?

Question de Pascal : est-on obligés de passer par MiniZinc ? Non : OR-Tools a une API Python (`cp_model`).
- Ce qui manque : le modèle réécrit en `CpModel` (le canal `total[p, a]` par contraintes réifiées, l'objectif avec `max(0, …)`), une validation croisée contre `horaire.mzn`, la dépendance `ortools` (dont la version peut différer du CP-SAT 9.15 de MiniZinc), et surtout une interface `SolverAdapter.solve` neutre : aujourd'hui, elle reçoit des chaînes MiniZinc (`extra_constraints`).
- Gains : modèle construit une fois par instance (plus d'aplatissement à chaque appel), `AddHint` pour démarrer à chaud, `deterministic_time` consommé rapporté (D10).
- Pertes : indépendance du solveur (D2), et deux modèles à garder identiques.

**Décision (Pascal)** : on garde le cap avec MiniZinc. On refactorisera vers l'API à la fin du projet, si le besoin se fait sentir (mesures du temps d'aplatissement). Consigné dans TODO.md, étape 10. L'interface de 5a reste telle quelle pour l'instant.

## 2026-11-09 — Passage au travail en équipe et scaffold commun (Claude)

**Contexte** : trois membres (Mély, Tristan, Xavier) rejoignent Pascal sur le dépôt. Les étapes 5b, 6, 7a et 7b avancent en parallèle cette semaine, chacune sur sa branche.

**Fait (C)**
- `TEAM.md` : règles communes (une branche par sous-étape, fusion par *pull request* seulement avec une suite verte, relecture par un autre membre, interfaces partagées modifiées seulement après concertation, entrées du DEVLOG signées et ajoutées à la fin), puis une fiche par membre : fichiers, classes, dépendances, commande de test.
- `CLAUDE.md` : la règle 0 (pédagogie) vaut pour chaque membre ; nouvelle règle 7 (travail en équipe) : les règles 3 et 5 s'appliquent par personne et par branche. Arbre cible : `initialization.py`, `selection.py` et `registry.py` ajoutés dans `src/ga/`.
- `TODO.md` : légende généralisée (« le membre responsable ») ; étape 6 détaillée ; étape 7 découpée en 7a (sélection et registre) et 7b (variation) ; nouvelle section « Travail en équipe ».
- CI : déclenchée aussi par les *pull requests* vers `main`.
- **Scaffold commun** : interfaces, classes concrètes en squelette (`raise NotImplementedError`, suivi d'un commentaire qui nomme l'étape et le membre), exceptions et gabarits de messages :
  - `src/memetic/local_search.py` (5b) : `Neighborhood`, `LocalSolver`, `LocalSearchResult`, `LocalSearchConstraints` (gabarits des contraintes MiniZinc), `RandomEmployeesNeighborhood` (validation de `size` écrite), `MiniZincLocalSolver` ;
  - `src/ga/initialization.py` (6) : `PopulationInitializer[G]`, `RandomBlockInitializer` ;
  - `src/ga/operators.py` (7b) : `VariationOperator[G]` (`encoding_type`, `is_compatible_with` écrit), `Crossover[G]`, `Mutation[G]`, `UniformGeneCrossover`, `ShiftStartMutation`, `BlockBoundaryMutation`, `ActivityMutation` ;
  - `src/ga/selection.py` (7a) : `ParentSelector[G]`, `MutableSelector[G]`, `check_selectable` (vérifications communes, écrites), `TournamentSelector` (validation de `size` écrite), `UniformMutableSelector` ;
  - `src/ga/registry.py` (7a) : `OperatorRegistry`, `IncompatibleOperatorError`, `DuplicateOperatorError`, `UnknownOperatorError`.
- Tests : `tests/fixtures.py` (outil commun : `evaluated_individual`, `cost_with_total`, `reference_genome`, `FakeLocalSolver`) et un squelette de tests par module. Chaque squelette contient les tests de contrat du scaffold (verts) et, en tête de fichier, la liste des cas à couvrir.

**Décisions de forme**
- Les opérateurs de variation manipulent des **génomes**, pas des individus : le moteur construit et évalue les individus. Un opérateur ne dépend ainsi que de son encodage (D5).
- Les sélecteurs tirent par lot (`select(population, count, rng)`, D7), avec remise, sur `cost.total`. La population doit être évaluée.
- Un initialiseur rend des individus **non évalués** : l'évaluation reste la responsabilité du moteur.
- La sélection est sortie de `operators.py` (`selection.py`, `registry.py`), pour que les membres des étapes 7a et 7b ne modifient jamais le même fichier.
- `NotImplementedError` sans message : la règle « les messages sont des constantes » ne justifie pas une classe de messages pour du code temporaire.
- Sur `main`, aucun test ne vise les squelettes : la suite reste verte. Les tests complets de 5b (C) seront écrits sur la branche de Pascal ; ceux de 6, 7a et 7b sont écrits par leurs auteurs (P), guidés par la liste en tête de chaque fichier.

**Correctif** : `docs/PROJECT_STRUCT.md` ne listait pas `tests/test_solver.py`. Mon remplacement de l'étape 5a visait une ligne `├──`, alors que la dernière ligne de l'arbre commence par `└──`, et il ne l'a pas signalé. Le bloc des tests est réécrit dans l'ordre alphabétique.

**Tests** : 21 tests de contrat, instantanés ; suite complète : 208 tests verts, y compris avec `-W error::DeprecationWarning` comme dans la CI.

**Suite** : commit du scaffold sur `main`, puis création des quatre branches.

## 2026-11-09 — Étape 5b : tests du `LocalSolver` (Claude, branche `etape-5b-local-solver`)

**Fait (C)** : `tests/test_local_search.py`, 26 tests, qui servent de cahier des charges à l'implémentation de Pascal.
- Contrat du scaffold (5 tests, verts dès maintenant) : interfaces abstraites, résultat figé, gabarits des contraintes, validation de `size`.
- `RandomEmployeesNeighborhood`, sans MiniZinc (instance synthétique, trois employés) : exactement `size` employés libérés quand tous sont faisables, numéros dans 1..n ; `size` au-delà du nombre d'employés ⇒ tous libérés ; un employé infaisable toujours libéré, **en plus** des `size` employés tirés parmi les faisables ; même graine ⇒ même sélection ; sur 200 graines, chaque employé finit par être libéré.
- `fixing_constraints` et `cost_bound_constraints`, sans MiniZinc (optimum de bench_1) : neuf contraintes par employé fixé (cinq jalons, quatre activités) ; aucune si tout le monde est libéré ; borne = coût de couverture (94) pour une entrée faisable ; aucune borne pour une entrée structurellement infaisable, ni pour une entrée qui viole la contrainte « au moins 1 ».
- `improve` avec un adaptateur scénarisé (`ScriptedAdapter`, sans MiniZinc) : la solution devient le résultat ; sans solution (`UNSATISFIABLE`, `NO_SOLUTION`), l'entrée est rendue telle quelle (même objet) ; issue, employés libérés et statistiques transmis ; le solveur reçoit les contraintes de fixation et la borne ; le voisinage reçoit le générateur.
- `improve` avec CP-SAT : sur bench_1, jamais pire que l'entrée et employés non libérés inchangés ; réparation d'un employé dégénéré (résultat faisable, de coût 94) ; tout le monde libéré ⇒ optimum 94 ; trois quarts identiques avec personne de libéré ⇒ `UNSATISFIABLE` et entrée rendue ; bench_5 avec un budget de 0,5 unité ⇒ `NO_SOLUTION` et entrée rendue ; même graine ⇒ même résultat et mêmes statistiques.

**Validation des tests** : sur une copie du dépôt, hors de la branche, contre une implémentation de référence jetable : 26 tests verts. Quatre mutants de la référence sont tous détectés : borne ajoutée même à une entrée infaisable, tirage parmi tous les employés au lieu des faisables, employés infaisables non libérés, fixation des employés libérés au lieu des autres. Un cinquième, une borne sur `cost.total` au lieu de `coverage_cost`, est équivalent : la borne ne s'applique qu'aux entrées faisables, dont les pénalités sont nulles.

**État de la branche** : 5 tests verts, 21 en erreur (`NotImplementedError`), comme prévu. La suite complète n'y redeviendra verte qu'avec l'implémentation ; la branche ne sera pas fusionnée avant.

**Suite** : implémentation par Pascal de `fixing_constraints`, `cost_bound_constraints`, `RandomEmployeesNeighborhood.select`, puis `improve`.

## 2026-11-10 — Étape 5b : `LocalSolver` validé (Pascal, revue par Claude)

**Fait (P)** : `RandomEmployeesNeighborhood.select`, `MiniZincLocalSolver.improve`, `fixing_constraints` et `cost_bound_constraints` dans `src/memetic/local_search.py`.

**Blocage : signification de `size`.** La première version lisait `size` comme le **total** des employés libérés, infaisables compris, et tronquait la liste à `size` éléments. `test_infeasible_employee_is_always_freed` (avec `size = 0`) échouait. Le contrat de D11 est : `size` employés tirés **parmi les faisables**, **plus** tous les infaisables. La troncature était le vrai danger : quelle que soit la lecture de `size`, un employé infaisable fixé rend le sous-problème insatisfiable d'emblée (jalons hors domaine), et le `LocalSolver` ne répare plus.

**Correctifs après revue**
- `cost_bound_constraints` : une seule évaluation ; plus de `FeasibilityChecker` en double (`CostBreakdown.is_feasible` couvre déjà les violations structurelles et la contrainte « au moins 1 ») ; borne sur `coverage_cost` plutôt que `total`. Les deux valeurs sont égales pour une entrée faisable (mutant équivalent, voir l'entrée du 2026-11-09), mais `cout_total` du modèle est exactement le coût de couverture : la borne ne doit pas dépendre du fait implicite que les pénalités sont nulles.
- `fixing_constraints` : `ModelIndexing.FIRST_INDEX` au lieu de `1` ; `enumerate` sur les activités, sans indices ; jalons parcourus comme une séquence de paires (variable, valeur).
- Tirage reproductible : candidats triés avant `rng.sample`, plutôt que l'ordre d'itération d'un `set`.
- Choix de Pascal : l'expression conditionnelle qui choisit l'horaire rendu dans `improve` est gardée, son intention étant explicite sur une ligne.

**Tests** : 26 tests de `tests/test_local_search.py` verts ; suite complète : 228 tests verts, y compris avec `-W error::DeprecationWarning`.
- `test_unsatisfiable_subproblem_returns_the_input` affichait `MiniZincWarning: model inconsistency detected` : toutes les variables étant fixées, MiniZinc détecte l'incohérence dès l'aplatissement. L'avertissement est attendu ; il est désormais ignoré dans ce test, comme dans `test_solver.py` (oubli de Claude). Le traitement de cet avertissement dans `SolverAdapter.solve` lui-même est noté dans TODO.md (5a), à discuter en équipe.

**Suite** : *pull request* de `etape-5b-local-solver` vers `main`. Après la fusion, l'option `LocalSolver` de l'étape 6 (Mély) pourra être branchée sur `MiniZincLocalSolver`.

## 2026-11-13 — Étape 6 : Initialisation de la population (Mély)

**Fait (P)** : Implémentation de `RandomBlockInitializer.initialize`, `random_genome`, `random_gene`
dans `src/ga/initialization.py`.

**Génération des génomes**
- Chaque employé possède quatre blocs d'Activités, d'une durée minimale de 4 périodes.
- La durée totale des blocs est tirée aléatoirement entre 22 et 30 périodes, selon la plage utile disponible.
- Les périodes restantes sont réparties aléatoirement entre les quatre blocs.
- Les activités et la période de début sont tirées aléatoirement dans leurs domaines respectifs.
- Le générateur `rng` est utilisé pour assurer la reproductibilité.

**Option `LocalSolver`** : Si un solveur local est fourni, chaque horaire généré lui est transmis. L'horaire retourné est réencodé avec `BlockEncoding` pour construire un nouvel individu non évalué.

**Tests** : 11 tests de `tests/test_initialization.py` verts ; suite complète : 236 tests verts. Vérification de la taille de population, de la faisabilité structurelle, de la reproductibilité, de la diversité, des tailles invalides et de l'intégration d'un faux solveur local. Les cinq benchmarks ont également été testés.

**Suite** : Mettre à jour `TODO.md`, puis préparer la *pull request* de `etape-6-initialisation` vers `main` après validation finale.










## 2026-11-13 — Étape 6 : initialisation contre le vrai solveur (Pascal)

**Fait (C)** : `TestInitializationWithCpSat` dans `tests/test_initialization.py`. `RandomBlockInitializer` est branché sur `MiniZincLocalSolver` (CP-SAT, `DeterministicTimeLimit(5.0)`), par l'intermédiaire d'un `RecordingLocalSolver` qui note chaque paire (horaire tiré, résultat). Invariants vérifiés pour chaque individu : faisabilité structurelle, horaire rendu ré-encodé sans perte par `BlockEncoding`, entrée gardée telle quelle si le solveur ne trouve pas de solution, coût de couverture jamais pire qu'une entrée déjà faisable.

**Mesures (graine 0, 6 individus)**

| Instance | Employés libérés | Issues | Individus faisables | Temps |
|---|---|---|---|---|
| bench_1 | 1 | 6 × OPTIMAL | 6 / 6 (coûts 116 à ≈ 2·10⁶, cellules quasi dures sous-couvertes) | 2,8 s |
| bench_1 | 3 (tous) | 6 × OPTIMAL | 6 / 6, tous à l'optimum 94 | 4,1 s |
| bench_3 | 2 | 6 × UNSATISFIABLE | 0 / 6 | 3,2 s |
| bench_5 | 2 | 6 × UNSATISFIABLE | 0 / 6 | 3,9 s |
| bench_5 | 8 (tous) | 6 × NO_SOLUTION (budget épuisé) | 0 / 6 | 25,8 s |

**Constats à discuter en équipe**
- **Asymétrie pénalité / contrainte dure** (relevée par Pascal) : l'évaluation (étape 4) traite « au moins 1 employé si demande > 0 » comme une **pénalité** ; le `LocalSolver` résout `horaire.mzn`, où c'est une **contrainte dure** (ligne 154), qu'on ne peut pas relâcher en ajoutant des contraintes.
- Les horaires tirés au hasard violent presque toujours « au moins 1 ». Sur bench_3 et bench_5, avec 2 employés libérés, les UNSATISFIABLE sont un **artefact de cette contrainte dure** : un sous-problème pénalisé aurait rendu la solution la moins pénalisée du voisinage, donc une amélioration. Ces individus ne sont pas perdus pour autant : du point de vue de l'algorithme génétique, ils ont un coût pénalisé fini (4·10⁷ à 10⁸) et participent à la sélection ; seule l'amélioration par le `LocalSolver` leur échappe. Décision D12 ajoutée à TODO.md.
- Tout libérer sur bench_1 fait converger toute la population vers l'optimum : elle perd toute diversité dès l'initialisation. Ce constat vient de la taille du voisinage, pas de la contrainte dure. Sur bench_5, le budget de 5 unités ne suffit même pas pour trouver une première solution.
- Pistes pour la diversité : réparer seulement une partie de la population ; voisinage plus petit à l'initialisation ; tirage guidé par la demande. À trancher avant l'étape 8 (convergence et restart).

**Tests** : 15 tests de `tests/test_initialization.py` verts (environ 19 s, dont 4 qui appellent CP-SAT).

**Environnement** : `.venv` local (Python 3.14, MiniZinc 2.10 du bundle MiniZincIDE trouvé automatiquement), alors que le README demande Python 3.13.

## 2026-11-13 — Étape 7a : Sélection et registre des opérateurs (Tristan, tests générés par claude)

Fait (P) : Implémentation de `TournamentSelector.select` et `UniformMutableSelector.select` dans `src/ga/selection.py`, et de `OperatorRegistry` (`register`, `names`, `create`, `check_compatibility`) avec ses trois erreurs dans `src/ga/registry.py`.

Sélection

* Les deux sélecteurs appellent d'abord `check_selectable` (`count` invalide, population vide, individu non évalué).
* Tirage par lot avec remise (D7) : `select` rend un `tuple` d'exactement `count` individus tirés dans la population, sans jamais la modifier.
* Tournoi : pour chaque parent, `size` individus sont tirés avec `rng.choices(..., k=size)`, puis on retient celui de plus faible `cost.total` (`min`). En cas d'égalité, le premier candidat tiré l'emporte. Un tournoi de taille 1 équivaut à un tirage uniforme.
* `UniformMutableSelector` : `rng.choices(..., k=count)`, sans regard au coût.
* Le seul aléa provient du `random.Random` passé en paramètre (D5).

Registre

* `register` associe un nom à une fabrique (classe ou fonction) et lève `DuplicateOperatorError` si le nom existe déjà ; le registre reste inchangé après l'erreur.
* `names` rend les noms triés ; `create` appelle la fabrique avec `**parameters` et rend une nouvelle instance à chaque appel.
* `check_compatibility` utilise `VariationOperator.is_compatible_with` et lève `IncompatibleOperatorError` sinon. Le registre dépend de la base commune `VariationOperator` (`src/ga/operators.py`), et non seulement de `Crossover[G]` et `Mutation[G]`.
* Les trois erreurs construisent leur message depuis `RegistryMessages` et conservent les valeurs en attributs (`registry_name`, `operator_name`, `known` trié, `operator_class`, `expected_encoding`, `actual_encoding`).
* Changement d'interface à signaler en revue : les erreurs scaffoldées comme classes vides ont maintenant un `__init__` avec paramètres (le site d'appel passe les données brutes, pas le message).

Tests : 36 tests dans `tests/test_selection.py` et 19 dans `tests/test_registry.py`.

* Sélection : contrat commun aux deux sélecteurs (taille, tuple, provenance, population d'un seul individu, population non modifiée), erreurs de `check_selectable`, tests statistiques à graine fixée (le meilleur gagne un grand tournoi, un meilleur individu est tiré plus souvent, chaque individu finit par être tiré), et tests écrits à la main avec un `ScriptedRandom` (tirages écrits d'avance : vainqueur exact de chaque tournoi, règle d'égalité, table des 9 paires ordonnées dont les victoires sont 5, 3 et 1).
* Registre : `register` puis `create` (type, paramètres, fabrique fonction, nouvelle instance), `names` (vide, trié), doublon et nom inconnu (noms cités dans le message, noms connus triés), compatibilité avec le vrai `BlockEncoding` et un encodage factice.
* Aucun test n'appelle `select` deux fois pour comparer les résultats ; la reproductibilité est vérifiée par une seule exécution contre une valeur attendue.

Suite : Mettre à jour `TODO.md`, relancer la suite complète (`python -m unittest discover`, 286 tests, 1 ignoré, tous verts), puis préparer la pull request de `etape-7a-selection` vers `main` après validation finale.

## 2026-11-14 — suivi étape 7a : Sélection et registre des opérateurs (Tristan, tests générés par claude)

Fait (P) : Correction d'erreurs trouvées suite au merge de la [`PR #4`](https://github.com/pascalcharp/memetic_pipeline/pull/4).

Sélection

* Création de `_play_tournament_round` dans `TournamentSelector` pour améliorer la lisibilité du code ; la méthode est privée (préfixe `_`).

Registre

* `self.operators` renommé `self._factories`, avec l'annotation `dict[str, Callable[..., Any]]` : le dictionnaire contient des fabriques (classes ou fonctions), pas des `VariationOperator`. L'attribut privé empêche de contourner le contrôle des doublons ; `names()` sert à le consulter.
* `register` : le bloc if-else est remplacé par une clause de garde.

Documentation

* `TODO.md` : cases de 7a cochées
* `TEAM.md` : ligne `Étape 7a` cochée
* `DEVLOG.md` : cinq lignes vides retirées avant l'entrée du 2026-11-13 et saut de ligne ajouté en fin de fichier.

Tests : 2 nouveaux tests dans `tests/test_registry.py` (21 au total), et nettoyage des deux fichiers de tests.

* Nouveaux tests : deux registres distincts ne partagent pas leurs fabriques ; un registre vide lève `UnknownOperatorError` dont `known` est vide.
* Le test de la valeur par défaut du tournoi compare `size` à `SelectionDefaults.TOURNAMENT_SIZE`, au lieu de construire un second `TournamentSelector()`.
* Nombres magiques retirés. Dans `test_selection.py`, constantes de module (`CONTRACT_COUNT`, `BEST_ALWAYS_WINS_COUNT`, `UNIFORM_TOLERANCE_RATIO`, `MIDDLE_TOTAL`) et variables locales `count` / `size` dans chaque test, pour que le rôle de chaque nombre soit lisible. Dans `test_registry.py`, noms d'opérateurs en constantes et noms de classes tirés de `__name__`.
* Les deux tests de contrat de `test_registry.py` sont renommés selon la convention given_when_then.
* La docstring de `ScriptedRandom` note que les tests sont liés à l'emploi de `rng.choices` dans le tournoi : une réécriture avec `randrange` ou `sample` les casserait, même si le comportement restait correct (compromis accepté).

## 2026-11-16 — Étape 7b : opérateurs de variation pour `BlockEncoding` (Xavier ; revue et corrections avec Pascal)

Fait (P), par Xavier, branche `feature/block-encoding` (PR #7) : `UniformGeneCrossover` (masque uniforme gène par gène, d'après Syswerda 1989), `ShiftStartMutation`, `BlockBoundaryMutation` et `ActivityMutation` dans `src/ga/operators.py`, avec leurs tests ; un `.editorconfig` (indentation Python à 4 espaces).

Revue (Pascal, 2026-11-16). La CI était verte, mais les tests remplaçaient le générateur aléatoire par des `mock`, qui rendaient la valeur attendue et masquaient des bogues. Appliquées avec un vrai `random.Random` à 200 génomes faisables de bench_5, les mutations donnaient : `ActivityMutation`, 52 activités invalides ; `ShiftStartMutation`, 59 génomes inchangés et 8 infaisables ; `BlockBoundaryMutation`, 2 blocs de moins de 4 périodes. Corrections faites par Pascal sur la branche de Xavier, avec son accord, une à une : un test qui échoue d'abord (écrit par Claude), puis la correction.

Bogues corrigés

* `ActivityMutation` tirait un indice dans la liste des activités de remplacement au lieu d'une activité (`randrange(len(...))`) : activité 0 inexistante, activité d'origine retirée par hasard, activité la plus haute jamais tirée. Correction : `rng.choice(new_activities)`.
* `BlockBoundaryMutation` modifiait le mauvais gène dès qu'un gène avait été écarté : les blocs étaient choisis dans `genes_to_try[index]`, mais écrits dans `mutated[index]`.
* `BlockBoundaryMutation` levait `GenomeCannotMutate` en pleine exécution quand aucun gène ne pouvait céder le transfert tiré (par exemple un quart faisable de durées 6, 6, 5, 5 avec un transfert de 3). Elle rend maintenant le génome inchangé, comme `ActivityMutation` sur une instance à une seule activité.
* `BlockBoundaryMutation` déplaçait du temps entre deux blocs quelconques, au lieu de deux blocs voisins comme le demandent la docstring et le plan. Correction : tirage parmi les paires (bloc qui reçoit, bloc qui cède) de blocs consécutifs, dans les deux sens, où le bloc qui cède a assez de marge.
* `ShiftStartMutation` tirait un décalage nul une fois sur quatre (`randrange(4)`), et ne ramenait le début que dans la fenêtre de début : un quart long pouvait finir après la fenêtre de fin (toutes les violations observées étaient des `END_WINDOW`). Le début est maintenant ramené entre `windows.start.earliest` et `min(windows.start.latest, windows.end.latest − longueur du quart)`, la longueur valant `Σd + 2 × BREAK_DURATION + LUNCH_DURATION − INCLUSIVE_BOUNDS_CORRECTION`.

Décisions et nettoyage

* « If it works, don't fix it » : la logique de Xavier est gardée (boucle de `BlockBoundaryMutation` qui écarte les gènes un à un, masque généré du croisement) ; seuls les défauts ont été corrigés.
* `Encoding.clone` retiré (interface et implémentations) : `src/ga/chromosome.py` est un module partagé validé, et les génomes sont immuables (D7), donc partageables sans copie. `encode(decode(g))` ne garantissait pas non plus de rendre le même génome pour un génome infaisable. `chromosome.py` et `tests/test_individual.py` sont revenus à leur état de `main`.
* Nombres magiques déplacés dans `OperatorDefaults` : `MIN/MAX_BOUNDARY_TRANSFER`, `MIN/MAX_SHIFT_AMPLITUDE`, `SHIFT_DIRECTIONS`, `MIN_ACTIVITY_COUNT_TO_MUTATE` ; indices d'activité à partir de `ModelIndexing.FIRST_INDEX`. Nouvelle méthode `BlockBoundaryMutation.get_transfer_bounds(genome)`, qui rend pour l'instant les bornes fixes et prépare une amplitude calculée (suggestion de Xavier, reportée dans TODO.md, 7b).
* Messages d'erreur : toutes les exceptions sont levées avec un gabarit de `OperatorMessages` (`WRONG_PARENT_COUNT`, `PARENT_LENGTH_MISMATCH`, `EMPTY_GENOME`, `GENE_CANNOT_GIVE`), formaté par le code qui lève l'exception (convention commune, comme `selection.py` ; la forme du registre attend D14).
* `GenomeNoGeneToMutateError` et `GenomeCannotMutate` réunies en `EmptyGenomeError`, levée par les trois mutations pour un génome vide (erreur d'appel). `ActivityMutation` levait jusque-là une `ValueError` de Python.
* Fautes de frappe et noms corrigés (`GeneCannotMutateBoundaryError`, `length`, `minimum_duration`, `*_MUTATION`, neuf noms de tests). Le franglais des noms de variables est toléré pour l'instant.

Tests : 41 tests dans `tests/test_operators.py` (tests écrits par Claude pour les corrections).

* Nouveaux tests avec un vrai `Random` à graine fixée, qui vérifient des propriétés sur beaucoup de mutations, sur des génomes construits à la main et sur 50 génomes faisables de bench_5 tirés par `RandomBlockInitializer` : activité valide et différente, toutes les activités tirées ; un seul gène modifié, Σd conservée, durées ≥ 4, blocs voisins ; décalage jamais nul, quart décalé faisable selon `FeasibilityChecker` (qui sert d'oracle : les tests ne recalculent pas les fenêtres) ; génome rendu inchangé quand rien n'est mutable ; entrées jamais modifiées ; reproductibilité.
* Cas construits pour révéler les bogues : gène dont tous les blocs sont à la durée minimale placé avant un gène mutable (bogue du mauvais gène) ; quart de 8 heures au début faisable le plus tardif (fenêtre de fin).
* Supprimés, car ils décrivaient les comportements fautifs ou testaient une méthode privée devenue obsolète : six tests à base de mock. Les autres tests de Xavier sont gardés, deux avec un mock adapté (`rng.randint`).
* Messages : un test par exception vérifie que le message contient l'information utile (opérateur, nombres reçus et attendus, longueurs, transfert).

Leçon : un mock du générateur aléatoire rend la valeur que le test attend ; il peut cacher un indice pris pour une valeur (bogue 1) ou ne jamais emprunter le chemin fautif (bogue 2, invisible sur des génomes d'un seul gène). Les propriétés vérifiées avec un vrai générateur ont trouvé les quatre bogues.

Suite complète : 326 tests, tous verts.

Reste avant la fusion : relecture par Xavier ; `git push` ; description de la PR #7 (elle recopie l'énoncé de la tâche) ; la branche s'appelle `feature/block-encoding` au lieu de `etape-7b-variation`. TEAM.md sera coché à la fusion.

## 2026-11-16 — Planification de la semaine du 16 novembre, D4 et scaffold commun des étapes 8, 8b et 9 (Pascal et Claude)

**D4 tranchée** (Pascal et Claude) : remplacement (μ+λ) sans doublons ; convergence par stagnation du meilleur pendant G générations ; restart en gardant une élite de k individus et en régénérant le reste avec l'initialiseur de l'étape 6 ; variante « peine de mort » complétée par les meilleurs infaisables quand les faisables manquent. Valeurs par défaut : G = 10, k = 1. Ajout de Claude, à confirmer en équipe : s'il y a moins de μ génomes distincts, on complète avec des doublons dans l'ordre des coûts. Détail dans TODO.md (D4).

**Répartition** (TEAM.md, semaine du 16 novembre) : Pascal, 5c (D12) puis 9-intégration ; Tristan, 8 ; Mély, 8b (collecteurs) ; Xavier, 9. D13, D14 et l'entrée 5c, jusque-là seulement sur la branche `etape-5c-couverture-souple`, arrivent sur `main` avec la planification. TEAM.md : lignes 5b, 6, 7b et D4 cochées.

**Scaffold commun** (Claude), en un seul commit sur `main`, avant la création des branches :
- étape 8 (`src/ga/population.py`) : interfaces `SurvivorSelector`, `ConvergenceCriterion`, `RestartPolicy` ; squelettes de `PlusSurvivorSelector`, `DeathPenaltySurvivorSelector`, `StagnationCriterion`, `EliteRestart` (validation des paramètres écrite) ; `PopulationDefaults`, messages, exceptions ;
- étape 8b (`src/observability/`) : infrastructure écrite et testée — événements typés de D8 et `make_record` (`events.py`), destinations (`sinks.py`), `ObservationHub` (`hub.py`), `configure_logging` et `get_logger` (`logging_config.py`), `RunDirectory` et `config.json` (`run_directory.py`) ; `results/` ajouté au `.gitignore`. Dans `collectors.py` : interface `MetricCollector` et squelettes des quatre collecteurs ;
- étape 9 (`src/memetic/`) : `Executor` et `SequentialExecutor` écrits et testés (`executor.py`) ; `TerminationCriterion` et squelette de `GenerationLimit` (`termination.py`) ; `SeedStreams` et squelette de `derive_task_seeds` (`seeds.py`) ; champs de `MemeticConfig` et squelette de `validate` (`config.py`) ; `MemeticResult` et squelette de `Memetic`, dont la docstring décrit le déroulement attendu et les points d'émission des événements (`engine.py`) ;
- tests : contrats des scaffolds (`test_population.py`, `test_collectors.py`, `test_engine.py`, avec les cas à couvrir en tête de fichier), infrastructure (`test_observability.py`, `test_executor.py`) ; faux objets du moteur ajoutés à `tests/fixtures.py`.

**Choix de conception du scaffold** :
- les événements sont des dataclasses figées, une par type (`RunStarted`, `LocalSearchDone`, …), qui portent des objets du domaine ; les enregistrements sont des dictionnaires de valeurs simples, construits par les collecteurs. Ainsi le moteur n'a rien à sérialiser, et les collecteurs choisissent ce qu'ils mesurent ;
- `LocalSearchDone` porte le coût avant et après la recherche locale, et le nom de l'opérateur : de quoi mesurer le taux de faisabilité par opérateur avant et après réparation (première expérience de l'étape 10) ;
- les destinations refusent les types numpy (`json` de la bibliothèque standard) au lieu de les convertir en silence ;
- les exceptions suivent la convention commune (le code qui lève formate le gabarit), en attendant D14.

Suite complète verte.

## 2026-11-19 — Étape 8b : collecteurs (Mély)

Fait (M), par Mély, branche `etape-8b-observabilite` : implémentation des quatre collecteurs de mesures dans `src/observability/collectors.py`, conformément à la décision D8.

Collecteurs implémentés

- `CostStatisticsCollector` : statistiques des coûts à chaque fin de génération (minimum, moyenne, médiane, maximum, écart-type, nombre d'individus faisables et moyennes des coûts décomposés).
- `DiversityCollector` : diversité génotypique et phénotypique, ainsi que nombre de coûts distincts. Fréquence de mesure configurable.
- `FeasibilityRateCollector` : taux de faisabilité avant et après le `LocalSolver`, regroupés par origine et opérateur, pour chaque génération et pour toute l'exécution.
- `SolverEffortCollector` : nombre d'appels et charge du solveur (nœuds, échecs, propagations et temps de résolution), par génération et cumulée.

Revue (Pascal, 2026-11-19). La logique des quatre collecteurs a été validée. Les tests existants passaient, mais plusieurs ajustements étaient nécessaires pour respecter les conventions de `CLAUDE.md`.

Corrections apportées

- Création de `InvalidPopulationError`, dérivée de `CollectorError`, et ajout d'un message centralisé dans `CollectorMessages`. Les collecteurs de coûts et de diversité lèvent maintenant la même exception lorsqu'une population est vide ou contient un individu non évalué.
- Conservation de `total_min` et `total_max` en `int`, plutôt qu'en `float`. Ajout d'assertions vérifiant explicitement ces types.
- Remplacement des listes de compteurs et des indices numériques dans `FeasibilityRateCollector` par la dataclass `_FeasibilityCounts`.
- Remplacement des listes de statistiques et des `getattr()` dans `SolverEffortCollector` par la dataclass `_SolverEffortCounts`, qui accumule directement les valeurs rapportées.
- Remise à zéro des compteurs des deux collecteurs avec état à la réception de `RunStarted`.
- Simplification de la diversité génotypique avec `Counter` et `frozenset`, sans tenir compte de la permutation des employés, et de la diversité phénotypique avec `grid.tolist()`.
- Nettoyage du code : suppression des conversions et commentaires inutiles, ajout d'annotations de types, organisation des imports et ajustements de mise en forme.

Tests

- 24 tests unitaires des collecteurs réussis avec Python 3.13 après les corrections.
- Vérification des types `int` de `total_min` et `total_max`.
- Les tests spécifiques aux populations invalides et à la remise à zéro entre deux exécutions restent à ajouter.

Reste avant la fusion : ajouter les tests spécifiques manquants, compléter `TODO.md` et `TEAM.md`, relancer la suite complète et faire réviser les corrections dans la Pull Request.

## 2026-11-20 — Étape 8b : seconde revue et fusion de la PR #8 (Pascal et Claude)

Seconde relecture de la PR #8 après les corrections de Mély (commit `56f823f`), puis fusion dans `main` (`979fd57`).

- Les points « à corriger » de la première revue (2026-11-19, commentaire sur la PR) sont tous réglés : `InvalidPopulationError` avec son gabarit dans `CollectorMessages`, même règle dans les deux collecteurs qui lisent la population ; `total_min` et `total_max` en `int` ; dataclasses `_FeasibilityCounts` et `_SolverEffortCounts` à la place des indices et des `getattr` ; remise à zéro au `RunStarted`.
- Les tests annoncés comme « restant à ajouter » dans l'entrée du 2026-11-19 ont été écrits sur la branche avant la fusion : populations vides ou non évaluées (les deux collecteurs) et remise à zéro entre deux exécutions (les deux collecteurs avec état). `tests.test_collectors` compte maintenant 28 tests.
- Les journaux de Mély avaient été poussés directement sur `main` (`0df9f44`, `3d65b08`) avant la fin de la PR ; ce commit les complète (cases de TODO.md et de TEAM.md) sans modifier son entrée.
- Détails mineurs laissés à sa discrétion, sans bloquer la fusion : espaces en fin de ligne dans les imports de `collectors.py`, lignes vides entre les classes, message `INVALID_POPULATION` sans espace réservé (par exemple `{generation}`) pour le diagnostic, `96` et `42` écrits en dur dans les nouveaux tests.

Suite complète verte sur `main` après la fusion.

## 2026-11-20 — Étape 5c : D12 tranchée, plan du modèle assoupli (Pascal et Claude)

**Décision D12 : deux fichiers.**
- `src/model/horaire_assoupli.mzn` (nouveau) : la couverture « au moins 1 » devient le compteur `violations_couverture`, et l'objectif `cout_penalise = cout_total + POIDS_COUVERTURE × violations_couverture`. C'est le modèle du pipeline : il minimise la même fonction de coût que `CostEvaluator.total`, avec le poids fourni par Python (`PenaltyWeights.coverage_violation`).
- `src/model/horaire.mzn` : le modèle original fourni, gardé **inchangé** comme référence (couverture dure). Il sert aux comparaisons (résolution complète, variante « peine de mort ») et reste la spécification d'origine du problème.

**Pourquoi deux fichiers plutôt qu'un modèle paramétré (`COUVERTURE_DURE: bool`)** : le modèle fourni reste intact et lisible tel quel, et chaque fichier a un seul objectif. Le prix : la logique commune existe en deux copies MiniZinc, à garder alignées (lien avec D13, à reprendre après 5c).

**Conséquence sur l'architecture** : le `SolverAdapter` reçoit le modèle à résoudre (Stratégie, D5) ; une variante décrit le fichier, le nom de son objectif et si elle attend le poids de la pénalité. La borne de coût du `LocalSolver` dépend de la variante : avec le modèle assoupli, elle porte sur `cout_penalise` et se pose dès que l'entrée n'a aucune violation structurelle.

Plan détaillé dans TODO.md, 5c. Prochaine tâche : scaffold et tests (Claude), puis le modèle, l'adaptateur et la borne (Pascal).

## 2026-11-20 — Étape 5c : scaffold et tests du modèle assoupli (Claude)

**Fait (C)**, branche `etape-5c-couverture-souple` :
- `ProjectPaths` : `REFERENCE_MODEL_FILE` (`horaire.mzn`) et `RELAXED_MODEL_FILE` (`horaire_assoupli.mzn`) remplacent `MODEL_FILE` (sonde MiniZinc et test de fumée : modèle de référence).
- `solver.py` : `ModelVariant` (nom, fichier, objectif, `penalizes_coverage`) avec `parameters(weights)` en squelette ; `ModelVariants.REFERENCE` et `ModelVariants.RELAXED` ; `ModelObjective.PENALIZED_COST` ; `RelaxedModelNames` (`POIDS_COUVERTURE`, `violations_couverture`). Le `SolverAdapter` reçoit `model` (`RELAXED` par défaut) et `weights` ; `solve` résout encore le modèle de référence, en attendant l'implémentation.
- `local_search.py` : contrat de `cost_bound_constraints` selon la variante (docstring) ; le corps garde la règle d'avant 5c.
- `horaire_assoupli.mzn` : copie exacte de `horaire.mzn`, avec en tête la liste des changements à faire.
- Tests : `tests/test_relaxed_model.py` (nouveau, appelle MiniZinc : empreinte de `horaire.mzn`, optimum de bench_1 avec les deux modèles, validation croisée terme par terme sur quatre horaires fixés dont trois qui violent « au moins 1 », instance à couverture impossible, poids transmis par Python) ; `test_solver.py` (variantes et paramètres, sans MiniZinc ; modèle et poids de l'adaptateur) ; `test_local_search.py` (bornes du modèle assoupli, sans MiniZinc ; CP-SAT : plus d'UNSAT avec le modèle assoupli, l'ancien cas UNSAT passe au modèle de référence).

**État** : 12 tests rouges (7 échecs, 5 erreurs), tous les autres verts. Validés contre une implémentation de référence jetable, hors du dépôt : suite complète verte (416 tests).

**Découverte en validant** : dès qu'une variable porte `::add_to_output`, minizinc-python ne rend plus que les variables annotées. Le modèle assoupli doit donc annoter aussi les six variables de décision, sinon le `SolverAdapter` échoue (`'Solution' object has no attribute 'debut'`). Ajouté à l'en-tête du modèle et à TODO.md.

**À surveiller** : avec l'implémentation jetable, la suite complète a pris environ deux fois plus de temps (116 s au lieu de 56 s), le modèle assoupli devenant celui du pipeline. C'est le point « effet du poids sur la propagation et le temps de CP-SAT » du plan : à mesurer par module.

**Limite connue** : `test_relaxed_model_improves_a_coverage_violation_with_two_freed_employees` passe déjà avec le modèle de référence sur bench_1 (deux employés libérés sur trois suffisent à couvrir). Le cas qui distingue vraiment les deux modèles (bench_3 et bench_5, 6 cas sur 6 en UNSAT le 2026-11-13) relève des mesures prévues au plan.

## 2026-11-20 — Étape 5c : modèle assoupli comparé au modèle de référence en résolution complète (Pascal et Claude)

**Fait (P)** : `horaire_assoupli.mzn` écrit par Pascal (paramètre `POIDS_COUVERTURE`, compteur `violations_couverture`, objectif `cout_penalise`, annotations `::add_to_output`). Correctif après revue : l'annotation se place avant le `=` (`var int: x :: add_to_output = expr;`) ; placée après l'expression, elle annote l'expression, MiniZinc l'accepte sans rien dire et la variable n'est pas rendue. La validation croisée Python / MiniZinc (`TestCrossValidation`) est verte : mêmes `violations_couverture`, `cout_total` et `cout_penalise` que `CostEvaluator` sur les quatre horaires.

**Mesures (C)** : résolution complète des deux modèles sur les cinq bench, CP-SAT, poids de 1 000 000. Scripts jetables, hors du dépôt.

Série 1 — 1 thread, graine 0, 120 unités déterministes (les conditions du pipeline, D7 et D10) :

| Bench | Référence : objectif (violations) | Assoupli : objectif (violations) |
|---|---|---|
| bench_1 | 94, optimum prouvé (0) | 94, optimum prouvé (0) |
| bench_2 | 38 (0) | 38 (0) |
| bench_3 | 9 000 080 (0) | 93 000 118 (45) |
| bench_4 | aucune solution (budget épuisé, statut `UNKNOWN`, pas un UNSAT) | 154 000 178 (73) |
| bench_5 | 32 000 343 (0) | 151 000 463 (96) |

Série 2 — 8 threads, au plus 180 s de temps mural ; tous les optimums sont prouvés :

| Bench | Optimum | Référence : 1ʳᵉ solution / optimum prouvé | Assoupli : 1ʳᵉ solution / optimum prouvé |
|---|---|---|---|
| bench_1 | 94 | 0,16 s / 0,18 s | 0,14 s / 0,16 s |
| bench_2 | 38 | 0,14 s / 1,1 s | 0,16 s / 0,9 s |
| bench_3 | 16 | 0,45 s / 2,0 s | 0,41 s / 1,5 s |
| bench_4 | 10 | 0,55 s / 1,6 s | 0,58 s / 2,0 s |
| bench_5 | 267 | 0,77 s / 48,9 s | 0,83 s / 40,7 s |

**Conclusions**
- Le modèle assoupli prouve les mêmes optimums que le modèle de référence, sans violation à l'optimum. En multithread, les temps sont équivalents : écarts de −20 % à +25 % dans les deux sens, sur une seule mesure chacun, donc du bruit.
- En monothread et à budget égal, l'assoupli est nettement moins bon sur bench_3 à bench_5 : la contrainte dure élimine d'emblée les horaires qui laissent une cellule vide, la pénalité ne propage rien. Ses premières solutions ont beaucoup de violations (88 000 097 contre 21 000 083 sur bench_3, en multithread aussi) ; avec 8 threads, CP-SAT les élimine en moins d'une seconde, avec 1 thread il n'y arrive pas en 120 unités. En contrepartie, il trouve toujours une solution (bench_4 : aucune avec la contrainte dure).
- Le modèle de référence reste le bon outil pour une résolution complète ; il est gardé pour cela (D12).
- La mesure décisive reste celle du `LocalSolver` (1 thread, 2 employés libérés, bench_3 et bench_5 ; 6 cas sur 6 en UNSAT avec la contrainte dure le 2026-11-13), où la borne de coût élague dès le départ. À faire quand `solve` et la borne seront écrits.
- Ne pas baisser le poids pour compenser : la lenteur vient de l'absence de propagation, pas de la taille du poids ; un poids plus faible ferait seulement préférer des violations à une sous-couverture coûteuse.

## 2026-11-20 — Étape 5c : `SolverAdapter` et borne du `LocalSolver` validés ; mesure sur bench_5 (Pascal, revue par Claude)

**Fait (P)** : `ModelVariant.parameters`, `SolverAdapter.solve` (résout `self.model.path`, transmet `POIDS_COUVERTURE`), `MiniZincLocalSolver.cost_bound_constraints` selon la variante, docstring du module.

**Correctifs après revue**
- `solve` : le poids était ajouté au modèle comme une nouvelle déclaration (`add_string("var int POIDS_COUVERTURE = …")`) : erreur de syntaxe, et, corrigée, une double déclaration d'une variable de décision. Le paramètre déjà déclaré reçoit une valeur, comme les données de l'instance : `minizinc_instance[name] = value`.
- Borne : d'abord posée seulement pour une entrée faisable, avec `coverage_cost`, puis conditionnée à `coverage_violations == 0`. La règle de D12 est `structural_violations == 0`, avec `total` comme borne : une entrée qui viole « au moins 1 » est une solution du sous-problème assoupli, et `coverage_cost` seul (160 au lieu de 21 000 160 dans le test) rendrait ce sous-problème insatisfiable. L'objectif vient de `self.adapter.model.objective`, plus de nom écrit en dur.

**Mesure décisive (C) : le `LocalSolver` sur bench_5**, le cas qui a motivé D12. Initialisation de 6 individus tirés au hasard, 2 employés libérés, 1 thread, 5 unités par appel (ancien `test_unrepairable_samples_enter_unchanged_on_bench_5`) :

| Appel | Issue | Coût total avant (violations) | Coût total après (violations) |
|---|---|---|---|
| 1 | solution | 101 000 373 (54) | 86 000 396 (47) |
| 2 | solution | 86 000 399 (55) | 71 000 398 (44) |
| 3 | solution | 84 000 362 (40) | 55 000 387 (30) |
| 4 | budget épuisé | 80 000 359 (45) | inchangé |
| 5 | solution | 83 000 362 (43) | 64 000 375 (29) |
| 6 | solution | 76 000 396 (44) | 66 000 411 (46) |

Avec la contrainte dure : 6 UNSAT sur 6 (2026-11-13). Avec le modèle assoupli : 5 améliorations sur 6, coût total en baisse de 12 à 35 %, plus aucun UNSAT. L'appel 6 finit avec deux violations de plus mais un coût total plus bas : c'est bien le coût pénalisé qui est minimisé. L'appel 4 épuise son budget sans solution alors que l'entrée en est une : CP-SAT ne la reçoit pas comme point de départ. Piste pour plus tard : la lui fournir comme indice (*warm start*).

**Test d'initialisation revu (C)** : le test bench_5 de `TestInitializationWithCpSat` prenait 55 s, parce que les sous-problèmes autrefois insatisfiables dès l'aplatissement sont maintenant vraiment résolus. Son idée de départ (sans solution à cause de la contrainte dure) ne tenait plus ; il passait encore seulement grâce à l'appel 4. Remplacé par deux tests, sur 3 individus et 1 unité :
- `test_reference_model_leaves_unrepairable_samples_unchanged_on_bench_5` : avec le modèle de référence, au moins un UNSAT, l'horaire tiré gardé tel quel (1,4 s) ;
- `test_relaxed_model_improves_samples_on_bench_5` : avec le modèle assoupli, aucun UNSAT et au moins un horaire strictement amélioré (3,5 s ; les trois le sont).
- `assert_common_invariants` vérifie la borne selon la variante : `total` jamais pire dès que l'horaire tiré n'a pas de violation structurelle (assoupli), `coverage_cost` jamais pire s'il est faisable (référence).

Suite complète verte : 417 tests en 67 s (116 s avant la révision du test, 56 s avant 5c).

Sortie JSON du modèle assoupli : `violations_couverture` et `cout_penalise` ajoutés (Pascal) ; correctif après revue, les virgules entre les champs, que `json.loads` refusait (minizinc-python n'utilise pas cet item `output`, les tests ne pouvaient pas le voir). Vérifiée sur bench_1 : `Cout` = 94, `violations_couverture` = 0, `cout_penalise` = 94. L'en-tête du fichier, qui liste les changements de 5c, est gardé tel quel.

**Reste pour 5c** : la même mesure sur bench_3 ; suivi (`docs/PROBLEME.md`, `docs/PROJECT_STRUCT.md`, arbre de CLAUDE.md).

## 2026-11-20 — Étape 5c : mesure du `LocalSolver` sur bench_3 (Claude)

Même protocole que le 2026-11-13 : graine 0, 6 horaires tirés au hasard par `RandomBlockInitializer`, 2 employés libérés, CP-SAT 1 thread, 5 unités déterministes par appel. Les deux modèles sur les mêmes horaires tirés.

| Appel | Coût total tiré (violations) | Référence | Assoupli : coût après (violations) | Baisse |
|---|---|---|---|---|
| 1 | 40 000 090 (16) | UNSAT | 25 000 085 (9) | 37 % |
| 2 | 45 000 067 (19) | UNSAT | 31 000 054 (9) | 31 % |
| 3 | 99 000 051 (39) | UNSAT | 51 000 047 (17) | 48 % |
| 4 | 57 000 114 (23) | UNSAT | 37 000 068 (11) | 35 % |
| 5 | 88 000 123 (39) | UNSAT | 47 000 097 (20) | 47 % |
| 6 | 83 000 110 (35) | UNSAT | 51 000 090 (22) | 39 % |

- Modèle de référence : 6 UNSAT sur 6, comme le 2026-11-13 (2,5 s en tout).
- Modèle assoupli : 6 solutions sur 6 (budget épuisé, optimalité non prouvée), coût total en baisse de 31 à 48 %, violations de couverture divisées par deux environ ; aucune violation structurelle (24,4 s en tout, 3,3 à 4,0 s par appel).
- Avec bench_5 (5 améliorations sur 6, un budget épuisé sans solution), D12 atteint son objectif : le `LocalSolver` améliore les horaires qui violent « au moins 1 », au lieu de les rendre inchangés.
- Coût : chaque appel utilise maintenant son budget (environ 4 s pour 5 unités), au lieu d'échouer en quelques millisecondes. Le budget par appel devient un vrai paramètre d'expérience (étape 10), à mettre en balance avec le nombre d'appels par génération (NR, NM).

Toutes les cases de 5c sont cochées, sauf le suivi de la documentation.

## 2026-11-20 — Étape 5c : empreinte de `horaire.mzn` indépendante des fins de ligne (Claude)

**Blocage** : la CI de la PR #9 a échoué sur `test_reference_model_is_unchanged` (empreinte `8930e402…` au lieu de `ba6ba10d…`). Le modèle n'avait pas changé : la copie de travail de Pascal a des fins de ligne Windows (CRLF), alors que Git stocke le fichier en fins de ligne Unix (`core.autocrlf=input`), et l'empreinte du test avait été calculée sur la copie locale.

**Correctif** : le test remplace les CRLF par des LF avant de calculer l'empreinte, qui est maintenant celle du fichier tel que Git le stocke. Il passe sur la copie CRLF comme sur une copie LF (la CI).

**Leçon** : une empreinte de fichier dans un test se calcule sur un contenu normalisé, ou sur le blob Git (`git show HEAD:<fichier>`), jamais sur la seule copie de travail.

## 2026-11-21 — Étape 8 : gestion de la population (Tristan, code et tests générés avec l'aide de Sonnet 5.5 Medium, vérifiés par Tristan)

**Fait (P)** : `PlusSurvivorSelector`, `DeathPenaltySurvivorSelector`, `StagnationCriterion` et `EliteRestart` dans `src/ga/population.py`, avec leurs tests dans `tests/test_population.py`. Le code et les tests ont été générés avec l'aide de Sonnet 5.5 ; Tristan a vérifié les tests. Tous les tests passent (suite complète verte).

**Décision d'équipe (suite de D4)**
- Les deux sélecteurs suivent la même règle : s'il y a moins de `size` génomes distincts, on complète avec les doublons écartés, dans l'ordre de préférence (`cost.total` pour le (μ+λ), faisables d'abord pour la peine de mort). La taille de la population reste donc μ.
- `EliteRestart` garde jusqu'à `elite_count` individus **distincts**, sans complément par des doublons : s'il y a moins de `elite_count` génomes distincts, on en garde moins et on en régénère davantage. La taille de la population est conservée.
- Ce choix remplace l'option « population réduite » discutée en revue : `DeathPenaltySurvivorSelector` ne rend plus moins de `size` individus.

**Corrections issues de la revue**
- `check_selectable` est appelé au début de chaque `select` : `size` invalide, population vide et individu non évalué lèvent `InvalidSelectionParameterError`, `EmptyPopulationError` et `UnevaluatedIndividualError`, au lieu de rendre `()` ou de lever un `AttributeError`.
- Fonction commune `_distinct_by_cost(ordered, size, fill_duplicates)` pour les deux sélecteurs. La complétion prend les doublons **écartés pendant le parcours** : avec `[A, A, A, B]` et `size = 4`, on obtient `[A, B, A, A]` et non `[A, B, A, B]`.
- Code mort retiré : les `if size == 0 or len(population) == 0` des sélecteurs (déjà couverts par `check_selectable`) et le `if len(population) == 0: return tuple()` d'`EliteRestart.restart`, inatteignable puisque `elite_count ≥ 1` fait lever l'exception avant. Une population vide lève `InvalidPopulationParameterError`.
- `StagnationCriterion.has_converged` lève `PopulationError` pour une population vide, documenté dans la docstring.
- Docstrings ajoutées (`select`, `_distinct_by_cost`, `_update_convergence`, `has_converged`), docstring du module (D4) mise à jour, imports réordonnés, parenthèses inutiles retirées.

**Blocage : `EliteRestart` appelait l'initialiseur pour 0 individu.** `test_givenEliteEqualToPopulationSize_whenRestart_thenNothingIsRegenerated` échouait : `initializer.calls` contenait `(0, rng)`. Quand l'élite remplit déjà la population, `restart` rend maintenant le résultat sans appeler l'initialiseur. Ce test comparait aussi à la population dans l'ordre d'entrée alors que le restart rend l'élite triée par coût : il compare maintenant à `IDS_BY_COST`.

**Tests**
- Complétion par doublons déplacée dans `TestCommonSurvivorSelectors`, puisque la règle est commune aux deux sélecteurs.
- Nouveaux tests : exceptions de `check_selectable`, infaisable distinct avant doublon faisable, population vide pour `StagnationCriterion` et `EliteRestart`, élites en doublon, moins de génomes distincts que `elite_count`.
- Nombres magiques remplacés par des constantes (`BEST_INDEX`, `DUPLICATE_COUNT`, `REFERENCE_GENERATION`, `DROP_GENERATION`, `SINGLE_DISTINCT`, `FIRST_CALL`) et un utilitaire `copies_of`. Aucun test n'appelle une méthode deux fois pour comparer les résultats, sauf le test de `reset`, qui vérifie un état avant et après.

**Reste**
- Étape 9 : le test d'intégration attend une population de taille μ (pas « ≤ μ »). `RestartPolicy` n'a pas besoin de changer d'interface.

## 2026-11-22 — Étape 9 : boucle mémétique (Xavier ; reprise par Pascal et Claude)

**Fait (P)**, par Xavier, PR #11 (branche `feature/menetic_pipeline`) : `Memetic`, `MemeticConfig.validate`, `derive_task_seeds` (générateur infini de graines, `numpy.random.default_rng([graine maître, génération, lot])`), `GenerationLimit`, `Origins` en `str, Enum` (sérialisable en JSON) ; `collectors` et `sinks` de `MemeticConfig` remplacés par un `ObservationHub` (`dispatcher`).

**Revue (2026-11-22)** : la suite passait, mais les valeurs des tests (NR = 2, NM = 1) masquaient deux bogues. Xavier n'étant pas disponible, Pascal a repris la branche en local et l'a corrigée avec Claude.

**Bogues corrigés**
- Chaque tâche NR tirait NR parents et les passait tous à `recombine` : avec le vrai `UniformGeneCrossover`, NR = 3 levait `WrongParentCountError` et NR = 1 passait un seul parent. NR = 2 tombait par hasard sur le nombre de parents attendu.
- Chaque tâche NM tirait NM individus et les mutait tous : NM² mutations par génération (9 au lieu de 3 pour NM = 3).
- Les tâches ajoutaient leurs enfants à `self.population` pendant `executor.map` : la tâche suivante tirait ses parents dans la population agrandie (contraire à D7, et condition de course pour un futur exécuteur parallèle).
- `MemeticResult.best` valait `population[0]`, qui n'est le meilleur que si `SelectPop` trie par coût (faux avec `DeathPenaltySurvivorSelector`).
- Graines : la recherche locale des mutations utilisait le générateur de la sélection ; les deux boucles partageaient le générateur `LOCAL_SEARCH` ; le restart utilisait celui de `SelectPop` ; l'initialisation ignorait la graine dérivée.

**Nouveau déroulement d'une génération** (docstring de `engine.py`) : on tire d'un coup les `NR × parent_count` parents dans P (une graine `PARENT_SELECTION`), puis on lance NR tâches `CrossoverTask(parents, graine)` ; on tire de même les NM individus à muter, puis NM tâches `MutationTask(génome, graine)`. Une tâche ne modifie rien et n'émet rien : elle rend ses `ImprovedChild` (résultat du `LocalSolver`, coût avant, individu évalué). Les événements sont émis par le fil principal après le lot (D8). Chaque tâche utilise son `random.Random` pour l'opérateur puis pour le `LocalSolver` : le stream `LOCAL_SEARCH` est retiré de `SeedStreams`.

**Interfaces communes**
- `LocalSearchResult.seed_horraire` (ajouté par la PR) est retiré : le moteur évalue l'horaire décodé avant d'appeler `improve`, comme prévu par la docstring. `local_search.py`, `fixtures.py`, `test_local_search.py` et `test_collectors.py` reviennent à l'interface de 5b.
- `derive_task_seeds(master_seed, generation, stream)` : le paramètre `task_count`, devenu inutile, est retiré ; borne des graines dans `SeedDefaults.MAX_TASK_SEED`. `SeedsCollection` est retirée.
- `MemeticConfig.dispatcher` : `field(default_factory=ObservationHub)` au lieu d'une instance partagée par toutes les configurations. La validation est faite au début de `run` (et non dans le constructeur), comme le dit sa docstring.
- `Executor.map` accepte un `Iterable` (changement de Xavier, gardé).

**Tests** : `test_engine` compte 46 tests. Les tests des méthodes privées de la première version (`_generate_seed`, `_init_population`, `_process_result`) sont retirés avec ces méthodes. Nouveaux tests : NR = 3 (chaque croisement reçoit exactement `parent_count` parents ; vrai `UniformGeneCrossover` sans erreur), NM = 3 (exactement NM mutations), parents tirés dans la population d'avant le lot, meilleur individu exact quand `SelectPop` ne trie pas par coût, même historique quand l'exécuteur traite les tâches dans un autre ordre, hub fermé à la fin, hub par défaut propre à chaque configuration. Graines du moteur (`TestEngineSeeds`) : les tâches de mutation reçoivent les mêmes générateurs quel que soit NR ; l'opérateur et le `LocalSolver` d'une tâche partagent le générateur de la tâche ; l'initialiseur et le restart reçoivent les générateurs de leurs streams. Ces quatre tests échouent si l'on réintroduit l'un des quatre défauts de graines de la première version (vérifié en réintroduisant chacun). Suite complète verte (506 tests).

**Leçon** : des constantes de test qui coïncident avec une valeur du domaine (NR = 2 = nombre de parents, NM = 1) masquent les confusions entre ces grandeurs. Choisir des valeurs qui les distinguent.

**Reste**
- Le restart n'émet pas d'`IndividualCreated` (origine `RESTART`) pour les individus régénérés ; D8 le prévoit. À ajouter avec la 9-intégration, en décidant où placer ces événements par rapport à `Restarted`.
- 9-intégration (Pascal) : exécution complète sur `bench_1` avec `MiniZincLocalSolver`.

## 2026-11-22 — Étape 8 : corrections mineures après la fusion de la PR #10 (Pascal)

Points de la deuxième revue de la PR #10, laissés pour après la fusion :
- `StagnationCriterion.has_converged` lève `EmptyPopulationForConvergenceError` (nouvelle sous-classe de `PopulationError`) au lieu de la classe de base, pour une population vide ; test renommé, hiérarchie vérifiée.
- `population.py` : deux lignes vides avant `PlusSurvivorSelector` (PEP 8), espace finale retirée après `# Implémentations`.
- D4 dans TODO.md alignée sur la docstring du module : complétion par les doublons écartés, élite distincte au restart, même règle de complétion pour la peine de mort.
- Docstring de `_distinct_by_cost` : si la population compte elle-même moins de `size` individus, aucune copie n'est inventée (cas impossible dans le moteur, μ+λ ≥ μ).
- `EliteRestart.restart` : `if missing_count == 0` au lieu de `if not missing_count`.

Aucun changement de comportement. Suite complète verte.

## 2026-11-22 — Étape 9-intégration : assemblage de référence et exécution complète sur bench_1 (Pascal)

**Fait (C)** : scaffold de `src/memetic/assembly.py` (`AssemblyDefaults`, `AssemblySettings`, squelette de `build_block_memetic_config`) et `tests/test_integration.py`, validés contre un assemblage de référence jetable (hors dépôt).

**Fait (P)** : `build_block_memetic_config`, par Pascal. Composants : `BlockEncoding`, `RandomBlockInitializer` (avec le `LocalSolver` si `initial_local_search`), `TournamentSelector`, `UniformGeneCrossover`, `UniformMutableSelector`, `ShiftStartMutation`, `MiniZincLocalSolver` sur `CpSatAdapter` (modèle assoupli, monothread, `DeterministicTimeLimit`) avec `RandomEmployeesNeighborhood`, `CostEvaluator`, `PlusSurvivorSelector`, `StagnationCriterion`, `EliteRestart`, `GenerationLimit`. Le même évaluateur et le même initialiseur servent au moteur, au `LocalSolver` et au restart.

**Tests** (24, verts) :
- `TestAssembly` (11, sans MiniZinc) : composants attendus, paramètres transmis, CP-SAT sur le modèle assoupli en monothread sous limite déterministe, objets partagés, option `LocalSolver` à l'initialisation, hub par défaut propre à chaque configuration, composants neufs à chaque appel ;
- `TestMemeticOnBench1` (13, environ 30 s) : deux exécutions de même graine sur bench_1, l'une sans mesure, l'autre avec les quatre collecteurs de 8b, un `MemorySink` et un `JsonlSink`. Taille et nombre de générations, coût du meilleur qui ne remonte jamais, faisabilité structurelle de chaque individu, borne de la recherche locale, appels réels à CP-SAT, restart exercé, résultat identique avec et sans collecteurs, ordre des événements, enregistrements de chaque collecteur, fichier JSONL identique au `MemorySink`.

**Résultat** : avec la graine 7 (6 individus, NR = 2, NM = 2, 4 générations, stagnation d'une génération), le prototype atteint l'optimum de bench_1 (94, prouvé par CP-SAT ; docs/PROBLEME.md) et fait un restart. **Le prototype fonctionne de bout en bout.**

**Blocage apparent** : dans PyCharm, un test semblait boucler. C'était la durée de `setUpClass` (les deux exécutions, environ 30 s), attribuée au premier test de la classe dans PyCharm, et affichée après la ligne du dernier test de `TestAssembly` en console (`unittest -v` exécute `setUpClass` avant d'afficher le nom du test suivant). Note ajoutée dans la docstring de `TestMemeticOnBench1`.

**Reste** : trancher l'émission d'`IndividualCreated` (origine `RESTART`) pour les individus régénérés au restart (D8).

## 2026-11-22 — Étape 9-intégration : événements et charge du solveur à l'initialisation et au restart (Pascal)

**Constat** : le nombre d'individus régénérés au restart n'est pas fixe (μ − min(k, génomes distincts), entre μ − k et μ − 1), et le moteur ne savait pas lesquels étaient nouveaux : aucun `IndividualCreated` au restart. Plus grave pour l'étape 10 : avec l'option `LocalSolver` de l'initialiseur, les recherches locales de l'initialisation et du restart n'émettaient aucun `LocalSearchDone`. Le `SolverEffortCollector` (D10) sous-estimait donc la charge du solveur (sur bench_1 avec les réglages d'intégration : 6 appels à l'initialisation et 5 par restart, absents des 24 comptés), ce qui aurait faussé la comparaison avec CP-SAT seul en faveur du mémétique.

**Décision (Pascal)** : un retour explicite plutôt qu'une enveloppe du `LocalSolver` déclarée dans la configuration (oublier de la brancher aurait perdu la mesure sans erreur).
- `LocalSearchRecord(input_horaire, result)` (`local_search.py`) : une recherche locale faite hors du moteur ;
- `PopulationInitializer.initialize` rend `InitializationResult(individuals, searches)` ; `RandomBlockInitializer` note chaque appel à son `LocalSolver` ;
- `RestartPolicy.restart` rend `RestartResult(elite, newcomers, searches)`, avec la propriété `population` (élite puis nouveaux) ; `EliteRestart` transmet les recherches de l'initialiseur ;
- le moteur émet un `LocalSearchDone` par recherche (origine `INITIALIZATION` ou `RESTART`, opérateur `None`, coûts avant et après évalués), puis un `IndividualCreated` par nouvel individu : à la génération 0 avant `GenerationEnded(0)`, au restart entre `Converged(g)` et `Restarted(g)`.

**Interfaces communes modifiées** : étape 6 (`PopulationInitializer`) et étape 8 (`RestartPolicy`). Tests adaptés : `test_initialization`, `test_operators` (`.individuals`), `test_population` (`.population`, nouveaux tests du découpage élite / nouveaux et du passage des recherches), `fixtures.FakeRestartPolicy`.

**Tests** : `test_initialization` (+2 : recherches rendues dans l'ordre des individus, aucune sans solveur), `test_population` (+2), `test_engine` (+2 : recherches de la génération 0 avant les individus ; recherches et nouveaux individus du restart entre `Converged` et `Restarted`, origine `RESTART`), `test_integration` (ordre des événements avec initialisation et restart ; une recherche locale par nouvel individu, quelle que soit son origine). Suite complète verte (536 tests).

## 2026-11-22 — Étape 10a : script d'expériences `run_experiment` (Pascal et Claude)

**Fait (C)** : `src/drivers/run_experiment.py`, lancé par `python -m src.drivers.run_experiment CONFIG [--results-dir R] [--log J]`.
- La configuration JSON contient `description` (texte lisible), `instance` (nom d'un fichier de `data/`) et `settings` (champs de `AssemblySettings`, facultatifs). Elle est validée avant toute exécution : clé obligatoire absente, clé ou paramètre inconnu, type incorrect (un booléen n'est pas un nombre, un entier est accepté comme réel), JSON invalide, instance introuvable lèvent `InvalidExperimentConfigError`, avec le chemin et la clé en cause. Les domaines (taille au moins 1, etc.) restent validés par `MemeticConfig` et les composants.
- Le moteur est construit par `build_block_memetic_config`, avec les quatre collecteurs de 8b dans un `MemorySink`.
- Le fichier de résultats `<config>_<HHMMSS>.json` contient la configuration complète, la provenance (commit, versions, date, durée), le meilleur individu (coût décomposé, horaire), l'effort cumulé du solveur, les taux de faisabilité cumulés et les statistiques par génération. Il n'écrase jamais un fichier existant (`ResultsFileExistsError`).
- L'entrée d'`EXPLOG.md` donne la description, les chemins, les paramètres principaux, le coût obtenu et l'effort cumulé du solveur ; le journal est créé avec un en-tête s'il est absent ou vide.

**Conventions (Pascal)** : configurations dans `experiments/config/`, résultats dans `experiments/results/<AAAA-MM-JJ>/` (date locale), journal `experiments/EXPLOG.md`. Les résultats sont **versionnés** : la règle `results/` du `.gitignore`, qui ignorait aussi `experiments/results/`, devient `/results/` (le répertoire de `RunDirectory` à la racine). Les chemins sont ajoutés à `ProjectPaths`.

**Copie de travail modifiée (`git_dirty`)** : le commit noté est celui de `HEAD`, qui ne suffit pas à reproduire un résultat produit avec du code non commité (c'était le cas d'un premier essai, avant le commit du script : il a été supprimé). `working_tree_is_dirty(repository, excluded)` (`run_directory.py`) lance `git status --porcelain` en excluant les sorties des expériences (`experiments/results/`, `EXPLOG.md`), qu'on accumule souvent avant de les commiter ; les configurations comptent. L'état est lu avant l'exécution et noté dans les résultats (`git_dirty` : `true`, `false`, ou `null` hors d'un dépôt Git) ; l'entrée d'`EXPLOG.md` signale en gras une copie de travail modifiée. Dans l'image Docker de la CI, il n'y a ni `git` ni `.git/` : l'état est `null`, et les cinq tests de `working_tree_is_dirty`, qui créent un dépôt temporaire, sont ignorés (`OK (skipped=6)`).

**Première expérience** : `experiments/config/integration_bench1.json` (les réglages de la 9-intégration), lancée après le commit du script, avec une copie de travail propre. Coût 94 (l'optimum de bench_1), 4 générations, 1 restart ; effort cumulé : 35 appels (6 à l'initialisation, 24 dans les générations, 5 au restart), 118 failures, 237 945 propagations ; CP-SAT ne rapporte pas `nodes`.

**Tests** : `tests/test_run_experiment.py`, 29 tests (lecture et validation de la configuration, chemins par défaut, écriture des résultats sans écrasement, journal et mention de l'état Git, et une exécution courte de bout en bout sur bench_1 par la ligne de commande) ; `tests/test_observability.py`, 5 tests de `working_tree_is_dirty` dans un dépôt Git temporaire (propre, fichier modifié, fichier non suivi, modifications seulement dans les chemins exclus, hors d'un dépôt). Suite complète verte.

**Blocage (CI de la PR #13)** : `test_givenBaseConfig_whenLoaded_thenIntegrationSettings` échouait dans la CI (`FileNotFoundError` sur `/app/experiments/config/integration_bench1.json`) : le Dockerfile ne copie que `src/`, `data/` et `tests/`. **Correctif** : `COPY experiments/config/ experiments/config/`. Les résultats et le journal ne sont pas copiés ; pour les produire depuis le conteneur, monter le dépôt. Vérifié en local dans l'image avant de pousser : `OK (skipped=6)`. **Leçon** : un test qui lit un fichier du dépôt hors de `src/`, `data/` et `tests/` demande une ligne `COPY` ; lancer la suite dans Docker (`docker build` puis `docker run`) avant d'ouvrir la PR.

## 2026-11-23 — Étape 10 : `drivers` déplacé de `src/` vers `experiments/` (Pascal)

**Décision (Pascal).** `src/` est le cœur : modèle, algorithme génétique, mémétique, observabilité. `experiments/` contient ce qui sert à l'exploiter : scripts de pilotage (`experiments/drivers/`), scripts d'analyse (`experiments/analysis/`, à venir avec 10b), configurations, résultats et journal. Le cœur ne dépend jamais d'`experiments/` ; l'inverse est la règle.

**Changements.**
- `src/drivers/` → `experiments/drivers/` (`git mv`, historique conservé) ; `experiments/__init__.py` ajouté, pour que `experiments` soit un paquet.
- Commande : `python -m experiments.drivers.run_experiment CONFIG [--results-dir] [--log]`. Mise à jour dans le script (docstring, `prog`, en-tête d'EXPLOG.md), dans `tests/test_run_experiment.py`, le README, `docs/HOWTO.md`, l'en-tête d'`experiments/EXPLOG.md`.
- Dockerfile : copie `experiments/__init__.py`, `experiments/drivers/` et `experiments/config/` ; toujours pas les résultats ni le journal.
- Arbres de `CLAUDE.md` et `docs/PROJECT_STRUCT.md`, titre de l'étape 10 au TODO ; 10b tranché : le script de tracé ira dans `experiments/analysis/`.

**Validation.** Suite complète verte : 570 tests en local ; 570 tests dans Docker, `OK (skipped=6)`.

## 2026-11-23 — Étape 10 : seuil générationnel sur bench_2 (Pascal et Claude)

**Question.** Mély a observé qu'une exécution sur bench_2 échoue à 6 générations et réussit à 30. Combien de générations faut-il pour atteindre l'optimum prouvé (38, TP précédent : modèle dur, CP-SAT 8 threads) ?

**Méthode.** 21 graines (0 à 20), réglages par défaut de l'assemblage, 80 générations ; configurations dans `experiments/config/bench2_seuil/`, commitées avant le lancement (`e522073`, copie de travail propre), 6 exécutions en parallèle (CP-SAT monothread sous limite déterministe : le parallélisme ne change pas les résultats). Une exécution par graine suffit : le nombre de générations demandé n'en change pas le début, donc la première génération à 38 est aussi celle d'un essai plus court. Vérifié : les statistiques par génération sont identiques, sur la partie commune, à celles d'essais exploratoires à 6, 40, 60 et 80 générations. Les entrées des exécutions parallèles ont été écrites dans des journaux séparés, puis ajoutées à `EXPLOG.md` dans l'ordre des graines (des ajouts concurrents au même fichier pourraient s'entremêler).

**Résultats** (détail et synthèse dans `experiments/EXPLOG.md`). Les 21 graines atteignent 38, sans seuil net : génération du succès min 2, médiane 8, max 68 ; environ 40 % de succès à 6 générations, 80 % à 30, 100 % à 68. La faisabilité est acquise dès la génération 0 à 4 ; les retards viennent de plateaux à 39 ou 40, longs de 10 à 35 générations, que les restarts (élite gardée) ne débloquent pas vite.

**CP-SAT seul sur bench_2** (mesures hors `run_experiment`, modèle dur) : en monothread, pas de preuve d'optimalité en 200 unités déterministes (environ 150 s de résolution, 240 M propagations, meilleure solution 38, graines 0 et 1) ; avec 8 threads, preuve en 1,0 à 1,5 s, comme au TP. Avec plusieurs threads, CP-SAT ne rapporte les statistiques que d'un seul thread : seul le monothread donne une mesure d'effort comparable. Le mémétique fait 80 générations en 2,5 à 3,8 s de résolution cumulée (3,4 à 4,9 M propagations), sans preuve. Reste à mesurer quand CP-SAT monothread *trouve* 38 (courbes « meilleur coût en fonction de l'effort », au TODO).

**Blocage.** `xargs -I {}` de macOS refuse les commandes de plus de 255 octets (« command line cannot be assembled, too long ») : la première série ne s'est pas lancée. Correctif : `xargs -n 1 sh -c '...' _`, le fichier passé en argument.

## 2026-11-25 — Étape 12-0 : réutiliser le `minizinc.Model` (Pascal et Claude)

**Constat.** On a instrumenté un appel à `CpSatAdapter.solve` sur bench_2 (voisinage 1) : il lance trois processus `minizinc`. Deux sont des analyses d'interface (`--model-interface-only`, 0,13 à 0,14 s chacune) dont minizinc-python a besoin pour connaître les entrées et sorties du modèle ; la troisième est la compilation suivie de la résolution (0,19 s, dont environ 0,01 s de résolution CP-SAT). Dans les résultats de Mély (PR #15), 97 à 99 % du temps réel des exécutions avec un voisinage de 1 se passe hors de CP-SAT ; 81 % avec un voisinage de 2 ; 5 à 8 % avec un voisinage de 3 ou 4.
- La première analyse vient du `minizinc.Model` neuf construit à chaque appel : la création de l'`Instance` analyse le modèle quand celui-ci n'a pas encore d'`output_type` en cache.
- La seconde vient de `Instance.add_string`, qui efface le cache d'analyse de l'`Instance` ; `solve` analyse donc de nouveau. Elle disparaîtra avec 12-1, si l'équipe le retient (sous-problème décrit par des paramètres, ou appel direct de l'exécutable `minizinc`).
- Le FlatZinc, lui, n'est pas mis en cache et ne peut pas l'être : les contraintes de fixation et la borne de coût changent à chaque appel.

**Changement.** `SolverAdapter.__init__` construit le `minizinc.Model` une seule fois (`self.minizinc_model`) ; `solve` construit toujours une `Instance` neuve à partir de lui. L'`Instance` copie les fragments et les données du modèle : les contraintes et données d'un appel ne touchent pas le modèle partagé. Pour l'étape 12 (fils) : le seul état écrit dans le modèle partagé est `output_type`, au premier appel, et cette écriture est idempotente.

**Tests** (`tests/test_solver.py`, `TestSharedMiniZincModel`, 4 tests) : une seule analyse d'interface par appel à partir du deuxième (le test échouait avant le changement, avec 2 analyses) ; une contrainte impossible ne fuit pas dans l'appel suivant ; une valeur fixée non plus ; un adaptateur réutilisé donne le même résultat qu'un adaptateur neuf (solution, échecs, propagations). Suite complète verte : 574 tests.

**Vérification de bout en bout.** On a refait `bench2_pop18_s00` (config de Mély) avant et après le changement, sur la même machine. Les fichiers de résultats sont identiques, hors durées, état Git et `solve_time_seconds`. Le temps réel passe de 249 s à 173 s (−30 %).

**Suite.** Les autres rôles (sélecteurs, survivants, restart, convergence, voisinage) suivront le même patron : un nom dans `StrategyRoles`, un dictionnaire de fabriques, un champ dans `StrategyChoices`.

## 2026-11-25 — Étape 10d : plan du témoin « individus aléatoires + LocalSolver » (Pascal et Claude)

**Question (Pascal).** L'algorithme fait-il mieux qu'une marche aléatoire ? On se concentre sur bench_2, et le témoin doit soumettre au solveur autant d'individus qu'une exécution du mémétique.

**Décision.** Le premier témoin garde la boucle mémétique entière et remplace seulement le croisement et la mutation par des stratégies qui rendent des génomes aléatoires (`random_genome`, choisies par la clé `strategies` de 10c). Le budget est le même par construction (2 × NR + NM appels par génération), et la comparaison isole l'apport des opérateurs. Plan au TODO (10d).

**Précisions.**
- Ce témoin est un échantillonnage aléatoire, pas une marche aléatoire au sens strict : les nouveaux individus ne dépendent pas de la population. Le témoin fort, une recherche locale itérée (1+1) sur un seul individu, est planifié en 10e.
- Bench_2 étant saturé (38 dans 21 cas sur 21 pour le mémétique), on comparera le meilleur coût en fonction des appels cumulés et le nombre d'appels avant l'optimum, pas seulement le coût final.
- Voisinage 1 : à partir de V3, le solveur trouve l'optimum seul dès la génération 0 et les opérateurs ne jouent plus de rôle.
- `PlusSurvivorSelector` garde le parent en cas d'égalité (tri stable) ; pour 10e, il faudra une sélection qui accepte l'enfant à coût égal.

**Coordination.** Mély a une branche en cours (`etape-10-validation-strategies` : ratios NR/NM, opérateurs de mutation, recherche locale initiale), sans recouvrement avec ce témoin.

## 2026-11-25 — Étape 10d : scaffold et tests des opérateurs témoins (Claude, pour Pascal)

**Scaffold.** `RandomGenomeCrossover` et `RandomGenomeMutation` dans `src/ga/operators.py` : constructeur (`instance`), `encoding_type` (`BlockEncoding`), `parent_count` (2, comme `UniformGeneCrossover`) et le contrat dans la docstring ; `recombine` et `mutate` lèvent `NotImplementedError` (Pascal). `OperatorDefaults.RANDOM_CROSSOVER_CHILD_COUNT` (2). Au catalogue, le nom `random_genome` pour les deux rôles et deux fabriques qui passent l'instance du contexte. `docs/AVAILABLE_STRATEGIES.md` à jour.

**Contrat retenu.** Les génomes suivent exactement la loi de l'initialisation : avec un `rng` dans le même état, le croisement rend deux tirages successifs de `RandomBlockInitializer.random_genome`, la mutation un tirage, et aucun des deux ne consomme autre chose dans `rng`. La recherche locale qui suit dans la même tâche voit donc un état du générateur bien défini. Le croisement vérifie le nombre de parents, sans lire leurs gènes ; la mutation accepte un génome vide.

**Tests** (écrits par Claude, validés contre une implantation jetable hors du dépôt, injectée en mémoire) :
- `tests/test_operators.py`, `TestRandomGenomeOperators`, 15 tests : compatibilité d'encodage, nombre de parents et d'enfants, égalité avec les tirages de l'initialiseur, état du `rng` après l'appel, entrées ignorées (parents différents ou génome vide : même résultat ; des parents dont la lecture d'un gène échoue), mauvais nombre de parents (message avec l'opérateur et les nombres), reproductibilité, tirages différents selon la graine, faisabilité structurelle de 200 tirages sur bench_2 et bench_5.
- `tests/test_catalog.py` : les deux noms ajoutés aux classes attendues, et un test qui vérifie que l'instance du contexte est transmise.
- `tests/test_integration.py`, `TestRandomGenomeWitnessOnBench1`, 5 tests avec MiniZinc (environ 30 s) : exécution complète sur bench_1 avec les deux stratégies, même nombre de recherches locales par génération que le mémétique (2 × NR et NM), individus structurellement faisables, reproductibilité.

**Import.** `operators.py` importe maintenant `RandomBlockInitializer` (`src/ga/initialization.py`) ; pas de cycle, puisque `initialization` n'importe pas `operators`.
**Constat annexe : la reproductibilité dépend de la machine.** La même exécution faite sur le Mac de Pascal (Python 3.14.0, MiniZinc 2.10.0) diffère de celle de Mély (Python 3.13.18) sur les seuls compteurs de CP-SAT (8700 contre 8784 échecs, 6 640 268 contre 6 596 583 propagations). La trajectoire est identique : coûts par génération, faisabilité, diversité, restarts, meilleure solution. Les versions de MiniZinc et de CP-SAT ne sont pas consignées dans les fichiers de résultats, si bien qu'on ne peut pas dire d'où vient l'écart. À ajouter (TODO 12-0), avant les campagnes sur le serveur de Xavier.

## 2026-11-27 — Étape 10g : témoin CP-SAT seul sur bench_3 (Pascal et Claude)

**Question.** Avec les configurations retenues par Mély, le mémétique réduit-il l'effort du solveur par rapport à CP-SAT seul sur bench_3 ? Contre le chiffre du TP (16 prouvé en 1,9 s), non : mais ce chiffre vient de CP-SAT 8 threads. Il fallait un témoin dans les conditions des sous-problèmes : 1 thread, limite déterministe.

**Driver.** `experiments/drivers/run_cpsat_alone.py` appelle l'exécutable `minizinc` directement (`-i -s`) plutôt que de passer par `SolverAdapter` : MiniZinc imprime alors les statistiques du solveur après chaque solution, ce qui donne la trajectoire « meilleur coût en fonction de l'effort ». `SolverAdapter` ne garde que la dernière solution, et on n'a pas voulu changer cette interface commune pour un témoin. Le driver réutilise l'écriture des résultats et du journal de `run_experiment`. Tests : 30 (configuration, lecture de la sortie, ligne de commande, document et journal, résolution réelle de bench_1). Analyse `experiments/analysis/analyze_bench3_cpsat_alone.py` et 9 tests.

**Résultat.** Six résolutions (modèles de référence et assoupli, graines 0 à 2, 5400 unités) : aucune solution sans violation quasi stricte, même après 887 à 2 825 M de propagations. Au même effort que la configuration économique de Mély (280 M, coût médian 38), CP-SAT seul est à 6 à 9 × 10⁶. Le mémétique réduit donc très fortement l'effort face à CP-SAT monothread : l'objectif 2 de l'étape 10 est atteint sur bench_3. Rapport : `experiments/analysis/bench3_cpsat_alone.md`.

**Constats.**
- Le `solveTime` rapporté par CP-SAT via MiniZinc dépasse la durée réelle des runs (4608 s pour 3274 s) : il ne mesure pas le temps écoulé du processus. Les comparaisons se font en propagations.
- Pendant les runs, chaque processus n'avait qu'environ 56 % d'un cœur (machine partagée, veille possible). La veille suspend les processus sans les tuer ; `caffeinate -i -s -w <pid du lanceur>` l'empêche jusqu'à la fin d'une série.
- Sous macOS, `xargs -I` refuse les lignes de plus de 255 octets : le lancement en parallèle passe par un petit script (`xargs -P 4 -n 1 script`). Le lanceur de séries de 10h réglera ce point proprement.
## 2026-11-26 — Étape 10d : témoin « redémarrages aléatoires » et temps déterministe cumulé (Pascal et Claude)

**Question.** Le mémétique bat-il le hasard (objectif 1 de l'étape 10) ? Décision de Pascal : deux témoins, du plus simple au plus sévère ; d'abord les redémarrages aléatoires, puis la marche aléatoire. Pascal demande aussi le temps déterministe dans les métriques cumulées, en plus des échecs et des propagations.

**Temps déterministe.** fzn-cp-sat ne le rapporte pas dans ses statistiques MiniZinc (`%%%mzn-stat`), seulement dans son journal (`-v`) : une ligne `%% deterministic_time: 0.253438`. Avec `--verbose-solving`, MiniZinc transmet `-v` au solveur seul. Dans le flux JSON, cette ligne arrive comme un objet `comment`, que minizinc-python ignore. `CommentCapturingInstance` (sous-classe de `minizinc.Instance`) garde ces commentaires en redéfinissant `_parse_stream_obj`, une méthode interne de minizinc-python 0.10 : si elle change, les tests du temps déterministe échouent. `CpSatAdapter.deterministic_time_of` lit la dernière valeur (regex ancrée en début de ligne, pour ne pas lire le paramètre `max_deterministic_time`). Nouveau champ `SolverStatistics.deterministic_time`, sommé par `SolverEffortCollector` (`deterministic_time`), rapporté dans les résultats et dans EXPLOG.md. Vérifié par un test : sans le journal, la recherche est identique (mêmes échecs, propagations et solution) ; le journal ne sert qu'à lire la mesure. Coût : environ 290 lignes de journal par appel, négligeable.

**Témoin 1.** Plutôt qu'une boucle à part, le témoin passe par le moteur : `RandomGenomeCrossover` et `RandomGenomeMutation` (`src/ga/baselines.py`, nom `random_genome` au catalogue de 10c) ignorent leurs entrées et rendent des génomes aléatoires neufs, tirés par `RandomBlockInitializer` sans LocalSolver. Moteur, LocalSolver, sélection, restarts, mesure et journal sont ceux du mémétique, avec le même budget d'appels (2·NR + NM par génération) : seule la variation change. Une seule clé de configuration suffit (`"strategies": {"crossover": "random_genome", "mutation": "random_genome"}`).

**Expérience.** bench_2, 21 graines, 80 générations, réglages par défaut : `bench2_memetique_ref` contre `bench2_temoin_redemarrages` (commit `c760577`, copie de travail propre, 6 exécutions en parallèle). Mémétique : 21/21 succès (médiane 8 générations) ; témoin : 1/21 (meilleur coût final médian 42). Temps déterministe cumulé : 1,07 contre 3,82 (×3,6) ; propagations : 4,1 M contre 14,3 M. Cause : 60 à 70 % des enfants du mémétique sont faisables avant la recherche locale ; un génome aléatoire presque jamais, et le LocalSolver (voisinage 1) n'en répare que 1 %. Le mémétique relancé redonne exactement `bench2_seuil` (21/21). Rapport : `experiments/analysis/bench2_temoin_redemarrages.md` ; synthèse dans EXPLOG.md.

**Limite relevée.** Le fichier de résultats ne garde que l'effort cumulé de l'exécution, pas l'effort par génération : on ne peut pas lire l'effort au moment du succès. À ajouter pour les courbes « meilleur coût en fonction de l'effort » (TODO, étape 10).

## 2026-11-26 — Étape 10d : fusion avec le plan et le scaffold du 25 novembre (Pascal et Claude)

**Blocage.** La branche `etape-10d-temoin-aleatoire` existait déjà sur GitHub (plan et scaffold du 25 novembre, commits `9998822` et `ddc8dfd`), mais Claude était reparti de `main` sans la voir : même témoin, fait deux fois. Le push a été refusé (non fast-forward). Leçon : vérifier les branches distantes (`git ls-remote --heads origin`) avant de créer une branche.

**Réconciliation (décision de Pascal).**
- Fusion (pas de rebase) pour garder `c760577`, le commit cité par les résultats de la première série.
- On garde l'emplacement et l'API du scaffold : `RandomGenomeCrossover` et `RandomGenomeMutation` dans `src/ga/operators.py`, construits avec `instance`, et ses 21 tests. Le catalogue et ses tests sont pris de la branche distante. `src/ga/baselines.py` et `tests/test_baselines.py`, doublons, sont supprimés.
- `recombine` et `mutate` écrits par Claude, par composition avec `RandomBlockInitializer.random_genome`. C'est le même contrat que la première implémentation : la série `bench2_temoin_redemarrages` reste valide. Vérifié en relançant les graines 0 et 9 hors dépôt : statistiques par génération et effort cumulé identiques.
- On garde le temps déterministe et la première série. La série prévue par le plan (population 18, 26 générations, contre `bench2_population`) et le témoin fort de 10e (recherche locale itérée, acceptation « pas pire ») restent à faire.

**Validation.** 640 tests, verts en local et dans Docker (`OK (skipped=6)`).

## 2026-11-26 — Étape 10d : série prévue au plan (population 18) et effort par génération (Pascal et Claude)

**Mesure ajoutée.** Le fichier de résultats garde maintenant l'effort du solveur de chaque génération (`solver_effort_by_generation` : appels, échecs, propagations, temps déterministe ; génération 0 et restarts compris). `SolverEffortCollector` l'émettait déjà ; `run_experiment` ne gardait que le cumul. Test : la somme par génération redonne l'effort cumulé.

**Expérience** (plan du 25 novembre). bench_2, réglages de Mély (population 18, 26 générations, NR = NM = 6, voisinage 1), 21 graines : `bench2_temoin_aleatoire` contre `bench2_memetique_pop18` (le mémétique de `bench2_pop18` relancé pour le temps déterministe et l'effort par génération). Commit `9535bc7`, copie de travail propre. Mémétique 21/21 succès, 72 appels avant 38 en médiane ; témoin 1/21. Wilcoxon apparié sur l'effort avant 38 (appels, propagations, temps déterministe ; exécutions censurées au-delà du budget) : le témoin dépense plus dans les 21 paires, p = 9,5 × 10⁻⁷. Rapport : `experiments/analysis/bench2_temoin_aleatoire.md` ; script : `experiments/analysis/analyze_random_witness.py`, qui calcule le test de Wilcoxon exact en Python pur (ni scipy ni matplotlib dans l'environnement).

**Incident évité.** Le script d'analyse a été écrit dans `experiments/analysis/` pendant la série : un fichier non suivi rend la copie de travail « modifiée » pour les exécutions qui démarrent. Il a été déplacé hors du dépôt quelques secondes plus tard. Les 42 résultats ont `git_dirty = false` : aucune exécution n'a démarré dans l'intervalle. Règle : ne rien écrire dans le dépôt tant qu'une série tourne.

## 2026-11-27 — Étape 10 : bilan et plan de travail après 10g (Pascal et Claude)

**Bilan de Pascal.** Sur bench_2, le mémétique trouve l'optimum ; il bat nettement le hasard (10d) et CP-SAT seul. Sur bench_3, il ne trouve jamais l'optimum (16). Il bat encore CP-SAT seul à 1 thread (10g), mais ce témoin est faible.

**Constats (Claude).**
- **Le témoin de 10g est faible.** Un essai unique de CP-SAT 8 threads (portefeuille, modèle de référence) trouve 16 vers 31 s de temps écoulé et le prouve vers 68 s, pour 318 s de CPU en tout. À effort CPU comparable, le mémétique est battu sur bench_3 : la configuration économique dépense environ 140 s de `solveTime` et finit à 38.
- **La recherche locale est le goulot.** C'est le facteur le plus fort des séries de Mély, et les voisinages 3 et 4 s'effondrent faute de solveur assez fort.
- **Les exécutions sont tronquées.** La dernière amélioration arrive en médiane aux générations 21 à 24 sur 26.
- Le mode `interleave_search:true` n'a pas tourné sur un seul thread par MiniZinc : `num_workers:8` l'emporte sur `-p 1`.

**Décision.** Trois étapes, dans cet ordre :
1. 10j, le témoin portefeuille (la vraie barre), en parallèle de 10h dont il partage la calibration ;
2. 10k, la recherche locale renforcée sur bench_3, un levier à la fois : base prolongée, arrêt à l'effort, modèle dur sur les individus faisables, voisinages structurés, portefeuille dans les sous-problèmes ;
3. 10i, les croisements.

Ce sont des intuitions à mesurer. Le récit visé pour le rapport : sur bench_2, le croisement fait la différence ; sur bench_3, la limite devient la recherche locale.

## 2026-11-27 — Organisation : TODO.md archivé, TASKS.md (Pascal et Claude)

**Décision de Pascal.** `TODO.md` a servi à concevoir et programmer le cœur, et ce travail est terminé. Avec les ajouts de l'étape 10, il devenait difficile à suivre. Il est archivé dans `docs/archive/TODO.md`, avec ses décisions de conception D1 à D14 et l'historique des étapes 1 à 12-0. `TASKS.md` le remplace, rangé **par ordre de priorité** :
1. 10h (protocole de Mély sur bench_4 et bench_5) et 10j (témoin CP-SAT avec portefeuille), en parallèle ;
2. 10k (recherche locale renforcée sur bench_3) ;
3. 10i (croisements).

Viennent ensuite les tâches en attente (10e et 10f sur leur branche ; la série de Xavier) et celles reportées depuis l'archive. Les tâches gardent leur identifiant d'origine, cité dans les branches, l'EXPLOG et les rapports.

**Liens mis à jour :**
- les règles de travail de `CLAUDE.md` (planification dans `TASKS.md`) ;
- `README.md`, `TEAM.md` et les documents de `docs/` ;
- les commentaires du code et des tests qui citaient `TODO.md`.

Suite complète verte en local.

## 2026-11-28 — Étape 10k : base prolongée (Pascal et Claude)

**Expérience.** La configuration économique de Mély sur bench_3 (`bench3_validation`), prolongée de 26 à 80 générations, 21 graines : série `bench3_base_prolongee`. L'effort par génération était déjà enregistré depuis 10d (`solver_effort_by_generation`) ; rien à coder de ce côté. Métriques de comparaison, décision de Pascal : les **propagations** et le **temps déterministe** cumulés ; le `solveTime` n'est qu'indicatif.

**Exécution.** Commit `7b80fb8`, copie de travail propre. Graines 0 à 16 sur le Mac (4 processus, sous `caffeinate`) ; graines 17 à 20 sur le serveur de Xavier (x86_64, Docker, image construite depuis notre `Dockerfile` avec git en plus, clone séparé dans `~/pascal` pour ne pas toucher à celui de Mély). Environ 14 min par exécution sur le Mac, 16 min sur le serveur. Chaque exécution a écrit dans un journal séparé, regroupé ensuite dans `EXPLOG.md` par graine, avec la machine : pas d'écritures concurrentes.

**Résultats** (rapport `experiments/analysis/bench3_base_prolongee.md`, script `analyze_bench3_base_prolongee.py`, tests écrits par Claude) :
- la troncature est réelle : 16 graines sur 21 s'améliorent après la génération 26, Wilcoxon apparié p = 3,1 × 10⁻⁵ ; coût médian de 38 à 30 ; dernière amélioration en médiane à la génération 65 ; jamais l'optimum 16 (meilleur : 22) ;
- le prix : 3,3 fois plus d'effort (temps déterministe médian de 102 à 327), et un rendement environ 10 fois plus faible après la génération 26 ;
- les restarts (aucun avant la génération 26, 4 en médiane ensuite) prennent 38 % de l'effort après la génération 26, pour 19 % des améliorations ;
- avec le voisinage 1, un appel normal consomme environ 0,1 unité de temps déterministe sur un budget de 5 : la recherche locale est limitée par son voisinage, pas par son budget ;
- le nombre de coûts distincts dans la population tombe de 18 à 6 vers la génération 26, et un restart le remonte à 18. Lecture de Pascal : l'algorithme ralentit parce que nos stratégies de croisement, de mutation et de voisinage bloquent la diversité. Les mesures génotypique et phénotypique valent 1,0 partout (doublons exacts éliminés) : une distance entre individus est nécessaire pour le confirmer ;
- le mémétique bat toujours CP-SAT 1 thread (10g) à propagations égales ; à effort CPU comparable, le portefeuille (mesure provisoire de 10j) trouve 16 et le mémétique finit à 30.

**Reproductibilité d'une architecture à l'autre.** Les graines 0 à 3 refaites sur le serveur ont exactement la même trajectoire de coût, mais des compteurs d'effort qui diffèrent de 0 à 1,4 % (propagations et temps déterministe, dès la génération 0). Le temps déterministe de CP-SAT n'est donc reproductible qu'à environ 1 % près entre arm64 et x86_64. Ces écarts changent parfois la trajectoire elle-même : la graine 12 diverge dès la génération 3 sur le Mac (37 à la génération 26), alors que sur le serveur elle reproduit exactement `bench3_validation` (29), pourtant d'un autre commit. Règle pour 10k : une base et ses leviers tournent sur la même architecture. Contre-épreuves hors de la série (gardées dans le scratchpad, non versionnées).

## 2026-11-28 — Étape 10k : arrêt à l'effort (Pascal et Claude)

**Code.** `EffortBudget` (`src/memetic/termination.py`) : arrêt à la fin de la génération où l'effort cumulé du solveur atteint un budget, en temps déterministe (par défaut) ou en propagations ; le nombre de générations reste un plafond de sécurité. Décisions de Pascal : critère choisi par un rôle `termination` au catalogue (`generation_limit` par défaut, `effort_budget`), plutôt que par des champs de `AssemblySettings` ; arrêt à la fin de la génération plutôt qu'au milieu d'un lot.
- Le critère apprend l'effort par les événements `LocalSearchDone`, reçus sur le fil principal : il est aussi un `MetricCollector`. `ObservationHub` gagne `subscribe(collector)`, un ajout qui ne change rien à l'existant. La fabrique du catalogue l'abonne au hub du contexte de construction : `BuildContext` gagne `dispatcher` et `generations`, facultatifs ; `MissingBuildContextError` s'ils manquent.
- Nom : `EffortBudget` et non `EffortLimit`, déjà pris dans `solver.py` (la limite d'un appel au solveur).
- `StrategyChoices` gagne `termination` : le rôle apparaît dans les résultats (`strategies`) et dans l'EXPLOG.
- Tests écrits par Claude : `tests/test_termination.py` (paramètres, cumul, seuil, plafond, remise à zéro, abonnement, catalogue, moteur avec un faux solveur qui rapporte un effort fixe), exécution réelle sur bench_1 dans `test_run_experiment.py`. Suite complète verte (709 tests).

**Validation** (série `bench3_arret_effort`, rapport `experiments/analysis/bench3_arret_effort.md`). La configuration économique arrêtée à un budget refait exactement la trajectoire de la base prolongée : une série complète n'apprendrait rien (décision de Pascal : validation courte). Graines 17 à 20, sur le serveur comme leur base, budget 200 unités : arrêt aux générations prédites (36, 50, 53, 37) avec les coûts prédits (50, 22, 37, 38), trajectoires de coût et d'effort identiques à la base jusqu'à l'arrêt, dépassement du budget d'au plus 1,4 %. Les compteurs sont identiques d'un commit à l'autre (`7b80fb8` puis `583233c`) : les ajouts ne changent pas le comportement du moteur.

## 2026-11-29 — Étape 10k : modèle dur sur les individus faisables (Pascal et Claude)

**Code.** `MiniZincLocalSolver` reçoit un `feasible_adapter` facultatif (le modèle de référence), utilisé quand l'entrée est faisable ; les entrées infaisables restent au modèle assoupli. `cost_bound_constraints` prend l'adaptateur choisi. Réglage `AssemblySettings.hard_model_when_feasible` (faux par défaut), choisi comme les autres paramètres de la recherche locale plutôt qu'au catalogue. Tests écrits par Claude (`test_local_search.py`, `test_integration.py`).

**Attente, vérifiée avant la série.** Pour une entrée faisable, la borne du modèle assoupli exclut déjà toute violation (pénalité ≥ 10⁶) : les deux modèles ont les mêmes solutions. Micro-banc sur les 21 meilleurs horaires de la base prolongée, mêmes employés libérés : coût identique dans les 168 sous-problèmes, effort de 0,86 (voisinage 1) et 0,89 (voisinage 2) fois celui du modèle assoupli. Seuls 36 % des appels portent sur une entrée faisable. Pascal a choisi de lancer la série quand même : résultat propre, et une base complète sur le serveur.

**Séries** (serveur, 8 processus, commit `20be03e`) : `bench3_base_budget` et `bench3_modele_dur`, 21 graines chacune, arrêtées à 330 unités de temps déterministe. Nouvelle analyse générique `compare_at_budget.py` (levier contre base, graine par graine, à budget égal), tests écrits par Claude. Rapport : `experiments/analysis/bench3_modele_dur.md`.
- Aucun effet significatif sur le coût : au budget 100, 8 graines meilleures et 2 pires (p = 0,18) ; au budget 330, 4 meilleures et 7 pires (p = 0,50).
- Environ 5 % d'effort en moins à génération égale ; 29 générations contre 24 dans le budget 100, 80 contre 80 dans le budget 330.
- Les trajectoires divergent dès la génération 10 en médiane (égalités départagées autrement) : les écarts par graine mesurent surtout la sensibilité de l'algorithme.
- Contrôle : la base du serveur reproduit exactement la base prolongée sur leur préfixe commun (coût et effort identiques pour les graines 17 à 20 ; coût identique pour les graines du Mac sauf s12).

**Incidents.**
- Premier lancement : le changement de branche a échoué sur le serveur (résultats copiés restés en fichiers non suivis), et la commande a continué. Les 42 exécutions ont échoué à la lecture de leur configuration, sans rien écrire. Relancé avec des commandes enchaînées par `&&`.
- Contrôle de cohérence d'abord faux : il comparait des trajectoires de longueurs différentes (arrêt au budget avant la génération 80). Corrigé : comparaison sur le préfixe commun.
- La connexion SSH de surveillance a coupé pendant la série (veille du Mac probable) ; la série n'a pas été affectée. Surveillance relancée sous `caffeinate`.

**Constat pour la suite.** La recherche locale perd surtout sur la réparation : 40 à 45 % des enfants restent infaisables après elle, et les individus d'un restart presque tous. Piste : viser la réparation (voisinage plus grand ou guidé par la couverture pour les infaisables).

## 2026-11-28 — Étape 10h : expérimentations bench_4 (Mély)

- Calibration des configurations économique et candidate.
- Génération de 124 configurations complémentaires.
- Implémentation de run_series.py : parallélisme configurable,
  quatre processus par défaut, reprise et journalisation séquentielle.
- Implémentation de generate_series.py : génération des configurations
  par instance, réglage et graine, sans écrasement.
- Réutilisation des fonctions du driver run_experiment.py.
- Ajout de 30 tests unitaires pour les deux nouveaux drivers.
- Code et tests rédigés avec l'assistance de ChatGPT.
- Validation de la suite complète : 710 tests, OK.

Les expérimentations complètes et les comparaisons avec les
témoins CP-SAT restent à réaliser.

## 2026-11-29 — Étape 10h : résultats et analyses de bench_4 (Mély)

**Expérimentations.** Campagne de 126 exécutions, réparties
en six configurations de 21 graines. Réutilisation des
deux calibrations et exécution des 124 configurations
complémentaires avec quatre workers.

**Validation.** Vérification de l'intégrité des résultats,
des graines, des paramètres, du nombre de générations
et de la provenance Git.

**Analyses.**

- Statistiques descriptives des coûts et de l'effort.
- Distinction entre solutions faisables et propres.
- Comparaisons appariées par graine.
- Réutilisation du test de Wilcoxon exact de Pascal.
- Correction de Holm sur les six comparaisons principales.
- Comparaisons à effort égal par génération.
- Analyse de la convergence, de la diversité et de
  la faisabilité avant et après recherche locale.

**Résultats.** La configuration candidate NR3/NM12,
voisinage 2 et budget 10 obtient un coût moyen de 28.81,
contre 32.05 pour la configuration qualité NR6/NM6.
La différence finale n'est pas statistiquement significative
après correction de Holm. La candidate présente néanmoins
un compromis descriptif favorable entre qualité et effort.

**Correction.** Les mesures d'effort absentes à la génération
0 sans recherche locale initiale sont interprétées comme
nulles uniquement lorsqu'aucun appel au solveur n'a eu lieu.

**Documentation.** Cinq rapports bench4 et une synthèse
comparative des instances bench_2, bench_3 et bench_4.

**Tests.** Ajout de 27 tests unitaires pour les scripts
d'analyse, tous réussis. Au total, 57 nouveaux tests
ont été ajoutés dans le cadre de ce travail, en incluant
les tests du générateur et du lanceur.

Code, tests et rapports rédigés avec l'assistance de ChatGPT.

La suite complète devra être revalidée après intégration
des derniers changements de main.

**Travail restant.** Comparaison avec les témoins CP-SAT
et campagne bench_5. La tâche 10h globale reste ouverte.
## 2026-11-29 — Étape 10k : coût par cellule et par période (Pascal et Claude)

**Code.** `CostEvaluator.cell_costs(horaire)` rend un `CellCosts` : les deux termes de `cout_total` (sous-couverture et surcouverture) et la pénalité de couverture, cellule par cellule, en tableaux en lecture seule de la forme de la demande, à 0 hors de la plage utile. `period_costs(horaire)` en fait la somme par période ; `TimeWindowNeighborhood` s'en servira pour choisir ses fenêtres.
- Pénalité de couverture comprise (question de Pascal) : une première version l'omettait, en supposant qu'une cellule non couverte aurait un sous-coût quasi dur. C'est faux : sur bench_3, 28 des 96 cellules à demande non nulle ont un sous-coût de 1 ou 2 ; sur bench_1, 4 ont un sous-coût nul. Une violation y aurait été presque invisible pour la fenêtre. Les pénalités structurelles restent dehors : elles portent sur un employé, et la fenêtre libère déjà les employés infaisables en entier (D11).
- Pas de coût par employé (question de Pascal) : le coût d'une cellule ne dépend que du nombre d'employés présents, et les employés sont interchangeables. Une sous-couverture n'est causée par aucun employé présent ; une surcouverture l'est par tous ensemble. La fenêtre guide donc par le temps, et le solveur choisit qui déplacer.
- `evaluate` réutilise le même calcul (`cell_costs_from`, `useful_period_mask`) au lieu de le refaire sur la plage utile. Contrôle : mêmes `CostBreakdown` que l'ancienne version sur 3 000 horaires aléatoires des cinq instances, dont la moitié de quarts bruts infaisables (script dans le scratchpad, non versionné).
- Tests écrits par Claude : `TestCellCosts` (valeurs à la main, pénalité sur une cellule non couverte même à sous-coût nul, poids personnalisé, pénalités structurelles exclues, lecture seule, plage utile, entrée non modifiée, optimum de bench_1) et `TestCellCostsAgreeWithEvaluate` (sommes égales aux termes de `evaluate` sur 200 horaires aléatoires, faisables ou non), dans `tests/test_evaluation.py`. Suite complète verte (772 tests).

**Aparté : bris de symétrie dans le génome** (idée de Pascal). Mesure sur `bench3_base_budget` : la diversité phénotypique (ordre des employés compté) ne dépasse la génotypique (ordre ignoré) que de 0,03 individu par génération en moyenne. Il n'y a donc presque pas de doublons par permutation dans la population, et une forme canonique du génome n'apporterait presque rien. Le vrai gaspillage observé, ce sont des individus distincts de même coût (8 ou 9 coûts distincts sur 18 vers la génération 20). La symétrie peut encore coûter dans le croisement (alignement prévu en 10i) et dans le sous-problème quand k ≥ 2 (contrainte `lex_lesseq` sur les employés libérés, petite idée de 10k).

## 2026-11-29 — Étape 10k : rôle `neighborhood` au catalogue (Pascal et Claude)

**Code.** Le voisinage de la recherche locale se choisit par son nom, comme le critère d'arrêt : rôle `neighborhood`, nom `random_employees` (défaut). `build_block_memetic_config` crée le voisinage par le catalogue.
- La taille vient de `settings.neighborhood_size`, passée par `BuildContext.neighborhood_size`, comme `generations` pour `generation_limit` : les configurations existantes gardent leur sens, et il n'y a pas deux sources pour la même taille. Un paramètre `size` dans le choix est refusé.
- `StrategyChoices` gagne `neighborhood` : le rôle apparaît dans les résultats (`strategies`) et dans l'EXPLOG.
- Tests écrits par Claude : `TestNeighborhoodCatalog` (`tests/test_catalog.py`), assemblage (`tests/test_integration.py`), configurations (`tests/test_run_experiment.py`). Suite complète verte (770 tests).
- Contrôle : deux exécutions courtes (bench_2 graine 3, bench_3 graine 0) donnent des populations finales identiques sur `main` et sur la branche.

**Design de la fenêtre temporelle, revu.** Les meilleurs horaires de `bench3_base_budget` commencent entre 1 et 14 et finissent entre 36 et 48 : tous les employés travaillent des périodes 14 à 36. Le design de l'archive (libérer les employés qui chevauchent la fenêtre) libérerait donc tout l'horaire. Décision de Pascal : libérer des variables (jalons et activités touchés par la fenêtre, chez tous les employés), au prix d'un changement de l'interface `Neighborhood`. Détails dans TASKS.md.

## 2026-11-29 — Étape 10k : `Release`, libération de variables (Pascal et Claude)

**Code.** `Neighborhood.select` rend une `Release` au lieu d'un ensemble d'employés : employés libérés en entier, couples (employé, jalon) et couples (employé, bloc d'activité). `MiniZincLocalSolver.fixing_constraints` fixe tout ce qu'elle ne libère pas. `LocalSearchResult` porte la `release`, et `freed_employees` devient une propriété (les employés libérés en entier). `ModelVariableNames.MILESTONES` donne les cinq jalons dans l'ordre de la journée.
- Les contraintes sont émises dans le même ordre qu'avant (employé par employé, cinq jalons puis quatre activités) : pour une libération d'employés entiers, le texte MiniZinc est identique caractère pour caractère. Contrôle : deux exécutions courtes (bench_2 graine 3, bench_3 graine 0) donnent des populations finales identiques sur `main` et sur la branche.
- `Release` vérifie son domaine (`InvalidReleaseError` : employé < 1, jalon inconnu, bloc hors de 1 à 4). Le numéro maximal d'employé n'est pas vérifié, faute d'instance.
- Tests écrits par Claude, dans `tests/test_local_search.py` : `TestRelease` (domaine, requêtes, taille, égalité), `TestPartialFixingConstraints` (texte identique à l'ancienne implantation sur 30 tirages, contrainte retirée seule pour un jalon ou une activité libre, paires redondantes, nombre de contraintes) et `TestPartialReleaseWithCpSat` (jamais pire, variables fixées inchangées, libération vide). Suite complète verte (806 tests).

**Constat.** Une libération « fenêtre » est un sous-problème bien plus dur qu'un employé entier. Sur l'horaire faisable de bench_3 de coût 30, libérer les pauses et le dîner de tous les employés, avec les activités des blocs 2 et 3 (30 variables), ne donne aucune solution sous la limite habituelle de 5 unités, pas même l'horaire d'entrée : le solveur ne le reçoit pas comme point de départ. Avec 50 unités, l'optimum du sous-problème est prouvé en environ 22 unités, et le coût passe de 30 à 22. Le dîner et le bloc 3 seuls (12 variables) se résolvent en 0,03 unité (coût 28). La calibration de la fenêtre devra régler la largeur et la limite par appel ensemble.

## 2026-11-29 — Étape 10k : `warm_start` impossible, recherche libre (Pascal et Claude)

**`warm_start`.** Test sur une copie du modèle assoupli, dans le scratchpad : `ann: indications;` et `solve :: indications minimize cout_penalise;`, avec `warm_start_array` sur les cinq jalons et les activités de l'horaire courant. L'annotation arrive dans le FlatZinc, mais `fzn-cp-sat` (OR-Tools 9.15, MiniZinc 2.10.0) l'ignore : son journal ne mentionne aucun indice, et le sous-problème de 30 variables reste sans solution sous 5 unités. Piste abandonnée.

**Recherche libre.** Le même journal montre `search_branching: FIXED_SEARCH` : avec un seul thread, `fzn-cp-sat` suit l'ordre des variables, sauf avec l'option `-f` de MiniZinc. Avec elle, il alterne plusieurs stratégies (LP, redémarrages rapides, recherche par cœurs, recherche locale), toujours sur un seul thread.
- Reproductible : deux exécutions identiques donnent le même coût et le même temps déterministe.
- Micro-banc sur les 10 premiers meilleurs horaires de `bench3_base_budget` (optimums locaux, coût proche de 30), à 5 unités par appel (script dans le scratchpad, non versionné) :

| Sous-problème | Réussite (fixe / libre) | Gain moyen (fixe / libre) | Temps dét. médian (fixe / libre) |
|---|---:|---:|---:|
| k = 1 | 10 / 10 | 0,0 / 0,0 | 0,001 / 0,001 |
| k = 2 | 10 / 10 | 0,6 / 0,6 | 0,12 / 0,20 |
| k = 3 | 8 / 10 | 1,4 / 3,6 | 5 / 5 |
| dîner et bloc 3 (12 variables) | 10 / 10 | 0,6 / 0,6 | 0,011 / 0,016 |
| libération partielle (30 variables) | 5 / 10 | 3,1 / 8,0 | 5 / 5 |

- Lecture : la recherche libre ne change rien aux petits sous-problèmes, et elle débloque les gros. L'effondrement des voisinages 3 et 4 dans les séries de Mély vient peut-être en partie de la recherche fixe.

**Code.** `SolverOptions.free_search` (`SolverDefaults.FREE_SEARCH`, faux), transmis par `CpSatAdapter` à minizinc-python (`free_search=True`) seulement s'il est vrai : sans lui, les arguments restent exactement ceux d'avant. Réglage `AssemblySettings.free_search`, qui vaut pour les deux adaptateurs. Contrôle : trajectoires identiques à `main` sur deux exécutions courtes. Tests écrits par Claude :
- `tests/test_solver.py` : défaut, arguments, mode de recherche lu dans le journal de CP-SAT (`FIXED_SEARCH` ou `AUTOMATIC_SEARCH`), optimum de bench_1, reproductibilité ;
- `tests/test_local_search.py` : la libération partielle de 30 variables est résolue en recherche libre ;
- `tests/test_integration.py` (assemblage) et `tests/test_run_experiment.py` (réglage).

Suite complète verte (870 tests).

**À noter pour 10j.** Le témoin « CP-SAT seul, 1 thread » (`run_cpsat_alone.py`) appelle `minizinc` sans `-f` : il a tourné en recherche fixe. C'est un témoin plus faible que CP-SAT en recherche libre sur un seul thread.


## 2026-11-29 — Étape 10k : taille des sous-problèmes dans les résultats (Pascal et Claude)

**But.** Relier l'effort par appel à la taille du sous-problème, avant de calibrer la fenêtre temporelle.

**Constat.** `LocalSearchDone` portait déjà la taille, par `result.release.freed_variable_count` : l'événement ne change pas. Ce qui manquait, c'est un enregistrement qui la regroupe.

**Implantation.**
- `SubproblemSizeCollector` (`src/observability/collectors.py`) : un enregistrement `subproblem_sizes` par groupe (origine, `freed_variables`), cumulé à la fin de l'exécution seulement. Les groupes sont triés par origine puis par taille. Champs (`SubproblemSizeFields`, `SolverEffortFields`) :
  - appels, `solutions` (issue avec solution), `improved` (coût total en baisse), `feasible_after` ;
  - l'effort, sommé avec la même règle pour `None` que `SolverEffortCollector`.
- `run_experiment` branche ce cinquième collecteur. Le fichier de résultats gagne la clé `subproblem_sizes`. L'ajout est compatible : la version du schéma reste 1, et `run_series` reconnaît encore les anciens résultats.
- Tests écrits par Claude :
  - `TestSubproblemSizeCollector` (`tests/test_collectors.py`) : groupes et tri, sommes et `None`, solutions, améliorations, faisables, remise à zéro ;
  - `tests/test_run_experiment.py` : la somme des groupes redonne `solver_effort` (appels, propagations, temps déterministe) ; avec le voisinage par défaut, les tailles sont des multiples de 9.
- Branche partie de `etape-10k-recherche-libre` (PR #29), pour éviter un conflit dans TASKS.md : à fusionner après #29.

**Premier coup d'œil** (bench_3, k = 3, recherche libre, graine 0, budget 150, au Mac) : tous les appels libèrent 27 variables, D11 n'en ajoute jamais. L'effort moyen par appel est de 4,2 unités à l'initialisation, 3,8 pour les enfants du croisement et 3,5 pour les mutations, sur un plafond de 5. Même près d'un optimum local, un sous-problème de 3 employés coûte presque le plafond en recherche libre : c'est ce qui donne environ 65 unités par génération. La trajectoire est identique à celle de l'essai d'avant le collecteur (coût 23 après 2 générations) : le collecteur ne change pas l'exécution.

## 2026-11-29 — Étape 10k : calibration de la fenêtre temporelle (Pascal et Claude)

**But.** Mesurer l'effort et la réussite par appel selon le nombre de variables libérées, en recherche libre, pour choisir la cible K de `TimeWindowNeighborhood`.

**Implantation**
- `experiments/drivers/calibrate_window.py` :
  - horaires de départ : les 21 meilleurs horaires de `bench3_base_budget`, leurs mutants, et des enfants de croisement ;
  - libérations : des fenêtres de 2 à 30 périodes, construites et placées selon le design de TASKS.md (`window_release`, `random_window`), et des employés entiers (k = 1 à 3) comme témoins ;
  - un appel par cas, soit 882 appels, à 5 unités par appel, sur 8 processus.
- `experiments/analysis/analyze_window_calibration.py` : tableaux par tranche de taille (effort et issue, amélioration, réparation).
- Rapport : `experiments/analysis/bench3_calibration_fenetre.md`. Données : `experiments/results/2026-11-29/bench3_calibration_fenetre.json` (commit `c19af4d`).
- Tests écrits par Claude, dans `tests/test_calibrate_window.py` :
  - variables libérées par une fenêtre, sur des quarts écrits à la main ;
  - placement et coupe à la plage utile ;
  - construction des cas ;
  - tableaux de l'analyse sur des lignes écrites à la main ;
  - un appel réel à CP-SAT.
- Le premier essai, fait dans le scratchpad, et l'exécution versionnée donnent exactement les mêmes issues, coûts et temps déterministes.

**Résultats** (détails dans le rapport)
- **Coût.** Une fenêtre est bien moins chère que des employés entiers de même taille. Jusqu'à 28 variables, elle est toujours prouvée optimale avant le plafond : temps médian de 0,08 unité pour 17 à 20 variables, de 1,1 pour 25 à 28. Avec 3 employés entiers (27 variables), le temps médian est de 5,0 et 62 % des appels atteignent le plafond.
- **Gain.** Sur les horaires sans cellule découverte, le gain moyen par appel est de :
  - 1,3 pour une fenêtre de 10 à 12 variables (0,01 unité) ;
  - 7,1 pour une fenêtre de 25 à 28 variables (1,6 unité) ;
  - 3,6 pour 3 employés entiers (3,4 unités).
- **Réparation.** Une fenêtre ne répare presque pas : 6 horaires sur 362 se retrouvent sans cellule découverte. Les employés entiers réparent : 24 sur 33 avec k = 3.
- Le chiffre de 22 unités pour 30 variables, noté dans TASKS, venait d'une recherche fixe sur une libération éparse.

**Erreur corrigée en cours de route.** Le premier résumé comptait les « réparés » avec `is_feasible`, qui ignore les cellules quasi dures (sous-couvertes, avec un sous-coût de 10⁶). Les cellules découvertes se lisent dans le coût (10⁶ chacune), et l'analyse versionnée les compte ainsi. Précision du 2026-11-29, à l'étape de la fenêtre : la première version de cette entrée disait que `is_feasible` ne vérifie que la structure. Il vérifie aussi les violations de couverture, c'est-à-dire personne sur une cellule à demande non nulle.

**Décisions pour `TimeWindowNeighborhood`** (TASKS.md)
- Cible K = 24 variables au départ.
- Repli par la couverture, confirmé par Pascal : des employés entiers si l'horaire a des cellules découvertes, une fenêtre sinon.
- Série contre `bench3_base_budget`, puis peut-être K = 16 et K = 28.

## 2026-11-29 — Étape 10k : voisinage par fenêtre temporelle (Pascal et Claude)

**Implantation** (`src/memetic/local_search.py`)
- `window_release` et `activity_blocks` passent du banc de calibration à `src`. Le banc les importe, et ses résultats restent identiques.
- `TimeWindowNeighborhood(instance, target_variables=24, repair_size=1)` :
  - **réparation** : si l'horaire a une violation structurelle, une violation de couverture ou une cellule quasi dure, le voisinage délègue à `RandomEmployeesNeighborhood(instance, repair_size)`. C'est le repli par la couverture, confirmé par Pascal ;
  - **amélioration** : un centre tiré uniformément dans la plage utile, puis la plus grande fenêtre centrée sur lui qui libère au plus K variables. On part de la plage entière et on rétrécit d'une période à la fois ; les fenêtres sont emboîtées ;
  - si aucune fenêtre ne libère entre 1 et K variables, repli sur les employés entiers.
- Écart au design de TASKS : avec une largeur qui varie, on tire le centre et non le début.
- Catalogue : nom `time_window`, paramètre `target_variables`. La taille de la réparation vient de `settings.neighborhood_size`, comme pour `random_employees`.
- Constantes : `NeighborhoodDefaults.WINDOW_TARGET_VARIABLES = 24` (calibration), `MIN_WINDOW_TARGET_VARIABLES = 1`. Message `INVALID_WINDOW_TARGET`.

**Tests** (écrits par Claude)
- `tests/test_local_search.py` :
  - `TestTimeWindowNeighborhood`, sans MiniZinc : défauts, validation, détection de la réparation, taille dans la cible, fenêtre maximale pour chaque centre, coupe à la plage utile, réparation par employés entiers (mêmes tirages que `RandomEmployeesNeighborhood`), employé infaisable libéré en entier, repli quand la cible est trop petite, reproductibilité ;
  - `TestTimeWindowWithCpSat` : une recherche réelle, en recherche libre, sur l'horaire faisable de bench_3 ne fait jamais pire.
- `tests/test_catalog.py` : `TestTimeWindowCatalog`.
- `tests/test_run_experiment.py` : configuration avec la forme objet et la cible.
- Suite complète verte (921 tests).

**Série préparée** : `bench3_fenetre_k24`, 21 graines, sur le serveur. C'est `bench3_libre_k1` avec la fenêtre (K = 24).

**Essai** (graine 0, budget 60, au Mac) : coût 21 avec la fenêtre, contre 40 pour `bench3_libre_k1`. La base s00 finit à 30 avec 330 unités ; l'optimum est 16. Seuls 26 appels sur 324 sont des fenêtres, parce que les enfants et les mutants ont presque toujours des cellules découvertes et partent en réparation. Les fenêtres améliorent 24 fois sur 26, pour 0,2 à 0,6 unité par appel.

**Correction d'une précision de l'entrée précédente** : `is_feasible` compte aussi les violations de couverture ; il n'ignore que les cellules quasi dures. Corrigé dans l'entrée de la calibration et dans `analyze_window_calibration.py`.

## 2026-11-30 — Étape 10k : séries de la recherche libre et de la fenêtre sur bench_3 (Pascal et Claude)

**Exécution.**
- Sur le serveur de Xavier (`xavier-l.dev`), par SSH avec une clé dédiée, dans l'image Docker du projet reconstruite depuis `main` (`memetic-pipeline-pascal-10k-exp`, avec `git` pour la provenance). C'est l'environnement exact de `bench3_base_budget` : Python 3.13.18, MiniZinc 2.10.0. Le Python et le MiniZinc installés directement sur le serveur (3.14 et 2.11) n'ont pas servi.
- `bench3_fenetre_k24`, `bench3_libre_k1` et `bench3_libre_k3`, 21 graines chacune, budget 330, commit `d437c39`, copies propres, environ 45 minutes par série sur 8 processus.
- Les exécutions lancées après minuit UTC sont rangées dans `experiments/results/2026-12-01/`.

**Résultats** (rapport : `experiments/analysis/bench3_fenetre.md`)
- **Recherche libre seule** (`libre_k1` contre la base) : médiane 32 contre 38 à 100 unités (p = 0,03), 29 contre 30 à 330 unités (p = 0,28). Les appels sont moins chers (129 générations au lieu de 80), mais les horaires ne sont pas meilleurs.
- **Fenêtre** (`fenetre_k24` contre `libre_k1`) : 21 graines gagnées sur 21 à 100, 200 et 330 unités (p = 9,5·10⁻⁷). Médiane 17 à 330 unités ; toutes les graines finissent à 16 ou 17, et 4 atteignent l'optimum prouvé. Un coût de 20 est atteint en 59 unités médianes, alors que la base n'y arrive jamais.
- **3 employés entiers** (`libre_k3`) : médiane 18 à 330 unités, mais 4 générations seulement (3,5 unités par appel). C'est presque de la recherche à grand voisinage pure. La fenêtre reste meilleure (17 graines gagnées, 3 égales, 1 perdue, p = 6,1·10⁻⁵).
- **Division du travail** dans `fenetre_k24` :
  - les fenêtres font 17 % des appels et prennent 42 % de l'effort, à 0,58 unité par appel, et améliorent l'horaire 30 % du temps ;
  - les réparations par 1 employé font 83 % des appels, à 0,16 unité par appel.

**Outil.** `experiments/analysis/analyze_subproblem_sizes.py` additionne `subproblem_sizes` d'une série par taille, et sépare employés entiers et libérations partielles. Tests écrits par Claude dans `tests/test_analyze_subproblem_sizes.py` (9 tests).

**Essai exploratoire sur bench_4 et bench_5**
- Fumée au Mac, graine 0 :
  - au budget 60, aucune fenêtre ne s'active ;
  - au budget 300, sur bench_4, la fenêtre atteint 10, l'optimum prouvé, alors que `libre_k1` reste à 44 ;
  - au budget 300, sur bench_5, une cellule sans personne persiste. La réparation par 1 employé ne la couvre pas, et la fenêtre ne s'active jamais.
- Série de 35 exécutions lancée sur le serveur (commit `45840ed`, 1 000 unités) : `bench4_fenetre_k24`, `bench4_libre_k1`, et `bench5_fenetre_k24_r1`, `_r2`, `_r3` (réparation par 1, 2 ou 3 employés).

## 2026-11-30 — Étape 10k : stratégie hybride, étape 1 : réparation guidée par la couverture (Pascal et Claude)

**Plan.** Il est accepté par Pascal et consigné dans TASKS.md en trois étapes :
1. réparation guidée par la couverture, sans état ;
2. choix adaptatif des voisinages (ALNS), récompensé par le gain par unité d'effort, avec des poids mis à jour entre les lots par le hub pour garder D7 ;
3. séries.

**Implantation**
- `CostEvaluator.quasi_hard_cells_mask(coverage)` est extrait d'`evaluate`, qui s'en sert. `CostEvaluator.uncovered_cells(horaire)` donne les cellules découvertes : violations de couverture et cellules quasi dures, les mêmes que celles qui déclenchent la réparation.
- `TimeWindowNeighborhood` reçoit deux paramètres, aussi exposés au catalogue (`time_window`). Les valeurs par défaut gardent le comportement d'origine.
  - `repair` (`RepairModes`) : `employees`, ou `targeted_window`, une fenêtre centrée sur une cellule découverte tirée au hasard. Le tirage au hasard évite de buter sans fin sur la même cellule. Une violation structurelle garde la réparation par employés entiers (D11). Si aucune fenêtre ne convient, repli sur les employés entiers.
  - `window_choice` (`WindowChoices`) : `uniform`, ou `cost_weighted`, un centre tiré selon `period_costs` avec un plancher de 10 % du coût moyen (`NeighborhoodDefaults.WINDOW_WEIGHT_FLOOR_SHARE`).
- Message `UNKNOWN_WINDOW_MODE`.

**Tests** (écrits par Claude)
- `TestUncoveredCells` (`tests/test_evaluation.py`) : cas écrits à la main, et accord avec `evaluate` sur des horaires aléatoires des cinq instances.
- `TestCoverageGuidedWindow` (`tests/test_local_search.py`) :
  - modes invalides, défauts identiques au comportement d'origine ;
  - fenêtre de réparation centrée sur une cellule découverte, cellule variable d'un tirage à l'autre ;
  - D11, repli sur les employés ;
  - centres pondérés qui favorisent les périodes coûteuses, plancher qui garde toutes les périodes possibles.
- Un appel réel à CP-SAT pour la réparation guidée.
- Catalogue : modes transmis, défauts, mode inconnu refusé.

**Fumées au Mac**
- Non-régression : la graine 0 de `bench3_fenetre_k24` au budget 60 refait exactement la même trajectoire, propagations comprises.
- **bench_5**, graine 0, 300 unités : la réparation guidée répare la population à la génération 6 et atteint **290** (optimum 267). Avec la réparation par 1 employé, une cellule sans personne restait pendant 30 générations (1 000 322). 140 appels de réparation sur 144 améliorent, sans aucun repli sur les employés.
- Mais une fenêtre de réparation coûte 2,3 unités par appel, d'où 7 générations seulement. Une cible propre à la réparation est à calibrer.
- Le centre pondéré n'a pas encore joué, faute de budget après la réparation.

## 2026-11-30 — Étape 10k : calibration de la cible de réparation (Pascal et Claude)

**But.** Sur bench_5, les fenêtres de réparation centrées sur une cellule découverte coûtaient 2,3 unités par appel avec une cible de 24 variables. Il fallait choisir une cible propre à la réparation.

**Implantation**
- `TimeWindowNeighborhood(repair_target_variables=...)`, aussi exposé au catalogue. Défaut : 16 (`NeighborhoodDefaults.REPAIR_TARGET_VARIABLES`).
- `calibrate_window` se généralise : options `--instance` et `--source-glob`, et un mode `--mode repair`. Ce mode prend les mutants et les enfants à réparer, et leur applique des fenêtres ciblées (cibles 6 à 24) et 1, 2 ou 3 employés entiers, autour d'une même cellule pour toutes les cibles. Sans option, le banc refait la calibration de bench_3 à l'identique.
- `analyze_window_calibration` ajoute, pour le mode repair, `repair_by_label_table` : cellules couvertes par appel et par unité d'effort, horaires réparés, part au plafond.

**Tests** (écrits par Claude)
- `TestBuildRepairCases` : horaires de départ à réparer, fenêtres dans leur cible et emboîtées pour un même horaire, témoins, reproductibilité.
- Tableau de réparation et ordre des étiquettes.
- Cible de réparation dans le voisinage et au catalogue.

**Résultats** (rapport : `experiments/analysis/bench34_calibration_reparation.md`, commit `7c90b44`)
- Par unité d'effort, les petites fenêtres ciblées l'emportent de loin. Sur bench_4 : 564 cellules couvertes par unité avec une cible de 8, contre 67 pour 1 employé entier et 10 pour 3 employés.
- Une cible de 16 couvre plus de 80 % des cellules d'une cible de 24, pour 7 % (bench_3) à 15 % (bench_4) de son effort. **Décision : 16 par défaut.**
- Une réparation complète en un seul appel demande des employés entiers : les cellules d'un enfant sont dispersées (28 en médiane sur bench_3, 49 sur bench_4). 3 employés réparent 78 horaires sur 98 sur bench_3, une fenêtre de 24 seulement 24.
- Ce compromis revient à l'ALNS, avec un plancher de probabilité par voisinage. Sinon, les petites fenêtres, très rentables par unité d'effort (chaque cellule vaut 10⁶), prendraient toute la place.
- bench_5 viendra avec les meilleurs horaires de l'essai du serveur.

## 2026-11-30 — Étape 10k : stratégie hybride, étape 2 : ALNS (Pascal et Claude)

**Implantation**
- `src/memetic/adaptive.py` : `AdaptiveNeighborhood`, à la fois `Neighborhood` et `MetricCollector`. Il est hors de `local_search.py`, parce que les événements dépendent de `local_search`.
  - Deux portefeuilles, réparation et amélioration. Le contexte vient du coût, avec le même critère que `TimeWindowNeighborhood`.
  - Roulette : `plancher / n + (1 − plancher) × poids / somme des poids`, plancher de 0,2. Un seul tirage de `rng`, puis le voisinage choisi fait sa propre sélection.
  - Apprentissage par gain par unité d'effort (décision de Pascal) : `LocalSearchDone` accumule le gain (jamais négatif) et le temps déterministe. À `GenerationEnded`, score normalisé par le meilleur du contexte, et `poids ← 0,7 × poids + 0,3 × score`. `RunStarted` remet tout à zéro.
  - D7 : les poids ne changent qu'entre les générations, à partir d'événements émis depuis le fil principal.
  - Enregistrement `adaptive_weights` par génération, repris dans les résultats (`ResultKeys.ADAPTIVE_WEIGHTS`).
- `Release.operator` : nom du voisinage du portefeuille, exclu de l'égalité.
- Catalogue : nom `adaptive`, avec les paramètres `repair_targets`, `repair_employee_counts`, `improve_targets`, `probability_floor` et `reaction`. Abonnement au hub de l'assemblage. Noms des voisinages : `AdaptiveOperatorNames`.

**Tests** (écrits par Claude, `tests/test_adaptive.py`, 19 tests)
- Paramètres invalides, contexte, probabilités et plancher, tirages conformes aux probabilités, délégation et étiquette.
- Calcul des poids (normalisation par contexte, appels sans gain ou sans effort, voisinages inconnus), enregistrement, remise à zéro.
- Catalogue (portefeuilles, paramètres, champs manquants du contexte).
- Deux exécutions identiques sur bench_1 avec CP-SAT.

**Fumées au Mac** (graine 0)
- Reproductibilité : deux exécutions identiques sur bench_3, poids compris.
- Premier portefeuille, avec la réparation par 1, 2 et 3 employés : l'exploration coûte cher (1,4 et 3,1 unités par appel pour 2 et 3 employés sur bench_3). Résultats : 35 à 60 unités sur bench_3 (`fenetre_k24` : 21) ; 17 à 330 unités ; 284 sur bench_5 à 300 unités.
- Portefeuille avec 1 seul employé : **16 sur bench_3 dès 100 unités** (l'optimum, en 180 générations à 330 unités), et **277 sur bench_5** à 300 unités, en 55 générations (optimum 267).
- **Décision : portefeuille de réparation par défaut = fenêtres ciblées 8 et 16, et 1 employé.** Les poids finissent par favoriser la fenêtre de réparation de cible 8.

## 2026-12-01 — Étape 10j : témoin fort CP-SAT (Mély)

- Ajout du paramètre facultatif threads au driver CP-SAT.
- Mesure du temps CPU total des processus enfants.
- Ajout du paramètre interleave_search.
- Validation expérimentale du portefeuille monothread
  déterministe avec num_workers:1.
- Trois répétitions de calibration aux traces identiques.
- Observation de propagations non cumulatives avec le
  portefeuille.
- 20 expérimentations multithreads : 20 optimums prouvés.
- 12 expérimentations avec portefeuille monothread.
- 18 expérimentations classiques supplémentaires.
- Généralisation du script d'analyse aux quatre instances
  et aux trois témoins.
- Intégration en lecture seule des résultats des branches
  10h et 10k.
- Production de douze analyses comparatives.
- Rapport principal : experiments/analysis/temoin_portefeuille.md.
- Validation complète : 990 tests, aucun échec, 6 ignorés.

Limites restantes :
- CPU mesuré incluant la compilation MiniZinc.
- Absence de mesure CPU intermédiaire.
- Portée exacte des compteurs de propagations à confirmer.
- Provenance Git automatique indisponible dans Docker.
- Comparaison à effort CPU égal conservatrice, non exacte.

Assistance IA utilisée pour les modifications du driver,
les tests, les scripts d'analyse et la documentation.
Aucune modification des algorithmes du moteur mémétique.

## 2026-12-01 — Étape 10k : résultats de l'essai bench_4 et bench_5, et de l'ALNS sur bench_3 (Pascal et Claude)

**Exécution**
- Serveur, image Docker `memetic-pipeline-pascal-10k-exp`. Essai bench_4/5 au commit `45840ed` (35 exécutions), puis `bench3_alns` au commit `2b1839d` (21 exécutions).
- L'enchaînement automatique des deux séries a échoué au `git checkout` : les résultats de bench_3, commités dans `main` depuis le Mac, étaient restés non suivis sur le serveur. Ils ont été vérifiés identiques par empreinte, mis de côté, puis `bench3_alns` a été lancé à la main.
- Résultats rapatriés dans `experiments/results/2026-12-01/`, entrées ajoutées à `EXPLOG.md`.
- `compare_at_budget` gagne l'option `--seeds`, pour les séries exploratoires de 7 graines (test ajouté, écrit par Claude).

**bench_4 et bench_5** (rapport `experiments/analysis/bench45_fenetre.md`, 7 graines, 1 000 unités)
- bench_4 : la fenêtre gagne les 7 graines contre `libre_k1` à chaque budget. Médiane 11 à 1 000 unités contre 36 ; 2 graines à l'optimum 10. Les séries de Mély, sans fenêtre, plafonnaient à 22 avec trois fois plus d'effort.
- bench_5 : réparer par 1 employé l'emporte sur 2 ou 3 (médiane 271 contre 277 ; meilleure exécution 269, optimum 267). Les gros voisinages réparent mieux à chaque appel, mais coûtent 5 à 10 fois plus et ne laissent que 11 à 22 générations.

**ALNS sur bench_3** (rapport `experiments/analysis/bench3_alns.md`, 21 graines, 330 unités)
- Convergence environ 2,5 fois plus rapide que `fenetre_k24` (21 graines gagnées sur 21 à 50 unités), pour le même coût final (17 ; 5 graines à l'optimum contre 4).
- Le gain vient de la fenêtre de réparation de cible 8, à 0,014 unité par appel.
- **Défaut** : en amélioration, la récompense est normalisée génération par génération avec très peu d'appels (2 en médiane). Elle désigne qui a amélioré dans la génération, pas le meilleur gain par unité d'effort : la fenêtre de 24 garde la plus grande probabilité et la moitié de l'effort, alors qu'elle rapporte 6 fois moins par unité que la fenêtre de 16. Piste notée dans TASKS.

**Calibration de la réparation sur bench_5** (même méthode que bench_3 et bench_4, au Mac, commit `2b1839d` ; section de `bench45_fenetre.md`)
- 113 horaires de départ, tirés des meilleurs horaires de l'essai.
- La fenêtre ciblée de cible 8 reste la plus rentable : 158 cellules couvertes par unité d'effort, contre 21 pour 1 employé entier.
- La cible 16 coûte 0,67 unité par appel sur bench_5, plus qu'un employé entier (0,43), pour autant de cellules couvertes : avec 5 activités, le coût d'une fenêtre croît vite avec sa taille.

## 2026-12-01 — Étape 10i : distance entre horaires (Pascal et Claude)

**Plan révisé de 10i** (décisions de Pascal, consignées dans TASKS) : base des comparaisons = l'ALNS de 10k avec le meilleur λ ; instances bench_3 et bench_4, à effort égal (bench_2 est saturé) ; le témoin (1+1) de 10e est reporté à la rédaction du rapport. Première sous-étape : la mesure de la distance des enfants à leurs parents.

**Implantation** (`src/model/distance.py`)
- Distance de deux horaires = nombre minimal de cellules employé × période qui diffèrent, sur le meilleur appariement des employés (ils sont interchangeables). Version normalisée par le nombre de cellules, dans [0, 1].
- L'appariement est un problème d'affectation sur la matrice des écarts (`employee_mismatches`). Il est résolu par l'algorithme hongrois (`min_cost_assignment`, potentiels et chemins augmentants, en E³), écrit dans le projet plutôt que d'ajouter scipy : l'image Docker ne change pas. Force brute : E!, soit 40 320 permutations pour bench_5.
- `nearest_and_farthest` : distances d'un enfant à son parent le plus proche et au plus éloigné, pour le futur collecteur.
- Coût mesuré : 0,035 ms pour deux grilles 8 × 48.

**Tests** (écrits par Claude, `tests/test_distance.py`, 15 tests) : algorithme hongrois contre la force brute sur 300 matrices aléatoires (tailles 1 à 6), coûts réels et ex æquo, exemple connu, matrices invalides ; distance nulle entre un horaire et une permutation de ses employés, symétrie, inégalité triangulaire, normalisation, formes incompatibles, parent le plus proche et le plus éloigné.

**Événement `OffspringCreated`** (même branche)
- `src/observability/events.py` : génération, origine, opérateur, horaires des parents (deux pour un croisement, un pour un mutant), horaire de l'enfant avant la recherche locale, coût avant.
- `engine.py` : `ImprovedChild` garde les parents décodés et l'horaire d'avant la recherche locale. La tâche décode les génomes des parents qu'elle a déjà reçus : rien n'est partagé entre les tâches, et l'événement est émis depuis le fil principal, juste avant le `LocalSearchDone` du même enfant (D7). L'initialisation et le restart n'ont pas de parents : pas d'événement.
- Aucun collecteur ne l'écoute encore : les trajectoires des exécutions ne changent pas.
- Tests (écrits par Claude) : trois tests dans `test_engine.py` (un événement par enfant avec le bon nombre de parents ; placé juste avant la recherche locale du même enfant, qui reçoit cet horaire ; parents = génomes reçus par les opérateurs, décodés). Le test d'ordre des événements de `test_integration.py` connaît le nouvel événement.

**Collecteur `OffspringDistanceCollector`** (même branche)
- `src/observability/collectors.py` : chaque `OffspringCreated` est mis en attente, puis complété par le `LocalSearchDone` qui le suit. Pour chaque enfant : distance au parent le plus proche et au plus éloigné, avant et après la recherche locale ; déplacement de la recherche (enfant avant contre enfant après) ; faisabilité avant et après ; amélioration.
- Groupes (origine, opérateur, classe de distance au parent le plus proche, largeur 0,05), cumulés et écrits à `RunEnded`. Les classes donnent la courbe « réparabilité selon la distance ».
- Bug attrapé par les tests : 0,15 / 0,05 vaut 2,9999… en virgule flottante, et la distance tombait dans la classe inférieure. Le quotient est arrondi avant la partie entière.
- `run_experiment` : sixième collecteur, clé `offspring_distances` des résultats.
- Script `experiments/analysis/analyze_offspring_distances.py` : moyennes par opérateur et courbe de réparabilité par classe.
- Tests (écrits par Claude) : `tests/test_offspring_distance.py` (8 tests), `tests/test_analyze_offspring_distances.py` (2), un test dans `test_run_experiment.py` (un enfant compté par recherche locale de croisement ou de mutation).
- Essai au Mac (bench_3, ALNS, graine 0, 40 unités, 21 générations) : les enfants de croisement sont à 0,105 du parent le plus proche en moyenne, les mutants à 0,033. Faisables après la recherche locale : 88 % des enfants de croisement à moins de 0,05 du parent le plus proche, 19 à 21 % entre 0,10 et 0,20, 0 % au-delà. Une seule graine courte : à confirmer par la série de mesure.

**Deux mesures de plus dans `OffspringDistanceCollector`** (proposées après le premier essai, acceptées par Pascal)
- Constat de l'essai : la faisabilité après la recherche locale chute avec la distance au parent le plus proche, donc il y a un compromis. Mais être faisable ne suffit pas : une copie réparée d'un parent n'apporte rien. Et la distance d'un enfant de croisement dépend autant de la diversité des parents que de l'opérateur.
- **Distance entre les parents** et **équilibre** de l'enfant entre eux, `nearest / (nearest + farthest)`, dans [0, 0,5] : 0 pour une copie d'un parent, 0,5 à mi-chemin. Non défini si les deux parents sont identiques à l'enfant (`balance_count`). Croisements seulement.
- **Survie** : l'`IndividualCreated` qui suit la recherche locale donne l'individu ; au `GenerationEnded` de sa génération, l'enfant a survécu s'il est dans la population gardée. Reconnaissance par identité (les sélecteurs rendent les objets reçus), donc un doublon d'un individu existant ne compte pas.
- Analyse : colonnes « Gardés », « Distance des parents » et « Équilibre » ; part gardée par classe de distance. Les résultats sans ces champs restent lisibles.
- Tests (écrits par Claude) : 6 de plus dans `test_offspring_distance.py` (équilibre d'un enfant intermédiaire, copie d'un parent, parents identiques, mutants, survie par identité et non par égalité, survie jugée à la génération de naissance seulement, initialisation ignorée) ; fixtures partagées dans une classe commune ; un test de l'analyse sur d'anciens résultats.
- Essai au Mac (bench_3, ALNS, graine 0, 40 unités ; même temps réel qu'avant, 148 s) : enfants de croisement à 0,276 de distance entre parents, équilibre 0,313, 32,5 % gardés ; mutants 36,1 % gardés. Par classe, la part gardée des enfants de croisement baisse de 62 % (moins de 0,05) à 8–17 % (0,15 et plus). L'essai ne couvre que le début de la recherche, quand la population a encore des horaires infaisables : des enfants infaisables peuvent y survivre.

## 2026-12-01 — Étape 10k : mémoire de la récompense de l'ALNS (Pascal et Claude)

**Implantation**
- `AdaptiveNeighborhood` gagne `reward_memory` (λ, dans [0, 1[), aussi au catalogue. À chaque génération, gain, effort et appels de chaque voisinage sont cumulés avec escompte (`OperatorTotals.discount_and_add`). Le score est le rapport du gain cumulé à l'effort cumulé, normalisé par le meilleur du contexte.
- Avec λ = 0 (défaut), le cumul est la génération seule : comportement identique à celui d'avant.
- Motivation (`bench3_alns.md`, point 3) : avec 2 appels d'amélioration par génération en médiane, la normalisation génération par génération désignait qui avait amélioré, pas qui rapporte le plus par unité d'effort.

**Tests** (écrits par Claude, `tests/test_adaptive.py`) : paramètre invalide, score comme rapport des cumuls, voisinage non appelé dans la génération encore noté, remise à zéro, paramètre au catalogue.

**Fumée au Mac** (bench_3, graines 0 à 3, 330 unités, λ = 0,9 contre 0)
- La récompense suit l'efficacité : probabilité moyenne de la fenêtre d'amélioration de 16 de 0,51 à 0,76 ; part de l'effort de la fenêtre de 24 de 50 % à 34 % ; environ 25 % de générations en plus.
- Coût inchangé : bench_3 plafonne à 16–17 dès 100 unités. La décision se prendra sur bench_4 et bench_5 (série lancée sur le serveur).

**Portefeuille entrelacé de CP-SAT** (piste ouverte par le témoin de 10j)
- Essayé puis retiré : en recherche libre avec un seul thread, `fzn-cp-sat` pose déjà `interleave_search: true` avec un portefeuille de sous-solveurs (journal du solveur). Ajouter l'option ne change rien : trajectoires identiques au bit près sur bench_4 (graine 0, 100 unités).
- Constat noté dans la docstring de `SolverOptions`. Le témoin monothread de 10j tourne sans `-f` : une variante avec `-f` serait le vrai témoin fort monothread.

## 2026-12-01 — Étape 10k : série λ sur bench_4 et bench_5, λ = 0,9 par défaut (Pascal et Claude)

**Série** (serveur, commit `b3ba741`, rapport `experiments/analysis/bench45_alns_lambda.md`) : `bench4_alns_m00`, `bench4_alns_m09`, `bench5_alns_m00`, `bench5_alns_m09` ; 7 graines, 1 000 unités, recherche libre ; 28 exécutions, aucune au plafond de 800 générations.

**Résultats**
- λ = 0,9 fait ce qu'on attendait de la correction : en amélioration, la fenêtre de 16 (3,5 à 5 fois plus rentable par unité d'effort) passe d'environ 45 % à 72 % des appels ; la réparation change peu. 6 à 30 % de générations en plus dans le même budget.
- Descente plus rapide une fois la réparation faite : bench_4, coût 20 en 35 unités contre 57 ; bench_5, coût 275 en 226 contre 280, et atteint par les 7 graines contre 6.
- Même coût final ; aucun écart significatif sur 7 graines. En fin de budget sur bench_4, λ = 0 est légèrement devant (médiane 11 contre 12, p = 0,44). Hypothèse non vérifiée : la fenêtre de 24, moins sollicitée, servirait à sortir des plateaux.
- Contre la fenêtre seule (`bench4_fenetre_k24`, `bench5_fenetre_k24_r1`), l'ALNS confirme bench_3 : convergence 2 à 3 fois plus rapide, même coût final.

**Décision (Pascal)** : λ = 0,9 par défaut (`AdaptiveDefaults.REWARD_MEMORY`), et base de l'étude des croisements (10i). Choix sur l'allocation de l'effort et la vitesse, pas sur une victoire statistique. La configuration `bench3_alns` ne fixait pas λ : elle fixe maintenant `"reward_memory": 0.0`, pour reproduire `bench3_alns.md` à l'identique.

**Tests** (écrits par Claude) : les tests de la règle de base de `AdaptiveNeighborhood` fixent λ = 0 explicitement (`NO_MEMORY`), pour ne plus dépendre du défaut ; suite complète verte.

**Divers** : `main` fusionnée dans la branche (conflit du DEVLOG : les deux entrées gardées) ; résultats et entrées de l'EXPLOG rapatriés du serveur.

## 2026-12-02 — Étape 10i : série de mesure du croisement (Pascal et Claude)

**Série** (serveur, commit `30d89db`, du 2026-12-01 22:52 UTC au 2026-12-02 04:18 UTC, 21 exécutions en parallèle ; rapport `experiments/analysis/bench34_croisement_mesure.md`) : `uniform_gene` (NR = 3, NM = 12) contre sans croisement (NR = 0, NM = 18), bench_3 (330 unités) et bench_4 (1 000 unités), 21 graines, ALNS à λ = 0,9 ; 84 exécutions, aucune au plafond.

**Résultats**
- bench_3 : le croisement est neutre (mêmes coûts à tous les budgets, p ≥ 0,42).
- bench_4 : **la série sans croisement fait mieux** (médiane 11 contre 13 à 600 unités, p = 0,035 ; 10 graines à l'optimum contre 4, p = 0,10). Même vitesse au début : l'écart apparaît après 100 unités.
- Mécanisme mesuré par `OffspringDistanceCollector` : la réparabilité s'effondre avec la distance au parent le plus proche (bench_4 : 70 %, 33 %, 10 %, 1,3 %, puis ~0 % de faisables après la recherche locale, par classe de 0,05). La moitié des enfants de `uniform_gene` sont à 0,10 ou plus de leurs deux parents et ne sont presque jamais réparés, pour le même effort par appel que les mutants ; un tiers sont des quasi-copies d'un parent. La classe de compromis (0,05 à 0,10) ne reçoit que 16 % des enfants. C'est la thèse du rapport, mesurée.
- Le défaut d'alignement (D3) se voit dans les vraies exécutions : plus proche + plus éloigné dépasse la distance des parents (0,330 contre 0,302 sur bench_4), et 38 % des enfants sont plus loin que ne pourrait l'être un enfant « entre » ses parents.

**Décision proposée** : `bench4_sans_croisement` devient la référence des croisements de 10i ; prochaine série : `aligned_uniform` (PR #41) sur bench_3 et bench_4, avec la prédiction écrite dans le rapport (masse reportée sous 0,15, plus d'enfants réparés, coût au moins égal à la série sans croisement).

**Divers** : résultats et entrées de l'EXPLOG rapatriés (`2026-12-01` pour bench_3, `2026-12-02` pour bench_4).
## 2026-12-01 — Étape 10i : croisement avec alignement des employés (Pascal et Claude)

**Implantation** (`src/ga/operators.py`, branche `etape-10i-croisement-alignement`)
- `AlignedUniformCrossover`, nom `aligned_uniform` au catalogue (reçoit l'instance pour le nombre de périodes).
- Avant l'échange uniforme, les employés du second parent sont appariés à ceux du premier : affectation de coût minimal sur la matrice des écarts entre les lignes des grilles « employé × période » (`employee_mismatches`, `min_cost_assignment` de `src/model/distance.py`). Les gènes du second parent sont remis dans cet ordre, puis `UniformGeneCrossover` fait l'échange (composition).
- Choix : déléguer l'échange plutôt que le réécrire. L'aléa est exactement celui de `uniform_gene` (un tirage par gène), l'appariement est déterministe : à parents déjà alignés, les deux croisements donnent les mêmes enfants avec le même `rng`. La comparaison des séries isole donc l'effet de l'alignement.

**Propriété vérifiée** : chaque enfant est « entre » ses parents, `d(enfant, p1) + d(enfant, p2) = d(p1, p2)`. Sur 100 paires de génomes aléatoires par instance, 0 violation ; sans alignement, 84 % (bench_3) à 97 % (bench_4) des enfants dépassent la distance de leurs parents, de 13 à 18 cellules en moyenne. Explication : sans alignement, un enfant peut recevoir deux fois le même quart et perdre celui qui couvrait d'autres périodes. Coût : environ 0,1 ms par croisement.

**Tests** (écrits par Claude, `tests/test_aligned_crossover.py`, 15 tests ; plus `test_catalog`) : appariement = permutation ; copie permutée réalignée sur l'original ; coût de l'appariement = distance ; enfants « entre » leurs parents sur bench_3, bench_4 et bench_5 ; témoin uniforme qui ne l'est pas ; parents égaux à une permutation près → copies du premier ; mêmes enfants que `uniform_gene` à parents alignés ; même consommation du `rng` ; enfants complémentaires par paire appariée ; déterminisme ; erreurs avec le nom de l'opérateur et les longueurs.

**Fumée au Mac** (bench_3, graine 0, 15 unités, ALNS à λ = 0,9) : exécution complète, clé `offspring_distances` remplie ; plus proche + plus éloigné = distance des parents pour les enfants alignés (0,104 + 0,262 = 0,366), mais pas pour les enfants uniformes (0,333 contre 0,303). Une graine et 11 générations : aucune conclusion sur la réparabilité.

**Suite** : série `croisement_aligne` sur bench_3 et bench_4, après le rapatriement de la série de mesure.

## 2026-12-02 — Étape 10i : croisement glouton guidé par la couverture (Pascal et Claude)

**Implantation** (`src/ga/operators.py`, branche `etape-10i-croisement-glouton`)
- `GreedyCoverageCrossover`, nom `greedy_coverage` au catalogue ; paramètre `candidate_count` (défaut 2).
- Les deux parents fournissent une réserve de 2E quarts ; l'enfant en garde E, choisis un à un. À chaque étape, le quart ajouté est celui qui rend le plus bas le coût de l'horaire partiel. Ce coût est le coût total de `CostEvaluator` : couverture et pénalité « au moins 1 » (`cell_costs_from`), plus la pénalité structurelle du quart. La contribution de chaque quart à la couverture est calculée une fois, puis additionnée.
- Chaque quart de la réserve sert au plus une fois. Le quart est tiré parmi les `candidate_count` meilleurs de l'étape ; un mélange avant le tri stable départage les égalités au hasard.
- Choix : deux enfants, comme les croisements uniformes, pour garder 18 enfants par génération et comparer à `uniform_gene` et `aligned_uniform` à réglages égaux. Avec le glouton pur (`candidate_count = 1`), les deux enfants seraient presque toujours identiques ; le défaut 2 les rend différents tout en restant proches du glouton.
- Nouvelle exception `InvalidOperatorParameterError` (`candidate_count < 1`), message dans `OperatorMessages`.

**Mesures au Mac** (40 à 50 paires de parents aléatoires par instance) : le coût de couverture moyen des enfants est 28 à 37 % plus bas que celui des parents (bench_4 : 32 M contre 50 M ; `aligned_uniform` : 47 M). Environ 2 ms par croisement. Sur des parents aléatoires, l'enfant est à 0,20 à 0,23 de son parent le plus proche.

**Comportement à connaître** : un quart structurellement cassé peut être choisi. S'il couvre encore des cellules sans personne, il évite plus de pénalités de couverture (10⁶ chacune) que sa pénalité structurelle (10⁶). Le choix suit le coût total de l'évaluateur, donc c'est voulu. Une copie intacte du même quart passe toujours avant.

**Tests** (écrits par Claude, `tests/test_greedy_crossover.py`, 17 tests ; plus `test_catalog`) : les contributions des quarts s'additionnent en la couverture du génome ; coût partiel d'une couverture complète = coût du génome ; pénalité structurelle d'un quart cassé ; enfants tirés de la réserve, chaque quart au plus une fois ; glouton pur minimal à chaque étape ; enfants meilleurs que les parents en moyenne sur bench_3 à bench_5 ; copie intacte avant la copie cassée ; déterminisme ; deux enfants le plus souvent différents ; parents non modifiés ; erreurs avec le nom de l'opérateur ou la valeur fautive ; fabrique du catalogue avec son paramètre.

**Fumée au Mac** (bench_3, graine 0, 15 unités, ALNS à λ = 0,9) : exécution complète, coût 24 en 11 générations, clé `offspring_distances` remplie pour `GreedyCoverageCrossover`. Une graine : aucune conclusion.

**Suite** : série `bench4_croisement_glouton` sur le protocole allégé, après celle de `aligned_uniform`.

## 2026-12-02 — Étape 10i : série allégée du croisement aligné (Pascal et Claude)

**Protocole allégé** (décision de Pascal : gérer le temps, s'orienter d'abord vers un croisement performant) : bench_4 seulement, 21 graines, 400 unités au lieu de 1 000, environ 50 minutes sur le serveur. Les témoins `bench4_sans_croisement` et `bench4_croisement_uniforme` sont tronqués au même budget ; pas de nouveau témoin. bench_3, où le croisement était neutre, est reporté.

**Série** (serveur, commit `4de2ba3`, rapport `experiments/analysis/bench4_croisement_aligne.md`) : `bench4_croisement_aligne`, 21 exécutions en 49 minutes.

**Résultats**
- Prédiction réfutée. Médiane 17 à 300 et 400 unités, contre 12 sans croisement (p = 0,0011) et 14 avec `uniform_gene` (p = 0,066, non significatif). Optimum à 400 unités : 2 graines, comme `uniform_gene`, contre 6 sans croisement.
- L'alignement corrige bien le défaut (plus proche + plus éloigné = 0,296, égal à la distance des parents), mais les enfants au-delà de 0,15 ne passent que de 38 % à 31 %, et les enfants réparés restent à 31 %.
- La réparabilité par classe de distance est la même pour les deux croisements (71 % sous 0,05, 30 % de 0,05 à 0,10, 8 % de 0,10 à 0,15). Elle dépend de la distance, pas de l'alignement.
- Le retard se forme dans la première époque (meilleur coût médian 19 contre 16 et 17, même durée) ; ensuite, les deux croisements améliorent autant (41 et 42 améliorations), contre 62 sans croisement.

**Interprétation** : la cause principale est la distance entre les parents (0,30) face au rayon de réparation (environ 0,05). Un enfant qui prend ses quarts à parts comparables dans chaque parent sort de ce rayon, aligné ou non. Leviers qui en découlent : croisement déséquilibré (interpolation), ou parents proches.

**Divers** : `main` intégrée dans la branche (sans conflit) ; résultats et entrées de l'EXPLOG rapatriés du serveur, sha256 vérifiés ; les originaux sont mis de côté dans `~/pascal/sauvegarde_bench4_croisement_aligne/` sur le serveur.

## 2026-12-02 — Étape 10i : série allégée du croisement glouton (Pascal et Claude)

**Série** (serveur, commit `e7409ed`, rapport `experiments/analysis/bench4_croisement_glouton.md`) : `bench4_croisement_glouton`, 21 graines, 400 unités, `candidate_count` = 2 ; 45 minutes par exécution (médiane).

**Résultats**
- Premier croisement qui égale la série sans croisement : médiane 12 à 300 et 400 unités, aucun écart significatif (p ≥ 0,18). Nettement meilleur que `aligned_uniform` (p = 0,004) ; meilleur que `uniform_gene` en tendance (p = 0,14). Optimum à 400 unités : 3 graines, contre 6 sans croisement et 2 pour les autres croisements.
- Descente plus rapide : coût 20 en 33 unités contre 42 sans croisement ; meilleur coût médian à la fin de la première époque 15, contre 16 à 19. L'avance se perd après les restarts (45 améliorations, contre 62 sans croisement).
- À distance égale, les enfants gloutons se réparent deux à dix fois plus souvent : 83 % sous 0,05 (contre 70 %), 52 % de 0,05 à 0,10 (33 %), 30 % de 0,10 à 0,15 (8 à 10 %). 54 % faisables après la recherche locale, contre 31 % pour les croisements uniformes. Autant de générations que sans croisement.

**Interprétation** : la réparabilité ne dépend pas seulement de la distance, mais aussi de la qualité de départ de l'enfant. Le rayon de réparation s'élargit quand l'enfant est construit avec l'information du coût. C'est une précision de la thèse du rapport.

**Divers** : résultats et entrées de l'EXPLOG rapatriés du serveur, sha256 vérifiés ; analyse faite dans un worktree, pour ne pas toucher au travail en cours sur le croisement temporel.

## 2026-12-02 — Étape 10i : croisement temporel (Pascal et Claude)

**Ordre** : Pascal garde l'ordre prévu (temporel, puis interpolation), par méthode, malgré le résultat de la série alignée.

**Implantation** (`src/ga/operators.py`, branche `etape-10i-croisement-temporel`)
- `TemporalCutCrossover`, nom `temporal_cut` au catalogue.
- Choix 1 : les parents sont **alignés** d'abord (composition avec `AlignedUniformCrossover`). Couper le quart d'un employé n'a de sens qu'entre deux quarts semblables.
- Choix 2 : **une seule coupe** `t`, commune à tout l'horaire, tirée dans la plage utile (`OperatorDefaults.CUT_MARGIN` garde au moins une période de chaque côté). Loin de la coupe, la couverture de l'enfant est celle d'un parent.
- Règle de coupe d'un quart : chaque jalon vient du parent d'avant s'il tombe avant `t`, sinon du parent d'après ; l'activité d'un bloc suit le jalon où il commence. Deux enfants, coupes inverses. Un seul tirage aléatoire.

**Mesures**
- Sur des parents aléatoires (100 paires par instance) : 16 à 26 % des enfants sont structurellement faisables avant la recherche locale ; enfant à 0,10 à 0,13 de son parent le plus proche.
- Essai au Mac (bench_3, graine 0, 60 unités) : un enfant du croisement coûte **3,2 unités** de recherche locale et libère 27 variables en moyenne, contre 0,07 unité et 10 variables pour un mutant (0,11 pour un enfant glouton). Les quarts cassés à la coupe sont tous libérés pour la réparation (règle D11), d'où des sous-problèmes trois fois plus gros, souvent arrêtés à la limite de 5 unités. La réparation réussit bien : 14 enfants faisables sur 18. Chaque génération coûte 15 à 22 unités, contre environ 1 avec le glouton.

**Tests** (écrits par Claude, `tests/test_temporal_crossover.py`, 17 tests ; plus `test_catalog`) : jalons et activités d'un quart coupé (quarts faisables de bench_4 écrits à la main) ; coupe avant ou après le quart ; coupe dans la plage utile, bornes atteintes ; coupes extrêmes → l'un ou l'autre parent ; enfants = les deux coupes des parents alignés ; parents permutés → copies ; un seul tirage ; déterminisme ; parents non modifiés ; erreurs avec le nom de l'opérateur ; fabrique du catalogue.

## 2026-12-02 — Étape 10i : série allégée du croisement temporel (Pascal et Claude)

**Série** (serveur, commit `2d52c75`, rapport `experiments/analysis/bench4_croisement_temporel.md`) : `bench4_croisement_temporel`, 21 graines, 400 unités ; le croisement tel qu'il est spécifié (option a de Pascal) ; 17 minutes par exécution (médiane).

**Résultats**
- Premier croisement qui bat nettement la série sans croisement : médiane 10, l'optimum prouvé, dès 200 unités, contre 13 et 12 (p = 0,008 à 0,024). 16 graines sur 21 à l'optimum à 300 unités, contre 5 sans croisement. Il bat aussi `uniform_gene`, `aligned_uniform` et `greedy_coverage` à partir de 200 unités (p ≤ 0,007).
- Départ plus lent (coût 20 en 82 unités, contre 42), et seulement 51 générations dans le budget, contre 269. Mais il atteint l'optimum dans la première époque (25 générations en médiane) et fait peu de restarts (3 contre 20).
- 78 % des enfants sont faisables après la recherche locale (31 % pour `uniform_gene`, 54 % pour le glouton). Entre 0,15 et 0,25 de leur parent le plus proche, 57 % sont réparés, contre moins de 2 % pour le croisement uniforme.

**Interprétation** : la réparation « coûteuse » constatée à l'essai est ce qui fait marcher ce croisement. Les quarts cassés à la coupe sont tous libérés (D11) : la recherche locale reçoit un grand sous-problème (21 variables contre 12 pour un mutant, graine 0), placé autour de la coupe. Les croisements prennent 86 % de l'effort, et cet effort est rentable. Le rayon de réparation dépend donc aussi de la taille et de la place du sous-problème donné à la recherche locale. Ma prédiction (série très désavantagée à effort égal) était fausse.

**Confusion à lever** : le gain vient-il de la recombinaison, ou seulement des grands sous-problèmes imposés à la recherche locale ? Un témoin les séparerait : une mutation qui casse les quarts autour d'une période, sans second parent. bench_5 départagerait mieux les variantes, puisque bench_4 est arrivé à l'optimum.

**Divers** : résultats et entrées de l'EXPLOG rapatriés du serveur, sha256 vérifiés.

## 2026-12-02 — Étape 10i : croisement par interpolation (Pascal et Claude)

**Implantation** (`src/ga/operators.py`, branche `etape-10i-croisement-interpolation`), d'après le design de l'étape 7c (idée de Pascal, 2026-11-21)
- `LinearInterpolationCrossover`, nom `linear_interpolation` au catalogue ; paramètre `max_weight` (défaut 0,5), le bouton de réglage de la distance.
- Parents alignés d'abord (composition avec `AlignedUniformCrossover`). Un poids `d` tiré dans `[0, max_weight]`, commun à tous les employés ; le premier enfant interpole les jalons avec `d`, le second avec `1 − d`. Arrondi `floor(x + 1/2)`.
- Activités (décision de Pascal) : elles ne s'interpolent pas numériquement, l'interpolation est probabiliste. Chaque bloc prend l'activité du second parent avec une probabilité égale au poids de ce parent (`d` pour le premier enfant, `1 − d` pour le second), sinon celle du premier ; un tirage par bloc. J'avais d'abord pris les activités du parent le plus proche ; corrigé avant la PR.
- Garantie vérifiée : deux parents structurellement faisables donnent deux enfants structurellement faisables (300 paires sur bench_3 à bench_5 : 100 %). Les règles d'un quart sont linéaires à bornes entières, et l'arrondi les préserve.
- Nouveau message `INVALID_MAX_WEIGHT` dans `OperatorMessages` ; l'exception `InvalidOperatorParameterError` existait déjà.

**Mesures**
- Sur des parents aléatoires : enfant à 0,11 à 0,13 de son parent le plus proche.
- Essai au Mac (bench_3, graine 0, 60 unités, activités probabilistes) : 30 générations, coût 18. Un enfant libère 12 variables et coûte 0,11 unité, comme un mutant (11 variables, 0,11 unité). Enfants faisables : 31 % avant la recherche locale, 48 % après (des cellules restent découvertes, puisque la faisabilité compte aussi la couverture). Comme prévu, ses enfants structurellement faisables donnent à la recherche locale de petits sous-problèmes, contrairement au croisement temporel. Avec les activités du parent le plus proche, le premier essai donnait 49 % et 64 %.

**Tests** (écrits par Claude, `tests/test_interpolation_crossover.py`, 19 tests ; plus `test_catalog`) : jalons à mi-chemin et arrondi des demis ; poids nul → copie ; poids 1 → toutes les activités du second quart ; part des activités du second quart proche du poids (2 000 tirages) ; arrondi différent de `round()` ; enfants faisables sur bench_3 à bench_5 ; enfants = interpolations `d` et `1 − d` des parents alignés ; poids dans son intervalle ; `max_weight` petit → enfants plus proches ; parents permutés → copies ; ordre des tirages (poids, puis un par bloc) ; déterminisme ; parents non modifiés ; erreurs ; fabrique du catalogue avec son paramètre. Suite complète verte (1 100 tests).

## 2026-12-02 — Étape 10i : croisement temporel à deux points (Pascal et Claude)

**Idée de Pascal** : le croisement temporel est un croisement à un point, coupé le long de l'axe du temps ; le croisement à deux points en est la généralisation naturelle.

**Implantation** (`src/ga/operators.py`, branche `etape-10i-croisement-deux-points`)
- Choix : un paramètre `cut_count` (1 par défaut, ou 2) de `TemporalCutCrossover`, plutôt qu'une nouvelle classe. Même nom au catalogue (`temporal_cut`), avec `{"cut_count": 2}` dans la configuration.
- Deux coupes distinctes `t1 < t2` (`rng.sample`) ; avant `t1` et à partir de `t2`, le premier parent ; entre les deux, le second. Le second enfant fait l'inverse.
- Règle de coupe généralisée : on parcourt les jalons en commençant par le parent du premier segment ; tant que le jalon du parent courant tombe avant la fin de son segment, on le garde, sinon on passe au segment suivant. Avec une coupe, c'est exactement la règle d'avant.
- Reproductibilité vérifiée : avec une coupe, enfants et état du générateur identiques à l'ancienne implantation sur 300 paires (bench_3 à bench_5). La série `bench4_croisement_temporel` reste donc reproductible.
- Nouveau message `INVALID_CUT_COUNT` dans `OperatorMessages`.

**Mesures**
- Sur des parents aléatoires (bench_4) : 16 % des enfants structurellement faisables avant la recherche locale, contre 18 % avec une coupe.
- Essai au Mac (bench_3, graine 0, 60 unités) : 5 générations, coût 22. Un enfant libère 22 variables et coûte 2,25 unités (un mutant : 11 variables, 0,09 unité) ; 73 % des enfants faisables après la recherche locale. Même profil que la coupe unique.

**Tests** (écrits par Claude, 11 de plus dans `tests/test_temporal_crossover.py`, 28 au total) : milieu du quart pris au second quart (jalons et activités, cas écrit à la main) ; coupes autour du quart → copie du second ; coupes avant ou après le quart → copie du premier ; deux coupes distinctes et croissantes, bornes atteintes ; seconde coupe après toutes les périodes = coupe unique ; enfants = coupes des parents alignés ; parents permutés → copies ; déterminisme ; fabrique du catalogue avec `cut_count` ; `cut_count` invalide rejeté. Suite complète verte (1 092 tests).

## 2026-12-02 — Étape 10i : série allégée du croisement par interpolation (Pascal et Claude)

**Lancement** (décision de Pascal) : avant la fusion de la PR #48, pendant la panne de GitHub Actions. Branche `etape-10i-serie-interpolation` partie du commit de la PR, `main` intégrée (conflit du DEVLOG : les deux entrées gardées). En remplacement de la CI, suite complète lancée dans l'image Docker du serveur avant la série : 1 100 tests OK (1 sauté).

**Série** (serveur, commit `59152d0`, rapport `experiments/analysis/bench4_croisement_interpolation.md`) : `bench4_croisement_interpolation`, 21 graines, 400 unités, `max_weight` = 0,5 ; 45 minutes par exécution (médiane).

**Résultats** (prédiction confirmée, et pronostic de Pascal aussi)
- Médiane 15 à 300 et 400 unités. Moins bonne que la série sans croisement (p = 0,009 à 0,033), comme `uniform_gene` (p ≥ 0,41) ; nettement moins bonne que `temporal_cut` (p ≤ 0,001). 4 graines à l'optimum à 400 unités, contre 6 sans croisement et 16 avec `temporal_cut`.
- Un enfant libère 11,5 variables et coûte 0,076 unité : exactement un mutant. 41 % faisables après la recherche locale.
- À distance égale, réparabilité des croisements uniformes : 69 % sous 0,05, 7 % de 0,10 à 0,15, 1,6 % de 0,15 à 0,20 (`temporal_cut` : 87 %, 69 %, 57 %). Pourtant, ses enfants sont aussi loin de leurs parents que ceux du croisement temporel (parent le plus éloigné : 0,238 contre 0,235).

**Interprétation** : c'est l'expérience qui manquait pour expliquer le croisement temporel. À distance comparable, seul change le sous-problème de réparation : grand et placé autour de la coupe pour le temporel, ordinaire pour l'interpolation, dont les enfants sont structurellement faisables. La garantie de faisabilité, un atout sur le papier, devient un handicap. Le témoin « mutation qui casse les quarts autour d'une période » reste le test direct de la recombinaison.

**Divers** : résultats et entrées de l'EXPLOG rapatriés du serveur, sha256 vérifiés.

## 2026-12-02 — Étape 10i : croisement temporel à une et deux coupes sur bench_5 (Pascal et Claude)

**Séries** (serveur, commit `036aea8`, rapport `experiments/analysis/bench5_croisement_temporel.md`) : `bench5_croisement_deux_points`, `bench5_croisement_temporel` et `bench5_sans_croisement`, 7 graines chacune, 400 unités. Une vague de 21 exécutions en 23 minutes : trois conteneurs de 7, chacun avec son propre journal (`--log`), fusionnés ensuite dans l'EXPLOG. Référence `uniform_gene` : `bench5_alns_m09` (mêmes réglages, graines 0 à 6), tronquée à 400 unités.

**Choix** : Pascal a demandé la série à deux coupes sur bench_5. bench_5 n'avait aucune référence au protocole allégé : j'ai ajouté la coupe unique et le témoin sans croisement, en 7 graines chacun pour tenir dans l'heure.

**Résultats** (médianes à 400 unités ; aucun écart significatif sur 7 graines)
- `uniform_gene` 273, une coupe 275, sans croisement 277, deux coupes 277.
- Le croisement temporel démarre lentement (317 contre 289 à 100 unités, p = 0,016), puis passe devant la série sans croisement (6 graines sur 7, p = 0,078). À 400 unités, il est encore dans sa première époque (27 générations, aucun restart) et son coût baisse encore : le budget est trop court pour le juger sur bench_5.
- Deux coupes : derrière la coupe unique à tous les budgets (5 graines sur 7 à 400 unités, p = 0,19) ; enfants plus chers (2,31 unités contre 1,92) et moins souvent réparés (70 % contre 83 %). À mettre de côté.
- Même mécanisme que sur bench_4 : 21 à 22 variables libérées par enfant temporel, 74 à 78 % de l'effort dans les croisements.

**Suite suggérée** : `temporal_cut` à une coupe et témoin sans croisement sur bench_5 à 1 000 unités.

**Divers** : résultats et journaux rapatriés du serveur, sha256 vérifiés ; les trois journaux par série fusionnés dans l'EXPLOG.

## 2026-12-02 — Étape 10i : témoin du croisement temporel, la coupe sans la recombinaison (Pascal et Claude)

**But** : le croisement temporel fait deux choses à la fois. Il recombine deux moitiés de journée, et il casse des quarts à la coupe, ce qui donne à la recherche locale un grand sous-problème (D11). Le témoin ne garde que la seconde.

**Implantation** (`src/ga/operators.py`, branche `etape-10i-temoin-coupe-cassante`)
- `CutBreakCrossover`, nom `cut_break` au catalogue, paramètre `break_count` (défaut 1).
- Choix : un croisement témoin (2 parents → 2 enfants), comme `RandomGenomeCrossover`, plutôt qu'une mutation. Il prend la place du croisement à NR = 3 sans changer la sélection des parents ni le nombre d'appels au solveur par génération.
- Une coupe `t` est tirée par `TemporalCutCrossover.draw_cut` (même loi). Chaque enfant copie son parent ; `break_count` quarts tirés parmi ceux qui chevauchent `t` sont cassés. Casser : le premier jalon à `t` ou après prend la valeur du précédent ; l'écart nul rend le quart infaisable, et la recherche locale le libère en entier.
- Calibration de `break_count` = 1 : dans les séries temporelles, un enfant du croisement libère en moyenne 7 (bench_4) à 10 (bench_5) variables de plus qu'un mutant, soit environ un employé.
- Nouveau message `INVALID_BREAK_COUNT` dans `OperatorMessages`.

**Mesures**
- Sur des parents aléatoires : 0,92 à 0,96 quart cassé par enfant (bench_3 à bench_5) ; 4 à 8 % de copies exactes (coupe qui ne chevauche aucun quart).
- Essai au Mac (bench_3, graine 0, 60 unités) : 13 générations, coût 18. Un enfant libère 18 variables et coûte 0,54 unité (enfant temporel aux mêmes essais : 21 à 27 variables, 1,3 à 3,2 unités) ; 95 % réparés.

**Tests** (écrits par Claude, `tests/test_cut_break_crossover.py`, 16 tests ; plus `test_catalog`) : casse d'un quart écrit à la main (milieu et fin) ; quart cassé infaisable ; chaque enfant = son parent avec un quart cassé parmi ceux qui chevauchent la coupe ; `break_count` grand → tous ; deux casses ; coupe sans quart → copie exacte ; même loi de coupe que `temporal_cut` ; ordre des tirages ; parents non modifiés ; erreurs ; fabrique du catalogue avec son paramètre. Suite complète verte (1 127 tests).

## 2026-12-02 — Étape 10i : croisement temporel sur bench_5 à 1 000 unités (Pascal et Claude)

**Séries** (serveur, commit `e916273`, rapport `experiments/analysis/bench5_croisement_temporel_1000.md`) : `bench5_croisement_temporel_1000` et `bench5_sans_croisement_1000`, 7 graines, 1 000 unités, plafond 800 générations ; mêmes réglages que `bench5_alns_m09` (`uniform_gene`), la référence. Deux conteneurs de 7, journaux séparés fusionnés dans l'EXPLOG. Vérification : jusqu'à 400 unités, les trajectoires reproduisent exactement celles des séries à 400 unités.

**Résultats** (médianes, optimum prouvé 267)
- À 1 000 unités : `temporal_cut` 270, `uniform_gene` 273, sans croisement 274. Aucune graine à 267 ; la meilleure finit à 268 (comme la meilleure de `uniform_gene`).
- `temporal_cut` bat la série sans croisement sur les 7 graines à 800 et 1 000 unités (p = 0,016), et passe devant `uniform_gene` en médiane à partir de 600 unités (p = 0,25 à 1 000 unités, 4 graines gagnées, 1 égale, 2 perdues).
- Départ lent : derrière les deux autres jusqu'à 400 unités ; 66 générations en 1 000 unités contre 268 à 270.

**Conclusion** : le croisement temporel ne craque pas bench_5 dans ce budget, mais c'est le meilleur des trois en fin de budget. Pistes pour le départ lent : un croisement temporel moins coûteux par enfant (raccord propre des quarts, ou moins de croisements par génération), ou plus de budget.

## 2026-12-02 — Étape 10i : série du témoin cut_break sur bench_4 (Pascal et Claude)

**Série** (serveur, commit `c875bd1`, rapport `experiments/analysis/bench4_temoin_coupe_cassante.md`) : `bench4_temoin_coupe_cassante`, 21 graines, 400 unités, réglages de `bench4_croisement_temporel` sauf le croisement (`cut_break`, `break_count` = 1) ; 18 minutes par exécution (médiane).

**Résultats**
- Calibration tenue : un enfant du témoin libère 18 variables (temporel : 19,6), coûte 0,76 unité (1,05), et 83 % sont réparés (78 %).
- Mais le témoin = la mutation seule : médiane 12 à 400 unités, comme la série sans croisement (p = 0,99), 6 graines à l'optimum. `temporal_cut` le bat nettement (10, 16 graines à l'optimum ; p = 0,00043 à 200 unités, 0,019 à 400).
- Explication : après la recherche locale, l'enfant du témoin est revenu presque à son parent (distance 0,026) ; l'enfant temporel reste dans une région nouvelle (0,117).

**Conclusion** : le gain du croisement temporel vient de la recombinaison et du grand sous-problème réunis. Le grand sous-problème seul reconstruit le parent (témoin = mutation) ; la recombinaison seule, avec un sous-problème de mutant, ne se répare pas (interpolation = croisement uniforme). Forme finale de la thèse du rapport : un croisement utile apporte l'information d'un autre parent et donne à la recherche locale un sous-problème à la mesure de la jonction.

## 2026-12-02 — Étape 10i : croisement temporel à raccord propre (Pascal et Claude)

**But** (demande de Pascal) : attaquer le départ lent de `temporal_cut`, dont chaque enfant coûte cher en réparation, pour tenter de craquer bench_5.

**Implantation** (`src/ga/operators.py`, branche `etape-10i-croisement-raccord-propre`)
- Paramètre `junction` de `TemporalCutCrossover` : `free` (défaut, le raccord d'avant) ou `clean`. Nouvelle classe de constantes `JunctionModes`, nouveau message `INVALID_JUNCTION`.
- Raccord propre : si le quart du raccord libre est structurellement infaisable, on cherche parmi tous les découpages (suites croissantes de numéros de segment, une par jalon) celui dont le quart est faisable et qui change de parent le moins de jalons. À égalité, le premier dans l'ordre lexicographique. Le quart entier d'un parent est un découpage : si les parents sont faisables, il en existe toujours un. Sinon, le raccord libre est gardé. Fonctionne avec une ou deux coupes ; pas d'aléa de plus.
- Refonte de `cut_shift` en `free_segments`, `shift_from_segments` et `closest_feasible_shift`. Raccord libre vérifié identique à main : 600 paires sur bench_3 à bench_5, une et deux coupes.

**Mesures**
- Parents aléatoires : 100 % des enfants structurellement faisables (bench_3 à bench_5, une et deux coupes) ; enfant à 0,08 à 0,12 de son parent le plus proche.
- Essai au Mac (bench_3, graine 0, 60 unités) : 26 générations (3 à 5 avec le raccord libre), coût 17. Un enfant libère 14 variables et coûte 0,15 unité, presque comme un mutant (11 variables, 0,11 unité). 62 % faisables avant la recherche locale, 76 % après.

**Prédiction** (avant la série) : d'après le témoin `cut_break` (le grand sous-problème seul = la mutation) et l'interpolation (les enfants faisables reçoivent un sous-problème de mutant), le raccord propre devrait démarrer plus vite mais perdre l'essentiel de l'avantage du croisement temporel.

**Tests** (écrits par Claude, 7 de plus dans `tests/test_temporal_crossover.py`, 35 au total) : enfants faisables sur bench_3 à bench_5, une et deux coupes ; raccord libre faisable gardé ; raccord libre infaisable remplacé par un découpage faisable, sans découpage faisable plus proche (recherche exhaustive) ; parents sans découpage faisable → raccord libre ; mêmes tirages que le raccord libre ; fabrique du catalogue avec `junction` ; `junction` inconnu rejeté. Suite complète verte (1 134 tests).

## 2026-12-02 — Étape 10i : séries du croisement temporel à raccord propre (Pascal et Claude)

**Séries** (serveur, commit `b8ffeb3`, deux conteneurs en même temps, environ une heure) : `bench4_croisement_raccord_propre` (21 graines, 400 unités) et `bench5_croisement_raccord_propre_1000` (7 graines, 1 000 unités). Réglages des séries à raccord libre, sauf `junction` = `clean`. Rapport : `experiments/analysis/croisement_raccord_propre.md`.

**Résultats**
- Les enfants sont bon marché : 13 variables libérées et 0,08 unité par enfant sur bench_4 (19,8 et 1,06 avec le raccord libre) ; 272 générations en 400 unités au lieu de 51.
- Départ plus rapide : bench_4, 15 contre 18 à 100 unités (p = 0,041) ; bench_5, 277 contre 285 à 200 unités (7 graines sur 7, p = 0,016).
- Mais l'avantage du croisement temporel disparaît. bench_4 : médiane 12 à 400 unités, comme la mutation seule (p = 0,69) et le témoin `cut_break` (p = 0,71), derrière le raccord libre (10, 14 graines perdues sur 21, p = 0,005) ; 5 graines à l'optimum contre 16. bench_5 : 272 à 1 000 unités, comme `uniform_gene` (273), derrière le raccord libre (270, 5 graines sur 7, p = 0,25) ; meilleure graine 270, bench_5 n'est pas craqué.
- Les enfants restent plus près de leurs parents après la recherche locale (0,087 contre 0,117 sur bench_4) et sont moins souvent réparés (62 % contre 78 %).

**Interprétation** : la prédiction est confirmée. La réparation coûteuse du raccord libre est le mécanisme du gain. Le grand sous-problème autour de la coupe laisse la recherche locale raccorder les deux moitiés de journée en tenant compte de la couverture. Le raccord propre choisit le découpage faisable le plus proche, sans regarder la couverture, puis ne laisse qu'un sous-problème de mutant. La thèse du rapport a maintenant ses deux contre-exemples : sans recombinaison (témoin `cut_break`) et sans grand sous-problème (raccord propre, interpolation), le croisement ne fait pas mieux que la mutation ou le croisement uniforme.

**Suites possibles, non décidées** : passer du raccord propre au raccord libre en cours d'exécution ; garder le raccord libre avec moins de croisements par génération.

**Données** : 28 résultats dans `experiments/results/2026-12-02/` (sha256 vérifiés contre le serveur) ; les deux journaux séparés des conteneurs sont fusionnés dans l'EXPLOG.

## 2026-12-02 — Étape 10i : croisement par extrapolation du consensus et mélange de croisements (Pascal et Claude)

**Origine** : après les séries du raccord propre, Pascal tire la leçon que les croisements ne doivent pas être « disciplinés » : ils doivent apporter de la diversité en gardant des éléments favorables des parents, et produire des enfants réparables, pas faisables. Il propose un croisement par extrapolation, d'après le papier de Sakuma et Kobayashi (« Extrapolation-Directed Crossover for Job-shop Scheduling Problems: Complementary Combination with JOX », GECCO 2000).

**Lecture du papier**
- Définitions par les distances seules : pour deux parents à distance `d`, un enfant à au plus `d` de chacun est dans la zone d'interpolation, sinon dans la zone d'extrapolation. Plus de 99 % des enfants de JOX sont dans la zone d'interpolation, et la population converge ; une mutation aléatoire explore trop large en fin de recherche.
- EDX n'est pas une extrapolation arithmétique : c'est une recherche locale stochastique qui part du parent A et choisit, avec la probabilité `p_ex` (0,66 à 0,75 au mieux, 1 est moins bon), un voisin qui s'éloigne du parent B ; acceptation de Metropolis. EDX est appliqué à 10 à 25 % des paires, JOX au reste. Sur abz5, l'optimum est trouvé dans 24 essais sur 30, contre 4 avec JOX et une mutation.

**Transposition retenue** (option (a), décision de Pascal) : le guidage par le coût est celui de notre recherche locale. Le croisement ne modifie pas les génomes ; il dit à la recherche locale où chercher : dans le **consensus** des parents alignés (les variables où ils s'accordent), ce que la population a figé et qu'aucune interpolation n'explorera. La recherche locale doit changer au moins une de ces variables : dans le consensus, s'éloigner de A, c'est s'éloigner de B.

**Implantation** (branche `etape-10i-croisement-consensus`)
- `FocusedChild` (`src/ga/operators.py`) : un enfant avec le nom de son opérateur et un voisinage imposé facultatif. `Crossover.recombine_focused`, appelé par le moteur ; par défaut, les enfants de `recombine` avec le même aléa, sans voisinage imposé : les croisements existants et les trajectoires des séries passées ne changent pas.
- Moteur : un enfant avec voisinage imposé passe par `LocalSolver.improve_focused` ; les événements portent l'opérateur de chaque enfant (`ImprovedChild.operator`).
- `LocalSolver.improve_focused` (par défaut `FocusNotSupportedError`) ; `MiniZincLocalSolver` : libère le voisinage imposé et les employés structurellement infaisables (D11), ajoute la contrainte `x1 != v1 \/ x2 != v2 \/ …` sur les variables du voisinage, toujours avec le modèle assoupli et sans borne de coût (l'entrée n'est plus une solution du sous-problème ; comme Metropolis, l'enfant peut coûter plus cher).
- `ConsensusCrossover` (`consensus`, paramètre `target_variables`, défaut 16 comme les fenêtres de réparation) : fenêtre centrée sur une variable du consensus tirée au hasard, élargie tant qu'elle libère au plus `target_variables` variables du consensus. Enfants : copies exactes des deux parents (le second, aligné), avec le même voisinage imposé.
- `MixedCrossover` (`mixed`, paramètre `crossovers` : liste de `{"name", "parameters", "weight"}`) : tire un croisement selon les poids, pour mélanger le consensus au croisement temporel comme EDX à JOX. Les enfants portent le nom du croisement tiré.

**Essai au Mac** (bench_4, graine 0, 60 unités, mélange `temporal_cut` 0,75 / `consensus` 0,25) : 6 générations, coût 27. Les enfants du consensus partent de leur parent (distance 0) et finissent à 0,087 après la recherche locale ; les enfants temporels, à 0,209.

**Reproductibilité** : l'essai du raccord propre (bench_3, 60 unités), refait après le changement du moteur, redonne exactement la même trajectoire (26 générations, coût 17, mêmes propagations, mêmes minima par génération).

**Tests** (écrits par Claude) : 30 dans `tests/test_consensus_crossover.py` (consensus, fenêtre la plus grande dans la cible, enfants copiés avec le même voisinage, seul aléa, absence de consensus, `recombine_focused` par défaut, mélange pondéré, erreurs, catalogue) ; 11 dans `tests/test_focused_search.py` (contrainte « au moins un changement », `improve_focused` avec un adaptateur scénarisé et avec CP-SAT, branchement dans le moteur, opérateur par enfant dans les événements) ; `tests/test_catalog.py` étendu. Suite complète : 1 176 tests verts.

## 2026-12-03 — Étape 10i : série du croisement par consensus (Pascal et Claude)

**Série** : `bench4_croisement_consensus` (serveur, commit `c010bc5`, 21 graines, 400 unités), mélange `temporal_cut` 0,75 / `consensus` 0,25, réglages de `bench4_croisement_temporel` sauf le croisement.

**Résultats** (rapport `experiments/analysis/croisement_consensus.md`)
- Les enfants du consensus sont 23 % des enfants de croisement. Ils finissent à 0,047 de leur parent ; un sur quatre seulement fait mieux que son parent, mais la sélection en garde la moitié. Croisements moins chers en moyenne (0,72 unité par appel contre 1,06), donc plus de générations (70 contre 51).
- Départ plus rapide : médiane 13 contre 18 à 100 unités (15 graines gagnées sur 21, p = 0,024).
- Optimum atteint un peu plus tard entre 150 et 300 unités (par exemple 9 graines contre 12 à 200 unités), même fin : 17 graines à l'optimum contre 16 à 400 unités (p = 0,77). Contre la mutation seule à 400 unités : p = 0,003, comme le croisement temporel seul.

**Interprétation** : sur bench_4, le consensus ne reproduit pas l'effet d'EDX sur abz5. Ses enfants sont des mutants guidés, avec un petit sous-problème : ils accélèrent le début mais n'aident pas à finir. La thèse du rapport tient (le grand sous-problème autour de la coupe fait le gain). Le mélange ne nuit pas à la fin et pourrait valoir la peine là où le départ compte (bench_5).

**Données** : 21 résultats dans `experiments/results/2026-12-03/`, entrées dans l'EXPLOG.

## 2026-12-03 — Étape 10i : séries complémentaires du croisement par consensus, fin des expériences (Pascal et Claude)

**Séries** (serveur, en parallèle, branche `etape-10i-serie-consensus-bench5`) : `bench4_croisement_consensus_moitie` (21 graines, 400 unités, mélange `temporal_cut` 0,5 / `consensus` 0,5, demande de Pascal : « voir si en brassant plus les choses ça pourrait avoir un effet positif ») et `bench5_croisement_consensus_1000` (7 graines, 1 000 unités, mélange 0,75 / 0,25). Les configurations bench_4 ont été ajoutées par un second commit sur la même branche, pendant que bench_5 tournait : la provenance de chaque exécution est lue avant son démarrage, et le commit n'ajoutait que des configurations.

**Résultats** (rapport `experiments/analysis/croisement_consensus.md`)
- bench_4, 0,5 / 0,5 : 93 générations contre 51, mais l'optimum arrive plus tard. Graines à l'optimum à 400 unités : 13, contre 16 (temporel) et 17 (0,75 / 0,25) ; à 200 unités : 6, contre 12 et 9. Aucune différence significative graine par graine (p = 0,14 à 200 unités, 0,74 à 400), mais l'ordre est net.
- bench_5, 0,75 / 0,25 : médiane 270 comme le temporel à 1 000 unités (p = 0,88) ; départ un peu meilleur (303 contre 317 à 100 unités, p = 0,23).

**Conclusion** : le consensus n'améliore la recherche ni sur bench_4 ni sur bench_5. C'est le troisième contre-exemple de la thèse, après le raccord propre et l'interpolation.

**Décision de Pascal** : fin des expériences. Le temps manque et l'examen final approche. La suite est la présentation des meilleurs résultats, sous l'angle de l'effort solveur réduit pour atteindre un coût donné.

**Données** : 28 résultats dans `experiments/results/2026-12-03/` (21 + 7), entrées dans l'EXPLOG (journaux des deux conteneurs).

## 2026-12-03 — Rapport : description du modèle et des stratégies (Pascal et Claude)

**Modèle** (`rapport/description_modele.tex`, construit avec Pascal) : une table de notation en sections (paramètres structurels $N_e$, $N_a$, $N_p$, $p_{\min}$, $p_{\max}$ ; ensembles $E$, $A$, $P$, $P_u$ ; paramètres vectoriels $d$, $c^{+}$, $c^{-}$ en notation exponentielle ; variables de décision $t$, $\alpha$, $\ell$ de l'encodage par blocs ; expression dérivée $n$), une table des contraintes $\chi_1$ à $\chi_7$ (jalons, étendue, plage utile, couverture dure du modèle de référence) et la fonction de coût $Z$. Pascal justifiera dans le texte le choix du modèle assoupli pour l'algorithme mémétique.

**Stratégies** (`rapport/description_strategies.tex`) : la configuration de `bench4_croisement_temporel` (meilleur résultat sur bench_4 : 16 graines sur 21 à l'optimum à 400 unités) et un pseudocode par composant, relu contre le code : boucle mémétique (`engine.py`), initialisation et redémarrage, tournoi et sélection (μ+λ) sans doublons, alignement hongrois et croisement temporel à raccord libre, mutation `shift_start`, recherche locale CP-SAT avec borne de coût, choix adaptatif ALNS (portefeuilles, plancher, réaction, mémoire 0,9) et voisinages (fenêtres, fenêtres ciblées, employés entiers).

Pas encore compilé : LaTeX n'est pas installé sur le Mac de Pascal.

## 2026-12-04 — Étape 10i : résultat principal, stratégie retenue contre CP-SAT monothread (Pascal et Claude)

**Séries** (serveur, commit `d5b4475`, en parallèle) : `bench1/2/3_croisement_temporel` (21 graines chacune, 400 unités, configuration de `bench4_croisement_temporel` appliquée telle quelle) et `cpsat_monothread_paliers` : le témoin CP-SAT portefeuille déterministe à un thread (`interleave_search`), modèle de référence, 3 graines, paliers de 1 à 400 unités (1 000 sur bench_5). Puis, au commit `1d4327b`, des paliers fins (0,05, 0,1, 0,2 et 0,5 unité) sur bench_1 et bench_2, où le mémétique atteint l'optimum en moins d'une unité.

**Analyse** (`experiments/analysis/analyze_resultats_principaux.py`) : pour chaque instance, le meilleur coût du mémétique toutes graines confondues, et l'effort de première atteinte (temps déterministe cumulé, population initiale comprise). L'effort du témoin est encadré par le premier palier qui atteint ce coût. Le script vérifie que le coût du témoin ne remonte jamais d'un palier au suivant. bench_4 : `bench4_croisement_temporel` ; bench_5 : `bench5_croisement_temporel_1000` (7 graines).

**Résultats** (effort médian, en unités de temps déterministe)

| Instance | Meilleur coût (optimum) | Graines | Mémétique | CP-SAT monothread |
|---|---|---:|---:|---:|
| bench_1 | 94 (94) | 21/21 | 0,39 | ≤ 0,05 (optimum prouvé) |
| bench_2 | 38 (38) | 21/21 | 1,9 | ≤ 0,5 |
| bench_3 | 16 (16) | 13/21 | 194 | ≤ 400 (une graine ≤ 10) |
| bench_4 | 10 (10) | 16/21 | 156 | ≤ 10 |
| bench_5 | 268 (267) | 1/7 | 910 | 1 graine sur 3 (400 à 1 000), 269 pour les autres |

**Conclusion** : face à CP-SAT avec son portefeuille, même limité à un thread, le mémétique ne réduit pas l'effort du solveur sur ces instances. À budget égal, le témoin garde l'avantage partout (bench_5 : 272 à 275 à 100 unités, contre 317 pour le mémétique médian). La population initiale coûte à elle seule 2 à 20 unités. Le « 30 fois moins d'effort » sur bench_2 du brouillon venait de la comparaison avec CP-SAT 8 threads, preuve comprise ; le brouillon de `rapport/results.tex` est remplacé.

**Tests** (écrits par Claude) : 16 dans `tests/test_analyze_resultats_principaux.py`. Suite complète : 1 192 tests verts.

**Données** : 225 résultats dans `experiments/results/2026-12-04/` (63 + 138 + 24), entrées dans l'EXPLOG. Les doublons du serveur sont mis de côté dans `~/pascal/sauvegarde_doublons_20261204/` (sommes de contrôle identiques).

## 2026-12-04 — Étape 10i : croisement temporel sans appariement des employés (Pascal et Claude)

**Demande de Pascal** : essayer une série avec un croisement temporel sans appariement des employés. On mesure ainsi ce que l'appariement hongrois apporte au meilleur croisement.

**Implantation** : paramètre `align` de `TemporalCutCrossover` (`OperatorDefaults.TEMPORAL_ALIGN = True`, donc les séries passées ne changent pas), transmis par le catalogue. Avec `align = false`, le second parent n'est pas réordonné : l'employé `i` d'un enfant prend le début du quart de l'employé `i` d'un parent et la fin de celui de l'employé `i` de l'autre. Les coupes sont tirées de la même façon. Une valeur qui n'est pas un booléen (par exemple `"false"` dans un JSON) lève `InvalidOperatorParameterError`.

**Mesure sur parents aléatoires** (500 paires, 1 000 enfants par instance)

| Instance | Enfants faisables, avec / sans | Quarts cassés par enfant, avec / sans |
|---|---|---|
| bench_3 | 24 % / 12 % | 1,62 / 2,48 |
| bench_4 | 20 % / 8 % | 1,92 / 3,21 |
| bench_5 | 22 % / 9 % | 1,97 / 3,29 |

Sans appariement, la recherche locale reçoit un plus grand sous-problème, mais l'enfant hérite moins de ses parents. Selon la thèse du rapport (compromis entre la distance aux parents et la réparabilité), c'est un test direct : si le gain du croisement temporel ne venait que de la taille du sous-problème, ce témoin ferait au moins aussi bien.

**Note** : l'appariement hongrois n'est pas idempotent. En cas d'égalité de coût, réapparier un parent déjà apparié peut encore permuter des employés. Un test qui le supposait a été retiré.

**Essai au Mac** (bench_4, graine 0, 40 unités) : la configuration se charge et tourne (coût 16 en 2 générations).

**Série** : `bench4_croisement_sans_appariement`, 21 graines, 400 unités, plafond 600 générations, réglages de `bench4_croisement_temporel` sauf `align`.

**Tests** (écrits par Claude) : 8 dans `tests/test_temporal_crossover.py` (enfants coupés dans l'ordre des génomes, différents du croisement apparié, copies permutées non réassemblées, mêmes tirages, deux coupes, défaut, catalogue, valeur non booléenne). Suite complète : 1 200 tests verts.

## 2026-12-04 — Étape 10i : série du croisement temporel sans appariement (Pascal et Claude)

**Série** : `bench4_croisement_sans_appariement` (serveur, commit `ba5d7ba`, 21 graines, 400 unités), réglages de `bench4_croisement_temporel` sauf `align = false`.

**Résultats** (rapport `experiments/analysis/bench4_croisement_sans_appariement.md`)
- **Départ nettement plus rapide** : médiane 14 contre 32 à 50 unités (p = 0,027), et 11 contre 18 à 100 unités (p = 0,014). Graines à l'optimum à 100 unités : 6 contre 2.
- Fin : 19 graines à l'optimum contre 16 à 400 unités (5 graines gagnées, 2 perdues ; p = 0,45). Le pire coût final passe de 17 à 12.
- Les enfants coûtent plus cher (23 générations contre 51 dans le même budget ; 2,06 unités par appel sur employés entiers, contre 1,21). Ils sont plus loin de leurs parents (0,118 contre 0,061 avant la recherche locale), moins souvent faisables avant (27 % contre 47 %), aussi souvent après (81 % contre 78 %), plus souvent améliorés (76 % contre 62 %), et aussi souvent gardés (48 % contre 49 %).

**Interprétation** : avec appariement, quand la population converge, plus de la moitié des enfants (57 %) sont à moins de 0,05 de leur parent le plus proche, contre 37 % sans. L'appariement fabrique des quasi-copies dont la réparation est perdue. Le gain du croisement temporel vient du grand sous-problème autour de la coupe, pas de l'héritage de quarts appariés : tant que la recherche locale répare, s'éloigner davantage des parents paie. La thèse (compromis distance / réparabilité) tient, avec un point d'équilibre plus loin des parents. Face au témoin CP-SAT monothread, l'effort reste bien plus élevé (153 unités médianes pour l'optimum, contre ≤ 10).

**Données** : 21 résultats dans `experiments/results/2026-12-04/`, entrées dans l'EXPLOG.

## 2026-12-04 — Étape 10i : interdiction de l'inceste, sélecteur de couples distants (Pascal et Claude)

**Demande de Pascal** : ne pas croiser deux parents trop proches, qui donneraient une quasi-copie. **Règle pédagogique suspendue** (Pascal, 2026-12-04, contraintes de temps pour le rapport) : code et tests écrits par Claude.

**Implantation** (branche `etape-10i-parents-distants`)
- `DistantPairSelector` (`src/memetic/pairing.py`, nom `distant_pairs`) enveloppe le tournoi. Pour chaque couple, le premier parent vient du tournoi ; le second aussi, un candidat à la fois, jusqu'à ce que sa distance au premier atteigne `min_distance` (0,10 par défaut), au plus `max_tries` fois (10) ; sinon, repli sur le candidat le plus éloigné (le premier tiré à égalité). Avec `min_distance = 0`, les parents sont exactement ceux du tournoi.
- Distance avec appariement des employés (`schedule_distance`) ou sans (`employeewise_distance`, employé `i` contre employé `i`), selon `align` : elle doit suivre celui du croisement.
- Le sélecteur est aussi un collecteur abonné au hub, comme l'ALNS : un enregistrement `parent_pairing` par génération (couples, tirages refusés, replis, somme des distances retenues), gardé dans le fichier de résultats.
- Module hors de `src/ga/selection.py` : il dépend de l'observabilité, dont `src/ga` ne dépend pas.
- Le sélecteur de parents devient un rôle du catalogue (`parent_selector`) : `tournament` par défaut (taille prise dans `settings.tournament_size`, via `BuildContext.tournament_size`), `distant_pairs`. L'assemblage le crée par le catalogue. Les configurations existantes ne changent pas ; les fichiers de résultats et l'EXPLOG mentionnent désormais le rôle `parent_selector`.
- Contrat documenté dans `ParentSelector` : le moteur groupe les parents dans l'ordre, `parent_count` par croisement. C'était déjà le comportement du moteur ; le sélecteur en dépend (à signaler à l'équipe : interface commune).

**Tests** (écrits par Claude) : 36 dans `tests/test_pairing.py` (distance sans appariement, paramètres, choix du second parent avec un sélecteur scripté, seuil atteint exactement, repli et égalité, nombre de tirages, couples consécutifs, compte impair, équivalence au tournoi à seuil nul, reproductibilité, appariement, enregistrements, catalogue, deux exécutions réelles sur bench_1). Vérifiés par mutation : sept fautes introduites dans l'implantation, chacune détectée. `test_catalog` mis à jour (`to_json` contient le nouveau rôle). Suite complète : 1 236 tests, un échec **préexistant** sur `main` (`test_adaptive.TestAdaptiveEndToEnd.test_two_runs_with_the_same_seed_are_identical`, poids de l'ALNS légèrement différents d'une exécution à l'autre au Mac), sans lien avec cette branche.

**Essais au Mac** (bench_4, graine 0, `align = false`, `min_distance` = 0,10)
- 40 unités : la configuration se charge et tourne ; distance moyenne des couples 0,67.
- 200 unités : optimum 10 à la génération 9 ; distance moyenne des couples entre 0,59 et 0,75 à chaque génération ; 7 tirages refusés en tout, aucun repli. **Sans appariement, deux horaires sont presque toujours à plus de 0,5 l'un de l'autre** : un seuil de 0,10 n'écarte que les clones (le même individu tiré deux fois, ou deux copies).
- Dans `bench4_croisement_sans_appariement` (distance **avec** appariement, `offspring_distances`), les enfants à moins de 0,05 de leur parent le plus proche (37 %) ont des parents à 0,18 en moyenne, contre 0,34 à 0,48 pour les autres classes. Ils sont aussi souvent gardés (49 %) que les autres.
- **Décision de Pascal** : deux séries de 21 graines à 400 unités, seuil 0,10 : `bench4_parents_distants` (`align = false`, surtout anti-clones) et `bench4_parents_distants_apparies` (`align = true`). Configurations dans `experiments/config/`.

## 2026-12-04 — Étape 10i : séries de l'interdiction de l'inceste (Pascal et Claude)

**Séries** (serveur, commit `fb77787`, en parallèle, 11 processus chacune) : `bench4_parents_distants` (distance des parents sans appariement) et `bench4_parents_distants_apparies` (distance appariée). 21 graines, 400 unités, réglages de `bench4_croisement_sans_appariement` plus `distant_pairs` (`min_distance` 0,10).

**Résultats** (rapport `experiments/analysis/bench4_parents_distants.md`)
- **21 graines sur 21 à l'optimum** à 400 unités dans les deux séries, contre 19 pour la base (`bench4_croisement_sans_appariement`) et 16 avec appariement (`bench4_croisement_temporel`). Les deux graines gagnées (13 et 15) étaient bloquées à 12 ; aucune n'est perdue (p = 0,5).
- Effort médian pour l'optimum : 129 unités contre 152. Sur les 19 graines communes, pas de différence (p = 0,94). Coût à 150 unités : médiane 10 contre 11 (p = 0,066).
- Le sélecteur refuse peu : 0,19 tirage par couple (0,24 avec distance appariée), et presque aucun repli (0 % et 0,1 %). Les deux distances donnent presque les mêmes séries : 8 graines ont la même trajectoire.
- Enfants : plus loin de leurs parents (0,158 contre 0,118), faisables avant la recherche locale à 7 % contre 27 %, aussi souvent réparés (80 %), plus souvent améliorés (93 % contre 76 %). 18 générations contre 23.

**Interprétation** : le seuil de 0,10 n'écarte presque que les couples d'un individu avec lui-même. Le tournoi tire avec remise, et la population n'a pas de doublons. Ces couples donnaient deux copies exactes du parent. Une fois retirés, tous les enfants sont de vrais croisements. Ce gain va dans le même sens que l'abandon de l'appariement, sans être significatif à lui seul. À eux deux, ces changements font passer la configuration retenue de 16 à 21 graines sur 21 à l'optimum. Face au témoin CP-SAT monothread, l'effort reste bien plus élevé (environ 130 unités contre 10 au plus).

**Données** : 42 résultats dans `experiments/results/2026-12-04/`, entrées dans l'EXPLOG.

## 2026-12-04 — Étape 10i : croisement LOX transposé aux employés (Pascal et Claude)

**Demande de Pascal** : essayer le croisement LOX (*linear order crossover*, Falkenauer et Bouffouix, 1991). LOX est fait pour les permutations : un segment du premier parent reste en place, et le reste vient du second parent, dans son ordre, en sautant les éléments déjà présents. Quatre transpositions ont été proposées : sur les employés, sur le temps, sur les activités d'un quart, ou par un encodage en permutation. Pascal a choisi celle **sur les employés**.

**Implantation** : `LinearOrderCrossover` (`linear_order`). Un quart du second parent est « déjà présent » s'il est apparié (algorithme hongrois) à un quart du segment. Le segment `[c1, c2)` est tiré uniformément parmi les segments non vides, sauf le génome entier. Le second enfant inverse les rôles des parents sur le même segment.

**Équivalence signalée à Pascal avant la série** : l'appariement est une bijection, donc chaque enfant prend exactement un quart de chaque paire appariée. À la position des employés près, sans effet sur l'horaire (D3), c'est `aligned_uniform` avec pour masque les employés du segment. Seule la loi du masque diffère : un segment contigu dans l'ordre, arbitraire, du premier parent. Pascal a demandé une courte série pour voir.

**Série** : `bench4_croisement_lox`, 7 graines (0 à 6), 400 unités, réglages de `bench4_croisement_temporel` sauf le croisement.

**Tests** (écrits par Claude) : 17 dans `tests/test_linear_order_crossover.py`. Ils couvrent la règle de remplissage sur des gènes symboliques, le tirage du segment, la règle sur parents aléatoires, le même multiensemble de quarts que le croisement uniforme apparié de même masque, les enfants « entre » leurs parents, les copies permutées, le contrat et le catalogue. `test_catalog` est mis à jour. Suite complète : 1 253 tests verts.

## 2026-12-04 — Étape 10i : série courte du croisement LOX (Pascal et Claude)

**Série** : `bench4_croisement_lox` (serveur, commit `25904e3`, 7 graines, 400 unités), réglages de `bench4_croisement_temporel` sauf le croisement.

**Résultats** (rapport `experiments/analysis/bench4_croisement_lox.md`, graines 0 à 6)
- Médiane 14 à 400 unités, une graine sur 7 à l'optimum. Les autres séries, sur les mêmes graines : `aligned_uniform` 15 (0 graine sur 7), sans croisement 12 (1 sur 7), `uniform_gene` 14 (1 sur 7), croisement temporel 10 (5 sur 7).
- Graine par graine, contre `aligned_uniform` : mieux sur 4 graines, moins bien sur 3 (p = 0,48). Contre la série sans croisement : mieux sur 2, moins bien sur 5 (p = 0,48).
- Ses enfants ressemblent à ceux d'`aligned_uniform` : 20 % faisables avant la recherche locale, 37 % après, 39 % gardés.

**Interprétation** : prédiction confirmée. LOX sur les employés est un croisement uniforme apparié à masque contigu, et il en a les résultats. Il s'ajoute aux contre-exemples de la thèse : un croisement qui mélange des quarts entiers disperse les défauts de couverture, et ne donne pas à la recherche locale le sous-problème localisé du croisement temporel.

**Données** : 7 résultats dans `experiments/results/2026-12-04/`, entrées dans l'EXPLOG.

## 2026-12-05 — Étape 10i : croisement temporel à coupe guidée par le coût (Pascal et Claude)

**Demande de Pascal** : des idées de croisements qui pourraient battre `temporal_cut`. Parmi les propositions de Claude, Pascal a retenu la coupe guidée par le coût. La variante à deux coupes, aussi proposée, avait déjà été essayée sur bench_5 le 2026-12-02, sans gain (`bench5_croisement_temporel.md`).

**Idée** : réunir les deux résultats positifs de l'étape. `greedy_coverage` montrait que l'information de coût élargit le rayon de réparation ; `temporal_cut` montrait qu'il faut une jonction localisée. Le guidage choisit **où** l'on coupe, pas **combien** on casse : le raccord reste libre, puisque le raccord propre perdait.

**Implantation** : `GuidedCutCrossover` (`guided_cut`), sous-classe de `TemporalCutCrossover` à une coupe. Score d'une coupe `t` pour l'enfant « début de A, fin de B » : coût des périodes de A avant `t` plus coût des périodes de B à partir de `t` (`CostEvaluator.period_costs`, pénalités de couverture comprises). Chaque enfant a sa propre coupe : avec une coupe commune, le second enfant serait le pire des deux. La coupe est tirée parmi les `candidate_count` (4 par défaut) meilleures.

**Correctif avant la série** : départager les égalités par la plus petite période poussait la coupe vers le début de la journée, donc vers des quasi-copies d'un parent. Or les parents réparés coûtent peu, et beaucoup de coupes sont à égalité. Toutes les coupes à égalité avec la dernière retenue entrent donc dans le tirage.

**Contrôle hors ligne** (300 couples) :
- sur parents aléatoires, dominés par les pénalités de 10⁶, 42 % de quasi-copies (à moins de 0,05 d'un parent) contre 18 % pour `temporal_cut` ;
- sur 33 meilleurs horaires faisables de séries passées sur bench_4, 18 % contre 12 %, avec 6 coupes candidates en médiane.

Risque connu : quand un parent domine sur toute la journée, la coupe va vers un bord. Les parents distants (`distant_pairs`) limitent ce risque dans les séries.

**Séries** : `bench4_coupe_guidee` (7 graines, 400 unités) contre `bench4_parents_distants` ; `bench5_coupe_guidee_1000` et sa base `bench5_parents_distants_1000` (7 graines, 1 000 unités).

**Tests** (écrits par Claude) : 25 dans `tests/test_guided_cut_crossover.py` (score d'une coupe sur des coûts construits, égalités gardées, tirage, enfants égaux aux coupes temporelles à leur propre coupe, variante appariée, contrat, catalogue) ; `test_catalog` mis à jour.

## 2026-12-05 — Étape 10i : croisement en un point classique sur la suite de blocs (Pascal et Claude)

**Demande de Pascal** : un croisement en un point de manuel, sur le génome vu comme une suite de blocs. Par exemple, avec 2 employés : `t1, a11, a12, a13, a14, t2, a21, a22, a23, a24`.

**Implantation** : `OnePointBlockCrossover` (`one_point`), sans appariement. La coupe `k` est tirée uniformément dans `[1, 5E − 1]`, pour que chaque parent donne au moins une position. Le premier enfant prend les `k` premières positions du premier parent et le reste du second ; le second enfant fait l'inverse.

**Analyse avant la série** :
- Les employés avant le gène coupé viennent en entier d'un parent, et ceux d'après en entier de l'autre. C'est `uniform_gene` avec un masque « préfixe des employés », et l'ordre des employés est arbitraire (D3).
- Le gène coupé est hybride : les durées sont relatives au début, donc les blocs de l'autre parent sont décalés dans le temps. Ce quart peut être infaisable, et il est alors libéré (D11).
- C'est le croisement en un point de la linéarisation « employé d'abord ». `temporal_cut` est celui de la linéarisation « temps d'abord ». Le coût lie les employés d'une même période : la prédiction est donc un comportement de croisement uniforme.

**Série** : `bench4_croisement_un_point`, 7 graines, 400 unités, réglages de `bench4_croisement_temporel` sauf le croisement. Prédiction : médiane d'environ 14, au plus 1 graine sur 7 à l'optimum.

**Tests** (écrits par Claude) : 16 dans `tests/test_one_point_crossover.py` (suite de blocs et son inverse, tirage de la coupe, coupe dans un gène et entre deux gènes sur des parents construits, règle sur parents aléatoires, au plus un gène hybride, contrat, catalogue) ; `test_catalog` mis à jour.

## 2026-12-05 — Étape 10i : témoin « GA seul » (Pascal et Claude)

**Demande de Pascal** : aucune expérience ne montre ce que l'algorithme génétique fait sans l'aide du solveur. Idéalement, on voudrait montrer que le coût total minimum et moyen finit par s'approcher de l'optimum.

**Implantation** :
- `IdentityLocalSolver` : rend l'horaire reçu tel quel, avec l'issue `NO_SOLUTION`, rien de libéré et des statistiques vides.
- Réglage `local_search` d'`AssemblySettings` (vrai par défaut). Faux, il remplace `MiniZincLocalSolver` par le solveur identité, et l'initialiseur ne reçoit aucun solveur, même si `initial_local_search` est vrai.
- Le reste du moteur ne change pas. Les individus infaisables sont évalués avec les pénalités de 10⁶ par violation, et la sélection fait tout le travail. Le collecteur d'effort compte les appels, soit les individus évalués ; le temps déterministe reste « non rapporté ».

**Pilote** (graine 0, population 100, NR = 50, NM = 50, sur le Mac) :
- La vitesse : 3 000 générations en 1,5 à 3 minutes sans collecteurs ; 145 ms par génération sur bench_4 avec les collecteurs du pilote d'expériences.
- Sans restart, la population converge vite : sur bench_4, `uniform_gene` reste à 14 violations après 2 000 générations, `temporal_cut` à 5.
- Avec un restart après 100 générations sans amélioration, en 3 000 générations : bench_1 atteint l'optimum (94), bench_2 39 (optimum 38). bench_4 reste infaisable : une violation structurelle et une couverture de 65 avec `temporal_cut`, 2 à 4 violations avec `uniform_gene`. La mutation `activity` aide un peu `uniform_gene` (2 violations au lieu de 4) ; on garde `shift_start`, celle du mémétique.

**Séries** : 2 croisements (`uniform_gene`, qui ne casse aucun quart, et `temporal_cut` sans appariement, celui du mémétique retenu) × 5 instances × 7 graines, 3 000 générations, restart après 100 générations sans amélioration.

**Limite** : le GA seul ne dépense aucun temps déterministe ; il n'y a donc pas d'axe d'effort commun avec le mémétique. Le témoin montre où le GA seul plafonne, en générations et en individus évalués, pas une comparaison à effort égal.

**Taille des résultats** : environ 1 Mo par 1 000 générations (surtout `cost_statistics` et l'effort par génération), soit environ 3 Mo par exécution et 200 Mo pour les 70.

**Tests** (écrits par Claude) : 11 dans `tests/test_identity_local_solver.py` (solveur identité, réglage de l'assemblage, exécution complète sans MiniZinc sur bench_1 : chaque individu évalué sans effort, meilleur coût qui ne remonte jamais, reproductibilité).

## 2026-12-05 — Étape 10i : résultats de la coupe guidée et du croisement en un point (Pascal et Claude)

**Coupe guidée** (rapport `experiments/analysis/croisement_coupe_guidee.md`, serveur, commit `63a7215`, 7 graines) :
- bench_4 : optimum sur les 7 graines, comme la base ; effort médian 184 unités contre 114 (plus lente sur 4 graines, plus rapide sur 3, p = 0,81).
- bench_5 : 273 contre 273 à 1 000 unités ; départ un peu plus rapide (5 graines sur 7 meilleures à 200 unités). Meilleur coût 268, comme le meilleur connu du mémétique.
- Les enfants ressemblent davantage au meilleur parent (47 % à moins de 0,10 d'un parent contre 40 % sur bench_4), et la population converge plus vite. Même compromis que pour le raccord propre.

**Constat à part** : sur bench_5, la configuration retenue sur bench_4 (sans appariement, parents distants, `bench5_parents_distants_1000`) fait moins bien que le croisement temporel apparié : 273 contre 270 à 1 000 unités, 6 graines sur 7 moins bonnes de 400 à 800 unités (p ≈ 0,03). Ses enfants sont deux fois plus loin de leurs parents et coûtent deux fois plus à réparer (38 générations contre 65). Le tableau du résultat principal garde donc le croisement temporel apparié. La conclusion « l'appariement est inutile » vaut pour bench_4 seulement.

**Croisement en un point** (rapport `experiments/analysis/bench4_croisement_un_point.md`, commit `9856b46`, 7 graines) : prédiction confirmée. Médiane 16 à 400 unités, une graine sur 7 à l'optimum, au niveau des croisements uniformes ; moins bien que le croisement temporel sur 5 graines, mieux sur aucune (p = 0,063). Enfants réparés à 38 % contre 78 % pour le croisement temporel. Le croisement temporel est le croisement en un point de la linéarisation « temps d'abord » : c'est l'ordre des gènes qui fait la différence.

**Données** : 35 résultats dans `experiments/results/2026-12-05/`. Les entrées de l'EXPLOG seront rapatriées avec celles du témoin « GA seul », en cours sur le serveur.

## 2026-12-05 — Étape 10i : résultats du témoin « GA seul » et figure de convergence (Pascal et Claude)

**Séries** : 2 croisements × 5 instances × 7 graines, 3 000 générations (serveur, commit `5759e55`). Rapport : `experiments/analysis/temoin_ga_seul.md`.

**Résultats**
- bench_1 et bench_2 : toutes les graines finissent à 1 à 3 de l'optimum, et 10 exécutions sur 28 l'atteignent. Le coût moyen de la population suit le minimum (bench_1 : 99 pour 94 ; bench_2 : 45 pour 38, avec `temporal_cut`).
- bench_3 à bench_5 : jamais faisables. Le meilleur progresse encore, lentement (bench_4 : de 4 à 3 violations entre les générations 1 000 et 3 000).
- Violations restantes : des quarts cassés avec `temporal_cut` (la mutation `shift_start` ne les répare pas), des cellules découvertes avec `uniform_gene`.
- Individus évalués pour l'optimum de bench_1 et bench_2 : 85 000 à 450 000 pour le GA seul, contre 36 (médiane) pour le mémétique. Pas à effort égal, chaque individu du mémétique coûtant un appel au solveur.

**Cadrage pour le rapport** : l'hybride fait mieux que chacune de ses composantes seule (GA seul, recherche locale seule), pas mieux que CP-SAT monothread complet.

**Décision de Pascal** : les 70 résultats bruts (186 Mo) restent hors du dépôt, sur le serveur et sur le Mac ; `.gitignore` les exclut. La synthèse versionnée est `rapport/data/ga_seul_convergence_bench*.csv` (`experiments/analysis/export_ga_seul_convergence.py`).

**Figure** (demande de Pascal) : `rapport/figure_ga_seul.tex`, pgfplots, coût minimum et coût moyen superposés, médianes sur 7 graines, croisement temporel.
- En haut, bench_1 et bench_2 en échelle linéaire restreinte aux horaires faisables. Le coût moyen est interrompu là où il dépasse 10⁶ : un seul individu infaisable sur 100 y ajoute 10⁴, et chaque redémarrage réintroduit des individus aléatoires presque tous infaisables.
- En bas, bench_3 à bench_5 en échelle logarithmique, la zone infaisable grisée.
- Compilée avec TeX Live 2026 (image Docker locale, pgfplots ajouté) dans le gabarit du rapport, sans erreur ni débordement. Deux pièges : les coûts de 10⁶ et plus dépassent les dimensions de TeX sur un axe linéaire (d'où `restrict y to domain`) ; la case de la légende, un axe caché, héritait des graduations 0 à 3 000 et doit garder la même plage en x (« Dimension too large »).

**Tests** (écrits par Claude) : 7 dans `tests/test_export_ga_seul_convergence.py`.

## 2026-12-05 — Rapport : figure du témoin « GA seul » réduite au coût minimum (Pascal et Claude)

**Question de Pascal** : le coût médian de la population serait-il plus parlant que le coût moyen ? Sinon, ne garder que le coût minimum.

**Constat** : non. Sur bench_2, le coût médian dépasse 10⁶ dans 12 % des générations après la 50ᵉ ; quand il reste faisable, il saute entre 40 et 68 au rythme des redémarrages. Sur bench_1, il ressemble au coût moyen. Aucun des deux ne montre la convergence.

**Décision** : la figure (`rapport/figure_ga_seul.tex`) ne trace plus que le coût minimum de la population, avec l'optimum et la zone infaisable. Les CSV gardent le coût moyen et ajoutent le coût médian (`export_ga_seul_convergence.py`, fins de ligne Unix).

## 2026-12-05 — Étape 10i : pourquoi le GA seul plafonne sur bench_3 à bench_5 (Pascal et Claude)

**Question de Pascal** : la chute à partir de bench_3 viendrait-elle d'un manque de diversité, en particulier de la population initiale ? On dirait une convergence vers un très mauvais optimum local.

**Constats dans les résultats du témoin**
- Convergence, oui : avec `temporal_cut`, la population de 100 n'a plus que 1 à 4 coûts distincts sur les 500 dernières générations (médiane des graines), contre 6 à 8 sur bench_1 et bench_2. Les génomes restent tous distincts : ce sont des quasi-clones du meilleur.
- La population initiale n'explique pas tout : elle est remplacée environ 27 fois par exécution, sans effet ; les nouveaux individus (des dizaines de violations) sont éliminés par la sélection avant de rien transmettre. `uniform_gene` garde 30 à 60 coûts distincts et plafonne quand même.
- Hypothèse concurrente, les pas manquants : `shift_start` ne fait que translater un quart. Elle ne change ni les activités ni les durées, ce qu'exigent les violations restantes (quarts cassés avec `temporal_cut`, cellules découvertes avec `uniform_gene`). bench_1 a une activité, bench_2 deux, bench_3 à bench_5 trois à cinq.

**Implantation** : `MixedMutation` (`mixed` au catalogue des mutations), le pendant de `MixedCrossover`. La validation des éléments d'un mélange est mise en commun (`mixed_components`) ; le message d'erreur nomme le rôle.

**Séries** (7 graines, bench_3 à bench_5, `temporal_cut` sans appariement, base `bench{3..5}_ga_seul_temporel`) :
- `bench{3..5}_ga_seul_mutations` : mutation mélangée `shift_start` / `activity` / `block_boundary`, poids égaux ;
- `bench{3..5}_ga_seul_pop500` : population 500, NR = NM = 250, 600 générations (les mêmes 450 000 individus évalués), restart après 20 générations sans amélioration (15 000 individus évalués, comme la base).

**Tests** (écrits par Claude) : 9 dans `tests/test_mixed_mutation.py` ; `test_catalog` mis à jour.

## 2026-12-05 — Étape 10i : résultats, pourquoi le GA seul plafonne (Pascal et Claude)

**Séries** (serveur, commit `b162a5e`, 7 graines, bench_3 à bench_5) : `ga_seul_mutations` et `ga_seul_pop500`, contre `ga_seul_temporel`. Rapport : section 5 de `experiments/analysis/temoin_ga_seul.md`.

**Résultats** : chaque levier améliore 5 graines sur 7 sur chaque instance, sans différence significative (p de 0,16 à 0,47) ; aucune des 42 exécutions ne devient faisable. La population de 500 garde 30 à 180 coûts distincts, contre 1 à 4, et plafonne au même niveau.

**Lecture** : ce n'est pas d'abord un manque de diversité, c'est une barrière de faisabilité. Les violations restantes sont surtout des quarts de durée hors bornes (13 à 24 sur 7 graines par série). Le croisement temporel les crée, et aucune mutation ne change la durée totale d'un quart. Un quart cassé coûte 10⁶, autant qu'une cellule quasi dure découverte : le GA s'arrête sur des compromis qu'aucun pas d'un seul gène n'améliore. La recherche locale du mémétique fait les pas coordonnés qui manquent : elle libère des employés entiers sous les contraintes dures (D11).

**Données** : 42 résultats hors du dépôt (`.gitignore`), entrées dans l'EXPLOG.

## 2026-12-05 — Étape 10i : biais du tirage des quarts, option de tirage uniforme (Pascal et Claude)

**Question de Pascal** : `random_gene` tire les durées puis le début ; ce qui est tiré après est plus contraint. Y a-t-il un biais favorable à certains quarts ?

**Constat** : le début tiré en dernier ne biaise rien (sa plage ne dépend que de la longueur du quart). Le biais est dans la répartition des durées : après le minimum de 4 périodes par bloc, le surplus est distribué une période à la fois à un bloc tiré au hasard. La loi est multinomiale, symétrique entre les blocs, et concentrée autour de la répartition égale.
- bench_4 : 33 714 structures valides (début et quatre durées) ; en 200 000 tirages, 35 % ne sortent jamais (les quarts déséquilibrés). Écart-type du premier bloc 1,5 contre 2,6 en tirage uniforme. La durée totale uniforme surreprésente aussi les quarts courts (11 % de 22 périodes contre 4 %).
- Les quarts des meilleures solutions du mémétique (à l'optimum ou à 1 près) sont déséquilibrés : plus long bloc médian de 11 à 14,5 périodes. Leur répartition est 10 à 100 fois moins probable sous la référence qu'en tirage uniforme (médiane du rapport : 0,01 sur bench_3 et bench_5, 0,10 sur bench_4).

**Implantation** : option `duration_sampling` de `RandomBlockInitializer` et d'`AssemblySettings` (`DurationSampling` : `"multinomial"`, la référence, par défaut ; `"uniform"`). Le tirage uniforme choisit la durée totale en proportion du nombre de structures qui l'ont, puis une répartition uniforme du surplus (« étoiles et barres »), puis le début. Le code de référence est inchangé (`multinomial_gene`) : les séries passées restent reproductibles.

**Séries** : `bench{3..5}_ga_seul_uniforme_quarts_uniformes` et `bench{3..5}_ga_seul_temporel_quarts_uniformes`, 7 graines, réglages des témoins sauf le tirage.

**Tests** (écrits par Claude) : 9 dans `tests/test_uniform_duration_sampling.py`. Les nombres de structures par durée totale égalent ceux d'une énumération vérifiée par `FeasibilityChecker` ; chaque tirage est faisable et dans l'ensemble énuméré ; durées totales dans la bonne proportion ; répartitions uniformes ; référence inchangée.

## 2026-12-05 — Étape 10i : raccord propre dans le GA seul (Pascal et Claude)

**Question de Pascal** : compenser le croisement temporel en ramenant la durée totale du quart dans ses bornes ?

**Réponse** : le raccord propre (`junction = "clean"`, déjà codé) fait mieux qu'un ajustement de la durée. Il traite aussi les écarts trop courts entre pauses (environ un quart des violations restantes sur bench_5), et deux parents faisables donnent toujours des enfants faisables. Dans le GA seul, avec une initialisation qui ne tire que des quarts valides, plus aucun quart cassé n'apparaît.

**Série** : `bench{3..5}_ga_seul_raccord_propre`, 7 graines, réglages de `ga_seul_temporel` sauf `junction`. Configuration seulement, sans code.

## 2026-12-05 — Étape 10i : résultats du tirage uniforme et du raccord propre dans le GA seul (Pascal et Claude)

**Séries** (7 graines, bench_3 à bench_5) : `ga_seul_{uniforme,temporel}_quarts_uniformes` (commit `3f7ba9d`) et `ga_seul_raccord_propre` (commit `44df908`). Rapport : section 6 de `experiments/analysis/temoin_ga_seul.md`.

**Tirage uniforme** : il aide `uniform_gene` (mieux sur 5, 5 et 7 graines sur 7 ; bench_5 : p = 0,016), qui ne compose un horaire qu'avec les quarts tirés ; une graine devient faisable sur bench_3 (coût 100). Sans effet sur `temporal_cut`, dominé par les quarts cassés.

**Raccord propre** : premier levier qui rend le GA seul faisable au-delà de bench_2. bench_3 : 5 graines faisables sur 7 (coûts 45 à 54) ; bench_4 : 4 sur 7 (53 à 86) ; bench_5 : 1 à 6 violations, contre 3 à 7. Plus aucune violation structurelle. Mieux que le raccord libre sur 5, 7 et 5 graines (bench_4 : p = 0,016) et que `uniform_gene` sur 6, 6 et 7 graines. Loin de l'optimum (bench_4 : 53 au mieux, pour 10).

**Lecture** : la barrière était bien la casse que rien ne répare sans solveur. Le même opérateur s'inverse selon la présence de la recherche locale : dans le mémétique, le raccord propre perdait (bench_4 : 12 contre 10), parce que la casse y donne à la recherche locale son grand sous-problème. Illustration nette de la thèse du rapport.

**Données** : 63 résultats hors du dépôt (`.gitignore`), entrées dans l'EXPLOG.

## 2026-12-06 — Étape 10i : raccord propre dans la figure de convergence du GA seul (Pascal et Claude)

**Demande de Pascal** : ajouter la courbe du raccord propre à la figure de convergence ; Pascal réimporte les CSV dans Overleaf et ajuste la légende au besoin.

**Export** : `export_ga_seul_convergence.py` ajoute le croisement `raccord_propre` sur bench_3 à bench_5, là où sa série existe (`crossovers_for`). Les CSV de bench_3 à bench_5 gagnent trois colonnes (`min_`, `mean_`, `median_raccord_propre`) ; les colonnes existantes et les CSV de bench_1 et bench_2 sont inchangés.

**Figure** : `rapport/figure_ga_seul.tex` trace le coût minimum du raccord propre en orange sur la rangée du bas ; légende et légende de figure mises à jour. On y voit la courbe passer sous la zone infaisable sur bench_3 (vers la génération 2 200) et bench_4 (vers 1 400), et rester au-dessus sur bench_5.

**Tests** (écrits par Claude) : un test de plus dans `tests/test_export_ga_seul_convergence.py` (le raccord propre n'est exporté que sur bench_3 à bench_5).

## 2026-12-06 — Étape 10i : origine du premier horaire faisable du GA seul ; ratio croisements/mutations avec temporal_cut (Pascal et Claude)

**Question de Pascal** : les chutes brusques des courbes du raccord propre (bench_3 vers la génération 2 200, bench_4 vers 1 400) viennent-elles d'un croisement, d'une mutation ou d'un restart chanceux ?

**Rejeu** (script hors du dépôt) : chaque graine faisable est rejouée jusqu'à son premier horaire faisable, avec un collecteur qui note l'opérateur et l'origine des parents ; la trajectoire reproduit les résultats enregistrés. Les chutes des courbes sont celles de la 4ᵉ graine sur 7 qui devient faisable (médiane) : bench_3 graine 4, bench_4 graine 6. Le premier horaire faisable vient d'un croisement 8 fois sur 9 (une mutation, bench_3 graine 6). Les six franchissements tardifs arrivent 7 à 11 générations après un restart, les trois autres dans les 40 premières générations. Les parents sont des infaisables aux violations complémentaires (jusqu'à 15 violations) ; deux fois, l'élite conservée au restart est l'un d'eux. Lecture : le restart apporte la matière neuve, le croisement la combine.

**Constat** : le ratio NR/NM = 3/12 des séries `temporal_cut` vient des essais de Mély (bench_2 à bench_4), faits avec `uniform_gene`, croisement que la série sans croisement bat. Il n'a jamais été validé pour le croisement temporel.

**Séries** (décision de Pascal) : `bench4_ratio_temporel_{6_6,8_2}` et `bench5_ratio_temporel_{6_6,8_2}_1000`, 7 graines, mêmes réglages et budgets que les références 3/12. Les références atteignent leur budget bien avant le plafond de générations (bench_4 : 36 à 66 générations sur 600 ; bench_5 : 64 à 71 sur 800). Configurations seulement, sans code.

## 2026-12-06 — Étape 10i : figure du croisement temporel, raccord libre et raccord propre (Pascal et Claude)

**Demande de Pascal** : illustrer `temporal_cut` avec et sans raccord propre, dans le style de `figure_encodage.tex`. Fichier : `rapport/images/figure_croisement_temporel.tex` (TikZ ; préambule : bibliothèque `patterns` en plus de celles de la figure d'encodage).

**Exemple** : réel, vérifié avec `TemporalCutCrossover` sur bench_4 (coupe à la période 16, sans appariement). Le raccord libre donne un bloc 2 de 3 périodes (violation de l'écart pause 1 – dîner) ; le raccord propre prend la pause 1 au parent 2 et le quart redevient faisable. Choix d'une violation d'écart plutôt que de durée du quart : avec une seule coupe, un quart trop long ou trop court ne se répare qu'en copiant un parent entier (le début vient toujours du premier parent, la fin du second), ce qui illustre mal le raccord propre.

## 2026-12-06 — Étape 10i : résultats du ratio croisements/mutations avec temporal_cut (Pascal et Claude)

**Séries** (serveur, commit `b02c337`, 28 exécutions en une vague) : `bench4_ratio_temporel_{6_6,8_2}` et `bench5_ratio_temporel_{6_6,8_2}_1000`, contre les références 3/12. Rapport : `experiments/analysis/ratio_temporel.md`.

**Résultat** : à effort égal, 3/12 mène nettement au début (6/6 et 8/2 pires sur 6 ou 7 graines sur 7 à 100 et 200 unités sur bench_4, à 250 et 500 unités sur bench_5 ; p de 0,016 à 0,047). En fin de budget, l'écart n'est plus significatif, sans que les autres ratios dépassent jamais la référence. bench_4 : 5 graines sur 7 à l'optimum en 3/12, 3 sur 7 en 6/6 et en 8/2.

**Explication** : un enfant de `temporal_cut` coûte environ 6 fois plus d'effort qu'un mutant (bench_4 : 1,02 unité contre 0,16 ; bench_5 : 1,82 contre 0,30, moindres carrés sur les trois ratios). Le même budget achète deux fois moins de générations à 8/2 qu'à 3/12.

**Lecture** : la conclusion de Mély (moins de croisements) tient aussi pour le croisement temporel, mais pour une autre raison : `uniform_gene` nuisait, `temporal_cut` aide mais coûte cher. Le croisement n'est pas sous-exploité. Restent non testés : moins de croisements que 3/12, et plus d'enfants par génération à part constante.

## 2026-12-06 — Étape 10i : nombre d'enfants par génération avec temporal_cut (Pascal et Claude)

**Décision de Pascal** : tester le second levier, plus d'enfants par génération à part de croisements constante (« plus d'enfants, plus de diversité »).

**Séries** : `bench4_lambda_temporel_{6_24,12_48}` et `bench5_lambda_temporel_{6_24,12_48}_1000`, 7 graines, mêmes réglages et budgets que les références 3/12 sauf NR et NM (36 et 72 enfants par génération au lieu de 18). Configurations seulement, sans code. Effet confondu signalé : la stagnation de 10 générations représente plus d'effort quand les générations sont plus grosses.

## 2026-12-06 — Rapport : « germe » au lieu de « graine » (Pascal et Claude)

**Décision de Pascal** : dans le rapport, une graine aléatoire s'appelle un « germe » ; « graine » a une connotation vulgaire au Québec et pourrait distraire. Remplacé dans `rapport/results.tex`, `rapport/description_strategies.tex` et `rapport/images/figure_ga_seul.tex`, accords au masculin compris. Les documents du dépôt (DEVLOG, analyses, configurations) gardent « graine ».

## 2026-12-06 — Étape 10i : résultats du nombre d'enfants par génération avec temporal_cut (Pascal et Claude)

**Séries** (serveur, commit `a227ad7`, 28 exécutions en une vague) : `bench4_lambda_temporel_{6_24,12_48}` et `bench5_lambda_temporel_{6_24,12_48}_1000`, contre les références 3/12 (18 enfants). Rapport : `experiments/analysis/enfants_par_generation_temporel.md`.

**Résultat** : plus d'enfants par génération, c'est plus lent, jamais mieux. bench_4 : pire sur 6 ou 7 graines sur 7 à 100 et 200 unités (p de 0,016 à 0,031) ; 5, 4 et 2 graines à l'optimum à 400 unités pour 18, 36 et 72 enfants. bench_5 : 6/24 sans écart significatif ; 12/48 pire sur 7 graines sur 7 jusqu'à 500 unités (p = 0,016).

**Diversité** : elle baisse au lieu de monter. Coûts distincts dans la population : 8 à la référence, 5 à 6 avec plus d'enfants (sélection de 18 parmi 54 ou 90). Restarts : 3 à la référence, 0 ou 1 (générations plus coûteuses, stagnation de 10 générations rarement atteinte).

**Lecture** : sur les deux leviers (ratio et nombre d'enfants), la référence 3/12 avec 18 enfants reste le meilleur réglage testé.

## 2026-12-06 — Étape 10i : complémentarité des parents ; accouplement complémentaire (Pascal et Claude)

**Question de Pascal** : le croisement réussit quand il combine des solutions aux trous de couverture complémentaires ; peut-on orienter le choix des parents vers des paires complémentaires ?

**Mesure dans le mémétique** (script hors du dépôt ; 7 rejeux locaux de `bench4_croisement_temporel`, trajectoires différentes de celles du serveur, les compteurs de CP-SAT dépendant de la machine) : pour chaque paire de la population et chaque coupe, coût prédit de l'enfant = coûts par période du premier parent avant la coupe, du second après. Paire complémentaire : un coût prédit bat le meilleur parent. Sur 349 générations à populations faisables : au moins une paire complémentaire dans 100 % des générations (39 % des paires en stagnation, 45 % en progrès) ; au moins une paire dont l'enfant prédit battrait le meilleur de la population dans 73 % des générations en stagnation ; le tournoi tire déjà des paires complémentaires 56 à 67 % du temps. Mais l'enfant réel, construit à la meilleure coupe, coûte en médiane 3 000 037 de plus que prédit avant recherche locale (environ 3 cellules exigées non couvertes autour de la coupe) ; le gain prédit n'est que de 10 à 12 unités. Dans le mémétique, la jonction, pas le choix des parents, décide ; c'est aussi pourquoi la coupe guidée n'aidait pas.

**Accouplement complémentaire** (décision de Pascal : le tester dans le GA seul, où les coûts sont dominés par les cellules non couvertes) : `ComplementaryPairSelector`, nouveau sélecteur de parents `complementary_pairs`. Le premier parent vient du tournoi ; parmi `candidate_count` candidats (4) tirés par tournoi, le second est celui au plus grand gain prédit positif, sinon le premier candidat. Avec un seul candidat, il redonne le tournoi. Tests (écrits par Claude) : 15 dans `tests/test_complementary_pairing.py`. Séries : `bench{3..5}_ga_seul_complementaire`, 7 graines, contre `bench{3..5}_ga_seul_raccord_propre`.

## 2026-12-06 — Étape 10i : résultats de l'accouplement complémentaire dans le GA seul (Pascal et Claude)

**Séries** (serveur, commit `ceca7a4`) : `bench{3..5}_ga_seul_complementaire`, 7 graines, contre `bench{3..5}_ga_seul_raccord_propre`. Rapport : section 7 de `experiments/analysis/temoin_ga_seul.md`.

**Résultat** : aucun effet significatif. Le sélecteur trouve un partenaire complémentaire pour 88 à 98 % des couples, mais bench_3 : 4 graines mieux, 3 pire (p = 0,94) ; bench_4 : 1 / 6 (p = 0,27) ; bench_5 : 3 / 4 (p = 0,69). Une graine de bench_5 devient faisable (coût 328), la première du GA seul sur cette instance ; d'autres perdent la faisabilité. Avec la mesure dans le mémétique, conclusion : la complémentarité des parents n'est pas le facteur limitant ; le plateau tient à la diversité.

**Données** : 21 résultats hors du dépôt (`.gitignore`), entrées dans l'EXPLOG.

## 2026-12-06 — Étape 10i : restart continu (structure par âge, d'après ALPS) dans le GA seul (Pascal et Claude)

**Idée de Pascal** : répartir l'effort des restarts sur toutes les générations au lieu de restarts brutaux.

**Conception** : l'effort des restarts du GA seul est petit (environ 27 restarts de 99 individus en 3 000 générations, moins d'un individu neuf par génération). Le piège est la sélection élitiste : un immigrant aléatoire (environ 10⁷) est éliminé dès son arrivée par une population vers 10⁶. D'après ALPS (Hornby, GECCO 2006) : âge de lignée (`Individu.birth`, hors égalité ; un enfant hérite de la lignée la plus ancienne de ses parents), immigrants à chaque génération (`MemeticConfig.immigrant_count`, flux de graines `IMMIGRATION`, origine `immigration`), places réservées aux jeunes lignées (`AgeLayeredSurvivorSelector`, appelé par `SurvivorSelector.select_at` avec la génération courante).

**Pilote** (bench_4, 3 graines, 600 générations, local) : avec la seule sélection des survivants par âge, nettement pire (5 à 8 violations contre 0 à 3). Cause : un jeune perd presque tous ses tournois de parents contre la population mûre ; la couche jeune survit sans se reproduire. D'où le sélecteur de parents `age_layered_tournament` (`AgeLayeredTournamentSelector`) : une part `young_share` des couples est tirée parmi les jeunes. Mieux (2 à 5 violations), mais toujours derrière la référence ; variantes essayées sans gain net (couples jeune × population : 2 à 5 ; âge maximal 50 : 2 à 7).

**Compatibilité** : sans immigrant ni place jeune, rien ne change ; une exécution du GA seul (`bench3_ga_seul_raccord_propre`, graine 2) redonne exactement les 300 premières générations enregistrées. Tests (écrits par Claude) : 27 dans `tests/test_age_layered_population.py` ; suite complète verte.

**Séries** : `bench{3..5}_ga_seul_alps`, 7 graines, contre `bench{3..5}_ga_seul_raccord_propre`, à nombre d'individus évalués égal (155 par génération avec les immigrants, contre 150).

## 2026-12-06 — Étape 10i : résultats du restart continu (ALPS) dans le GA seul (Pascal et Claude)

**Séries** (serveur, commit `d85114a`) : `bench{3..5}_ga_seul_alps`, 7 graines, contre `bench{3..5}_ga_seul_raccord_propre`, à 450 000 individus évalués (immigrants compris). Rapport : section 8 de `experiments/analysis/temoin_ga_seul.md`.

**Résultat** : nettement pire. bench_3 : 1 graine faisable sur 7 contre 5 (6 graines pires, p = 0,22) ; bench_4 : aucune faisable contre 4, 7 graines pires (p = 0,016) ; bench_5 : 7 graines pires (p = 0,016), 51 violations restantes en tout contre 18. La population est pourtant deux fois plus diverse (25 à 29 coûts distincts contre 10 à 15).

**Lecture** : la diversité seule n'est pas le levier. Le restart brutal réunit l'élite et une population entièrement neuve, et c'est ce brassage concentré qui produit les franchissements (rejeu du 2026-12-06) ; étalé, l'apport neuf se dilue. Le code (lignée, immigrants, sélections par âge) reste disponible, inactif par défaut.

**Données** : 21 résultats hors du dépôt (`.gitignore`), entrées dans l'EXPLOG.

## 2026-12-06 — Rapport : version finale versionnée (Pascal et Claude)

**Contenu** : `rapport/ift4001_projet/` (rapport, annexe des stratégies, bibliographie, données des figures), téléchargé d'Overleaf puis révisé avec Pascal : huit inexactitudes corrigées (appariement des employés, taille des voisinages en variables, tournoi avec remise, légende de la calibration, référence ALNS, bibliographie vérifiée, borne de coût ≤, figure du croisement à jour) ; résumé réécrit, auteurs en liste ; pseudocodes et calibration en annexes ; redondances entre résultats, discussion et conclusion élaguées ; section hors pagination sur le code source et l'usage d'un modèle de langage. Corps du texte ramené de 13 à 10 pages (compilation dans l'image `texlive-pgfplots:local`).

**Versionnement** : sources seulement ; les fichiers produits par la compilation (dont le PDF) sont exclus par `.gitignore`.

## 2026-12-06 — Rapport : publication du PDF sur GitHub Pages (Pascal et Claude)

**Demande de Pascal** : rendre le PDF visible sur github.io, puis automatiser la publication.

**Mise en place** : branche `gh-pages` (le PDF, une page d'accueil qui y redirige, `.nojekyll`), servie à https://pascalcharp.github.io/memetic_pipeline/rapport.pdf ; seul le rapport est mis en ligne, pas `docs/`. Workflow `.github/workflows/rapport.yml` : compilation avec `xu-cheng/latex-action` (TeX Live complet, latexmk et biber) à chaque pull request qui touche le rapport ; compilation et publication (`peaceiris/actions-gh-pages`, branche orpheline) à chaque push sur `main` qui le touche, ou à la main. La page d'accueil est versionnée dans `rapport/pages/index.html`. Mode d'emploi : section 12 de `docs/HOWTO.md`.
