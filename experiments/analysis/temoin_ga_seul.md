# Témoin « GA seul » : l'algorithme génétique sans le solveur (étape 10i)

## 1. Question

Que fait l'algorithme génétique sans aucun appel au solveur ? Le coût minimum et moyen de la population finit-il par s'approcher de l'optimum ? Demande de Pascal, 2026-12-05 : sans ce témoin, on ne peut pas dire ce que la recherche locale apporte au GA.

## 2. Protocole

- `local_search = false` : le `LocalSolver` est `IdentityLocalSolver`, qui rend l'horaire tel quel. Initialisation aléatoire sans recherche locale. Les individus infaisables sont évalués avec une pénalité de 10⁶ par violation (structurelle, de couverture ou cellule quasi dure), et la sélection fait tout le travail.
- Deux croisements : `uniform_gene`, qui ne casse aucun quart, et `temporal_cut` sans appariement. Mutation `shift_start`, celle du mémétique.
- Population 100, NR = 50, NM = 50 (150 individus évalués par génération), tournoi 2, restart après 100 générations sans amélioration (élite 1), 3 000 générations, soit 450 000 individus évalués.
- 5 instances × 2 croisements × 7 graines (0 à 6) ; serveur, commit `5759e55`.
- **Pas d'axe d'effort commun avec le mémétique** : le GA seul ne dépense aucun temps déterministe. On compare en individus évalués, en sachant qu'un individu du mémétique coûte en plus un appel au solveur.

## 3. Résultats

### Meilleur coût de chaque graine après 3 000 générations

« 3 v + 44 » : 3 violations (3 × 10⁶) et un coût de couverture de 44.

| Instance (optimum) | `uniform_gene` | À l'optimum | `temporal_cut` | À l'optimum |
|---|---|---:|---|---:|
| bench_1 (94) | 94, 94, 95, 95, 95, 95, 95 | 2/7 | 94, 94, 95, 95, 95, 96, 97 | 2/7 |
| bench_2 (38) | 38, 38, 39, 39, 39, 39, 39 | 2/7 | 38, 38, 38, 38, 39, 39, 39 | 4/7 |
| bench_3 (16) | infaisable : 1 à 5 violations | 0/7 | infaisable : 2 à 5 violations | 0/7 |
| bench_4 (10) | infaisable : 1 à 8 violations | 0/7 | infaisable : 2 à 6 violations | 0/7 |
| bench_5 (267) | infaisable : 7 à 10 violations | 0/7 | infaisable : 3 à 7 violations | 0/7 |

### Trajectoire du meilleur (médiane des graines : violations / coût de couverture)

| Instance | Croisement | Génération 0 | 100 | 500 | 1 000 | 2 000 | 3 000 |
|---|---|---|---|---|---|---|---|
| bench_1 | `uniform_gene` | 0 v / 131 | 0 v / 100 | 0 v / 96 | 0 v / 96 | 0 v / 95 | 0 v / 95 |
| bench_1 | `temporal_cut` | 0 v / 131 | 0 v / 99 | 0 v / 97 | 0 v / 96 | 0 v / 96 | 0 v / 95 |
| bench_2 | `uniform_gene` | 6 v / 59 | 0 v / 41 | 0 v / 40 | 0 v / 39 | 0 v / 39 | 0 v / 39 |
| bench_2 | `temporal_cut` | 6 v / 59 | 0 v / 43 | 0 v / 39 | 0 v / 39 | 0 v / 39 | 0 v / 38 |
| bench_3 | `uniform_gene` | 36 v / 102 | 6 v / 110 | 3 v / 92 | 3 v / 91 | 2 v / 88 | 2 v / 83 |
| bench_3 | `temporal_cut` | 36 v / 102 | 4 v / 86 | 4 v / 61 | 4 v / 49 | 3 v / 44 | 3 v / 44 |
| bench_4 | `uniform_gene` | 62 v / 231 | 14 v / 157 | 12 v / 167 | 10 v / 160 | 7 v / 141 | 7 v / 152 |
| bench_4 | `temporal_cut` | 62 v / 231 | 6 v / 167 | 5 v / 127 | 4 v / 108 | 3 v / 89 | 3 v / 82 |
| bench_5 | `uniform_gene` | 62 v / 366 | 15 v / 382 | 14 v / 370 | 13 v / 359 | 10 v / 362 | 10 v / 360 |
| bench_5 | `temporal_cut` | 62 v / 366 | 11 v / 311 | 9 v / 298 | 7 v / 291 | 7 v / 290 | 6 v / 294 |

### Population finale (médiane des graines)

| Instance | Croisement | Individus faisables (sur 100) | Coût moyen |
|---|---|---:|---:|
| bench_1 | `uniform_gene` / `temporal_cut` | 100 / 100 | 118 / 99 |
| bench_2 | `uniform_gene` / `temporal_cut` | 11 / 100 | 3 v + 160 / 45 |
| bench_3 à bench_5 | les deux | 0 à 9 | plusieurs millions |

Le coût moyen dépend du temps écoulé depuis le dernier restart, qui remplace la population par des individus aléatoires (environ 27 à 29 restarts par exécution).

### Individus évalués pour atteindre l'optimum

| | GA seul (graines qui l'atteignent) | Mémétique, croisement temporel (21 graines) |
|---|---|---|
| bench_1 | 85 600 à 383 350 (4 graines sur 14) | 36 (médiane, 21 graines sur 21) |
| bench_2 | 100 300 à 446 050 (6 graines sur 14) | 36 (21 sur 21) |
| bench_3 | jamais | 324 (13 sur 21) |
| bench_4 | jamais | 360 (16 sur 21) |

## 4. Interprétation

**Sur les petites instances, le GA seul trouve l'optimum ou s'en approche.** Sur bench_1 et bench_2, toutes les graines finissent à 1 à 3 de l'optimum, et 10 exécutions sur 28 l'atteignent. Le coût minimum et le coût moyen de la population descendent ensemble vers l'optimum (bench_1 : moyenne finale 99 avec `temporal_cut`, pour un optimum de 94 ; bench_2 : 45 pour 38). Le GA cherche donc bien par lui-même : l'algorithme mémétique n'est pas un solveur déguisé autour d'un GA inutile.

**Sur bench_3 à bench_5, il ne devient jamais faisable en 3 000 générations.** Le meilleur s'améliore encore à la fin (génération du meilleur entre 2 000 et 2 900 en médiane), mais lentement : sur bench_4, `temporal_cut` passe de 4 à 3 violations entre la génération 1 000 et la génération 3 000. Ces séries ne permettent pas de dire si le GA seul convergerait vers l'optimum avec plus de générations, seulement qu'il n'y arrive pas dans ce budget.

**Les violations restantes ne sont pas de même nature selon le croisement.** Avec `temporal_cut`, ce sont des quarts cassés par la coupe (violations structurelles), que la mutation `shift_start` ne sait pas réparer : sur bench_5, le meilleur individu de la graine 0 a 3 quarts cassés pour un coût de couverture de 290, proche de l'optimum de 267. Avec `uniform_gene`, qui ne casse aucun quart, ce sont des cellules découvertes. Dans le mémétique, la recherche locale répare justement les quarts cassés (D11) : c'est ce qui rend le croisement temporel utilisable.

**Le solveur multiplie l'efficacité par plusieurs ordres de grandeur en individus évalués.** Le mémétique atteint l'optimum de bench_1 et bench_2 en 36 individus évalués (médiane), contre 85 000 à 450 000 pour le GA seul ; il atteint aussi l'optimum de bench_3 et bench_4, que le GA seul n'approche pas. Chaque individu du mémétique coûte un appel au solveur : la comparaison n'est donc pas à effort égal. Mais elle montre ce que chaque composante apporte.

**Pour le rapport**, le cadrage qui en découle : l'hybride fait mieux que chacune de ses composantes utilisée seule.
- Le GA seul trouve les petites instances mais plafonne sur les grandes.
- La recherche locale seule, à partir d'individus aléatoires (10d, 1 graine sur 21 à l'optimum de bench_2) ou itérée (10e, 5 sur 21), reste bloquée.
- Le mémétique atteint l'optimum de bench_1 à bench_4.

Il ne fait pas mieux que CP-SAT monothread complet, qui reste devant à effort égal sur les 5 instances (`rapport/results.tex`).

## 5. Pourquoi le GA seul plafonne sur bench_3 à bench_5

**Question de Pascal** : est-ce un manque de diversité, en particulier de la population initiale ? Avec `temporal_cut`, la population n'a plus que 1 à 4 coûts distincts à la fin : elle a bien convergé vers un mauvais optimum local. Deux hypothèses ont été testées, avec 7 graines sur bench_3 à bench_5 (serveur, commit `b162a5e`) :
- **la diversité** : `ga_seul_pop500`, population 500 et 600 générations, soit les mêmes 450 000 individus évalués ; redémarrage après 20 générations sans amélioration ;
- **les pas manquants** : `ga_seul_mutations`, une mutation qui tire au hasard entre `shift_start`, `activity` (change l'activité d'un bloc) et `block_boundary` (déplace la frontière entre deux blocs).

### Meilleur coût après 450 000 individus évalués (médiane des graines)

| Instance | Base (`ga_seul_temporel`) | Mutations mélangées | Population 500 |
|---|---|---|---|
| bench_3 | 3 v + 33 | 3 v + 21 (5 graines mieux, 2 moins bien, p = 0,47) | 2 v + 45 (5 / 2, p = 0,22) |
| bench_4 | 3 v + 92 | 3 v + 85 (5 / 2, p = 0,30) | 3 v + 74 (5 / 2, p = 0,16) |
| bench_5 | 6 v + 327 | 5 v + 287 (5 / 2, p = 0,27) | 5 v + 315 (5 / 2, p = 0,22) |

Aucune des 42 exécutions ne devient faisable. Coûts distincts dans la population à la fin : 1 à 2 avec les mutations mélangées, 30 à 180 avec la population de 500.

### Lecture

**Les deux leviers aident un peu, aucun ne lève le plateau.** Chacun améliore 5 graines sur 7 sur chaque instance, sans qu'aucune différence soit significative. La population de 500 garde beaucoup de diversité (30 à 180 coûts distincts contre 1 à 4), et plafonne pourtant au même niveau : **la diversité n'est pas la cause principale.** Les mutations mélangées donnent un meilleur coût de couverture, mais autant de violations.

**La cause est une barrière de faisabilité.** Les violations qui restent sont presque toutes des quarts dont la durée (fin − début) sort des bornes (13 à 24 sur 7 graines selon la série, puis quelques écarts trop courts entre pauses). Le croisement temporel les crée en raccordant le début d'un quart à la fin d'un autre. Aucune mutation ne change la durée totale d'un quart : `shift_start` le translate, `block_boundary` conserve la somme des durées, `activity` ne touche pas aux durées. Seul un croisement qui remplace le gène en entier peut réparer un tel quart, et il change alors la couverture ailleurs.

Le coût pénalisé rend ces compromis stables. Un quart cassé coûte 10⁶, autant qu'une cellule quasi dure découverte. Sur bench_3 à bench_5, couvrir toutes les cellules avec des quarts valides demande de déplacer plusieurs quarts ensemble. Avec `uniform_gene`, qui ne casse aucun quart, le GA plafonne aussi, avec des cellules découvertes au lieu de quarts cassés. Le GA trouve des horaires qui échangent quelques violations contre une bonne couverture, puis aucun pas d'un seul gène n'améliore le coût.

**Pour le rapport** : c'est exactement ce que la recherche locale apporte au mémétique. Elle libère des employés entiers et réoptimise ensemble leurs jalons et leurs activités sous les contraintes dures (D11). Elle fait donc d'un coup les pas coordonnés que le GA seul ne peut pas faire. La chute de bench_1 et bench_2 à bench_3 tient au nombre d'activités et d'employés : plus il y en a, plus la faisabilité demande de coordination.

## 6. Deux leviers sur la barrière : le tirage des quarts et le raccord propre

**Le tirage des quarts** (question de Pascal). `random_gene` distribue le surplus des durées période par période : la loi est multinomiale et concentrée autour de la répartition égale. Sur bench_4, 35 % des 33 714 structures valides ne sortent jamais en 200 000 tirages. Les quarts des meilleures solutions du mémétique sont déséquilibrés (plus long bloc médian de 11 à 14,5 périodes), et 10 à 100 fois moins probables sous ce tirage qu'en tirage uniforme. Option `duration_sampling = "uniform"` : chaque structure valide également probable.

**Le raccord propre** (question de Pascal : compenser la casse du croisement temporel). Avec `junction = "clean"`, un quart dont le raccord est infaisable prend le découpage faisable le plus proche ; deux parents faisables donnent des enfants faisables. Sans solveur, le GA ne crée alors plus de quart cassé.

Séries de 7 graines sur bench_3 à bench_5 (serveur, commits `3f7ba9d` et `44df908`), réglages des témoins sauf le levier.

### Meilleur coût après 450 000 individus évalués (médiane ; graines faisables)

| Instance | `uniform_gene` | + tirage uniforme | `temporal_cut` | + tirage uniforme | **`temporal_cut`, raccord propre** |
|---|---|---|---|---|---|
| bench_3 (16) | 2 v + 83 (0/7) | 1 v + 96 (1/7) | 3 v + 33 (0/7) | 2 v + 73 (0/7) | **52 (5/7)** |
| bench_4 (10) | 7 v + 130 (0/7) | 5 v + 141 (0/7) | 3 v + 92 (0/7) | 3 v + 97 (0/7) | **86 (4/7)** |
| bench_5 (267) | 10 v + 343 (0/7) | 6 v + 367 (0/7) | 6 v + 327 (0/7) | 5 v + 294 (0/7) | **2 v + 313 (0/7)** |

Coûts des graines faisables avec le raccord propre : 45 à 54 sur bench_3, 53 à 86 sur bench_4. Aucune graine n'atteint l'optimum.

Comparaisons graine par graine :
- tirage uniforme : avec `uniform_gene`, mieux sur 5, 5 et 7 graines sur 7 (bench_5 : p = 0,016) ; avec `temporal_cut`, pas d'effet (p de 0,47 à 0,81) ;
- raccord propre contre le raccord libre : mieux sur 5, 7 et 5 graines (bench_4 : p = 0,016 ; bench_5 : p = 0,078) ; contre `uniform_gene` : mieux sur 6, 6 et 7 graines (bench_4 : p = 0,031 ; bench_5 : p = 0,016).

Le raccord propre ne laisse aucune violation structurelle : il ne reste que des cellules découvertes (7, 4 et 18 au total sur les 7 graines, contre 21 à 36 quarts cassés avec le raccord libre).

### Lecture

**Le raccord propre lève la barrière sur bench_3 et bench_4.** C'est le premier levier qui rend le GA seul faisable au-delà de bench_2 : 9 exécutions sur 14. La barrière venait bien des quarts cassés que rien ne répare sans solveur. Une fois la recherche gardée dans la région structurellement faisable, la cohérence temporelle du croisement temporel fait mieux que `uniform_gene`. Le GA seul reste loin de l'optimum (bench_4 : 53 au mieux, pour 10) et ne devient pas faisable sur bench_5.

**Le même opérateur s'inverse selon qu'il y a une recherche locale ou non.** Dans le mémétique, le raccord propre perdait (bench_4 : médiane 12 contre 10, p = 0,005, `croisement_raccord_propre.md`) : la casse donne à la recherche locale un grand sous-problème autour de la coupe, et c'est ce qui fait gagner le croisement temporel. Sans recherche locale, la même casse n'est qu'une violation de plus. Pour le rapport, c'est l'illustration la plus nette de la thèse : la valeur d'un croisement dépend de ce que la recherche locale peut faire de ses enfants.

**Le tirage uniforme aide quand les quarts viennent de l'initialisation.** `uniform_gene` ne fait que recombiner des quarts entiers : il ne peut composer un horaire qu'avec les quarts tirés au départ et aux redémarrages. Lui donner les quarts déséquilibrés des bonnes solutions l'améliore nettement sur bench_5. Avec le raccord libre, le tirage ne change rien : les quarts cassés dominent.

## 7. Accouplement complémentaire

**Question** (Pascal, 2026-12-06) : le rejeu des graines faisables montre que le croisement comble les trous de couverture de deux parents complémentaires. Choisir les partenaires selon cette complémentarité aide-t-il le GA seul ?

**Séries** : `bench{3..5}_ga_seul_complementaire`, 7 graines, serveur, commit `ceca7a4`. Réglages de `bench{3..5}_ga_seul_raccord_propre` sauf le sélecteur de parents : `complementary_pairs` (`ComplementaryPairSelector`, 4 candidats). Le second parent est le candidat dont l'enfant prédit (coûts par période d'un parent avant la coupe, de l'autre après, meilleure coupe) bat le plus le meilleur des deux parents.

Le levier est bien engagé : un candidat complémentaire est trouvé pour 88 % des couples sur bench_3, 98 % sur bench_4 et bench_5 (replis : 11,8 %, 1,7 %, 1,5 %). Le nombre de restarts ne change pas (26 à 28).

| Instance (optimum) | Référence, raccord propre | Accouplement complémentaire | Mieux / pire (coût pénalisé) | p |
|---|---|---|---|---:|
| bench_3 (16) | 52 ; 5/7 faisables (45 à 54) | 52 ; 4/7 faisables (35 à 52) | 4 / 3 | 0,94 |
| bench_4 (10) | 86 ; 4/7 faisables (53 à 86) | 1 v + 70 ; 3/7 faisables (51 à 68) | 1 / 6 | 0,27 |
| bench_5 (267) | 2 v + 313 ; 0/7 faisables | 1 v + 342 ; **1/7 faisable (328)** | 3 / 4 | 0,69 |

Médianes à 450 000 individus évalués. Violations restantes, graine par graine, sans écart significatif : bench_5, 11 violations en tout contre 18 (p = 0,5) ; bench_3, 6 contre 7 ; bench_4, 4 contre 4.

**Lecture** : aucun effet significatif. Les graines faisables de bench_3 finissent un peu plus bas (35 à 52 contre 45 à 54), et une graine de bench_5 devient faisable, la première du GA seul sur cette instance, mais d'autres graines perdent la faisabilité ; bench_4 penche plutôt du mauvais côté. Choisir des partenaires complémentaires ne suffit pas : comme dans le mémétique, où la mesure montrait que les paires complémentaires abondent et que la jonction coûte plus que le gain prédit, la complémentarité « bon matin, bon après-midi » n'est pas ce qui manque. Le plateau tient à la diversité, que seuls les restarts renouvellent.

## 8. Restart continu (structure par âge, d'après ALPS)

**Question** (Pascal, 2026-12-06) : répartir l'effort des restarts sur toutes les générations, au lieu de restarts brutaux ?

**Séries** : `bench{3..5}_ga_seul_alps`, 7 graines, serveur, commit `d85114a`. Réglages de `bench{3..5}_ga_seul_raccord_propre`, sauf : 5 immigrants par génération, 30 places sur 100 réservées aux lignées de moins de 20 générations (`AgeLayeredSurvivorSelector`), 30 % des couples de parents tirés parmi les jeunes (`age_layered_tournament`), aucun restart. Comparaison à 450 000 individus évalués, immigrants compris (155 individus par génération contre 150).

| Instance (optimum) | Référence, restarts brutaux | Restart continu (ALPS) | Mieux / pire | p |
|---|---|---|---|---:|
| bench_3 (16) | 52 ; 5/7 faisables | 1 v + 76 ; 1/7 faisable | 1 / 6 | 0,22 |
| bench_4 (10) | 86 ; 4/7 faisables | 3 v + 82 ; 0/7 faisable | 0 / 7 | 0,016 |
| bench_5 (267) | 2 v + 313 ; 0/7 | 7 v + 315 ; 0/7 | 0 / 7 | 0,016 |

Violations restantes, total sur les 7 graines : bench_3, 14 contre 7 ; bench_4, 21 contre 4 ; bench_5, 51 contre 18.

| Instance | Coûts distincts dans la population (moyenne sur les générations, médiane sur les graines) | Restarts |
|---|---|---|
| bench_3 | 24,6 contre 10,2 | 0 contre 27 à 28 |
| bench_4 | 28,6 contre 14,7 | 0 contre 26 à 28 |
| bench_5 | 25,3 contre 10,5 | 0 contre 22 à 28 |

**Lecture** : le restart continu fait nettement moins bien que les restarts brutaux (pire sur 7 graines sur 7 sur bench_4 et bench_5), alors que la population est deux fois plus diverse. La diversité seule n'est donc pas le levier. Le restart brutal réunit d'un coup l'élite et une population entièrement neuve, qui évoluent ensemble ; le rejeu des graines faisables (DEVLOG, 2026-12-06) montre que c'est ce brassage concentré, 6 à 10 générations après le restart, qui produit les franchissements. Étalé, l'apport neuf (5 immigrants par génération) se dilue : les jeunes lignées mûrissent dans une couche de 30 places, sans jamais former une population neuve assez grande pour combler les trous de l'élite. Le pilote l'annonçait (bench_4, 600 générations) ; à 3 000 générations, l'écart se creuse.

## 9. Données

70 résultats (`bench{1..5}_ga_seul_{uniforme,temporel}_s*`, environ 2,7 Mo chacun, 186 Mo en tout), 42 pour la section 5 (`bench{3..5}_ga_seul_{mutations,pop500}_s*`) et 63 pour la section 6 (`bench{3..5}_ga_seul_{uniforme,temporel}_quarts_uniformes_s*`, `bench{3..5}_ga_seul_raccord_propre_s*`) 21 pour la section 7 (`bench{3..5}_ga_seul_complementaire_s*`) et 21 pour la section 8 (`bench{3..5}_ga_seul_alps_s*`), **gardés hors du dépôt** par décision de Pascal (2026-12-05) : sur le serveur (`experiments/results/2026-12-05/`) et sur le Mac de Pascal ; `.gitignore` les exclut. Leurs entrées sont dans l'EXPLOG.

La synthèse versionnée est dans `rapport/data/ga_seul_convergence_bench*.csv` : médianes sur les graines du coût minimum et du coût moyen de la population, une génération sur 5, pour les deux croisements. Elle vient de :

    python -m experiments.analysis.export_ga_seul_convergence

La figure du rapport (`rapport/figure_ga_seul.tex`, `\label{fig:ga_seul}`) la lit avec pgfplots. Les autres tableaux viennent de `cost_statistics` (`total_min`, `total_mean`, `feasible_count`) et de `best.cost` des fichiers de résultats.
