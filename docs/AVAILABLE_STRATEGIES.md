# Stratégies disponibles

Catalogue de ce que le pipeline offre déjà, rôle par rôle : la classe, son fichier, ses paramètres (avec leur valeur par défaut), ce qu'elle fait, ce qu'elle garantit, et si l'assemblage de référence (`build_block_memetic_config`, `src/memetic/assembly.py`) l'utilise. État au 23 novembre 2026.

Pour **brancher** une stratégie, ou en **écrire** une nouvelle, voir [`HOWTO.md`](HOWTO.md). Pour la correspondance entre les rôles et le pseudo-code, voir [`ALGO.md`](ALGO.md). La dernière section liste les stratégies **prévues** mais pas encore écrites.

Légende de la colonne « Réf. » : ✅ utilisée par l'assemblage de référence ; ➖ disponible, à brancher soi-même.

La colonne « Nom » donne le nom stable d'une stratégie dans le catalogue (`src/memetic/catalog.py`, étape 10c) : c'est ce qu'on écrit dans la clé `strategies` d'une configuration d'expérience pour la choisir sans code (voir [`HOWTO.md`, section 1](HOWTO.md#1-je-veux-lancer-une-expérience)). Pour l'instant, le croisement, la mutation, le critère d'arrêt, le voisinage de la recherche locale (étape 10k) et la sélection des parents (étape 10i) sont au catalogue.

1. [Encodage](#1-encodage)
2. [Initialisation](#2-initialisation)
3. [Sélection des parents](#3-sélection-des-parents)
4. [Croisement](#4-croisement)
5. [Sélection des individus à muter](#5-sélection-des-individus-à-muter)
6. [Mutation](#6-mutation)
7. [Recherche locale](#7-recherche-locale)
8. [Solveur, limites d'effort et modèles](#8-solveur-limites-deffort-et-modèles)
9. [Évaluation](#9-évaluation)
10. [Sélection des survivants (`SelectPop`)](#10-sélection-des-survivants-selectpop)
11. [Convergence](#11-convergence)
12. [Redémarrage](#12-redémarrage)
13. [Critère d'arrêt](#13-critère-darrêt)
14. [Exécution des lots](#14-exécution-des-lots)
15. [Observation : collecteurs et destinations](#15-observation--collecteurs-et-destinations)
16. [Stratégies prévues](#16-stratégies-prévues)

---

## 1. Encodage

Rôle `encoding` de `MemeticConfig`, interface `Encoding[G]` (`src/ga/chromosome.py`). L'encodage fixe le type `G` des génomes, donc les opérateurs et l'initialiseur compatibles.

| Classe | Paramètres | Réf. |
|---|---|---|
| `BlockEncoding` | aucun | ✅ |

**`BlockEncoding`** (décision D1). Un gène par employé (`BlockGene`) : la période de début, puis l'activité et la durée de chacun des quatre blocs (`ActivityBlock`). Les jalons se déduisent : `pause1 = debut + d1`, `diner = pause1 + 1 + d2`, `pause2 = diner + 4 + d3`, `fin = pause2 + d4`.
- Traduction pure et réciproque avec le phénotype `Horaire` (`decode(encode(h)) == h`) ; un génome peut décoder en horaire infaisable (D6).
- L'ordre des jalons est garanti par construction ; restent à respecter les durées minimales (`d_i ≥ 4`), l'amplitude du quart (6 à 8 heures rémunérées) et les fenêtres de l'instance.

---

## 2. Initialisation

Rôle `initializer`, interface `PopulationInitializer[G]` (`src/ga/initialization.py`). `initialize(size, rng)` rend un `InitializationResult(individuals, searches)` : des individus **non évalués** (le moteur les évalue) et les recherches locales faites pour les obtenir.

| Classe | Paramètres | Réf. |
|---|---|---|
| `RandomBlockInitializer` | `instance`, `encoding: BlockEncoding`, `local_solver: LocalSolver \| None = None`, `duration_sampling` (`"multinomial"` par défaut, ou `"uniform"`, étape 10i) | ✅ avec `local_solver` (`AssemblySettings.initial_local_search = True`) |

**`RandomBlockInitializer`**. Tire des génomes `BlockGenome` **structurellement faisables** : durées, amplitude, quart dans la plage utile, activités valides. Si `local_solver` est donné, chaque horaire tiré lui est passé, et l'individu est construit à partir de l'horaire rendu ; chaque appel est noté dans `searches` (la charge du solveur à l'initialisation est ainsi comptée, D10). Le même initialiseur sert au restart (`EliteRestart`).

---

## 3. Sélection des parents

Rôle `parent_selector`, interface `ParentSelector[G]` (`src/ga/selection.py`). Le moteur tire en **un seul appel** les `NR × parent_count()` parents d'une génération (D7), avec remise, puis les groupe **dans l'ordre**, `parent_count()` par croisement.

| Classe | Nom | Paramètres | Réf. |
|---|---|---|---|
| `TournamentSelector` | `tournament` | `size: int = 2` (`SelectionDefaults.TOURNAMENT_SIZE`, au moins 1), pris dans `AssemblySettings.tournament_size` | ✅ |
| `DistantPairSelector` (`src/memetic/pairing.py`) | `distant_pairs` | `min_distance` (0,10, dans [0, 1]), `max_tries` (10, au moins 1), `align` (`true`) ; tournoi de `AssemblySettings.tournament_size` | 🧪 étape 10i |
| `ComplementaryPairSelector` (`src/memetic/complementary.py`) | `complementary_pairs` | `candidate_count` (4, au moins 1) ; tournoi de `AssemblySettings.tournament_size` | 🧪 étape 10i |
| `AgeLayeredTournamentSelector` (`src/ga/selection.py`) | `age_layered_tournament` | `young_share` (0,3, dans [0, 1]), `max_age` (20, au moins 1) ; tournoi de `AssemblySettings.tournament_size` | 🧪 étape 10i |

**`TournamentSelector`**. Pour chaque parent, tire `size` individus au hasard (avec remise) et retient celui de plus petit `cost.total`. `size = 1` équivaut à un tirage uniforme ; plus `size` est grand, plus la pression de sélection est forte.

**`DistantPairSelector`** (interdiction de l'inceste, étape 10i). Tire les parents par couples consécutifs (croisements à deux parents seulement ; `count` impair refusé). Le premier parent vient du tournoi ; le second aussi, un candidat à la fois, jusqu'à ce que sa distance au premier atteigne `min_distance`, au plus `max_tries` fois. Sinon, **repli** sur le candidat le plus éloigné (le premier tiré à égalité). La distance est la part des cellules « employé × période » qui diffèrent : après appariement des employés si `align` (`schedule_distance`), employé `i` contre employé `i` sinon (`employeewise_distance`). **`align` doit suivre celui du croisement** : c'est la distance qu'il voit (`temporal_cut` avec `align = false` → `distant_pairs` avec `align = false`). Avec `min_distance = 0`, les parents sont exactement ceux du tournoi. Le sélecteur est abonné au hub : à chaque génération, un enregistrement `parent_pairing` (couples, tirages refusés, replis, somme des distances retenues), que le fichier de résultats garde sous `parent_pairing`. Le seuil 0,10 vise les quasi-copies : un enfant « entre » ses parents est au plus à la moitié de leur distance de son parent le plus proche.

**`ComplementaryPairSelector`** (accouplement complémentaire, étape 10i). Tire les parents par couples consécutifs (croisements à deux parents seulement). Le premier parent vient du tournoi, puis `candidate_count` candidats au second rôle, un tirage du tournoi chacun. Le gain d'un candidat est le coût du meilleur des deux parents moins le meilleur coût prédit d'un enfant du croisement temporel, sur toutes les coupes et dans les deux sens : coûts par période du premier parent avant la coupe, du second après (`GuidedCutCrossover.cut_scores`, `CostEvaluator.period_costs` : couverture et pénalités de couverture, sans les pénalités structurelles). Le candidat au plus grand gain positif est retenu (le premier tiré à égalité) ; sinon, **repli** sur le premier candidat. Avec `candidate_count = 1`, les parents sont exactement ceux du tournoi. Le sélecteur est abonné au hub : à chaque génération, un enregistrement `parent_pairing` (couples, replis, somme des gains prédits), gardé sous `parent_pairing` dans le fichier de résultats. Pensé pour le GA seul, où les coûts sont dominés par les cellules non couvertes ; dans le mémétique, la jonction coûte plus que le gain prédit (mesure du 2026-12-06, DEVLOG).

**Structure par âge** (étape 10i, d'après ALPS, Hornby 2006) : un « restart continu ». `Individu.birth` est la génération de naissance de la lignée (un enfant hérite de la plus ancienne de ses parents). `AssemblySettings.immigrant_count` ajoute à chaque génération des individus neufs, nés à cette génération ; `young_slots` > 0 remplace `PlusSurvivorSelector` par `AgeLayeredSurvivorSelector`, qui réserve `young_slots` places aux meilleurs individus de moins de `young_max_age` générations. **`AgeLayeredTournamentSelector`** forme chaque couple de parents, avec la probabilité `young_share`, de deux tournois parmi les jeunes : sans cela, un jeune perd presque tous ses tournois contre la population mûre et ne se reproduit pas. Son `max_age` doit suivre `young_max_age`. Pour un vrai restart continu, désactiver les restarts (`stagnation_generations` au-delà de `generations`).

Commun à tous les sélecteurs : `check_selectable(population, count)` lève `InvalidSelectionParameterError` (`count < 1`), `EmptyPopulationError` ou `UnevaluatedIndividualError`.

---

## 4. Croisement

Rôle `crossover`, interface `Crossover[G]` (`src/ga/operators.py`). Le moteur fait exactement **NR croisements par génération** (`crossover_count`) ; il n'y a pas de probabilité de croisement (voir [`HOWTO.md`, section 3](HOWTO.md#3-je-veux-modifier-la-probabilité-de-crossover)).

| Classe | Nom | Encodage | Parents → enfants | Paramètres | Réf. |
|---|---|---|---|---|---|
| `UniformGeneCrossover` | `uniform_gene` | `BlockEncoding` | 2 → 2 | aucun | ✅ |
| `AlignedUniformCrossover` | `aligned_uniform` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue) | 🧪 étape 10i |
| `GreedyCoverageCrossover` | `greedy_coverage` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue), `candidate_count` (défaut 2) | 🧪 étape 10i |
| `TemporalCutCrossover` | `temporal_cut` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue), `cut_count` (1 par défaut, ou 2), `junction` (`free` par défaut, ou `clean`), `align` (`true` par défaut) | 🧪 étape 10i |
| `LinearOrderCrossover` | `linear_order` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue) | 🧪 étape 10i |
| `GuidedCutCrossover` | `guided_cut` | `BlockEncoding` | 2 → 2 | `candidate_count` (4), `align` (true) | 🧪 étape 10i |
| `OnePointBlockCrossover` | `one_point` | `BlockEncoding` | 2 → 2 | — | 🧪 étape 10i |
| `LinearInterpolationCrossover` | `linear_interpolation` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue), `max_weight` (défaut 0,5) | 🧪 étape 10i |
| `RandomGenomeCrossover` | `random_genome` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue) | ➖ témoin |
| `CutBreakCrossover` | `cut_break` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue), `break_count` (défaut 1) | ➖ témoin de `temporal_cut` |
| `ConsensusCrossover` | `consensus` | `BlockEncoding` | 2 → 2 | `instance` (fournie par le catalogue), `target_variables` (défaut 16) | 🧪 étape 10i |
| `MixedCrossover` | `mixed` | `BlockEncoding` | celui des croisements mélangés | `crossovers` (obligatoire) : liste d'objets `{"name", "parameters", "weight"}` | 🧪 étape 10i |

**`UniformGeneCrossover`** (croisement uniforme, Syswerda 1989). Pour chaque employé, un tirage décide si les deux enfants échangent le gène de cet employé. Rend deux enfants complémentaires.
- Échange des **gènes entiers** : chaque quart reste faisable, seule la couverture change.
- Lève `WrongParentCountError` (pas exactement 2 parents) et `ParentLengthMismatchError` (parents de longueurs différentes).
- Limite connue (D3) : les employés sont interchangeables, et deux parents peuvent décrire presque le même horaire avec les employés permutés ; le croisement ne les aligne pas (voir `AlignedUniformCrossover`).

**`AlignedUniformCrossover`** (étape 10i). Le croisement uniforme, après appariement des employés des deux parents.
- Appariement : l'employé `i` du premier parent reçoit l'employé du second dont la ligne de la grille « employé × période » lui ressemble le plus, par une affectation de coût minimal sur la matrice des écarts (algorithme hongrois, `src/model/distance.py`, le même que la mesure de distance). Les gènes du second parent sont remis dans cet ordre, puis `UniformGeneCrossover` fait l'échange.
- Chaque enfant est « entre » ses parents : `d(enfant, parent 1) + d(enfant, parent 2) = d(parent 1, parent 2)`. Sans alignement, la somme dépasse la distance des parents pour 84 à 97 % des enfants de génomes aléatoires (13 à 18 cellules de trop en moyenne sur bench_3 à bench_5) : un enfant peut recevoir deux fois le même quart et perdre celui qui couvrait d'autres périodes.
- Deux parents identiques à l'ordre des employés près donnent deux copies du premier parent.
- Même aléa que `UniformGeneCrossover` (un tirage par gène) ; l'appariement est déterministe. Environ 0,1 ms par croisement.
- Lève `WrongParentCountError` et `ParentLengthMismatchError`, comme `UniformGeneCrossover`.

**`GreedyCoverageCrossover`** (étape 10i). Croisement glouton guidé par la couverture : il exploite le fait que le coût ne dépend que du nombre d'employés par cellule.
- Les deux parents fournissent une réserve de 2E quarts ; l'enfant en garde E, choisis un à un. À chaque étape, le croisement ajoute le quart qui rend le plus bas le coût de l'horaire partiel : couverture (sous-couverture, surcouverture, pénalité « au moins 1 ») plus la pénalité structurelle du quart s'il en a une. C'est le coût total de `CostEvaluator`, calculé sur l'horaire partiel.
- Chaque quart de la réserve sert au plus une fois. Le quart ajouté est tiré parmi les `candidate_count` meilleurs de l'étape (égalités départagées au hasard). Avec `candidate_count = 1`, c'est le glouton pur, mais ses deux enfants sont alors presque toujours identiques ; le défaut 2 les rend différents.
- Rend deux enfants construits indépendamment, comme les croisements uniformes (2 × NR enfants par génération).
- Un enfant n'est pas forcément « entre » ses parents : il peut garder deux quarts semblables, un de chaque parent.
- Sur des parents aléatoires (bench_3 à bench_5), le coût de couverture des enfants est 28 à 37 % plus bas que celui des parents ; environ 2 ms par croisement.
- Lève `WrongParentCountError`, `ParentLengthMismatchError` et, à la construction, `InvalidOperatorParameterError` (`candidate_count < 1`).

**`TemporalCutCrossover`** (étape 10i). Croisement temporel : une coupe dans le temps, commune à tout l'horaire.
- Les employés du second parent sont d'abord appariés à ceux du premier, comme dans `AlignedUniformCrossover`. Puis une période de coupe `t` est tirée dans la plage utile, de sorte que chaque côté garde au moins une période.
- Pour chaque paire appariée, le quart du premier enfant prend son début au premier parent et sa fin au second ; le second enfant fait l'inverse. Chaque jalon (début, pause 1, dîner, pause 2, fin) vient du parent d'avant s'il tombe avant `t`, sinon du parent d'après. L'activité d'un bloc vient du parent qui fournit le jalon où il commence.
- Près de la coupe, les deux moitiés d'un quart se raccordent souvent mal : sur des parents aléatoires, 16 à 26 % des enfants sont structurellement faisables avant la recherche locale.
- **Coût de réparation élevé.** Les quarts cassés sont tous libérés pour la réparation (D11) : au premier essai (bench_3), un enfant libère 27 variables en moyenne et coûte 3,2 unités de recherche locale, contre 0,07 pour un mutant. La réparation réussit bien (14 enfants sur 18).
- **Deux coupes** (`cut_count = 2`, croisement à deux points) : deux périodes distinctes `t1 < t2` ; avant `t1` et à partir de `t2`, le premier parent ; entre les deux, le second. Le milieu de la journée change de parent, le début et la fin restent. Deux jonctions, donc en principe plus de quarts cassés et de plus grands sous-problèmes de réparation. Avec une coupe, enfants et tirages sont exactement ceux d'avant l'ajout des deux coupes.
- **Raccord propre** (`junction = "clean"`) : un quart dont le raccord libre est structurellement infaisable prend le découpage faisable le plus proche (le moins de jalons changés de parent ; le quart entier d'un parent est toujours un découpage faisable si les parents le sont). Les enfants de parents faisables sont faisables ; un raccord libre faisable n'est jamais changé ; pas d'aléa de plus. Contrepartie : la recherche locale ne reçoit plus le grand sous-problème autour de la coupe (essai sur bench_3 : 14 variables et 0,15 unité par enfant, contre 21 à 27 variables et 1,3 à 3,2 unités avec le raccord libre).
- **Sans appariement** (`align = false`, témoin) : l'employé `i` d'un enfant prend le début du quart de l'employé `i` d'un parent et la fin de celui de l'employé `i` de l'autre, dans l'ordre des génomes. Les employés sont interchangeables (D3) : ces deux quarts n'ont en général rien de commun. Mesure ce que l'appariement apporte au croisement temporel ; mêmes tirages des coupes.
- Deux parents identiques à l'ordre des employés près donnent deux copies (avec appariement). Seul aléa : le tirage des coupes.
- Lève `WrongParentCountError`, `ParentLengthMismatchError` et, à la construction, `InvalidOperatorParameterError` (`cut_count` différent de 1 et de 2, `junction` inconnu, ou `align` qui n'est pas un booléen).

**`GuidedCutCrossover`** (étape 10i). Croisement temporel à une coupe et raccord libre, dont la coupe est guidée par le coût. Pour l'enfant qui prend le début de A et la fin de B, la coupe `t` a pour score le coût des périodes de A avant `t` plus celui des périodes de B à partir de `t` (`CostEvaluator.period_costs`). La coupe est tirée uniformément parmi les `candidate_count` meilleures, avec toutes celles qui sont à égalité avec la dernière. Chaque enfant a sa propre coupe. Si un parent domine sur toute la journée, les meilleures coupes sont aux bords et les enfants ressemblent à ce parent : un `candidate_count` plus grand rapproche le tirage du tirage uniforme.

**`OnePointBlockCrossover`** (étape 10i ; croisement en un point classique). Le génome est lu comme une suite de 5E positions, employé après employé : le début du quart, puis ses quatre blocs. Une coupe `k` est tirée uniformément dans `[1, 5E − 1]` : le premier enfant prend les `k` premières positions du premier parent et le reste du second, et le second enfant fait l'inverse. Les employés d'avant la coupe viennent en entier d'un parent et ceux d'après en entier de l'autre ; seul le gène coupé est hybride. Sans appariement. C'est le croisement en un point de la linéarisation « employé d'abord », là où `temporal_cut` est celui de la linéarisation « temps d'abord ».

**`LinearOrderCrossover`** (étape 10i ; LOX de Falkenauer et Bouffouix, 1991, transposé aux employés). Un segment `[c1, c2)` du premier parent reste en place ; les autres positions reçoivent, de gauche à droite, les quarts du second parent dans son ordre, en sautant ceux qui sont appariés (algorithme hongrois) à un quart du segment. Le second enfant inverse les rôles sur le même segment.
- L'appariement est une bijection : chaque enfant prend exactement un quart de chaque paire appariée. À la position des employés près (sans effet sur l'horaire, D3), c'est `aligned_uniform` avec pour masque les employés du segment ; seule la loi du masque diffère (un segment contigu dans l'ordre arbitraire du premier parent, plutôt qu'un tirage par gène).
- Enfants « entre » leurs parents ; deux parents identiques à l'ordre des employés près donnent deux copies. Seul aléa : le segment, uniforme parmi les segments non vides autres que le génome entier.
- Lève `WrongParentCountError` et `ParentLengthMismatchError`.

**`LinearInterpolationCrossover`** (étape 10i ; design de l'étape 7c). Interpolation linéaire des jalons des quarts appariés.
- Les employés du second parent sont d'abord appariés à ceux du premier, comme dans `AlignedUniformCrossover`.
- Un poids `d` est tiré dans `[0, max_weight]`, commun à tous les employés. Chaque jalon du premier enfant vaut `floor(j1 + d·(j2 − j1) + 1/2)` ; le second enfant utilise `1 − d`. Les activités s'interpolent de façon probabiliste : chaque bloc prend l'activité du second parent avec une probabilité égale au poids de ce parent (`d` ou `1 − d`), sinon celle du premier.
- **Garantie** : deux parents structurellement faisables donnent deux enfants structurellement faisables. Les règles d'un quart sont des inégalités linéaires à bornes entières, et l'arrondi `floor(x + 1/2)` les préserve ; `round()`, qui arrondit au pair, la casserait.
- `max_weight` règle la distance des enfants à leurs parents : petit, ils restent proches ; 0,5, ils vont jusqu'au mi-chemin.
- Aléa : le tirage de `d`, puis un tirage par bloc d'activité. Deux parents identiques à l'ordre des employés près donnent deux copies.
- Lève `WrongParentCountError`, `ParentLengthMismatchError` et, à la construction, `InvalidOperatorParameterError` (`max_weight` hors de `]0, 0,5]`).

**`RandomGenomeCrossover`** (témoin, étape 10d). Ignore les gènes des parents et rend deux génomes tirés au hasard, selon la loi de l'initialisation (`RandomBlockInitializer.random_genome`, deux tirages successifs avec le `rng` de la tâche). Garde 2 parents et 2 enfants, pour que le témoin soumette au solveur autant d'individus par génération que le mémétique. Lève `WrongParentCountError` si le nombre de parents n'est pas 2.

**`CutBreakCrossover`** (témoin de `TemporalCutCrossover`, étape 10i). La coupe et la casse, sans la recombinaison.
- Une période `t` est tirée comme dans `TemporalCutCrossover`. Chaque enfant est une copie de son parent, dont `break_count` quarts tirés parmi ceux qui chevauchent `t` (`début < t ≤ fin`) sont cassés. Rien ne vient de l'autre parent.
- Casser un quart : le premier jalon à `t` ou après prend la valeur du précédent. L'écart devient nul, le quart est structurellement infaisable, et la recherche locale le libère en entier (D11). Ses autres jalons et ses activités ne changent pas.
- Calibration (`break_count` = 1) : un enfant temporel libère en moyenne environ un employé de plus qu'un mutant (7 variables de plus sur bench_4, 10 sur bench_5).
- Sert à séparer les deux effets du croisement temporel : s'il fait aussi bien, le gain vient du grand sous-problème autour de la coupe ; s'il fait moins bien, la recombinaison compte.
- Lève `WrongParentCountError`, `ParentLengthMismatchError` et, à la construction, `InvalidOperatorParameterError` (`break_count < 1`).

**`ConsensusCrossover`** (étape 10i ; d'après EDX, Sakuma et Kobayashi, GECCO 2000). Extrapolation : explorer ce que la population a figé.
- Les employés du second parent sont appariés à ceux du premier. Le **consensus** est l'ensemble des variables où les parents alignés s'accordent (jalons de même valeur, activités de même valeur dans le même bloc).
- Une variable du consensus est tirée ; la fenêtre de temps centrée sur sa période grandit tant qu'elle libère au plus `target_variables` variables du consensus (au moins une période). Le voisinage imposé est la partie du consensus dans cette fenêtre.
- Les deux enfants sont des **copies exactes** des parents (le second, aligné), avec ce voisinage imposé (`FocusedChild.focus`). Leur recherche locale (`LocalSolver.improve_focused`) libère ce voisinage, plus les employés structurellement infaisables, et **doit changer au moins une variable du voisinage** : dans le consensus, s'éloigner de l'un des parents, c'est s'éloigner des deux. Pas de borne de coût (l'enfant peut coûter plus cher, comme l'acceptation de Metropolis d'EDX), et toujours le modèle assoupli.
- Sans aucune variable commune, les enfants n'ont pas de voisinage imposé (recherche locale habituelle). Seul aléa : le tirage de la variable centrale.
- Il faut un `LocalSolver` qui accepte un voisinage imposé (`MiniZincLocalSolver`) ; sinon `FocusNotSupportedError`.
- Lève `WrongParentCountError`, `ParentLengthMismatchError` et, à la construction, `InvalidOperatorParameterError` (`target_variables < 1`).

**`MixedCrossover`** (étape 10i). Mélange de croisements : à chaque croisement, l'un d'eux est tiré selon les poids et produit les enfants.
- Sert à combiner exploitation et exploration, comme EDX (10 à 25 % des paires) et JOX dans le papier : par exemple `temporal_cut` (poids 0,75) et `consensus` (poids 0,25).
- Les enfants portent le nom du croisement tiré dans les événements et les résultats (`offspring_distances` par opérateur).
- Aléa : le tirage du croisement, puis celui du croisement tiré.
- Configuration : `{"name": "mixed", "parameters": {"crossovers": [{"name": "temporal_cut", "weight": 0.75}, {"name": "consensus", "weight": 0.25}]}}` ; chaque croisement peut avoir ses `parameters`.
- Lève, à la construction, `InvalidOperatorParameterError` (aucun croisement, poids absents ou non strictement positifs, croisement d'un autre encodage, nombres de parents différents) ; le catalogue lève `InvalidMixedCrossoverError` pour un croisement mal décrit.

---

## 5. Sélection des individus à muter

Rôle `mutable_selector`, interface `MutableSelector[G]` (`src/ga/selection.py`). Le moteur tire en un seul appel les NM individus à muter, dans la population qui contient déjà les enfants du lot NR.

| Classe | Paramètres | Réf. |
|---|---|---|
| `UniformMutableSelector` | aucun | ✅ |

**`UniformMutableSelector`**. Tirage uniforme avec remise, sans regard au coût.

---

## 6. Mutation

Rôle `mutation`, interface `Mutation[G]` (`src/ga/operators.py`). Le moteur fait exactement **NM mutations par génération** (`mutation_count`). Chaque opérateur ci-dessous modifie **un seul gène** (un seul employé) par appel, et lève `EmptyGenomeError` pour un génome vide. Les amplitudes sont des constantes de `OperatorDefaults`.

| Classe | Nom | Encodage | Paramètres | Réf. |
|---|---|---|---|---|
| `ShiftStartMutation` | `shift_start` | `BlockEncoding` | `instance` (fournie par le catalogue) | ✅ |
| `BlockBoundaryMutation` | `block_boundary` | `BlockEncoding` | aucun | ➖ |
| `ActivityMutation` | `activity` | `BlockEncoding` | `instance` (fournie par le catalogue) | ➖ |
| `RandomGenomeMutation` | `random_genome` | `BlockEncoding` | `instance` (fournie par le catalogue) | ➖ témoin |
| `MixedMutation` | `mixed` | `BlockEncoding` | `mutations` (obligatoire) : liste d'objets `{"name", "parameters", "weight"}` | 🧪 étape 10i |

**`ShiftStartMutation`**. Décale le quart entier d'un employé tiré au hasard, de 1 à 3 périodes (`MIN_SHIFT_AMPLITUDE`, `MAX_SHIFT_AMPLITUDE`) vers le plus tôt ou le plus tard. Le décalage est borné pour que le quart reste dans les fenêtres de début et de fin de l'instance. Les durées ne changent pas.

**`BlockBoundaryMutation`**. Déplace la frontière entre deux blocs voisins d'un employé tiré au hasard : une durée augmente de 1 à 3 périodes (`MIN_BOUNDARY_TRANSFER`, `MAX_BOUNDARY_TRANSFER`), l'autre diminue d'autant. La somme des durées est conservée, et chaque durée reste au moins `ShiftStructure.MIN_ACTIVITY_DURATION`. Si aucun gène ne peut céder la quantité tirée, le génome est rendu inchangé.
- Limite connue : le déplacement d'une pause ou du dîner peut sortir de sa fenêtre ; une amplitude calculée à partir des contraintes du quart est prévue (`TODO.md` archivé, étape 7b).

**`ActivityMutation`**. Change l'activité d'un bloc tiré au hasard pour une **autre** activité de l'instance. Les jalons ne changent pas, donc le quart reste faisable. Sur une instance à une seule activité (`bench_1`), le génome est rendu inchangé.

**`RandomGenomeMutation`** (témoin, étape 10d). Ignore le génome reçu et rend un génome tiré au hasard, selon la loi de l'initialisation (`RandomBlockInitializer.random_genome` avec le `rng` de la tâche). Exception à la règle de la section : elle ne modifie pas un seul gène, et accepte un génome vide, puisqu'elle ne le lit pas.

**`MixedMutation`** (étape 10i). Mélange de mutations : à chaque mutation, l'une d'elles est tirée selon les poids et mute le génome. Sert au témoin « GA seul », où `shift_start` seule ne peut changer ni les activités ni les durées des blocs. Exemple : `{"name": "mixed", "parameters": {"mutations": [{"name": "shift_start", "weight": 1}, {"name": "activity", "weight": 1}, {"name": "block_boundary", "weight": 1}]}}`. Lève, à la construction, `InvalidOperatorParameterError` (aucune mutation, poids absents ou non strictement positifs, mutation d'un autre encodage) ; le catalogue lève `InvalidMixedCrossoverError` pour une mutation mal décrite.

---

## 7. Recherche locale

Rôle `local_solver`, interface `LocalSolver` (`src/memetic/local_search.py`). `improve(horaire, rng)` rend un `LocalSearchResult` : l'horaire amélioré (ou l'horaire d'entrée si aucune solution), l'issue, les variables libérées (`release`, et `freed_employees` pour les employés libérés en entier) et les statistiques du solveur.

| Classe | Paramètres | Réf. |
|---|---|---|
| `MiniZincLocalSolver` | `instance`, `adapter: SolverAdapter`, `neighborhood: Neighborhood`, `evaluator: CostEvaluator`, `feasible_adapter: SolverAdapter \| None = None` (étape 10k) | ✅ ; `feasible_adapter` sur le modèle de référence si `AssemblySettings.hard_model_when_feasible` |
| `IdentityLocalSolver` | — | 🧪 étape 10i : témoin « GA seul » si `AssemblySettings.local_search = false` |

**`IdentityLocalSolver`** (étape 10i, témoin « GA seul »). Rend l'horaire reçu tel quel, avec l'issue `NO_SOLUTION`, rien de libéré et des statistiques vides : aucun solveur n'est appelé, et la sélection fait tout le travail sur le coût pénalisé. Le collecteur d'effort compte quand même les appels, soit le nombre d'individus évalués. Accepte `improve_focused`, en ignorant le voisinage imposé.

**`MiniZincLocalSolver`** (décision D11). Fixe les cinq jalons et les quatre activités de chaque employé **non libéré** par le voisinage, puis demande au solveur de ré-optimiser les autres. Quand l'horaire d'entrée est une solution du sous-problème, ajoute la borne « coût ≤ coût actuel », et le résultat n'est jamais pire : avec le modèle `RELAXED`, dès qu'il n'a aucune violation structurelle ; avec le modèle `REFERENCE`, seulement s'il est faisable. Sans solution, rend l'horaire d'entrée avec l'issue du solveur.

**Modèle dur sur les individus faisables** (étape 10k). Avec un `feasible_adapter`, une entrée faisable (ni violation structurelle, ni violation de couverture) est ré-optimisée par lui, avec sa borne ; les entrées infaisables restent à `adapter`. On y met le modèle `REFERENCE` : le sous-problème reste satisfiable, puisque l'entrée en est une solution. Les solutions sont les mêmes qu'avec le modèle assoupli borné (une violation coûte plus que la borne) ; seule la propagation change. Mesuré sur bench_3 : environ 12 % d'effort en moins par appel, coût identique.

Le **voisinage** choisit les variables libérées ; rôle `neighborhood` au catalogue (étape 10k), interface `Neighborhood`, même fichier. `select(horaire, rng)` rend une `Release` (étape 10k) :
- `employees` : les employés libérés en entier (leurs cinq jalons et leurs quatre activités) ;
- `milestones` : des couples (employé, jalon), le jalon étant un nom de `ModelVariableNames.MILESTONES` ;
- `activities` : des couples (employé, bloc), les blocs allant de 1 à 4.

Tout le reste est fixé. Les employés structurellement infaisables doivent être libérés en entier (D11). `Release.of_employees(...)` construit une libération d'employés entiers ; `freed_variable_count` mesure la taille du sous-problème.

Le coût d'une libération partielle dépend de sa forme et du mode de recherche. En recherche fixe, une libération éparse (les pauses et le dîner de tous les employés, avec les activités des blocs 2 et 3, soit 30 variables) demande environ 22 unités de temps déterministe sur bench_3. En recherche libre (`free_search`), une fenêtre contiguë de 25 à 28 variables est prouvée optimale en 1,1 unité médiane, alors que 3 employés entiers (27 variables) atteignent le plafond de 5 unités dans 62 % des cas (calibration, `experiments/analysis/bench3_calibration_fenetre.md`). Le solveur ne reçoit pas l'horaire courant comme point de départ : sous une limite trop basse, il ne trouve rien, pas même l'entrée.

| Classe | Nom | Paramètres | Réf. |
|---|---|---|---|
| `RandomEmployeesNeighborhood` | `random_employees` | `instance`, `size: int = 1` (`NeighborhoodDefaults.RANDOM_EMPLOYEE_COUNT`, au moins 0) ; le catalogue passe `AssemblySettings.neighborhood_size`, pas un paramètre du choix | ✅ |
| `TimeWindowNeighborhood` | `time_window` | `instance`, `target_variables: int = 24` (`NeighborhoodDefaults.WINDOW_TARGET_VARIABLES`, au moins 1) ; `repair: str = "employees"` (`RepairModes` : `employees`, `targeted_window`) ; `window_choice: str = "uniform"` (`WindowChoices` : `uniform`, `cost_weighted`) ; `repair_target_variables: int = 16` (`NeighborhoodDefaults.REPAIR_TARGET_VARIABLES`, cible des fenêtres de réparation) ; ces quatre-là sont des paramètres du choix. `repair_size: int = 1`, que le catalogue prend dans `AssemblySettings.neighborhood_size` | |
| `AdaptiveNeighborhood` (`src/memetic/adaptive.py`) | `adaptive` | `repair_targets = [8, 16]`, `repair_employee_counts = [1]`, `improve_targets = [16, 24]`, `probability_floor = 0.2`, `reaction = 0.3`, `reward_memory = 0.9` (mémoire de la récompense : gain et effort cumulés avec escompte d'une génération à l'autre ; 0 = la génération seule ; 0,9 par défaut depuis le 2026-12-01, `bench45_alns_lambda.md`) (`AdaptiveDefaults`) ; abonné au hub, réparation de repli par `AssemblySettings.neighborhood_size` employés | |

**`RandomEmployeesNeighborhood`**. Libère `size` employés tirés au hasard, **plus** tous les employés structurellement infaisables (ils doivent être réparés). `size = 0` ne libère que les infaisables ; `size ≥` nombre d'employés libère tout l'horaire (résolution complète). Plus `size` est grand, plus le sous-problème est gros et la charge du solveur élevée.

**`TimeWindowNeighborhood`** (étape 10k). Fenêtre temporelle à taille contrôlée, avec repli sur des employés entiers pour réparer.
- **Réparation.** Si l'horaire a une violation structurelle, une violation de couverture ou une cellule quasi dure, le voisinage délègue à `RandomEmployeesNeighborhood(instance, repair_size)`. La calibration montre qu'une fenêtre ne répare presque pas : elle ne couvre que les cellules qui tombent dedans.
- **Amélioration**, sinon. On tire un centre uniformément dans la plage utile, puis on prend la plus grande fenêtre centrée sur lui, coupée à la plage utile, qui libère au plus `target_variables` variables. Une fenêtre `[début, fin]` libère, chez tous les employés, les jalons qui tombent dedans et les activités des blocs qui la chevauchent (`window_release`). On part de la plage entière et on rétrécit d'une période à la fois.
- Si aucune fenêtre ne libère entre 1 et `target_variables` variables, on se replie aussi sur les employés entiers.
- **Variantes guidées par la couverture** (stratégie hybride, étape 1). Les valeurs par défaut gardent le comportement d'origine.
  - `repair = "targeted_window"` : sans violation structurelle, la réparation libère la plus grande fenêtre, dans la cible, centrée sur une **cellule découverte** tirée au hasard (`CostEvaluator.uncovered_cells` : violation de couverture ou cellule quasi dure). On libère ainsi les variables des employés qui peuvent la couvrir. Repli sur les employés entiers si aucune fenêtre ne convient ; une violation structurelle déclenche toujours la réparation par employés entiers (D11). Sur bench_5 (graine 0, 300 unités), la réparation par 1 employé ne couvre jamais une cellule sans personne ; la réparation guidée répare la population dès la génération 6 et atteint 290 (optimum 267). Avec une cible de 24, ces fenêtres de réparation coûtaient 2,3 unités par appel. D'où une cible propre, `repair_target_variables`, de 16 par défaut d'après la calibration (`experiments/analysis/bench34_calibration_reparation.md`).
  - `window_choice = "cost_weighted"` : le centre de la fenêtre d'amélioration est tiré avec une probabilité proportionnelle au coût de la période (`CostEvaluator.period_costs`), plus un plancher de 10 % du coût moyen d'une période utile (`NeighborhoodDefaults.WINDOW_WEIGHT_FLOOR_SHARE`).
- La cible de 24 vient de la calibration en recherche libre : jusqu'à 28 variables, une fenêtre est prouvée optimale avant le plafond de 5 unités. **À utiliser avec `free_search`** : la calibration a été faite en recherche libre, et une fenêtre est bien plus dure en recherche fixe.

Exemple de configuration :

```json
"strategies": {"neighborhood": {"name": "time_window", "parameters": {"target_variables": 24, "repair": "targeted_window", "window_choice": "cost_weighted"}}},
"settings": {"free_search": true, "neighborhood_size": 1}
```

**`AdaptiveNeighborhood`** (étape 10k, stratégie hybride, étape 2 : ALNS). Choix adaptatif d'un voisinage dans deux portefeuilles.
- **Portefeuilles.** Pour réparer : une fenêtre centrée sur une cellule découverte par cible de `repair_targets` (noms `repair_window_<cible>`), et des employés entiers tirés au hasard pour chaque nombre de `repair_employee_counts` (`repair_employees_<nombre>`). Pour améliorer : une fenêtre par cible de `improve_targets` (`improve_window_<cible>`).
- **Choix.** Le contexte vient du coût de l'horaire (même critère que `TimeWindowNeighborhood`). La probabilité d'un voisinage est `plancher / n + (1 − plancher) × poids / somme des poids`. Le voisinage choisi fait sa propre sélection, et la `Release` porte son nom (`Release.operator`).
- **Apprentissage, par gain par unité d'effort.** `LocalSearchDone` accumule le gain (baisse du coût, jamais négative) et le temps déterministe de chaque voisinage. À `GenerationEnded`, le score de chaque voisinage appelé est son gain divisé par son effort, puis divisé par le meilleur score de son contexte ; son poids devient `(1 − réaction) × poids + réaction × score`.
- **Reproductibilité (D7).** Les poids ne changent qu'entre deux générations, à partir des événements émis par le moteur depuis le fil principal. Deux exécutions de même graine sont identiques.
- **Résultats.** Un enregistrement `adaptive_weights` par génération (poids, probabilité, appels, gain et effort de chaque voisinage), repris dans la clé `adaptive_weights` du fichier de résultats.
- **Portefeuille de réparation par défaut.** Un seul employé entier, avec les deux fenêtres ciblées. Fumées de la graine 0 : avec aussi 2 et 3 employés, l'exploration coûte cher (1,4 et 3,1 unités par appel sur bench_3) et laisse peu de générations. Avec 1 seul, l'ALNS atteint 16 sur bench_3 à 330 unités (17 avec 2 et 3 employés, 17 pour `fenetre_k24`), et 277 sur bench_5 à 300 unités (contre 284).
- **Le plancher** garde chaque voisinage dans le jeu. Par unité d'effort, les petites fenêtres de réparation l'emportent de loin (calibration de la réparation), et les réparations complètes par employés entiers disparaîtraient sans lui.


---

## 8. Solveur, limites d'effort et modèles

Tout est dans `src/memetic/solver.py`. Le `MiniZincLocalSolver` reçoit un `SolverAdapter`, qui reçoit des `SolverOptions` et un modèle (`ModelVariant`).

**Adaptateurs** (interface `SolverAdapter`) :

| Classe | Solveur MiniZinc | Limites comprises | Réf. |
|---|---|---|---|
| `CpSatAdapter` | `cp-sat` (OR-Tools CP-SAT) | `DeterministicTimeLimit`, `WallTimeLimit` | ✅ |

**`CpSatAdapter`**. Transmet la graine (`random_seed`), le nombre de threads, la limite et, si elle est demandée, la recherche libre. Demande le journal du solveur (`--verbose-solving`), seul endroit où CP-SAT rapporte le temps déterministe consommé : `SolverStatistics.deterministic_time` (étape 10d ; le journal ne change pas la recherche). Les autres solveurs du *bundle* MiniZinc (Gecode, Chuffed, HiGHS) n'ont pas encore d'adaptateur : voir [`HOWTO.md`, section 10](HOWTO.md#10-je-veux-essayer-la-boucle-avec-un-autre-solveur-sur-minizinc).

**Options** (`SolverOptions`) :

| Champ | Défaut | Remarque |
|---|---|---|
| `limit: EffortLimit` | `DeterministicTimeLimit(5.0)` (`SolverDefaults.DETERMINISTIC_TIME_UNITS`) | l'assemblage passe `AssemblySettings.deterministic_time_units` |
| `seed: int` | `0` | |
| `threads: int` | `1` | au moins 1 ; plus d'un thread rend CP-SAT non reproductible |
| `free_search: bool` | `False` (`SolverDefaults.FREE_SEARCH`) | recherche libre (option `-f` de MiniZinc, étape 10k) ; l'assemblage passe `AssemblySettings.free_search` |

**Recherche libre** (étape 10k).
- Sans elle, `fzn-cp-sat` avec un seul thread suit une recherche fixe, dans l'ordre des variables (`search_branching: FIXED_SEARCH` dans son journal).
- Avec elle, il alterne plusieurs stratégies (LP, redémarrages rapides, recherche par cœurs, recherche locale), toujours sur un seul thread et de façon reproductible sous limite déterministe.
- Mesuré sur 10 optimums locaux de bench_3, à 5 unités par appel : même résultat pour 1 ou 2 employés libérés ; avec 3 employés, gain moyen de 3,6 contre 1,4 ; avec une libération partielle de 30 variables, 9 réussites sur 10 contre 5, et un gain moyen de 8,0 contre 3,1.
- Fausse par défaut : toutes les exécutions antérieures au 2026-11-29 ont tourné en recherche fixe.
- `warm_start` (partir de l'horaire courant) n'est pas possible : `fzn-cp-sat` 9.15 ignore cette annotation.

**Limites d'effort** (décision D10), sous-classes d'`EffortLimit` :

| Classe | Paramètre | Reproductible | Comprise par |
|---|---|---|---|
| `DeterministicTimeLimit` | `units` (> 0), temps déterministe de CP-SAT | oui, avec un thread et une graine fixée | CP-SAT |
| `WallTimeLimit` | `seconds` (> 0) | non | tous les solveurs |

Une limite qu'un adaptateur ne comprend pas lève `UnsupportedLimitError` à sa construction.

**Modèles** (décision D12), constantes de `ModelVariants` :

| Modèle | Fichier | Couverture « au moins un employé par activité » | Objectif | Réf. |
|---|---|---|---|---|
| `ModelVariants.RELAXED` | `src/model/horaire_assoupli.mzn` | pénalité (même fonction de coût que `CostEvaluator.total`) | `cout_penalise` | ✅ |
| `ModelVariants.REFERENCE` | `src/model/horaire.mzn` (le modèle fourni, inchangé) | contrainte dure | `cout_total` | ➖ |

`REFERENCE` sert aux comparaisons (résolution complète par CP-SAT seul) et à une éventuelle variante « peine de mort ». Dans la recherche locale, un sous-problème qui viole la couverture y devient insatisfiable.

---

## 9. Évaluation

Rôle `evaluator` (`src/model/evaluation.py`). Il n'y a pas d'interface : une seule classe.

| Classe | Paramètres | Réf. |
|---|---|---|
| `CostEvaluator` | `instance`, `weights: PenaltyWeights = PenaltyWeights()` | ✅ (le même objet pour le moteur, le `LocalSolver` et le restart) |

**`CostEvaluator`**. `evaluate(horaire)` rend un `CostBreakdown` : coût de sous-couverture, de sur-couverture, cellules quasi dures, violations de la couverture « au moins un », violations structurelles, pénalités, et `total`, le coût à minimiser. `is_feasible` est vrai s'il n'y a ni violation structurelle ni violation de la couverture « au moins un employé par activité » : depuis D12, cette couverture est une pénalité dans le coût, mais elle compte toujours pour la faisabilité.

**Coût par cellule et par période** (étape 10k). `cell_costs(horaire)` rend un `CellCosts` : trois tableaux en lecture seule, de forme (périodes × activités), à 0 hors de la plage utile.
- `under` (employés manquants × sous-coût) et `over` (employés de trop × surcoût) : les deux termes de `cout_total`, additionnés dans `coverage_cost` ;
- `coverage_penalty` : le poids de la pénalité sur chaque cellule non couverte (demande > 0, personne) ;
- `total` = `coverage_cost + coverage_penalty`.

`period_costs(horaire)` somme `total` par période (tableau de longueur `period_count`, la période p à l'indice p − 1). Les sommes concordent exactement avec `evaluate` : coût de couverture plus pénalités de couverture. Les pénalités structurelles portent sur un employé, pas sur une cellule : elles n'y figurent pas. La pénalité est nécessaire, parce que le sous-coût d'une cellule non couverte peut être faible (1 ou 2 sur bench_3, 0 sur bench_1). Ils servent à guider la recherche locale vers les moments coûteux de la journée. Il n'y a pas de coût par employé : le coût d'une cellule ne dépend que du nombre d'employés présents, et les employés sont interchangeables.

**Poids** (`PenaltyWeights`) : `coverage_violation = 1 000 000` et `structural_violation = 1 000 000` par violation (`EvaluationDefaults`). Le poids de couverture est aussi transmis au modèle `RELAXED`.

---

## 10. Sélection des survivants (`SelectPop`)

Rôle `survivor_selector`, interface `SurvivorSelector[G]` (`src/ga/population.py`). `select(population, size, rng)` ramène parents et nouveaux individus à `size` individus. Les deux sélecteurs appellent `check_selectable`, ne modifient pas leur entrée, et rendent toujours `size` individus si la population en compte au moins autant.

| Classe | Paramètres | Élitiste | Réf. |
|---|---|---|---|
| `PlusSurvivorSelector` | aucun | oui | ✅ |
| `AgeLayeredSurvivorSelector` | `young_slots` (au moins 1), `max_age` (20, au moins 1) ; `AssemblySettings.young_slots` > 0 | oui | 🧪 étape 10i |
| `DeathPenaltySurvivorSelector` | aucun | parmi les faisables | ➖ |

**`PlusSurvivorSelector`** ((μ+λ) sans doublons, décision D4). Tri stable par `cost.total` croissant ; un seul exemplaire de chaque génome ; les `size` meilleurs. S'il y a moins de `size` génomes distincts, complète avec les doublons écartés, dans l'ordre des coûts. Le meilleur individu n'est jamais perdu.
- L'élimination des doublons empêche les copies produites par le `LocalSolver` (plusieurs individus réparés vers la même solution) d'envahir la population.
- Limite connue (D3) : deux génomes égaux à une permutation des employés près ne sont pas des doublons.

**`DeathPenaltySurvivorSelector`** (variante « peine de mort », D4). Les individus faisables d'abord, sans doublons et par `cost.total` croissant ; s'il en manque, les meilleurs infaisables ; s'il manque encore des individus, les doublons écartés (faisables d'abord). La population garde sa taille, et la variante se rapproche de la pénalité quand les faisables manquent. « Faisable » veut dire `cost.is_feasible` : ni violation structurelle, ni violation de la couverture « au moins un » (section 9).

---

## 11. Convergence

Rôle `convergence`, interface `ConvergenceCriterion[G]` (`src/ga/population.py`). `has_converged(population)` est appelé une fois par génération, après `SelectPop` ; `reset()` après chaque restart. Un critère garde un état : une configuration par exécution.

| Classe | Paramètres | Réf. |
|---|---|---|
| `StagnationCriterion` | `generations: int = 10` (`PopulationDefaults.STAGNATION_GENERATIONS`, au moins 1) | ✅ `AssemblySettings.stagnation_generations` |

**`StagnationCriterion`**. La population a convergé quand le coût du meilleur individu n'a pas **baissé** depuis `generations` générations. La première génération (et la première après `reset`) fixe la référence ; une hausse compte comme une génération sans baisse. Lève `EmptyPopulationForConvergenceError` pour une population vide.

---

## 12. Redémarrage

Rôle `restart`, interface `RestartPolicy[G]` (`src/ga/population.py`). `restart(population, rng)` rend un `RestartResult(elite, newcomers, searches)` ; le moteur publie les recherches et les nouveaux individus, puis remplace la population par `result.population`.

| Classe | Paramètres | Réf. |
|---|---|---|
| `EliteRestart` | `initializer`, `evaluator`, `elite_count: int = 1` (`PopulationDefaults.RESTART_ELITE_COUNT`, au moins 1) | ✅ `AssemblySettings.elite_count` |

**`EliteRestart`** (D4). Garde jusqu'à `elite_count` meilleurs individus **distincts** et régénère le reste avec `initializer` (donc avec son `LocalSolver`, s'il en a un), puis évalue les nouveaux. L'élite n'est jamais complétée par des doublons : s'il y a moins de `elite_count` génomes distincts, on en garde moins et on en régénère davantage. Le nombre de nouveaux individus varie donc entre `μ − elite_count` et `μ − 1`. Lève `InvalidPopulationParameterError` si `elite_count` dépasse la taille de la population.

---

## 13. Critère d'arrêt

Rôle `termination`, interface `TerminationCriterion[G]` (`src/memetic/termination.py`). `is_done(generation, population)` est consulté après chaque génération, à partir de la génération 0 (l'initialisation).

| Classe | Nom | Paramètres | Réf. |
|---|---|---|---|
| `GenerationLimit` | `generation_limit` | `maximum_generations: int` (au moins 1) ; le catalogue passe `AssemblySettings.generations` | ✅ |
| `EffortBudget` | `effort_budget` | `budget: float` (> 0), `metric: str = "deterministic_time"` (ou `"propagations"`, `EffortMetrics`), `maximum_generations: int \| None = None` ; le catalogue passe `AssemblySettings.generations` comme plafond | ➖ |

**`GenerationLimit`**. Exactement `maximum_generations` générations après l'initialisation.

**`EffortBudget`** (étape 10k). Arrêt à la **fin de la génération** où l'effort cumulé du solveur atteint `budget` : le dépassement est d'au plus une génération. L'effort est la somme de `metric` sur tous les appels au `LocalSolver` (initialisation, enfants, restarts) ; un appel qui ne rapporte pas la métrique ne compte pas. Les deux métriques sont déterministes sous limite déterministe et ne dépendent pas de la machine. Le temps déterministe est l'unité de `max_deterministic_time` des témoins « CP-SAT seul » : un budget s'exprime comme le leur.
- Le critère apprend l'effort par les événements `LocalSearchDone` : c'est aussi un `MetricCollector`, abonné au hub par `ObservationHub.subscribe`. Le catalogue le fait lui-même, avec le hub du contexte de construction (`BuildContext.dispatcher`).
- `maximum_generations` est un plafond de sécurité : sans lui, un solveur qui ne rapporterait jamais la métrique ferait tourner l'exécution sans fin.
- Dans une configuration d'expérience : `"strategies": {"termination": {"name": "effort_budget", "parameters": {"budget": 1500, "metric": "deterministic_time"}}}`, avec `settings.generations` comme plafond.

---

## 14. Exécution des lots

Rôle `executor`, interface `Executor` (`src/memetic/executor.py`). `map(tâche, lot)` applique une tâche à chaque élément d'un lot et rend les résultats **dans l'ordre du lot** (D7).

| Classe | Paramètres | Réf. |
|---|---|---|
| `SequentialExecutor` | aucun | ✅ (valeur par défaut de `MemeticConfig.executor`) |

**`SequentialExecutor`**. Exécute les tâches une à une, dans le fil courant. Les tâches du moteur sont indépendantes (chacune a sa graine, aucune ne modifie d'état partagé) : un exécuteur parallèle pourra le remplacer sans changer le résultat (TODO, D7).

---

## 15. Observation : collecteurs et destinations

Rôle `dispatcher` : un `ObservationHub(collectors, sinks)` (`src/observability/hub.py`), qui diffuse chaque événement du moteur aux collecteurs et écrit leurs enregistrements dans chaque destination (D8). Par défaut, un hub sans collecteur : rien n'est mesuré. Le moteur ferme le hub à la fin de `run`. Exemple complet : [`HOWTO.md`, section 2](HOWTO.md#2-je-veux-faire-rouler-la-boucle-mémétique-depuis-python) ; `run_experiment` branche les cinq collecteurs lui-même ([section 1](HOWTO.md#1-je-veux-lancer-une-expérience)).

**Collecteurs** (interface `MetricCollector`, `src/observability/collectors.py`). Les noms des champs sont des constantes de `RecordFields`, `CostStatisticsFields`, `DiversityFields`, `FeasibilityFields`, `SolverEffortFields` et `SubproblemSizeFields`.

| Classe | Paramètres | Enregistrement (`RecordNames`) | Quand | Contenu |
|---|---|---|---|---|
| `CostStatisticsCollector` | aucun | `cost_statistics` | à chaque fin de génération | taille, nombre de faisables, min, moyenne, médiane, max et écart-type de `cost.total`, moyennes du coût décomposé |
| `DiversityCollector` | `period_count` (`instance.period_count`), `every: int = 1` | `diversity` | toutes les `every` générations | diversité génotypique (insensible à la permutation des employés), phénotypique (grilles distinctes), nombre de coûts distincts |
| `FeasibilityRateCollector` | aucun | `feasibility_rates` | par génération et cumulé à la fin, par (origine, opérateur) | taux de faisabilité avant et après le `LocalSolver` |
| `SolverEffortCollector` | aucun | `solver_effort` | par génération et cumulé à la fin | nombre d'appels, `nodes`, `failures`, `propagations`, `deterministic_time` (temps déterministe consommé, étape 10d), temps de résolution (non déterministe) |
| `SubproblemSizeCollector` | aucun | `subproblem_sizes` | cumulé à la fin seulement, un enregistrement par (origine, `freed_variables`) | taille du sous-problème (`Release.freed_variable_count`, employés libérés par D11 compris), nombre d'appels, `solutions` (issue avec solution), `improved` (coût total en baisse), `feasible_after`, et le même effort que `SolverEffortCollector` ; étape 10k, pour relier l'effort par appel à la taille |
| `OffspringDistanceCollector` | `period_count`, `bin_width = 0.05` | `offspring_distances` | cumulé à la fin seulement, un enregistrement par (origine, opérateur, classe de distance au parent le plus proche) | enfants, faisables avant et après la recherche locale, améliorés, et sommes des distances normalisées (insensibles à l'ordre des employés) au parent le plus proche et au plus éloigné, avant et après la recherche locale, et du déplacement de la recherche ; enfants gardés par la sélection des survivants de leur génération (`survived`, par identité) ; pour les croisements, distance entre les parents et équilibre de l'enfant entre eux (`balance_sum` / `balance_count`, 0 = copie d'un parent, 0,5 = à mi-chemin) ; étape 10i, pour la thèse distance–réparabilité |

Les origines sont `initialization`, `crossover`, `mutation` et `restart` (`Origins`, `src/observability/events.py`) ; l'opérateur est le nom de la classe du croisement ou de la mutation, `None` pour l'initialisation et le restart.

**Destinations** (interface `RecordSink`, `src/observability/sinks.py`) :

| Classe | Paramètres | Écrit |
|---|---|---|
| `NullSink` | aucun | rien (destination par défaut d'un hub sans destination) |
| `MemorySink` | aucun | une liste en mémoire, `records` ; `of_event(nom)` filtre par type (pour les tests) |
| `ConsoleSink` | `stream = sys.stdout` | une ligne JSON par enregistrement |
| `JsonlSink` | `path` | une ligne JSON par enregistrement dans un fichier (créé ou écrasé) |
| `CsvSink` | `path`, `event` | un tableau CSV des seuls enregistrements de type `event` (colonnes fixées par le premier) |

**Autour** : `RunDirectory.create(expérience)` crée `results/<expérience>/<run_id>/` et ses chemins (`events_path`, `generations_path`, `run_log_path`, `config_path`) ; `write_config(seed, parameters)` écrit `config.json` (graine, commit Git, versions). `configure_logging(level, console, run_log)` configure le journal de diagnostic (`src/observability/logging_config.py`).

---

## 16. Stratégies prévues

Planifiées, pas encore écrites. Les tâches en cours sont dans [`TASKS.md`](../TASKS.md) ; les autres sont détaillées dans le [`TODO.md` archivé](archive/TODO.md) :

| Rôle | Stratégie | Où dans le TODO |
|---|---|---|
| Encodage | `DirectEncoding` (le phénotype comme génome), `SortedBlockEncoding` (gènes triés, contre l'interchangeabilité des employés) | étape 10, décisions D1 et D3 |
| Croisement | croisement avec alignement des employés entre les parents | étape 10, D3 |
| Croisement | `LinearInterpolationCrossover` : interpolation des jalons, avec appariement des employés, et variante biaisée par les coûts | 7c, optionnelle |
| Mutation | `BlockBoundaryMutation` avec une amplitude calculée à partir des contraintes du quart | 7b |
| Voisinage | `TimeWindowNeighborhood` : libère les employés qui chevauchent une fenêtre de temps coûteuse | 5b, optionnelle |
| Limite d'effort | `FailureLimit` (nombre d'échecs, reproductible avec Gecode) | D10 |
| Solveur | `CpSatApiAdapter` : CP-SAT par l'API Python d'OR-Tools, sans MiniZinc | étape 10, si l'aplatissement domine le temps |
| Exécution | exécuteur parallèle (threads ou processus) | D7 |
| Destination | `MongoSink` | D9, reportée |
