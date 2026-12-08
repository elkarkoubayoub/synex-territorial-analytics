import json
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import folium
import geopandas as gpd
import plotly.graph_objects as go

from html import escape
from folium.plugins import Fullscreen
try:
    from streamlit_folium import st_folium
except ModuleNotFoundError as error:
    if error.name != "streamlit_folium":
        raise

    def st_folium(carte, width=None, height=650, **kwargs):
        components.html(carte.get_root().render(), width=width, height=height, scrolling=True)
from data_loader import DATA_DIR
from provinces import carte_provinces, contours_provinciaux
from style import graphique


# Cartes originales d'Ayoub
def afficher_carte(nom_fichier, hauteur=950):

    p = DATA_DIR / nom_fichier

    if p.exists():
        components.html(
            p.read_text(encoding="utf-8"),
            height=hauteur,
            scrolling=True
        )
    else:
        st.error(f"Carte introuvable : {p.name}")


# Couleurs selon le temps d'accès
def couleur_accessibilite(minutes):

    if pd.isna(minutes):
        return "#94A3B8"

    if minutes <= 15:
        return "#16A34A"

    if minutes <= 30:
        return "#84CC16"

    if minutes <= 60:
        return "#F59E0B"

    return "#DC2626"
def ajouter_limites_provinces(carte):

    chemin = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "external"
        / "provinces_ttah.geojson"
    )

    if not chemin.exists():
        st.warning("Fichier des provinces introuvable.")
        return

    with open(chemin, encoding="utf-8") as f:
        provinces = json.load(f)

    folium.GeoJson(
        provinces,
        name="Limites des provinces",

        style_function=lambda feature: {
            "fillColor": "#0F766E",
            "color": "#334155",
            "weight": 2,
            "fillOpacity": 0.03
        },

        highlight_function=lambda feature: {
            "weight": 3,
            "color": "#0F766E",
            "fillOpacity": 0.10
        },

        tooltip=folium.GeoJsonTooltip(
            fields=["province"],
            aliases=["Province :"]
        )

    ).add_to(carte)
@st.cache_data
def charger_destinations():
    df = pd.read_csv(
        DATA_DIR / "destinations_controlees.csv"
    )

    df = df[df["decision"].eq("ADMIS")].copy()

    for col in ["latitude_etab", "longitude_etab"]:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    df = df[
        df["latitude_etab"].between(-90, 90)
        & df["longitude_etab"].between(-180, 180)
    ]

    return df


def ajouter_etablissements(carte, df, categorie):

    destinations = charger_destinations()

    services = df["service"].dropna().unique()

    destinations = destinations[
        destinations["service"].isin(services)
    ].drop_duplicates(subset=["service", "id_etab"])

    education = categorie == "education"

    couche = folium.FeatureGroup(
        name="Établissements scolaires"
        if education
        else "Établissements sanitaires",
        show=False
    )

    for _, ligne in destinations.iterrows():

        popup = f"""
        <b>Établissement :</b>
        {escape(str(ligne['nom_etab']))}<br>

        <b>Service :</b>
        {escape(str(ligne['service']))}<br>

        <b>Province :</b>
        {escape(str(ligne['province_etab']))}<br>

        <b>Statut :</b> Admis
        """

        folium.Marker(
            location=[
                ligne["latitude_etab"],
                ligne["longitude_etab"]
            ],
            popup=folium.Popup(popup, max_width=350),
            tooltip=escape(str(ligne["nom_etab"])),
            icon=folium.Icon(
                color="blue" if education else "purple",
                icon="graduation-cap" if education else "plus",
                prefix="fa"
            )
        ).add_to(couche)

    couche.add_to(carte)
def afficher_origines_locales(individuels, communaux, df):
    fig = carte_provinces()
    for trace in fig.data:
        trace.opacity = .32
    groupes = ["code_commune", "latitude_origine", "longitude_origine"]
    collectifs = communaux.groupby(groupes, as_index=False).agg(
        commune_ar=("commune_ar", "first"), minutes_reseau=("minutes_reseau", "first"),
        population=("population", "sum"), douars_representes=("code_douar", "nunique"),
    )
    individuels = individuels.assign(douars_representes=1)
    for points, nom, symbole, champ in [
        (individuels, "Origines individuelles", "circle", "douar_ar"),
        (collectifs, "Origines communales de substitution", "diamond", "commune_ar"),
    ]:
        if points.empty:
            continue
        fig.add_scatter(
            x=points.longitude_origine, y=points.latitude_origine, mode="markers",
            marker=dict(symbol=symbole, size=8, color=points.minutes_reseau.map(couleur_accessibilite),
                        line=dict(color="#294957", width=.7)),
            name=nom, customdata=points[[champ, "minutes_reseau", "population", "douars_representes"]],
            hovertemplate=("%{customdata[0]}<br>Temps : %{customdata[1]:.1f} min"
                           "<br>Population : %{customdata[2]}<br>Douars : %{customdata[3]}<extra></extra>"),
        )
    destinations = charger_destinations()
    destinations = destinations[destinations.service.isin(df.service.unique())].drop_duplicates(["service", "id_etab"])
    if df.province_origine.nunique() < len(contours_provinciaux()):
        ids = set(df.id_etab.dropna().astype(str))
        destinations = destinations[destinations.id_etab.astype(str).isin(ids)]
    if not destinations.empty:
        fig.add_scatter(
            x=destinations.longitude_etab, y=destinations.latitude_etab, mode="markers",
            name="Établissements admis", marker=dict(symbol="square", size=7, color="#2f5ea1"),
            customdata=destinations.nom_etab.fillna("Établissement OSM"),
            hovertemplate="%{customdata}<extra></extra>",
        )
    for label, couleur in [("0–15 min", "#16A34A"), (">15–30 min", "#84CC16"),
                           (">30–60 min", "#F59E0B"), (">60 min", "#DC2626")]:
        fig.add_scatter(x=[None], y=[None], mode="markers", name=label,
                        marker_color=couleur, hoverinfo="skip", legendgroup="classes")
    graphique(fig, 425)


def afficher_carte_dynamique(df, categorie, fond_osm=False):

    colonnes = [
        "latitude_origine",
        "longitude_origine",
        "minutes_reseau",
        "statut_trajet",
        "mode"
    ]

    manquantes = [
        c for c in colonnes if c not in df.columns
    ]

    if manquantes:
        st.error(f"Colonnes manquantes : {manquantes}")
        return

    points = df.copy()

    for col in [
        "latitude_origine",
        "longitude_origine",
        "minutes_reseau"
    ]:
        points[col] = pd.to_numeric(
            points[col], errors="coerce"
        )

    # Conserver les origines cartographiables
    points = points[
        points["latitude_origine"].between(-90, 90)
        & points["longitude_origine"].between(-180, 180)
        & points["statut_trajet"].eq("CALCULE")
        & points["minutes_reseau"].ge(0)
    ].copy()

    if points.empty:
        st.info(
            "Aucune origine avec trajet calculé "
            "à cartographier dans cette sélection."
        )
        return

    # Regrouper les douars partageant
    # une même origine communale
    individuels = points[
        points["mode"].eq("DOUAR")
    ].copy()

    communaux = points[
        points["mode"].eq("COMMUNE")
    ].copy()

    if not fond_osm:
        afficher_origines_locales(individuels, communaux, df)
        return

    carte = folium.Map(
        location=[35.1, -5.0],
        zoom_start=8,
        tiles="OpenStreetMap",
        control_scale=True
    )
    ajouter_limites_provinces(carte)
    Fullscreen(
        position="topright",
        title="Plein écran",
        title_cancel="Quitter le plein écran"
    ).add_to(carte)

    couche_douars = folium.FeatureGroup(
        name="Origines individuelles"
    ).add_to(carte)

    couche_communes = folium.FeatureGroup(
        name="Origines communales"
    ).add_to(carte)


    def texte(valeur):
        return escape(
            str(valeur) if pd.notna(valeur) else "N/D"
        )

    # Origines individuelles
    for _, ligne in individuels.iterrows():

        minutes = ligne["minutes_reseau"]

        popup = f"""
        <b>Douar :</b>
        {texte(ligne.get('douar_ar', 'N/D'))}<br>
        <b>Commune :</b>
        {texte(ligne.get('commune_ar', 'N/D'))}<br>
        <b>Province :</b>
        {texte(ligne.get('province_origine', 'N/D'))}<br>
        <b>Population :</b>
        {texte(ligne.get('population', 'N/D'))}<br>
        <b>Temps routier estimé :</b>
        {minutes:.1f} min<br>
        <b>Établissement :</b>
        {texte(ligne.get('nom_etab', 'N/D'))}<br>
        <b>Origine :</b> individuelle
        """

        folium.CircleMarker(
            location=[
                ligne["latitude_origine"],
                ligne["longitude_origine"]
            ],
            radius=5,
            color=couleur_accessibilite(minutes),
            fill=True,
            fill_opacity=0.85,
            weight=1,
            popup=folium.Popup(popup, max_width=350),
            tooltip=f"{minutes:.1f} min"
        ).add_to(couche_douars)

    # Origines communales de substitution
    groupes = communaux.groupby([
        "code_commune",
        "latitude_origine",
        "longitude_origine"
    ])

    for _, groupe in groupes:

        ligne = groupe.iloc[0]
        minutes = ligne["minutes_reseau"]
        population = groupe["population"].sum()
        nb_douars = groupe["code_douar"].nunique()

        popup = f"""
        <b>Commune :</b>
        {texte(ligne.get('commune_ar', 'N/D'))}<br>
        <b>Province :</b>
        {texte(ligne.get('province_origine', 'N/D'))}<br>
        <b>Douars représentés :</b> {nb_douars}<br>
        <b>Population représentée :</b>
        {population:,.0f}<br>
        <b>Temps routier estimé :</b>
        {minutes:.1f} min<br>
        <b>Établissement :</b>
        {texte(ligne.get('nom_etab', 'N/D'))}<br>
        <b>Origine :</b> communale approximative
        """

        folium.RegularPolygonMarker(
            location=[
                ligne["latitude_origine"],
                ligne["longitude_origine"]
            ],
            number_of_sides=4,
            radius=7,
            color=couleur_accessibilite(minutes),
            fill=True,
            fill_opacity=0.85,
            weight=2,
            popup=folium.Popup(popup, max_width=350),
            tooltip=f"Origine communale : {minutes:.1f} min"
        ).add_to(couche_communes)

    # Légende
    legende = """
    <div style="
        position: fixed;
        bottom: 25px;
        left: 25px;
        z-index: 9999;
        background: white;
        padding: 15px;
        border-radius: 10px;
        box-shadow: 0 2px 8px #999;
        font-size: 13px;
        color: #123047;
    ">
        <b>Temps routier estimé</b><br>
        <span style="color:#16A34A">●</span> 0–15 min<br>
        <span style="color:#84CC16">●</span> >15–30 min<br>
        <span style="color:#F59E0B">●</span> >30–60 min<br>
        <span style="color:#DC2626">●</span> >60 min<br>
        <hr>
        ● Origine individuelle<br>
        ◆ Origine communale
    </div>
    """

    carte.get_root().html.add_child(
        folium.Element(legende)
    )

    ajouter_etablissements(carte, df, categorie)
    
    folium.LayerControl().add_to(carte)
    carte.fit_bounds([
        [
            points.latitude_origine.min(),
            points.longitude_origine.min()
        ],
        [
            points.latitude_origine.max(),
            points.longitude_origine.max()
        ]
    ], max_zoom=12)

    st_folium(
        carte,
        width=None,
        height=650,
        returned_objects=[],
        key=f"carte_dynamique_{categorie}"
    )

    st.caption(
        "Les losanges représentent des origines "
        "communales de substitution, et non les "
        "positions exactes des douars."
    )
@st.cache_data
def charger_communes_geographiques():

    dossier = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "processed"
        / "geolocation"
    )

    communes = gpd.read_file(
        dossier / "communes_osm_ttah.geojson"
    )

    referentiel = pd.read_csv(
        dossier / "referentiel_communes_hcp_osm.csv"
    )

    communes = communes[
        ["element", "id", "geometry"]
    ].copy()

    communes = communes.rename(columns={
        "element": "element_commune_osm",
        "id": "id_commune_osm"
    })

    communes["id_commune_osm"] = (
        communes["id_commune_osm"].astype(str)
    )

    referentiel["id_commune_osm"] = (
        referentiel["id_commune_osm"].astype(str)
    )

    communes = communes.merge(
        referentiel,
        on=[
            "element_commune_osm",
            "id_commune_osm"
        ],
        how="inner",
        validate="one_to_one"
    )

    return communes.to_crs("EPSG:4326")
def couleur_enclavement(taux):

    if pd.isna(taux):
        return "#9CA3AF"

    if taux <= 10:
        return "#B9E3BD"

    if taux <= 25:
        return "#F7E5A0"

    if taux <= 50:
        return "#F5B45B"

    if taux <= 75:
        return "#E56B48"

    return "#A91D35"

def afficher_carte_enclavement(t, seuil, minimum, province="Toutes", fond_osm=False):

    communes = charger_communes_geographiques().copy()

    if province != "Toutes":
        communes = communes[
            communes["province_hcp"].eq(province)
        ]

    if communes.empty:
        st.info("Aucune géométrie disponible.")
        return

    # Jointure entre géométries et indicateurs
    geo = communes.merge(
        t,
        left_on=["province_hcp", "commune"],
        right_on=["province_origine", "commune_ar"],
        how="left",
        validate="one_to_one"
    )

    # Communes suffisamment couvertes
    geo["classable"] = (
        geo["couverture"].ge(minimum)
        & geo["taux_eloignement"].notna()
    )

    geo["couleur"] = geo.apply(
        lambda r: couleur_enclavement(
            r["taux_eloignement"]
        ) if r["classable"] else "#9CA3AF",
        axis=1
    )

    def formater(v, unite=""):
        if pd.isna(v):
            return "Non disponible"
        return f"{v:.1f}{unite}"

    geo["taux_affiche"] = geo[
        "taux_eloignement"
    ].apply(lambda v: formater(v, " %"))

    geo["couverture_affichee"] = geo[
        "couverture"
    ].apply(lambda v: formater(v, " %"))

    geo["temps_affiche"] = geo[
        "temps_moyen"
    ].apply(lambda v: formater(v, " min"))

    geo["statut_carte"] = geo["classable"].map({
        True: "Classée",
        False: "Non classée"
    })

    if not fond_osm:
        fig = go.Figure()
        for row in geo.itertuples():
            geom = row.geometry.simplify(.001, preserve_topology=True)
            if geom.is_empty or geom.geom_type not in {"MultiPolygon", "Polygon"}:
                continue
            polygons = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
            x, y = [], []
            for polygon in polygons:
                x.extend([p[0] for p in polygon.exterior.coords] + [None])
                y.extend([p[1] for p in polygon.exterior.coords] + [None])
            fig.add_scatter(
                x=x, y=y, fill="toself", fillcolor=row.couleur, mode="lines",
                line=dict(color="white", width=.7), showlegend=False, hoveron="fills",
                text=(f"{row.commune} · {row.province_hcp}<br>Au-delà de {seuil} min : {row.taux_affiche}"
                      f"<br>Avec estimation : {row.couverture_affichee}<br>{row.statut_carte}"),
                hovertemplate="%{text}<extra></extra>",
            )
        fig.update_layout(dragmode="pan")
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1.22)
        graphique(fig, 430)
        st.caption("Gris : estimation indisponible ou couverture inférieure au minimum sélectionné.")
        return

    carte = folium.Map(
        location=[35.1, -5.0],
        zoom_start=8,
        tiles="OpenStreetMap",
        control_scale=True
    )

    Fullscreen(position="topright").add_to(carte)
    ajouter_limites_provinces(carte)

    colonnes = [
        "commune",
        "province_hcp",
        "taux_affiche",
        "couverture_affichee",
        "temps_affiche",
        "statut_carte",
        "couleur",
        "geometry"
    ]

    folium.GeoJson(
        data=json.loads(geo[colonnes].to_json()),

        name="Enclavement par commune",

        style_function=lambda feature: {
            "fillColor": feature["properties"]["couleur"],
            "color": "#475569",
            "weight": 1,
            "fillOpacity": 0.75
        },

        highlight_function=lambda feature: {
            "weight": 3,
            "fillOpacity": 0.95
        },

        tooltip=folium.GeoJsonTooltip(
            fields=[
                "commune",
                "province_hcp",
                "taux_affiche",
                "couverture_affichee",
                "temps_affiche",
                "statut_carte"
            ],
            aliases=[
                "Commune :",
                "Province :",
                "Taux d'éloignement :",
                "Couverture :",
                "Temps moyen :",
                "Statut :"
            ]
        )

    ).add_to(carte)


    legende = f"""
    <div style="
        position:fixed;
        bottom:25px;
        left:25px;
        z-index:9999;
        background:white;
        padding:15px;
        border-radius:10px;
        box-shadow:0 2px 8px #999;
        font-size:13px;
        color:#123047;
    ">
        <b>Taux d'éloignement</b><br>
        Seuil : {seuil} min<br>
        Couverture minimale : {minimum} %<hr>

        <span style="color:#B9E3BD">■</span> 0–10 %<br>
        <span style="color:#F7E5A0">■</span> >10–25 %<br>
        <span style="color:#F5B45B">■</span> >25–50 %<br>
        <span style="color:#E56B48">■</span> >50–75 %<br>
        <span style="color:#A91D35">■</span> >75–100 %<br>
        <span style="color:#9CA3AF">■</span> Non classée
    </div>
    """

    carte.get_root().html.add_child(
        folium.Element(legende)
    )

    folium.LayerControl().add_to(carte)

    minx, miny, maxx, maxy = geo.total_bounds

    carte.fit_bounds([
        [miny, minx],
        [maxy, maxx]
    ])

    st_folium(
        carte,
        width=None,
        height=650,
        returned_objects=[],
        key="carte_enclavement"
    )

    st.caption(
        f"Communes représentées : {len(geo)} | "
        f"Communes classées : {geo['classable'].sum()} | "
        f"Communes non classées : {(~geo['classable']).sum()}"
    )