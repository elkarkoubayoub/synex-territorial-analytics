# Territoires Access — Dashboard interactif

## 1. Présentation

Territoires Access est une application interactive développée dans le cadre du Datathon Data-Territoires 2026.

Elle permet d'analyser et de visualiser l'accessibilité aux services de santé et d'éducation dans la région Tanger-Tétouan-Al Hoceïma.

Son objectif est d'identifier les disparités territoriales et les communes présentant des difficultés d'accès aux services essentiels, afin de contribuer à la prise de décision.

## 2. Fonctionnalités

L'application est organisée en sept pages :

- **Vue d’ensemble :** présentation du projet et des principaux indicateurs.
- **Accessibilité scolaire :** analyse de l'accessibilité aux écoles primaires, collèges et lycées.
- **Accessibilité sanitaire :** analyse de l'accessibilité aux hôpitaux et cliniques recensés.
- **Enclavement territorial :** carte choroplèthe et classement des communes selon leur taux d'éloignement.
- **Analyse comparative des provinces :** indicateurs territoriaux et comparaison des scénarios MCLP.
- **Intelligence territoriale :** synthèse, 2SFCA, typologie K-Means, optimisation, simulation et validation scientifique.
- **Méthodologie :** présentation des sources, des méthodes de calcul et des limites de l'étude.

L'application propose également des filtres interactifs, des cartes géographiques, des graphiques et l'exportation des résultats au format CSV.

## 3. Architecture du dashboard

| Fichier | Description |
|---|---|
| `app.py` | Point d'entrée de l'application et gestion de la navigation. |
| `home.py` | Page d'accueil et présentation générale. |
| `data_loader.py` | Chargement, préparation et contrôle des données. |
| `indicators.py` | Calcul des indicateurs d'accessibilité. |
| `service_page.py` | Pages d'analyse de l'éducation et de la santé. |
| `enclavement.py` | Analyse et classement des communes selon leur accessibilité. |
| `maps.py` | Construction des cartes interactives et choroplèthes. |
| `style.py` | Personnalisation de l'interface graphique. |

## 4. Données utilisées

Le dashboard exploite les résultats de la phase de calcul d'accessibilité disponibles dans le dossier `fiable_20261203/`.

Les principales ressources utilisées sont :

- `trajets_hybrides_fiable.csv` : résultats des calculs d'accessibilité.
- `destinations_controlees.csv` : établissements contrôlés.
- `carte_education.html` et `carte_sante.html` : cartes originales.
- `provinces_ttah.geojson` : limites administratives des provinces.
- `communes_osm_ttah.geojson` : géométries des communes.
- `referentiel_communes_hcp_osm.csv` : correspondances entre les communes HCP et OSM.

Le dashboard exploite les résultats existants sans relancer l'algorithme de Dijkstra.

## 5. Indicateurs analysés

- Temps moyen d'accès pondéré par la population.
- Taux d'éloignement de la population couverte.
- Taux de couverture des estimations.
- Population éloignée.
- Population sans estimation.
- Part des estimations individuelles.

## 6. Technologies utilisées

| Technologie | Utilisation |
|---|---|
| Python | Développement de l'application |
| Streamlit | Interface interactive |
| Pandas et NumPy | Traitement des données |
| Plotly | Visualisation statistique |
| Folium | Cartographie interactive |
| GeoPandas | Traitement des données géographiques |
| Streamlit-Folium | Intégration des cartes |

## 7. Installation et lancement

Installer les bibliothèques nécessaires :

`pip install streamlit pandas numpy plotly folium geopandas streamlit-folium`

Depuis la racine du projet, exécuter :

`python -m streamlit run dashboard/app.py`

L'application est ensuite accessible depuis l'adresse locale indiquée dans le terminal, généralement `http://localhost:8501`.

## 8. Limites

- Les temps d'accès sont des estimations routières et non des temps mesurés sur le terrain.
- Certaines origines communales sont utilisées comme approximations des positions des douars.
- Les communes insuffisamment couvertes ne sont pas classées sur la carte d'enclavement.
- La couverture géographique communale est partielle : 108 communes sur 129 disposent d'une correspondance HCP–OSM retenue.
- Une absence de trajet calculé ne signifie pas nécessairement un enclavement.
- Les seuils d'éloignement sont des choix analytiques et non des normes officielles.

## 9. Conclusion

Territoires Access constitue un outil d'exploration et d'aide à la décision permettant de transformer les résultats des traitements géospatiaux en indicateurs et visualisations interactives, accessibles et interprétables.
Voir la [documentation de la refonte](../docs/refonte_dashboard/README.md) pour le lancement, les captures et les validations.
