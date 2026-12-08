# Méthode de géolocalisation et d’appariement

## Périmètre et sources

Le traitement porte sur la région Tanger-Tétouan-Al Hoceïma (TTAH), en séparant la liste officielle et le complément OpenStreetMap (OSM).

| Service | Source officielle utilisée | Source OSM utilisée | Champs/format géographique |
|---|---|---|---|
| Éducation | `data/processed/official_list/education_menps_ttah.csv` (1 324 lignes, export existant des trois classeurs MENPS 2026) | `data/staging/unzipped/hotosm_mar_education_facilities_osm_geojson/education_facilities.geojson` (7 523 lignes nationales; filtre `adm1_name` TTAH) | GeoJSON EPSG:4326; id OSM, name, name_fr/name_ar/name_latin, amenity, admin1–admin4, géométrie |
| Santé | `data/processed/official_list/sante_msps_ttah.csv` (282 lignes, export existant ESSP 2025) | `data/raw/health_facilities/health_facilities.geojson` (8 654 lignes nationales; filtre `adm1_name` TTAH) | GeoJSON EPSG:4326; id, name, name_fr/name_ar, healthcare/amenity, admin1–admin4, géométrie |

Les classeurs MENPS source ont 7 colonnes (`NOM_ETABL`, `NOM_ETABA`, adresses et clés administratives) et aucun champ longitude/latitude. Le tableau `RESSP 2025` contient région, province/délégation, commune, nom et catégorie, sans coordonnées dans les cinq colonnes traitées. Les exports intermédiaires des notebooks ont été réutilisés plutôt que recalculés.

## Normalisation administrative et textuelle

- Les chaînes sont normalisées avec Unicode NFKC/NFKD, casse neutralisée, diacritiques latins retirés, espaces/punctuation uniformisés, et variantes arabes courantes des alef/ya/ta marbuta harmonisées.
- Les composantes latines et arabes sont comparées séparément. Aucune translittération ou traduction arabe↔latin n’est inventée.
- Les alias de provinces sont une courte liste explicite (ex. Tétouan/Tetouan; Tanger-Assila/Tanger-Assilah; M’Diq-Fnideq/Mdiq-Fnideq). Les communes sont comparées par égalité normalisée exacte : aucune fusion approximative de communes.
- Une signature de nom retire quelques mots génériques d’établissement uniquement pour générer des candidats. Elle ne sert jamais seule à attribuer une coordonnée.
- Les noms d’établissements génériques, les variantes de langue et les doublons OSM demeurent dans la revue si plusieurs candidats sont proches.

## Appariement et score

Le rapprochement compare le nom officiel (français et arabe lorsqu’il existe), les noms OSM disponibles, la commune, la province et la compatibilité de catégorie. Les candidats locaux sont d’abord limités à une commune **et** une province normalisées égales. La similarité de nom est calculée avec `difflib.SequenceMatcher` sur les signatures par langue; les candidats à moins de 74 points de similarité ne sont pas conservés dans la liste locale.

Score de classement des candidats locaux : `min(100, 0,8 × similarité_nom + 18 + 2 si catégorie compatible ou plausible)`. Un nom exact avec lieu exact et catégorie non contradictoire obtient 100 (98 si la catégorie nécessite examen). Les candidats globaux à nom exact mais avec clés administratives inconnues/différentes sont conservés comme preuve de revue avec un score administratif inférieur.

| Statut | Règle | Coordonnées affectées à l’officiel ? |
|---|---|---|
| `EXACT_MATCH_NEEDS_VALIDATION` | Nom exact normalisé, commune et province exactes, catégorie compatible/plausible et un seul objet OSM candidat | Oui, provisoirement; statut de validation reste `NEEDS_VALIDATION` |
| `PROBABLE_NEEDS_VALIDATION` | Similarité ≥ 88, clés administratives exactes, meilleur candidat unique avec marge suffisante | Non |
| `AMBIGUOUS_NEEDS_VALIDATION` | Plusieurs candidats proches ou score de nom insuffisant pour choisir | Non |
| `AMBIGUOUS_ADMIN_OR_CATEGORY` | Nom exact mais localisation administrative ou catégorie incompatible/incertaine | Non |
| `AMBIGUOUS_MULTIPLE_OFFICIAL` | Un même objet OSM est candidat exact pour plusieurs lignes officielles | Non pour toutes les lignes concernées |
| `NO_MATCH` | Aucun candidat répondant aux règles | Non |

Les catégories pharmacie, médecin, dentiste et laboratoire sont incompatibles avec les catégories MSPS de soins de santé primaires pour une attribution automatique. Les catégories hôpital/clinique restent seulement plausibles, car elles ne correspondent pas directement aux niveaux CSU/CSR/DR. Les candidats ambigus ne sont jamais acceptés automatiquement.

## Géolocalisation et systèmes de coordonnées

- Aucune géolocalisation externe n’a été appelée et aucun point communal n’a été substitué à un établissement.
- Pour un appariement exact unique seulement, la géométrie OSM du site est convertie en point. Les points OSM restent des points (`OSM_POINT`). Les polygones d’établissement sont représentés par leur centroïde calculé en projection métrique UTM locale puis transformé en WGS84 (`OSM_POLYGON_CENTROID`).
- Les coordonnées de sortie sont latitude/longitude en EPSG:4326; dans GeoJSON, l’ordre standard est `[longitude, latitude]` et le CRS déclaré est OGC:CRS84.
- Les établissements officiels sans correspondance fiable conservent latitude/longitude vides et une géométrie GeoJSON `null`.
- Tous les objets OSM de la région restent disponibles dans des fichiers supplémentaires distincts, avec leur id, géométrie d’origine, source, type, clés administratives et relation à la liste officielle.

## Contrôles effectués

- Valeur numérique et plage légale des latitudes/longitudes.
- Filtrage sur `adm1_name` TTAH fourni par la source OSM.
- Emprise large de contrôle `[-6.8, -2.8, 34.3, 36.5]`; ce rectangle n’est pas une frontière administrative et son passage ne prouve pas à lui seul l’appartenance à la région.
- Identifiants OSM dupliqués, coordonnées identiques répétées, noms officiels répétés, candidats multiples entre officiels, lignes sans correspondance, candidats ambigus et noms OSM manquants.
- Contrôle de conservation : chaque entrée officielle apparaît exactement une fois dans le CSV et le GeoJSON correspondant; les géométries ponctuelles reproduisent les coordonnées CSV.
- Tests unitaires des normalisations, alias explicites, correspondances exactes, candidats multiples, commune incorrecte, catégorie pharmacie et plages de coordonnées.

## Limites et décisions

1. Les 753 coordonnées d’écoles sont des attributions provisoires issues de correspondances OSM strictes, mais aucune inspection cartographique humaine n’a encore confirmé chaque cas.
2. 337 lignes scolaires restent ambiguës; 11 sont des rapprochements probables non affectés; 223 ne trouvent pas de candidat.
3. Aucun des 282 établissements sanitaires officiels n’est apparié au GeoJSON santé sous les règles ci-dessus. Les 877 entités OSM santé sont conservées séparément, non assimilées à la liste officielle.
4. Les données OSM ont une couverture bénévole inégale. Les points/polygones et les noms peuvent être incomplets ou obsolètes; l’absence de correspondance n’établit pas l’absence de service.
5. Le GeoPackage d’accessibilité disponible contient les couches de région et de province en nombre limité et ne fournit pas une couverture administrative communale complète pour TTAH. Un contrôle géométrique exact commune/province de tous les points et la vérification visuelle restent à effectuer.
6. La liste MSPS contient un même nom de site et de commune sous deux catégories (Tazroute, CSR-2 et DR); ce n’est pas compté comme doublon après inclusion de la catégorie dans la clé.
7. Aucun calcul de réseau routier n’est inclus dans cette étape.


## Mise à jour après audit des correspondances (21 novembre 2026)

L’égalité de signature (nom avec termes génériques retirés) sert uniquement à proposer des candidats et ne suffit jamais à rendre un rapprochement exact. Les clés sans lettres sont exclues afin qu’un suffixe numérique partagé ne crée pas de correspondance. L’export officiel contient désormais les champs de contrôle par ligne, et le fichier `verification_correspondances_scolaires_ttah.csv` consigne les 1 324 résultats scolaires. Après ces corrections, 709 lignes satisfont les critères stricts, 134 sont probables, 301 ambiguës et 180 sans candidat. Les correspondances exactes sont provisoires et ne sont pas confirmées par une source indépendante.

La carte de distribution des 709 points a été inspectée globalement; aucun outlier évident n’a été repéré. Ce contrôle n’est pas une validation individuelle d’adresse/position. Les couches `adm2` du GeoPackage d’accessibilité représentent des zones d’isodistance par `range`, non des frontières administratives; elles ne peuvent donc pas servir de test point-dans-commune/province.


## Comparaison du snapshot OSM du 15 novembre 2026

Les archives `archive/duplicate_osm_tree/osm/hotosm_mar_education_facilities_osm_gpkg.zip` et `_shp.zip` ont été contrôlées : elles contiennent le même jeu de 7 661 entités avec géométries identiques. Elles sont plus récentes que le GeoJSON du 12 octobre utilisé lors du traitement. Les 709 IDs des correspondances exactes sont toujours présents et leurs noms sont inchangés, mais 8 géométries ont été déplacées (5 de plus d’un kilomètre; maximum environ 13,7 km). Voir `data/processed/referentiels_geo/delta_osm_education_nov2026.csv`. Ce changement de position appelle une revue et une actualisation des coordonnées publiées; il ne peut pas être tranché par une seconde extraction OSM seule.
