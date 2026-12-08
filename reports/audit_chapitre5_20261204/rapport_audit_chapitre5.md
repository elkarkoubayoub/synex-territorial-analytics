# Audit de préparation du chapitre 5

Territoires Access · Datathon Data-Territoires 2026 · Tanger-Tétouan-Al Hoceïma · 4 décembre 2026

## Résumé exécutif

**GO CONDITIONNEL.** Le projet permet de consolider les temps d’accès et la population éloignée sur le périmètre estimé. La réalisation complète dépend d’une matrice origine–destination, d’une définition stable de la demande et de l’admission des sites candidats. Le graphe routier correct est déjà présent. Ses temps reproduisent les **7 817 estimations publiées**, et un contrôle direct de 80 trajets confirme les temps et distances sur ce réseau. Les mesures restent des estimations routières.

Le référentiel contient **3 017 douars, 129 communes rurales, 8 provinces ou préfectures, 1 382 463 habitants et 320 093 ménages**. Par service, seulement **783 814 à 784 007 habitants** disposent d’un temps (~56,7 %). La couverture des estimations, la géolocalisation des douars et l’existence d’une géométrie communale sont trois mesures distinctes.

| Section | Statut | Justification |
|---|---|---|
| 5.1 Temps minimal d’accès | PARTIAL | Minima vérifiés sur le graphe publié. 29 communes sans estimation et définition communale à expliciter. |
| 5.2 Population mal desservie | READY | Calcul et sensibilité possibles avec dénominateurs explicites et bornes sur le périmètre RGPH. |
| 5.3 2SFCA | BLOCKED | Les temps vers tous les établissements accessibles manquent. |
| 5.4 Architecture analytique | PARTIAL | Sources et restitution existantes. Chaîne analytique, verrouillage des dépendances et rejeu historique à compléter. |
| 5.5 K-Means | BLOCKED | 2SFCA absent, détour à valider et périmètre des communes classables à définir. |
| 5.6 MCLP | BLOCKED | Solveur disponible. Sites candidats admissibles, budgets et temps associés à constituer. |

## 1. Périmètre, état du projet et chaîne de preuve

La référence de structure est `docs/Documentation.1.pdf`, chapitre 5, pages physiques 11 à 13, pages imprimées 10 à 12. Le document de 15 pages a été lu à partir de la copie jointe à la conversation. Les deux copies locales, dans `docs/` et à la racine du dossier parent, ont le même SHA-256 `8f4c1588ff52e15a8c3e3211ba17680f46234fce1b981c892e263c90d8097c5c`. Le README racine décrit l’ingestion, la normalisation, le rapprochement et la validation, et le README du dashboard décrit la restitution depuis `fiable_20261203/`.

La revue a porté sur `data/raw`, `data/interim`, `data/processed`, `data/external`, `notebooks`, `scripts`, `src`, `tests`, `config`, `reports`, `outputs`, les exports V5 et fiables, les archives candidates et le dashboard. Les recherches locales et l’inventaire des deux ZIP accessibles (`../projet_complet.zip` et `v5_20261203/Accessibilite_hybride_V5_20261203.zip`) n’ont retrouvé ni `AGENTS.md`, ni `CLAUDE.md`, ni livrables V7 ou V7-B, ni matrice OD du chapitre 5. Les deux premiers figurent dans le manifeste comme entrées historiques, mais leur contenu est indisponible dans cette copie. Les archives ont été listées sans extraction. Le dossier `archive/` évoqué par le README n’est pas présent dans cette copie. Les journaux et documents historiques servent à expliquer les choix, et les contrôles ci-dessous reposent sur les artefacts locaux.

Le point d’entrée réel du dashboard lit `fiable_20261203/trajets_hybrides_fiable.csv`. Le manifeste contient 27 entrées et 9 sorties. Les **9/9 sorties** et **18/27 entrées** ont une copie de même empreinte. Les 9 entrées sans copie identifiée sont `AGENTS.md`, `CLAUDE.md`, le CSV RGPH historique, la couche communale ADM3, le GeoJSON historique RGPH, le rapport et le manifeste de l’audit fiable amont, ainsi que `reseau_audit.py` et `auditer_fiable.py`. Plusieurs copies vérifiées ont changé d’emplacement. Le script `fiable_20261203/accessibilite_fiable.py` déduit la racine à partir de son ancien emplacement, dépend du module historique `reseau_audit` et pointe vers des chemins absents. Son rejeu intégral est bloqué dans cette copie. Le contrôle indépendant du graphe et des exports, exécuté pendant cet audit, contourne cette dépendance pour vérifier les résultats existants.

`v5_20261203` fournit les 129 points de référence communaux et une variante de routage. Le rapport V5 annonce un graphe de 110 445 nœuds, des seuils de 500 m ou 2 km et une couverture intégrale. Cette variante et les résultats fiables ont des hypothèses différentes. Le cache V5 n’est pas retenu pour reproduire les temps actifs. Les anciens fichiers `optimized` servent de traces et de références, selon leur champ d’application.

## 2. Demande démographique et géographie

La sélection des lignes dont le code est numérique dans chacun des deux onglets thématiques du XLSX RGPH 2024 fournit exactement 3 017 codes distincts. Les codes sont des chaînes de **12 caractères pour 559 douars et 13 pour 2 458**. Les identifiants communaux actifs ont 7 ou 8 caractères et correspondent aux préfixes de tous les codes des douars. La jointure `code_commune_v5` retrouve 129 points sur 129, avec 98 variantes de code entre l’identifiant V5 et l’identifiant actif. Le rapprochement des communes de l’export démographique se fait sur le couple province–commune, et retrouve les 129 groupes avec les mêmes populations, ménages et nombres de douars. La population de chaque douar est identique dans les exports de trajets. Il n’y a aucun code manquant, aucun doublon douar-service et aucun écart de population ou de ménage entre les deux onglets et `douars_hcp.csv`. Les six champs historiques de distance RGPH sont chacun absents pour 587 douars. Les effectifs désignent le référentiel des douars ruraux, selon le périmètre annoncé dans le classeur.

Le fichier des géolocalisations dites fiables contient **1 442 propositions** distinctes avec coordonnées, dont 1 123 `Exact` et 319 `Forte`. Aucun doublon d’objet OSM ni de coordonnées exactes n’a été détecté dans ce sous-ensemble. Le rapport historique indique 1 391 contrôles d’inclusion réussis et 610 rattachements admis sous 1 km. La couche ADM3 historique manquante empêche de certifier à nouveau ces deux contrôles de bout en bout. Dans les trajets actuels, 595 ou 596 douars selon le service utilisent effectivement une origine individuelle.

Les 8 polygones provinciaux et les 146 polygones communaux OSM sont valides au test topologique en EPSG:4326. La clé `(element,id)` relie les 108 correspondances HCP–OSM à des géométries, dont 90 appariements exacts et 18 flous. Les 21 communes sans correspondance représentent **172 066 habitants** (~12,4 % du référentiel). La choroplèthe courante ne peut tracer qu’au plus 108 communes. Les agrégats tabulaires peuvent garder les 129 codes. Un appariement géométrique ne garantit ni une couverture suffisante ni l’exactitude administrative de la frontière. Éviter d’écarter les communes sans polygone de l’analyse statistique en utilisant un filtre cartographique.

## 3. Offre et rattachement

| Service | Lignes contrôlées | Admis | Nœuds distincts | Provinces avec offre admise | Écart de rattachement médian / maximum |
|---|---:|---:|---:|---:|---:|
| Primaire | 472 | 396 | 340 | 6 | 50,7 / 989,7 m |
| Collège | 237 | 227 | 219 | 8 | 42,0 / 664,1 m |
| Lycée | 161 | 158 | 153 | 7 | 43,2 / 966,4 m |
| Santé OSM | 81 | 81 | 77 | 7 | 40,5 / 241,5 m |
| Cliniques OSM | 16 | 16 | 16 | 3 | 26,8 / 159,4 m |

Les 967 lignes comprennent 89 rejets pour rattachement au-delà de 1 000 m. Pour chaque service, les admissions ont un identifiant distinct, des coordonnées et un nœud présent dans le graphe. Aucun doublon exact de coordonnées n’apparaît à l’intérieur de chaque service admis. Des établissements distincts partagent parfois le même nœud. Les 16 cliniques de la vue dédiée figurent déjà dans la santé OSM, qui comprend 65 hôpitaux et 16 cliniques. Les sources des admissions sont les primaires MENPS appariés à OSM, et les collèges, lycées et équipements sanitaires OSM repris du périmètre V5. Les observations restent limitées à ces classes et à leur exhaustivité locale.

Le registre scolaire MENPS de juillet 2026 local contient 1 324 établissements, dont 890 primaires, 250 collèges et 184 lycées. Le référentiel spatial contient 709 lignes munies de coordonnées OSM. Les statuts du référentiel sont principalement en attente de validation ou sans localisation. Les classeurs MENPS inspectés ne contiennent ni effectifs ni capacités d’accueil. Le champ `capacity` de l’extraction scolaire OSM est vide pour ses 1 617 lignes. Le registre MSPS ESSP 2025 local contient 282 structures régionales de soins de santé primaire. Les 282 identifiants sont uniques et le référentiel spatial correspondant ne contient aucune coordonnée validée ni valeur de capacité. Le jeu sanitaire actif décrit donc l’offre locale OSM d’hôpitaux et de cliniques. Les lits, personnels et capacités ne sont pas documentés de manière exploitable dans les tables actives.

## 4. Graphe dirigé et contrôle de Dijkstra

Le fichier `data/processed/network/ttah_road_network.graphml` fait 109 432 616 octets. Son SHA-256 est `bd513954efd823842acb6ddf01046d13efec35c862833615f2b445847173b51e`, identique à celui de l’entrée historique. Le GraphML indique OSMnx 2.2.0, EPSG:4326 et une création le 29 novembre 2026. Le contrôle XML et SciPy a compté **60 688 nœuds, 163 027 arcs et 161 965 couples orientés** après sélection du plus faible temps puis de la plus petite longueur entre arcs parallèles. Il compte **95 composantes faibles** (principale 60 432 nœuds) et **150 composantes fortes** (principale 60 383 nœuds).

Tous les poids contrôlés sont positifs et finis. Les longueurs vont de 0,652 m à 30 274,9 m (médiane 50,1 m). Les vitesses vont de 15 à 120 km/h (médiane 30). Les temps vont de 0,039 à 3 632,987 s (médiane 5,925 s) et suivent la conversion `3,6 × longueur_m / vitesse_km_h`. Les coûts sont exprimés en secondes, les sorties en minutes. Les distances sont les longueurs de l’itinéraire minimisant le temps. Entre les nœuds et les points géographiques, les écarts de rattachement restent séparés. Côté origines calculées, la médiane globale par service avoisine 528 m, le p95 911 m et le maximum 994 m.

Sur les cinq services, un Dijkstra multi-source du graphe inversé a reproduit les **7 817/7 817** temps publiés pour les nœuds exportés, avec un écart maximal inférieur à 10⁻⁹ minute. Les **80** trajets du fichier de contrôle, 40 individuels et 40 communaux, ont été recalculés en sens origine→destination. Les écarts maximaux à l’export étaient inférieurs à 10⁻⁹ minute et 10⁻⁹ km. Les identifiants de tous les nœuds de départ et des destinations admises appartiennent au graphe, et chaque établissement sélectionné existe dans les admissions du même service. Les relectures valident la cohérence de l’algorithme sur ce réseau, sans mesure de trajet de terrain.

Le code `accessibilite_fiable.py` utilise Dijkstra multi-source sur le réseau inversé pour sélectionner la meilleure destination. `notebooks/accessibility_optimized.ipynb` emploie aussi cette stratégie. Deux anciens notebooks école et santé appellent le multi-source sur `G`, ce qui doit être contrôlé avant toute réutilisation sur un réseau dirigé. L’export actif conserve **une seule destination minimale par douar et service**. Les fichiers communaux V5 conservent eux aussi des minima. Aucune matrice complète ni creuse n’a été retrouvée.

### Préparer une matrice avec le réseau existant

Regrouper les départs et destinations par nœud sans perdre les identifiants métier. Exécuter Dijkstra sur le réseau inverse depuis les nœuds des destinations par lots et garder les paires jusqu’à 3 600 s pour les scénarios de 15–60 min. Si les nœuds de départ sont moins nombreux, router depuis eux sur le réseau direct. Contrôler les résultats par Dijkstra direct et reproduire les minima pour une politique de rattachement identique. Stocker les paires et une table de statut d’origine. Un coût de zéro entre deux objets rattachés au même nœud est valide. Pour différencier paire au-delà du seuil et paire inaccessible, prévoir un indicateur distinct ou un contrôle de joignabilité dirigée.

Ordres de grandeur mesurés sur la machine pendant l’audit. L’analyse XML complète a pris ~23 s. Douze nœuds cibles jusqu’à 60 minutes ont pris ~0,09 s et 5,8 Mo de tampon dense temporaire. Un lot de 64 nœuds produit ~31 Mo de tampon. Pour les 736 nœuds cibles de l’offre active, une extrapolation linéaire donne ~6 s pour le noyau routier, hors lecture et export. Prévoir **une à cinq minutes** pour un prototype avec I/O et contrôles, à mesurer. Les 595 nœuds d’origine observés × 736 nœuds cibles donnent au plus 437 920 paires de nœuds et environ 7 Mo bruts à 16 octets par paire, hors métadonnées et index. Prévoir 50 à 100 Mo de marge de travail pour le scénario actif. Chaque structure CSR du graphe nécessite ~2,2 Mo, auxquels s’ajoutent les objets du parseur, les index et les tampons. Avec des lots de 64 et sans conserver l’arbre XML entier, l’objectif est de rester sous 1 Go de mémoire pour ce calcul, à confirmer par profilage du pipeline. L’espace libre observé sur C: était d’environ 1,74 Go. Les estimations doivent être refaites pour toute extension du réseau ou du nombre de sites.

## 5. Analyse par section

### 5.1 Temps minimal d’accès

| Service | Douars individuels / habitants | Douars estimés par commune / habitants | Douars sans trajet / habitants | Moyenne pondérée |
|---|---:|---:|---:|---:|
| Primaire | 596 / 393 243 | 968 / 390 764 | 1 453 / 598 456 | 18,47 min |
| Collège | 596 / 393 243 | 968 / 390 764 | 1 453 / 598 456 | 15,31 min |
| Lycée | 595 / 393 050 | 968 / 390 764 | 1 454 / 598 649 | 19,72 min |
| Santé OSM | 595 / 393 050 | 968 / 390 764 | 1 454 / 598 649 | 32,64 min |
| Cliniques OSM | 595 / 393 050 | 968 / 390 764 | 1 454 / 598 649 | 76,81 min |

Pour chaque service, 100 communes sur 129 ont au moins un douar estimé, 64 atteignent 50 % de population estimée et 62 atteignent 100 %. Les huit provinces sont représentées. Les 968 douars à origine communale utilisent 61 couples commune–nœud par service. Les lignes sans estimation sont dominées par le rattachement communal au-delà de 1 km, avec 1 435 ou 1 436 lignes selon le service. Les 18 autres lignes de chaque service combinent une origine communale admise et aucun chemin depuis les nœuds examinés dans le seuil de rattachement. Aucun temps négatif ni incohérence entre disponibilité du temps et mode n’a été observé. Les temps nuls sont au nombre de 97 en primaire, 70 au collège, 20 au lycée et 0 en santé et cliniques.

Le temps d’une commune depuis un point communal unique tel que décrit au §5.1 et la moyenne pondérée des estimations hybrides des douars sont deux indicateurs calculables selon des politiques différentes. Le CSV contient la deuxième matière première et ne fournit pas un temps communal strict pour les 129 communes au même standard de routage. Le fichier communal V5 utilise un autre réseau et un autre seuil. Pour un tableau hybride, garder un statut d’estimation par douar, une moyenne pondérée et les effectifs.

### 5.2 Population mal desservie

Soit P la population totale dans le périmètre, E la population avec une estimation valide, U = P − E et L la population estimée au-dessus du seuil. La part d’éloignement parmi les estimés est L/E, la couverture des estimations E/P et les bornes logiques sur la part d’éloignement dans toute la population sont L/P et (L+U)/P. Elles décrivent l’incertitude liée aux temps manquants pour ce modèle et pas l’erreur des temps modélisés. Un trajet exactement au seuil est couvert, et aucune valeur manquante ne peut être classée par ce seul motif.

| Service | Population estimée | >15 min | >30 min | >45 min | >60 min | >30 min parmi estimés |
|---|---:|---:|---:|---:|---:|---:|
| Primaire | 784 007 | 285 399 | 153 759 | 101 404 | 69 253 | 19,61 % |
| Collège | 784 007 | 306 666 | 102 186 | 42 605 | 0 | 13,03 % |
| Lycée | 783 814 | 336 933 | 147 343 | 92 456 | 61 195 | 18,80 % |
| Santé OSM | 783 814 | 576 386 | 330 458 | 206 504 | 129 502 | 42,16 % |
| Cliniques OSM | 783 814 | 746 051 | 633 166 | 545 815 | 458 280 | 80,78 % |

Les effectifs couverts au seuil sont E − L. La moyenne du tableau précédent est pondérée seulement sur E. Les agrégations par commune et province utilisent les mêmes formules. Le chargeur et la fonction du dashboard, exécutés sans interface, reproduisent les effectifs à 30 minutes des cinq services. Ils séparent les populations estimées et sans estimation. Ses seuils vont de 10 à 120 minutes par pas de 5, avec 30 minutes par défaut. Son classement communal utilise 50 % de couverture d’estimation par défaut. Ces valeurs sont des hypothèses analytiques. Exiger une ligne unique par douar dans le service avant agrégation et éviter de sommer des populations entre les services.

### 5.3 Méthode 2SFCA

Pour chaque établissement j, calculer le ratio Rⱼ = Sⱼ / Σᵢ Pᵢ sur les origines i dont le temps vers j est inférieur ou égal au seuil. Pour chaque origine, sommer les Rⱼ des établissements accessibles. La version Sⱼ = 1 mesure une offre en **établissements par habitant** sur ce périmètre, éventuellement rapportée à 10 000 habitants. Un établissement à demande nulle doit être identifié et traité sans division par zéro. L’origine routable sans établissement dans le seuil obtient un score nul. L’origine non évaluée garde un score manquant.

Le mode hybride actuel choisit parfois son nœud selon le service, dont 4 lignes de repli vers un autre nœud communal par service. Il faut figer la politique d’origine et l’appliquer avant de constituer les bassins. Agréger les poids au nœud pour chaque scénario après avoir garanti une affectation unique par douar. Sous-couvrir la demande peut gonfler les ratios. Sous-couvrir l’offre peut abaisser le score. Rapporter la part de demande exclue et comparer les hypothèses de raccordement, de service couvert et d’offre à la frontière. Les minutes vers le meilleur établissement ne donnent pas les ensembles d’établissements nécessaires aux deux étapes.

### 5.4 Architecture du module analytique

L’ETL, les rapprochements, le réseau et la restitution existent en modules ou notebooks. Le code réutilisable comprend `src/ingestion`, `src/normalisation`, `src/spatial` et `src/validation`. `config/settings.py` centralise une partie des paramètres. Il faut expliciter les projections par scénario. Les documents du projet utilisent EPSG:26191 et le rejeu fiable décrit un contrôle en UTM 30N. Les utilitaires historiques doivent être reliés à un contrat d’entrée versionné avant tout lancement. Les 9 tests unitaires actuels ont réussi. Ils concernent la géolocalisation des référentiels et ne valident pas à eux seuls les futurs modules analytiques.

```mermaid
flowchart TD
  A["RGPH, origines et offre"] --> B["Graphe et matrice des temps"]
  B --> C["Minima, éloignement et 2SFCA"]
  C --> D["Typologie K-Means"]
  B --> E["Scénarios MCLP"]
  C --> E
  D --> F["Tables et cartes pré-calculées"]
  E --> F
  C --> F
```

Le routage doit être mutualisé entre seuils et services, puis vérifié par des tests de direction, de minima, de conservation de la population, de seuil et de jointure. Le plan associé fixe les contrats des tables et les conditions de validation. L’intégration Streamlit reste une couche de lecture et de calcul d’indicateurs légers.

### 5.5 K-Means

| Variable | Source et unité | Disponibilité et distribution indicative |
|---|---|---|
| Temps d’accès scolaire | `minutes_reseau` par service, agrégation communale pondérée | 29/129 communes sans estimation dans chaque service. Médiane et intervalle interquartile des moyennes communales de 11,68 [5,56–20,65] min au primaire, 12,93 [6,95–19,76] au collège et 13,98 [9,38–23,41] au lycée. |
| Temps d’accès santé | Même champ, service `sante`, min | 29/129 communes sans estimation. Médiane communale 26,90 min [17,33–48,91]. Offre hôpitaux et cliniques OSM. |
| Score 2SFCA | OD puis Sⱼ, établissements par habitant en offre unitaire | Indisponible pour 129/129. Distribution à produire après construction des bassins. |
| Part au-dessus du seuil | `minutes_reseau`, `population` et indicateur dashboard, % des habitants estimés | 29/129 communes sans taux par service. La sensibilité régionale figure en 5.2. À 30 min et sur les 100 communes estimées, la médiane et l’intervalle interquartile valent 0 % [0–18,28] au primaire, 0 % [0–3,23] au collège, 0 % [0–20,47] au lycée et 31,52 % [0–100] en santé. |
| Indice de détour | Distance du trajet le plus rapide / distance directe sur les mêmes extrémités, sans unité | Pas de variable validée. L’export contient les distances réseau et les coordonnées hors réseau. La comparaison brute donne 210 ratios inférieurs à 1 en primaire et 9 en santé. |

Le détour brut illustre l’incohérence d’extrémités entre une longueur entre nœuds et une distance directe entre points géographiques. Calculer la distance géodésique entre les deux mêmes nœuds, ou modéliser explicitement les deux raccordements. Traiter les distances directes nulles ou très faibles et documenter le nombre de ratios exclus. Le détour rapporté est celui de l’itinéraire le plus rapide. Un contrôle WGS84 entre nœuds, hors distances directes inférieures à 100 m (117 lignes primaires et aucune en santé), donne une médiane de 1,541 au primaire et 1,599 en santé. Aucun ratio ainsi calculé n’est inférieur à 0,99 dans les cinq services. Les valeurs extrêmes et la pondération communale restent à traiter.

Une table de 129 communes peut être assemblée, avec statuts de disponibilité par variable. Tester plusieurs seuils minimaux de couverture et signaler les communes non classées. Publier les distributions, valeurs extrêmes et corrélations. Standardiser les variables après le choix du périmètre, comparer la suppression et l’imputation justifiée de champs secondaires, puis examiner plusieurs k avec méthode du coude, silhouette et Davies–Bouldin. Évaluer la stabilité entre graines, sous-échantillons et scénarios, fixer `random_state` et `n_init`, puis décrire les profils dans les unités d’origine. Les quatre profils du PDF servent à l’interprétation.

### 5.6 MCLP

Les 129 points communaux de V5 sont géoréférencés et appariés aux codes actifs. Leurs nœuds et écarts historiques sont liés au scénario V5. Le contrôle du nœud le plus proche sur le graphe actif, en UTM 30N, donne 24 points à 500 m ou moins, 62 à 1 000 m ou moins et 101 à 2 000 m ou moins, avec une médiane de 1 038 m. Ce contrôle précède la vérification des polygones et de la connectivité. Ils peuvent constituer des candidats de départ après nouveau contrôle sur le graphe actif. Les douars admissibles ou des sites identifiés sur le terrain constituent des variantes. La constructibilité, les droits d’usage et l’admissibilité administrative nécessitent des preuves distinctes. Le test d’optimisation jouet aboutit avec `scipy.optimize.milp` et HiGHS embarqué. PuLP et OR-Tools sont absents. Le solveur n’est donc pas le blocage pour modéliser les scénarios.

Pour un seuil τ par service, établir la couverture existante Aᵢ et la matrice binaire Cᵢⱼ = 1[tᵢⱼ ≤ τ] de la demande estimable vers chaque candidat. Fixer p et les contraintes de sites. Maximiser le gain sur les habitants non déjà couverts, avec au plus une couverture par origine et la contrainte de budget prévue. Recalculer la couverture avant/après à partir de la sélection et publier les gains par province, la demande restant hors seuil et la demande sans estimation. Comparer l’objectif régional à un maximin des gains provinciaux rapportés à la demande mal desservie estimable, ou introduire une contrainte minimale d’équité et étudier sa faisabilité. Prévoir une grille de p et de seuils et une comparaison du coût d’équité en habitants couverts. Aucun scénario final n’a été résolu pendant l’audit.

## 6. Environnement Python et dashboard

Le Python prescrit est `C:/Users/HP/miniconda3/envs/myenv/python.exe`, version 3.12.15. Les imports normaux tirent une partie des paquets du profil utilisateur. Avec `-s`, les versions NumPy 2.5.3, pandas 3.0.6, SciPy 1.18.1 et scikit-learn 1.9.1 sont sélectionnées. Le test minimal MILP réussit dans les deux configurations. Il faudra figer une configuration avant publication. La lecture des couches géographiques a réussi avec un avertissement `GDAL_DATA`.

| Type | Bibliothèques et versions importées sans `-s` |
|---|---|
| Calcul, tables et routage proposé | pandas 3.0.3, NumPy 2.4.6, SciPy 1.17.1, scikit-learn 1.8.0 |
| Contrôles et traitements spatiaux | GeoPandas 1.2.0, Shapely 2.1.2, NetworkX 3.7, OSMnx 2.1.2, openpyxl 3.1.5 |
| Restitution et formats | Matplotlib 3.10.9, Plotly 6.7.0, Folium 0.20.0, Streamlit 1.57.0, PyArrow 24.0.0 |
| Alternatives d’optimisation | PuLP et OR-Tools absents. HiGHS embarqué validé par le test SciPy. |
| Dépendance du dashboard | `streamlit-folium` absent du Python prescrit et de l’environnement virtuel local `projet/myenv`. |

SciPy et scikit-learn sont nécessaires pour la chaîne proposée, et pandas/NumPy pour les tables. GeoPandas et Shapely servent aux contrôles spatiaux. OSMnx et NetworkX sont utiles pour la construction historique ou les contrôles complémentaires. PyArrow est optionnel si les tables restent en CSV. Les bibliothèques de restitution sont nécessaires seulement aux formats ou vues qui les utilisent. Les imports analysés dépassent la liste actuelle de `requirements.txt`.

`app.py` organise les vues et les seuils. `home.py` présente le périmètre et les indicateurs. `data_loader.py` applique le typage, le cache et les contrôles de trajets. `indicators.py` calcule les dénominateurs. `service_page.py` affiche les résultats par service. `enclavement.py` groupe par commune, filtre et classe. `maps.py` charge les géométries et les joint aux statistiques. `style.py` fournit l’habillage. À terme, le chargeur peut consommer trois familles de tables versionnées pour 2SFCA, typologie et scénarios, et les vues présenter scores, profils, cartes, candidats, couverture gagnée et limites. Le lancement interactif complet est bloqué dans les interpréteurs inspectés par l’import `streamlit_folium`. Aucun paquet n’a été installé.

## 7. Validation scientifique et décision

Les risques prioritaires sont la population sans estimation, le biais d’offre (surtout les soins primaires MSPS non géocodés), la dépendance des origines au service, les vitesses modélisées et les effets de frontière. Le tableau `blocages_et_risques.csv` relie chaque risque aux conséquences, à son niveau de priorité et à un correctif. Les 80 contrôles du réseau et les 9 tests unitaires offrent une validation interne. Aucune preuve V7 ou V7-B n’a été trouvée dans le périmètre inspecté. Une validation empirique et une analyse d’incertitude restent à établir avant toute généralisation régionale.

**Décision finale — GO CONDITIONNEL.** Consolider 5.1 et 5.2 avec les dénominateurs et périmètres ci-dessus. Pour la chaîne complète, qualifier la demande et l’offre, produire la matrice OD à partir du graphe attesté, puis construire la matrice de typologie et les scénarios de sites. Le classement des communes et les gains d’implantation doivent être interprétés dans le périmètre estimé de chaque scénario.

