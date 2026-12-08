"""Restitution des tables calculées hors Streamlit."""

import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from provinces import OBJECTIFS, afficher_scenario
from style import entete, graphique

PAGES = {
    "overview": "Synthèse analytique",
    "map": "Accessibilité 2SFCA",
    "commune": "Typologie K-Means",
    "optimization": "Optimisation MCLP",
    "simulation": "Simulation interactive",
    "method": "Validation scientifique",
}
SERVICES = {"primaire":"Primaire","college":"Collège","lycee":"Lycée","sante":"Santé OSM","clinique_osm":"Cliniques OSM"}


@st.cache_data
def lire_tables(dossier):
    root=Path(dossier)
    params={"dtype":{"code_commune":str,"site_id":str}}
    tables = {
        "indicateurs":pd.read_csv(root/"indicateurs_communes.csv",**params),
        "typologie":pd.read_csv(root/"typologie_communes.csv",**params),
        "optimisation":pd.read_csv(root/"scenarios_mclp.csv",**params),
        "provinces":pd.read_csv(root/"mclp_provinces.csv",**params),
        "sites":pd.read_csv(root/"mclp_sites_selectionnes.csv",**params),
        "geo":json.loads((root/"indicateurs_communes_30min.geojson").read_text(encoding="utf-8")),
        "sans_polygone":pd.read_csv(root/"communes_sans_polygone.csv",**params),
    }

    optional = {
        "candidats": "mclp_candidats.csv",
        "profils": "typologie_profils.csv",
        "acp": "typologie_acp.csv",
        "sensibilite": "validation_sensibilite_sante.csv",
        "controle": "tableau_controle_final.csv",
    }
    for cle, nom in optional.items():
        if (root / nom).is_file():
            tables[cle] = pd.read_csv(root / nom, **params)
    if (root / "typologie_carte.geojson").is_file():
        tables["geo_typologie"] = json.loads((root / "typologie_carte.geojson").read_text(encoding="utf-8"))
    if (root / "validation_scientifique.json").is_file():
        tables["validation"] = json.loads((root / "validation_scientifique.json").read_text(encoding="utf-8"))
    return tables


def dossier_chapitre5():
    name=os.environ.get("TERRITOIRES_CH5_VERSION","v20261204")
    if not name.isascii() or not name.replace("_","").isalnum():
        raise ValueError("Identifiant de version invalide.")
    return Path(__file__).resolve().parents[1]/"outputs/chapitre5"/name


def carte_communes(table, geometries, max_value):
    from plotly import graph_objects as go
    from plotly.colors import sample_colorscale

    fig = go.Figure()
    rows = table.set_index("code_commune")
    for feature in geometries["features"]:
        properties = feature["properties"]
        code = properties["code_commune"]
        if properties["service"] != "primaire" or code not in rows.index:
            continue
        row = rows.loc[code]
        geom = feature["geometry"]
        polygons = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        lon, lat = [], []
        for polygon in polygons:
            for ring in polygon:
                for point in ring:
                    lon.append(point[0])
                    lat.append(point[1])
                lon.append(None)
                lat.append(None)
        score = row.score_10000
        color = "#bdbdbd" if pd.isna(score) else sample_colorscale("Viridis",[max(0,min(1,score/max(max_value,1e-12)))])[0]
        description = "Score indisponible" if pd.isna(score) else f"{score:.2f} établissements pour 10 000 hab."
        fig.add_trace(go.Scatter(x=lon,y=lat,mode="lines",fill="toself",fillcolor=color,
                                 line=dict(color="#ffffff",width=.6),
                                 hoveron="fills",text=f"{row.commune_ar} · {row.province}<br>{description}<br>Évalués : {row.E_sfca}",
                                 hoverinfo="text",showlegend=False))
    fig.add_trace(go.Scatter(x=[None],y=[None],mode="markers",hoverinfo="skip",showlegend=False,
                             marker=dict(color=[0],cmin=0,cmax=max_value,colorscale="Viridis",showscale=True,
                                         colorbar=dict(title="Établ. /<br>10 000 hab.", x=.96, xanchor="center", len=.80, thickness=18))))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False,scaleanchor="x",scaleratio=1.22)
    fig.update_layout(height=480,margin=dict(t=0,b=0,l=0,r=20),plot_bgcolor="white",
                      paper_bgcolor="white",dragmode="pan")
    return fig



def carte_classes(table, geo, couleurs):
    from plotly import graph_objects as go

    fig = go.Figure()
    classes = table.set_index("code_commune")
    legendes = set()
    for feature in geo["features"]:
        code = str(feature["properties"]["code_commune"])
        if code not in classes.index:
            continue
        row = classes.loc[code]
        geom = feature["geometry"]
        polygons = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        x, y = [], []
        for polygon in polygons:
            for ring in polygon:
                x.extend([point[0] for point in ring] + [None])
                y.extend([point[1] for point in ring] + [None])
        fig.add_scatter(
            x=x, y=y, mode="lines", fill="toself", fillcolor=couleurs.get(row.Classe, "#94a3b8"),
            line=dict(color="white", width=.7), name=row.Classe, legendgroup=row.Classe,
            showlegend=row.Classe not in legendes, hoveron="fills",
            text=f"{row.commune_ar} · {row.province}<br>Classe : {row.Classe}",
            hovertemplate="%{text}<extra></extra>",
        )
        legendes.add(row.Classe)
    fig.update_layout(dragmode="pan", legend=dict(title="Classe", orientation="h", y=-.03))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1.22)
    return fig


def afficher_typologie(data, a):
    t = data["typologie"].copy()
    t["Classe"] = t.classe.map(lambda n: str(int(n)) if pd.notna(n) else "Non classée")
    couleur = {str(n): color for n, color in enumerate(
        ["#006d77", "#316fa3", "#9962b8", "#b45f23", "#39865c"], start=1
    )}
    gauche, droite = st.columns(2)
    with gauche:
        st.subheader("Projection des communes classées")
        if "acp" in data:
            acp = data["acp"].assign(Classe=lambda df: df.classe.astype(str))
            graphique(px.scatter(acp, x="axe_1", y="axe_2", color="Classe", color_discrete_map=couleur,
                                  labels={"axe_1": "Axe 1 de l’ACP", "axe_2": "Axe 2 de l’ACP"}))
    with droite:
        st.subheader("Population par classe territoriale")
        groupes = t.groupby("Classe", as_index=False).P.sum()
        graphique(px.bar(groupes, x="Classe", y="P", color="Classe",
                         color_discrete_map=couleur | {"Non classée": "#94a3b8"},
                         labels={"P": "Population RGPH"}))
    if "geo_typologie" in data:
        with st.expander("Carte géographique des classes", expanded=True):
            graphique(carte_classes(t, data["geo_typologie"], couleur), 350)
    if "profils" in data:
        st.subheader("Profils moyens des classes")
        st.dataframe(data["profils"].rename(columns={
            "classe": "Classe", "communes": "Communes", "population": "Population",
            "moyenne_ponderee_min_primaire": "Temps primaire (min)",
            "moyenne_ponderee_min_sante": "Temps santé (min)",
            "sfca_primaire": "Score 2SFCA primaire", "sfca_sante": "Score 2SFCA santé",
            "L_sur_E_sante": "Part éloignée en santé",
        }).round(3), hide_index=True)
    st.subheader("Fiche communale")
    options = t.set_index("code_commune")
    commune = st.selectbox("Commune", options.index.tolist(), key="typologie_commune",
                           format_func=lambda x: f"{options.loc[x, 'province']} · {options.loc[x, 'commune_ar']} · {x}")
    row = options.loc[commune]
    st.metric("Classe territoriale", row.Classe)
    st.caption(f"Statut de classification · {row.statut}")
    st.dataframe(libelles_indicateurs(a[a.code_commune.eq(commune) & a.seuil_min.eq(30)]),
                 hide_index=True)


def libelles_indicateurs(df):
    colonnes = {
        "service": "Service", "P": "Population totale", "E": "Population évaluable",
        "U": "Sans estimation", "L": "Au-delà du seuil",
        "score_10000": "Établissements / 10 000 hab.", "E_sfca": "Population évaluée par 2SFCA",
        "U_sfca": "Population exclue du 2SFCA",
    }
    visibles = [c for c in colonnes if c in df.columns]
    return df[visibles].assign(service=df.service.map(SERVICES)).rename(columns=colonnes).round(2)


def afficher_optimisation(data):
    st.subheader("Gains comparés selon le nombre de nouveaux sites")
    s = data["optimisation"]
    gauche, droite = st.columns(2)
    service = gauche.selectbox("Service", list(SERVICES), index=3, format_func=SERVICES.get, key="opt_service")
    base = s[s.service.eq(service) & s.variante.eq("standard") & s.faisable.eq(True)]
    if base.empty:
        st.info("Aucun scénario standard disponible pour ce service.")
        return
    seuils = sorted(base.seuil_min.unique())
    tau = droite.selectbox("Seuil (min)", seuils, index=seuils.index(30) if 30 in seuils else 0, key="opt_seuil")
    choix = base[base.seuil_min.eq(tau)].copy()
    choix["Objectif"] = choix.objectif.map(OBJECTIFS).fillna(choix.objectif)
    choix["Objectif"] += choix.plancher.map(lambda p: f" · {p:.0%}" if pd.notna(p) else "")
    fig = px.line(choix.sort_values("p"), x="p", y="gain_net", color="Objectif", markers=True,
                  labels={"p": "Nouveaux sites", "gain_net": "Habitants supplémentaires couverts",
                          "province_min": "Couverture provinciale minimale"},
                  hover_data={"province_min": ":.2%"},
                  color_discrete_sequence=["#006d77", "#7c3aed", "#31769a", "#15803d", "#b45f23"])
    fig.update_xaxes(dtick=1)
    graphique(fig)
    if "sensibilite" in data:
        st.subheader("Sensibilité des résultats sanitaires")
        st.dataframe(data["sensibilite"].rename(columns={
            "variante": "Variante", "eloignement_pp": "Écart d’éloignement (points)",
            "sfca_delta": "Écart du score 2SFCA", "gain_delta": "Écart de gain (habitants)",
        }).round(2), hide_index=True)


def afficher_validation(data):
    st.subheader("Rejeu historique et matrice analytique")
    st.write("Le rejeu historique reproduit 7 817 minima sur les points d’origine publiés. "
             "La matrice analytique fixe un nœud par douar et conserve les couples accessibles "
             "en 60 minutes sur le réseau dirigé.")
    st.subheader("Dénominateurs et limites")
    st.write("Le 2SFCA représente une offre unitaire pour 10 000 habitants. Les vitesses sont modélisées. "
             "L’offre sanitaire couvre les hôpitaux et cliniques OSM admis. Les budgets MCLP sont exprimés en sites candidats.")
    v = data.get("validation", {})
    cols = st.columns(3)
    for col, label, key in zip(cols, ["V7", "V7-B", "Comparaison terrain"], ["v7", "v7_b", "comparaison_terrain"]):
        col.metric(label, v.get(key, "Indisponible").replace("_", " ").capitalize())
    if "controle" in data:
        st.subheader("Contrôles du calcul publié")
        st.dataframe(data["controle"].rename(columns={
            "etape": "Étape", "metrique": "Contrôle", "valeur": "Valeur",
            "reference": "Référence", "statut": "Statut", "decision_appliquee": "Décision",
        }), hide_index=True)


def afficher_chapitre5():
    section = st.query_params.get("vue_ch5", "overview")
    entete("Intelligence territoriale", "Accessibilité, typologie et optimisation des implantations")
    selected = st.segmented_control("Analyse", list(PAGES), format_func=PAGES.get,
                                    default=section if section in PAGES else "overview",
                                    label_visibility="collapsed", key="intelligence_vue") or "overview"
    folder = dossier_chapitre5()
    try:
        data = lire_tables(str(folder))
    except FileNotFoundError as exc:
        st.info(f"Résultats indisponibles pour la version {folder.name} · {Path(exc.filename).name}")
        return
    a = data["indicateurs"]
    if selected == "method":
        afficher_validation(data)
    elif selected == "simulation":
        afficher_scenario(data, SERVICES, "simulation", "sante", 3)
    elif selected == "optimization":
        afficher_optimisation(data)
    elif selected == "commune":
        afficher_typologie(data, a)
    elif selected == "map":
        with st.container(border=True):
            g, d = st.columns(2)
            service = g.selectbox("Service", list(SERVICES), index=3, format_func=SERVICES.get, key="sfca_service")
            seuils = sorted(a.seuil_min.unique())
            tau = d.selectbox("Seuil (min)", seuils, index=seuils.index(30) if 30 in seuils else 0, key="sfca_seuil")
        table = a[a.service.eq(service) & a.seuil_min.eq(tau)]
        vmax = a[a.seuil_min.eq(tau)].score_10000.max()
        g, d = st.columns([1.4, 1])
        with g:
            st.subheader("Carte communale des scores 2SFCA")
            graphique(carte_communes(table, data["geo"], vmax), 410)
        with d:
            st.subheader("Distribution des scores disponibles")
            graphique(px.histogram(table, x="score_10000", nbins=20, color_discrete_sequence=["#006d77"],
                                   labels={"score_10000": "Établissements pour 10 000 habitants"}), 410)
        st.caption("Gris : score indisponible. Les communes sans polygone restent dans les tableaux.")
        with st.expander("Communes sans polygone"):
            st.dataframe(data["sans_polygone"], hide_index=True)
    else:
        summary = a[a.seuil_min.eq(30)].groupby("service")[["P", "E", "U", "L", "E_sfca", "U_sfca"]].sum().reset_index()
        st.subheader("Population et couverture à 30 minutes")
        st.caption("Les estimations historiques et 2SFCA suivent deux politiques d’origine. Les cliniques sont incluses dans la santé OSM.")
        st.dataframe(libelles_indicateurs(summary), hide_index=True)
