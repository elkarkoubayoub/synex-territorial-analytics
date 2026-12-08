# Accessibilité hybride V5 · DataThon TTAH

**Traitement régional** · 3 017 douars et 1 382 463 habitants RGPH.

Origines individuelles admissibles après rattachement : **903**. Verdict humain CORRECT parmi elles : **0**.

| Service | Douar | Commune | Sans trajet | Douars au total |
|---|---:|---:|---:|---:|
| Collèges | 899 | 2118 | 0 | 3017 |
| Établissements scolaires | 899 | 2118 | 0 | 3017 |
| Lycées | 899 | 2118 | 0 | 3017 |
| Écoles primaires | 899 | 2118 | 0 | 3017 |
| Hôpitaux et cliniques OSM | 899 | 2118 | 0 | 3017 |

## Géolocalisation et origines

Les codes RGPH sont conservés en chaînes. V2 et V3-B sont réconciliées avec le cumul V4-H qui conserve les indicateurs V4-A2 et V4-A3. Les pistes exploratoires et les résultats V4 sans promotion servent à documenter la couverture. Les propositions V2 EXACT et V3-B restent algorithmiques.

Un point proposé doit appartenir à une seule commune polygonale et une seule province cohérentes. La marge minimale est de 100 m à chacune des deux limites. Une contestation, un objet OSM partagé ou un toponyme également porté par la commune ou la fraction écarte l'origine individuelle. Types retenus : village, hamlet, isolated_dwelling.

Les points communaux viennent de la livraison R2. Quand une commune n'y possède pas de point surfacique, un polygone valide de la couche nationale peut servir si le rapprochement commune/province est unique et que son point représentatif passe le contrôle provincial. La provenance des contours nationaux reste à établir. Chaque trajet communal est une estimation depuis un point commun à plusieurs douars.

Origines communales contrôlées : {'ORIGINE_ADMISE': 129}. Origines communales admissibles à plus de 1 km du graphe : 14. Origines dérivées de la couche nationale : ['بني عبد الله'].

## Réseau et destinations

Le GraphML local contient 110445 nœuds, 284587 arcs et 140 composantes fortes (principale : 110070 nœuds). Toutes les composantes sont utilisées selon la connectivité dirigée. Pour deux arcs de même sens et mêmes extrémités, priorité au temps puis à la longueur.

Le rattachement se fait au nœud le plus proche en EPSG:26191. Seuils retenus : 500 m pour un douar ou un établissement et 2 000 m pour une origine communale, proche de la borne maximale observée en R2 (1 892 m). Les écarts bruts sont exportés. Ils représentent des distances géométriques. Les temps et distances publiés couvrent les arcs routiers entre les nœuds. Le premier et le dernier tronçon hors graphe restent à mesurer.

Si le nœud communal le plus proche est isolé du service, le nœud communal R2 peut servir de repli. Il doit appartenir à la composante forte principale, rester à 2 000 m ou moins et donner un chemin dirigé. Nombre d'estimations utilisant ce repli : 40. L'origine géographique et son rattachement restent distincts.

Dijkstra multiorigine sur le graphe inversé sélectionne l'établissement joignable le plus rapide par service. La distance suit précisément cet itinéraire. Les égalités au même nœud privilégient le plus petit écart de rattachement puis l'identifiant. Un trajet de zéro minute indique un nœud commun.

Les temps reprennent travel_time_min du GraphML et le barème estimé par type de voie dans construire_graphe_routier_ttah.py, scénario du graphe d'origine. Quelques vitesses du barème en km/h : autoroute 95, route primaire 65, secondaire 47,5, résidentielle 18 et piste 12. Ils excluent trafic et attente. Les versions scolaires utilisent le niveau R2. La catégorie toutes écoles conserve les niveaux inconnus. La catégorie primaire utilise les seules destinations classées primaire.

Destinations admissibles : {'education': 1432, 'sante': 81}. Offre sanitaire : hôpitaux et cliniques OSM. Le registre MSPS local comporte 0 lignes avec coordonnées. Les GPS officiels de Tanger-Assilah restent absents des entrées identifiées. Les résultats sanitaires documentent la couverture du jeu de données local.

## Vérification et reproduction

Commande : `C:/Users/HP/miniconda3/envs/myenv/python.exe -B scripts/accessibilite_hybride_v5.py --date-tag 20261203`.

Contrôles : unicité et population RGPH, CRS, cohérence des poids, cardinalité des résultats et des statistiques, signes des coûts, provenance de chaque mode et SHA-256 des entrées avant/après.

Le CSV provincial fournit les effectifs, les dénominateurs de population ainsi que les médianes non pondérées par service et mode. Les cartes HTML fonctionnent sans fond distant. © OpenStreetMap contributors, ODbL.
