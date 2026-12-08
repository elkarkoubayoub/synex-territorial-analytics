# Plan de réalisation du chapitre 5

Projet Territoires Access · TTAH · 4 décembre 2026

Les travaux sont ordonnés par dépendance. Les durées de préparation sont des ordres de grandeur à confirmer après qualification des sources et des scénarios.

| Ordre | Travail à engager après autorisation | Contrôle de sortie | Dépend de |
|---|---|---|---|
| 1 | Geler les empreintes et les chemins actifs. Consigner Python et versions effectivement importées. Fixer un identifiant de population et un identifiant d’établissement indépendants des nœuds. | Le jeu RGPH réconcilie 3 017 codes, 1 382 463 habitants et 320 093 ménages. L’empreinte du graphe concorde. | Données locales |
| 2 | Consolider 5.1 et 5.2 par service. Produire tables communales, provinciales et régionales. Séparer temps agrégé des douars et, si demandé, temps depuis le point communal strict. | Reproduire les minima existants. Vérifier totaux, catégories et seuils 15/30/45/60, y compris les valeurs égales au seuil. | 1 |
| 3 | Qualifier une origine de demande stable, commune ou individuelle, et l’offre de chaque service. Déclarer le traitement des origines sans rattachement et des destinations frontalières. | Une ligne de population par code. Cohérence administrative, distance de raccordement, vérification de la direction et journal des rejets. | 1 |
| 4 | Calculer la matrice creuse demande–établissements. Router sur le graphe inverse depuis les nœuds cibles uniques et restituer les identifiants des établissements. | Comparaison à Dijkstra direct sur un échantillon stratifié. Réconciliation des minima sur le même scénario et contrôle des zéros, absences, seuils et établissements partageant un nœud. | 3 |
| 5 | Calculer 2SFCA par service et seuil, d’abord avec offre unitaire. Comparer les variantes de demande et de rattachement. | Pour chaque service et seuil, contrôler les ratios et vérifier que la somme des scores pondérés par la population égale l’offre des établissements ayant une demande positive, à la tolérance numérique près. | 4 |
| 6 | Assembler la matrice communale et ajuster des typologies concurrentes. Définir le détour entre nœuds ou inclure explicitement les deux raccordements. | Couverture, distributions et corrélations publiées. Validation par coude, silhouette, Davies–Bouldin, tailles de classes et stabilité entre graines, scénarios et sous-échantillons. | 2, 5 |
| 7 | Constituer des candidats et fixer les scénarios de seuil et de budget. Construire OD demande–sites puis comparer la couverture de référence, le MCLP régional et la variante d’équité. | Vérifier p, statut, écart d’optimalité et faisabilité de la solution, recalculer les gains indépendamment, publier gains nets et inconnus par province. | 3, 4 |
| 8 | Générer des tables et couches versionnées, puis intégrer les pages au dashboard. | Test de lecture, jointures cartographiques, légendes des données manquantes et cohérence des exports. Les modèles tournent hors de Streamlit. | 2, 5, 6, 7 |

## Contrats de données proposés

- `demande` garde une ligne par code RGPH avec population, commune, province, mode, nœud et contrôle de rattachement. Plusieurs codes peuvent partager un nœud. La population est agrégée seulement pour le calcul et réattribuée aux codes pour les statistiques.
- `offre` et `candidats` décrivent des objets distincts. Code, service, coordonnées, nœud, source, statut d'admission et capacité ou hypothèse unitaire restent disponibles. Les 16 cliniques de la vue dédiée figurent déjà dans l’offre santé.
- `od` conserve `origin_node_id`, `destination_node_id`, `temps_s`, le scénario et la version du graphe. Deux tables de correspondance conservent la demande et les établissements. Un manifeste indique le seuil maximal et différencie origine invalide, paire hors seuil et destination non joignable si un contrôle spécifique les distingue.
- `indicateurs_communes` contient les dénominateurs, la couverture, les statistiques pondérées, le score 2SFCA et le niveau de confiance par service. `typologie_communes` contient le statut de validation et la classe éventuelle. `scenarios_mclp` exporte sites, paramètres, objectif, statut du solveur, gains régionaux et provinciaux.
- Enregistrer les tables volumineuses en Parquet, les synthèses en CSV et les couches cartographiques en GeoPackage ou GeoJSON. Figer les paramètres en configuration, laisser l’orchestration à un script CLI et la logique testable dans `src/`. Journaliser les empreintes des entrées, le scénario, les versions de bibliothèques et la graine.

### Validation scientifique à établir

- Comparer les temps réseau à un échantillon indépendant, stratifié par service, province, mode et distance de rattachement. Publier taille de l’échantillon, biais, MAE, erreur médiane et quantiles. Les 80 trajets rejoués vérifient la cohérence du calcul sur le même graphe.
- Répéter les analyses selon les seuils, les vitesses routières, la couverture de l’offre, le choix des origines et l’admission de sites frontaliers. Examiner les résultats séparément selon la précision géographique et la couverture provinciale.
- Pour K-Means, comparer une référence sans détour aux variantes avec détour validé, standardiser les variables, définir les valeurs extrêmes et la population d’analyse avant l’ajustement. Éviter l’ajout simultané de plusieurs mesures quasi identiques.
- Pour MCLP, fixer un ensemble de sites et comparer l’objectif de gain régional à un objectif d’équité maximin sur les taux provinciaux, ou à une contrainte minimale d’équité avec analyse de faisabilité. Publier le compromis, le statut du solveur et le résidu de population sans estimation. Distinguer le potentiel analytique d’une implantation autorisée.

**Point de décision** — Les indicateurs peuvent être consolidés sur le périmètre estimé. La chaîne complète requiert les étapes 3 et 4 pour le 2SFCA, puis la qualification des variables et des scénarios MCLP.

