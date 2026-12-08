# Résultats de qualité — référentiels TTAH

**Date de calcul :** 21 novembre 2026  
**Source chiffrée :** `data/processed/referentiels_geo/resultats_qualite.json`  
**Environnement :** `C:\Users\HP\miniconda3\envs\myenv\python.exe`

## Synthèse de l’audit

La vérification a repris les correspondances scolaires provisoires après détection de deux fausses sources d’« exactitude » : une signature qui supprimait des mots génériques pouvait rendre différents noms équivalents, et des clés numériques seules pouvaient correspondre par suffixe commun. Ces cas sont maintenant seulement probables/ambigus; ils ne reçoivent pas de coordonnées. Parmi les 1 324 écoles officielles, 709 paires passent les contrôles automatisés stricts. Leur identité et position précise ne sont pas confirmées par une source indépendante; le taux de validation humaine reste 0%.

| Indicateur | Éducation | Santé | Total / remarque |
|---|---:|---:|---|
| Établissements officiels en entrée | 1 324 | 282 | 1 606 |
| Entités OSM TTAH en entrée | 1 617 | 877 | 2 494 |
| Coordonnées provisoires exactes avec contrôles automatisés réussis | 709 | 0 | 709 (44,15% des listes combinées) |
| Vérifiées par une source indépendante / humainement | 0 | 0 | 0% confirmé |
| Probables, sans coordonnées affectées | 134 | 0 | 134 |
| Ambiguës, sans coordonnées | 301 | 0 | 301 |
| Sans candidat | 180 | 282 | 462 |
| Lignes officielles à revoir ou non localisées | — | — | 897 |
| Entités OSM supplémentaires sans candidat officiel | 481 | 877 | 1 358 |
| Coordonnées OSM invalides ou hors emprise large | 0 | 0 | 0 (contrôle grossier seulement) |
| Identifiants OSM dupliqués par source régionale | 0 | 0 | 0 |
| Enregistrements OSM à coordonnées identiques | 0 | 0 | 0 |

## Ce qui a été vérifié

Pour les 709 lignes exactes, un audit ligne par ligne confirme : égalité du nom normalisé complet (latin ou arabe), égalité de commune et province, compatibilité de catégorie, coordonnées valides et dans l’emprise de contrôle grossière, géométrie OSM présente/valide, ID OSM attribué à une seule ligne officielle, et égalité entre coordonnées du CSV et du GeoJSON généré. **709/709 passent; 0 échec.** Deux autres lignes qui auraient partagé un même objet OSM ont été rétrogradées et privées de coordonnées.

La répartition des 709 points par province OSM a également été inspectée sur une carte d’ensemble; aucun regroupement aberrant évident n’est apparu. Cette carte donne uniquement un contrôle visuel grossier de distribution : elle ne prouve pas l’identité de chaque site ni sa position réelle précise. La source OSM ne constitue pas une référence indépendante de terrain.

## Résultats des sources OSM

| Jeu | Géométries sources | `name` principal absent | Province/commune absentes | CRS source |
|---|---|---:|---:|---|
| Éducation (1 617) | 1 269 Point; 347 Polygon; 1 MultiPolygon | 176 | 0 | EPSG:4326 |
| Santé (877) | 821 Point; 56 Polygon | 19 | 0 | EPSG:4326 |

Les polygones d’établissement sont représentés par leur centroïde calculé en projection UTM locale dans les exports ponctuels OSM. La précision `OSM_POLYGON_CENTROID` est conservée; le centroïde ne constitue pas une coordonnée GPS officielle. Les enregistrements restent distincts de la liste officielle.

## Limites administratives et santé

Les couches disponibles dans `education_access_ttah.gpkg` pour `adm2` sont des zones d’accessibilité/isodistance répétées selon des valeurs de `range`, pas des limites administratives communales/provinciales complètes. Il n’est donc pas possible de valider indépendamment les points par inclusion dans les frontières administratives. Le filtre `adm1_name` fourni par OSM et le rectangle `[-6.8, -2.8, 34.3, 36.5]` sont des contrôles utiles, mais le rectangle n’est pas une frontière TTAH.

Les 282 lignes MSPS restent sans coordonnées. Les 877 entités OSM santé sont séparées; aucune n’a de lien exact suffisamment probant sous les règles prudentes. Cela ne signifie pas que les établissements sont absents d’OSM. Les pharmacies et autres catégories incompatibles ne sont pas utilisées comme centres de santé primaires.

## Fichiers de contrôle

- `data/processed/referentiels_geo/resultats_qualite.json` : métriques calculées.
- `data/processed/referentiels_geo/verification_correspondances_scolaires_ttah.csv` : audit par école officielle, y compris les critères de vérification.
- `data/processed/referentiels_geo/candidats_appariement_education_ttah.csv` et `candidats_appariement_health_ttah.csv` : candidats triés et composantes de score.
- `reports/maps/carte_referentiels_ttah.html` : carte interactive.
- `reports/maps/verification_scolaire_709.png` : aperçu statique de distribution.

## Étapes restantes

1. Confirmer les 709 correspondances par une source MENPS géographique ou une revue terrain indépendante.
2. Décider des 134 candidats probables et des 301 lignes ambiguës; les 180 écoles sans candidat restent sans coordonnées.
3. Obtenir une source géographique fiable pour les 282 établissements sanitaires.
4. Obtenir des limites administratives complètes de TTAH pour un contrôle spatial indépendant.

La NEXT STEP 1 est avancée mais reste ouverte. Aucun calcul réseau n’a été lancé.


## Comparaison des archives OSM ajoutées dans `archive/duplicate_osm_tree/osm`

Les archives GPKG et SHP portent toutes deux le snapshot du 15 novembre 2026. Elles sont cohérentes : 7 661 identifiants communs et 7 661 géométries identiques entre les formats. Le GPKG distingue 2 913 points, 4 742 polygones et 6 multipolygones; le shapefile répartit ces éléments entre deux couches (2 913 points et 4 748 objets surfaciques). Le shapefile tronque certains noms de champs selon ses limites de format, mais les identifiants et géométries sont préservés.

Comparé à l’ancien GeoJSON du 12 octobre, le nouveau snapshot contient 7 661 objets nationaux contre 7 523 (7 475 identifiants communs). Pour TTAH, il compte 1 625 objets contre 1 617 (1 objet retiré, 9 ajoutés). Les 709 objets utilisés par les correspondances exactes sont tous présents dans le nouveau snapshot et leurs noms n’ont pas changé. En revanche, **8 géométries ont bougé**; les écarts de position représentative vont de 0,25 à 13,718 km et 5 dépassent 1 km. Les coordonnées actuellement publiées proviennent de l’ancien snapshot : ces 8 lignes sont à revalider et leurs coordonnées doivent être actualisées après décision.

Le détail des 8 changements est dans `data/processed/referentiels_geo/delta_osm_education_nov2026.csv`. Le nouveau snapshot reste une source OSM, pas une référence indépendante terrain; sa comparaison détecte des changements, sans confirmer la bonne localisation réelle.
