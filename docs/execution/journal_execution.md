# Journal d’exécution — NEXT STEP 1

**Projet :** Datathon Data-Territoires 2026 — accessibilité spatiale TTAH  
**Date :** 21 novembre 2026  
**Environnement :** `C:\Users\HP\miniconda3\envs\myenv\python.exe` (Python 3.12)

## Chronologie

> Note de migration (23 novembre 2026) : les chemins `data-hcp/` cités dans le récit historique décrivent l’emplacement au moment de l’exécution. Les jeux actifs sont désormais sous `data/`; les copies exactes archivées sont détaillées dans `archive/duplicate_file_migration.csv`.

1. Lecture de `docs/Documentation.1.pdf`, `docs/plan.html` et `rapport_avancement.html`. Le PDF fixe le périmètre régional, les sources et la chaîne d’analyse; le plan décrit les phases et une variante Data Warehouse/Power BI.
2. Inspection des notebooks `education.ipynb`, `sante.ipynb`, `sante_osm.ipynb` et `population.ipynb`, sans rejouer leurs cellules. Les exports officiels déjà nettoyés ont été réutilisés.
3. Inspection des classeurs MENPS et MSPS, des CSV officiels, des GeoJSON OSM et des GeoPackages disponibles. Les classeurs officiels ne fournissent pas de longitude/latitude; les GeoJSON OSM sont en EPSG:4326 et portent des attributs administratifs.
4. Vérification de `myenv` : GeoPandas, Shapely, Pyogrio, Folium, OpenPyXL, Plotly et pytest y sont installés. Le pipeline est exécuté avec cet environnement, comme demandé.
5. Création du script réutilisable `data-hcp/scripts/geolocalisation_referentiels.py`. Il normalise les noms, limite les rapprochements stricts aux noms et clés administratives exacts, garde les candidats incertains pour revue, attribue des coordonnées seulement aux correspondances exactes uniques, puis exporte CSV/GeoJSON, anomalies, métriques et carte interactive.
6. Premier essai : un `NameError` sur une variable de comptage inutilisée a interrompu le traitement. La ligne a été supprimée. Le filtre de région ne reconnaissait pas les accents précomposés; la normalisation Unicode a été corrigée en NFKD et le filtre a été vérifié sur les valeurs `adm1_name`.
7. Optimisation du rapprochement : calcul des coordonnées représentatives des polygones en projection UTM appropriée, indexation des objets par province/commune et traitement prioritaire des égalités exactes. Cette modification a évité des comparaisons exhaustives coûteuses.
8. Premier export de carte : la génération a échoué sur un nom de champ OSM incorrect. La référence a été corrigée et la carte Plotly autonome a été produite.
9. Détection de trois objets OSM scolaires proposés pour plusieurs lignes officielles (six lignes concernées). Ces lignes ont été rétrogradées en ambiguës et leurs coordonnées supprimées du référentiel officiel.
10. Exécution de sept tests unitaires : les plugins pytest automatiques de l’environnement ont d’abord échoué à charger `platformdirs.pytest_plugin`. Les tests ont ensuite été lancés avec le chargement automatique des plugins tiers désactivé : **7 tests réussis**.
11. Vérification croisée des volumes CSV/GeoJSON et des coordonnées attribuées; contrôle de la présence des propriétés OSM dans les GeoJSON et des couches dans la carte HTML.

## Fichiers créés

- `data-hcp/scripts/geolocalisation_referentiels.py`
- `data-hcp/tests/test_geolocalisation_referentiels.py`
- `data-hcp/data/processed/referentiels_geo/etablissements_scolaires_ttah.csv` et `.geojson`
- `data-hcp/data/processed/referentiels_geo/etablissements_sanitaires_ttah.csv` et `.geojson`
- `data-hcp/data/processed/referentiels_geo/osm_supplement_education_ttah.csv` et `.geojson`
- `data-hcp/data/processed/referentiels_geo/osm_supplement_health_ttah.csv` et `.geojson`
- `data-hcp/data/processed/referentiels_geo/candidats_appariement_education_ttah.csv`
- `data-hcp/data/processed/referentiels_geo/candidats_appariement_health_ttah.csv`
- `data-hcp/data/processed/referentiels_geo/anomalies_controle.csv` et les deux déclinaisons par service
- `data-hcp/data/processed/referentiels_geo/resultats_qualite.json`
- `data-hcp/reports/maps/carte_referentiels_ttah.html`
- `docs/execution/documentation_geolocalisation.md`
- `docs/execution/resultats_qualite.md`
- `rapport_execution.html`

## Fichiers existants modifiés

Aucun notebook, document de référence, source brute ou export existant n’a été modifié. Les nouveaux fichiers sont écrits dans des dossiers dédiés.

## Avertissements observés

- Pyogrio/GDAL émet un avertissement de configuration `GDAL_DATA` (« header.dxf » absent). La lecture GeoJSON et les exports requis se sont néanmoins exécutés; aucun fichier DXF n’est utilisé.
- Le navigateur intégré a bloqué l’ouverture directe d’un fichier `file://`. Le HTML de rapport et la carte ont été vérifiés par lecture structurée, liens, données embarquées et validation des GeoJSON; aucun accès contournant la politique navigateur n’a été tenté.

## État à la fin de la session

Les deux référentiels et la carte existent. Le jeu scolaire contient des coordonnées OSM pour des correspondances exactes uniques, mais elles restent `NEEDS_VALIDATION` en attendant le contrôle visuel humain. Aucun des 282 établissements sanitaires officiels n’a obtenu une correspondance suffisamment probante. La NEXT STEP 1 reste donc ouverte pour la validation scolaire et l’acquisition/identification d’une source géographique sanitaire fiable.


## Audit de vérification des correspondances (21 novembre 2026)

À la demande de vérification des rapprochements scolaires provisoires, l’audit a trouvé deux règles qui pouvaient surévaluer les exacts : égalité d’une signature après suppression de mots génériques, et égalité d’une clé composée uniquement de chiffres. Ces règles ont été corrigées; les cas concernés ne reçoivent plus de coordonnées. Le pipeline a été réexécuté avec l’environnement `myenv`. Résultat : 709 correspondances exactes provisoires (709 contrôles automatiques réussis, 0 échec), 134 probables, 301 ambiguës et 180 sans candidat; côté santé, 282 sans correspondance. Deux lignes touchées par une réutilisation d’ID OSM restent ambiguës sans coordonnées.

La distribution des 709 emplacements a été inspectée sur une carte régionale; aucun outlier évident n’a été observé. La vérification individuelle indépendante reste à faire : les données sources ne fournissent pas de coordonnées terrain officielles. Le GeoPackage d’accessibilité ne contient pas de frontières administratives complètes; ses couches `adm2` sont des zones d’isodistance, et l’emprise rectangulaire n’établit pas l’appartenance administrative. Le CSV `verification_correspondances_scolaires_ttah.csv` livre les contrôles détaillés par ligne. Les neuf tests unitaires ont réussi.


## Contrôle des nouvelles archives OSM (22 novembre 2026)

Inspection de `data-hcp/osm/hotosm_mar_education_facilities_osm_gpkg.zip` et `_shp.zip` : même snapshot (15 novembre 2026), 7 661 entités, mêmes IDs et géométries sur les deux formats. Comparaison avec le snapshot du 12 octobre : 7 475 IDs nationaux communs; dans TTAH, 1 616 objets conservés, 1 retiré et 9 ajoutés. Les 709 objets liés aux correspondances exactes sont tous encore présents avec les mêmes noms, mais 8 géométries ont changé (0,25 à 13,718 km; 5 dépassent 1 km). Le détail reproductible est exporté dans `data-hcp/data/processed/referentiels_geo/delta_osm_education_nov2026.csv`. Les anciennes coordonnées de ces 8 lignes doivent être revues avant réutilisation.
