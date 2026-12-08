# Accessibilité hybride à partir de fiable · DataThon TTAH

**3 017 douars RGPH et 15 085 lignes douar × service.**

| Service | DOUAR | COMMUNE | SANS_TRAJET | Temps audités repris | Destinations admises |
|---|---:|---:|---:|---:|---:|
| Écoles primaires | 596 | 968 | 1453 | 596 | 396 |
| Collèges | 596 | 968 | 1453 | 0 | 227 |
| Lycées | 595 | 968 | 1454 | 0 | 158 |
| Santé · offre locale admissible | 595 | 968 | 1454 | 0 | 81 |
| Cliniques OSM | 595 | 968 | 1454 | 595 | 16 |

## Origines et rattachement

Les codes RGPH ont été lus comme des chaînes. Sur les 1442 propositions de douars_fiables.csv, **1391** passent les contrôles d'identité et d'inclusion et **610** passent aussi le rattachement à 1 000 m. L'inclusion doit être unique dans les polygones valides de la commune et de la province attendues. Les objets OSM et les paires de coordonnées partagées sont examinés sur l'export complet. Les coordonnées OSM obtenues par appariement restent des propositions.

Les 129 origines V5 ont été jointes sur les couples normalisés province–commune, puis revérifiées par code et par position. 98 codes RGPH comportent un suffixe 2 absent de V5. Les deux formes d'identifiants sont conservées dans le CSV. 62 sont à 1 000 m ou moins du graphe retenu. L'origine issue du polygone national à Bni Abdellah relève du même contrôle provincial. Le seuil de 1 000 m est aussi appliqué aux origines communales dans cette mission. Si le nœud communal le plus proche ne permet aucun chemin dirigé, le calcul prend le plus proche nœud joignable dans le même seuil, avec le même point communal. Les origines individuelles emploient le nœud le plus proche.

## Destinations

| Service | Export fiable | Candidats après choix de source | Admis après contrôle | Source | Catégories admises |
|---|---:|---:|---:|---|---|
| Écoles primaires | 472 | 472 | 396 | FIABLE | MENPS_PRIMAIRE_APPARIE_OSM (396) |
| Collèges | 0 | 237 | 227 | V5 | COLLEGE_OSM (227) |
| Lycées | 0 | 161 | 158 | V5 | LYCEE_OSM (158) |
| Santé · offre locale admissible | 0 | 81 | 81 | V5 | HOPITAL_OSM (65), CLINIQUE_OSM (16) |
| Cliniques OSM | 16 | 16 | 16 | FIABLE | CLINIQUE_OSM (16) |

Le registre officiel MSPS local contient 282 lignes et 0 coordonnées documentées avec statut de validation retenu. La santé principale reprend l'offre V5 d'hôpitaux et de cliniques OSM selon les catégories exportées. Le service « cliniques OSM » reste une mesure distincte. Les nœuds de V5 sont recalculés en UTM 30N sur le graphe fiable, après vérification de la province. Pour les destinations auditées, la concordance du nœud et de l'écart historiques préserve le périmètre du rejeu. Les catégories OSM n'établissent pas une couverture des centres de soins de base du MSPS.

## Calcul, réutilisation et contrôles

Le graphe dirigé fiable contient 60688 nœuds, 163027 arcs et 150 composantes fortes. Dijkstra minimise travel_time en secondes. La distance en kilomètres est la somme des longueurs des arcs de ce même itinéraire. Le calcul respecte le sens douar ou commune vers établissement. À nœud d'arrivée égal, le plus petit écart de rattachement puis l'identifiant de l'établissement déterminent le point choisi.

Scénarios reconnus par empreintes de l'audit et contrôle des destinations : primaire, clinique_osm. Un temps est repris lorsque le code, le point, le nœud, l'écart de rattachement, le graphe, les destinations et le temps recalculé concordent. L'établissement choisi et la distance sont reconstruits dans tous les cas. Les écarts au graphe restent séparés des coûts routiers. Les valeurs RGPH d'origine figurent dans les champs distance_rgph_*.

80 trajets ont été contrôlés par Dijkstra direct et vérification de la somme des longueurs des arcs. Chaque code RGPH apparaît une fois par service. Les cartes HTML locales correspondent au CSV et les empreintes des entrées ont été comparées avant et après.

Sources OSM © OpenStreetMap contributors, ODbL. Temps de réseau dépendants des vitesses du graphe local.

Commande de reproduction depuis la racine du projet

`& "C:/Users/HP/miniconda3/envs/myenv/python.exe" -B data/processed/accessibilite_hybride/fiable_20261203/accessibilite_fiable.py`
