"""Visualisations provinciales et scénarios MCLP publiés."""

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from shapely.geometry import shape

from data_loader import ROOT
from style import carte_kpi, entete, graphique, nombre, pourcentage

OBJECTIFS = {
    "regional": "Efficacité régionale",
    "maximin": "Équité territoriale",
    "plancher": "Compromis efficacité–équité",
}
COUVERTURE = [
    (0.95, "≥ 95 %", "#08766c"), (0.90, "90–95 %", "#20958c"),
    (0.85, "85–90 %", "#58b7ae"), (0.80, "80–85 %", "#9ad5ce"),
    (0, "< 80 %", "#d5eeea"),
]
COLONNES = {
    "province": "Province", "E": "Population évaluable", "P": "Population totale",
    "U": "Sans estimation", "avant": "Couverte avant", "apres": "Couverte après",
    "gain_net": "Gain net", "hors_seuil": "Hors seuil",
    "taux_avant": "Couverture avant", "taux_apres": "Couverture après",
}


@st.cache_data
def contours_provinciaux():
    path = ROOT / "data/external/provinces_ttah.geojson"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    contours = {}
    for feature in data["features"]:
        geom = shape(feature["geometry"]).simplify(.002, preserve_topology=True)
        point = geom.representative_point()
        polygons = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
        lines = [list(p.exterior.coords) for p in polygons]
        contours[feature["properties"]["province"]] = (point.x, point.y, lines)
    return contours


def carte_provinces(table=None, sites=None, candidats=None):
    fig = go.Figure()
    lignes = {} if table is None else table.set_index("province").to_dict("index")
    avec_taux = table is not None
    groupes = set()
    for province, (x, y, polygons) in contours_provinciaux().items():
        ligne = lignes.get(province, {})
        part = ligne.get("taux_apres")
        if pd.isna(part):
            label, couleur = ("Indisponible", "#cbd5e1") if avec_taux else ("Provinces", "#80c6bf")
        else:
            label, couleur = next((label, color) for minimum, label, color in COUVERTURE if part >= minimum)
        lon, lat = [], []
        for polygon in polygons:
            lon.extend([p[0] for p in polygon] + [None])
            lat.extend([p[1] for p in polygon] + [None])
        info = province if not avec_taux else f"{province}<br>Couverture après : {pourcentage(part)}"
        if "taux_avant" in ligne:
            info += (f"<br>Couverture avant : {pourcentage(ligne['taux_avant'])}"
                     f"<br>Gain net : {nombre(ligne['gain_net'])} habitants"
                     f"<br>Population évaluable : {nombre(ligne['E'])}")
        fig.add_scatter(
            x=lon, y=lat, fill="toself", mode="lines", fillcolor=couleur,
            line=dict(color="#ffffff", width=1.1), name=label, legendgroup=label,
            showlegend=avec_taux and label not in groupes,
            legendrank=next((i for i, (_, n, _) in enumerate(COUVERTURE) if n == label), 10),
            hoveron="fills", text=info, hovertemplate="%{text}<extra></extra>",
        )
        groupes.add(label)
        fig.add_scatter(
            x=[x], y=[y], text=[province.replace("M'diq-Fnideq", "M’diq-Fnideq")],
            mode="text", textfont=dict(size=9, color="#10233f"), hoverinfo="skip",
            showlegend=False, legendgroup=label,
        )
    for points, title, color, symbol, visible in [
        (candidats, "Candidats analytiques", "#607084", "circle", "legendonly"),
        (sites, "Sites sélectionnés", "#ef7622", "diamond", True),
    ]:
        if points is not None and not points.empty:
            fig.add_scatter(
                x=points.lon, y=points.lat, mode="markers", name=title, visible=visible,
                marker=dict(size=9, color=color, symbol=symbol, line=dict(color="white", width=1)),
                customdata=points[["site_id", "province"]],
                hovertemplate="%{customdata[0]} · %{customdata[1]}<extra></extra>",
            )
    fig.update_layout(
        dragmode="pan",
        legend=dict(orientation="h", y=-.04, font=dict(size=10)),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1.22)
    return fig


def filtres_scenario(scenarios, services, cle, service_initial, sites_initiaux):
    base = scenarios.loc[scenarios.variante.eq("standard") & scenarios.faisable.eq(True)]
    codes = [code for code in services if code in set(base.service)]
    if not codes:
        st.info("Aucun scénario MCLP standard exploitable pour cette version.")
        return None

    def choisir(colonne, suffixe, titre, valeurs, initial=None, **kwargs):
        cle_widget = f"{cle}_{suffixe}"
        memoire = f"{cle_widget}_choix"
        precedent = st.session_state.get(cle_widget, st.session_state.get(memoire, initial))
        st.session_state[cle_widget] = precedent if precedent in valeurs else valeurs[0]
        valeur = colonne.selectbox(titre, valeurs, key=cle_widget, **kwargs)
        st.session_state[memoire] = valeur
        return valeur

    with st.container(border=True, key=f"ta_filters_{cle}"):
        a, b, c, d, e = st.columns([1.45, 1, 1, 1.6, 1.15], vertical_alignment="bottom")
        service = choisir(a, "service", "Service", codes, service_initial, format_func=services.get)
        subset = base[base.service.eq(service)]
        tau = choisir(b, "seuil", "Seuil de temps", sorted(subset.seuil_min.unique()), 30,
                     format_func=lambda n: f"{n} min")
        subset = subset[subset.seuil_min.eq(tau)]
        p = choisir(c, "sites", "Nombre de sites", sorted(subset.p.unique()), sites_initiaux)
        subset = subset[subset.p.eq(p)]
        labels = {}
        scenarios_par_objectif = {}
        for scenario in subset.itertuples():
            code = scenario.objectif
            label = OBJECTIFS.get(code, code)
            if pd.notna(scenario.plancher):
                code = f"{code}:{scenario.plancher}"
                label += f" · {pourcentage(scenario.plancher)}"
            labels[code] = label
            scenarios_par_objectif[code] = scenario.id_scenario
        objectif = choisir(d, "objectif", "Objectif", list(labels), "regional", format_func=labels.get)
        choix = scenarios_par_objectif[objectif]
        appliquer = e.button("Actualiser l’analyse", key=f"{cle}_appliquer", type="primary", width="stretch")
    cle_active = f"{cle}_scenario_actif"
    if appliquer or st.session_state.get(cle_active) not in set(base.id_scenario):
        st.session_state[cle_active] = choix
    if st.session_state[cle_active] != choix:
        st.caption("Paramètres modifiés. Actualisez l’analyse pour afficher le scénario sélectionné.")
    return base.loc[base.id_scenario.eq(st.session_state[cle_active])].iloc[0]


def afficher_scenario(data, services, cle, service_initial="college", sites_initiaux=1):
    result = filtres_scenario(data["optimisation"], services, cle, service_initial, sites_initiaux)
    if result is None:
        return
    table = data["provinces"].loc[data["provinces"].id_scenario.eq(result.id_scenario)].copy()
    sites = data["sites"].loc[data["sites"].id_scenario.eq(result.id_scenario)]
    if table.empty:
        st.warning("Le détail provincial de ce scénario est indisponible.")
        return
    if result.apres != result.avant + result.gain_net or not (table.apres == table.avant + table.gain_net).all():
        st.error("Incohérence du scénario publié entre couverture initiale, gain et couverture finale.")
        return
    st.caption(
        f"Scénario affiché · {services[result.service]} · {result.seuil_min} min · "
        f"{result.p} site(s) · {OBJECTIFS.get(result.objectif, result.objectif)}"
        + (f" · plancher {pourcentage(result.plancher)}" if pd.notna(result.plancher) else "")
    )
    a, b, c, d = st.columns(4)
    gain = pd.NA if pd.isna(result.taux_avant) or pd.isna(result.taux_apres) else (
        100 * (result.taux_apres - result.taux_avant)
    )
    carte_kpi(a, "Population déjà couverte", nombre(result.avant),
              f"{pourcentage(result.taux_avant)} de la population évaluable", "check")
    carte_kpi(b, "Gain net", nombre(result.gain_net),
              f"+{nombre(gain, 2)} points de couverture" if pd.notna(gain) else "Taux indisponible",
              "gain", "green")
    carte_kpi(c, "Population sans estimation", nombre(result.U),
              f"{pourcentage(result.U / result.population_rgph)} du référentiel total", "people", "violet")
    carte_kpi(d, "Couverture après optimisation", nombre(result.apres),
              f"{pourcentage(result.taux_apres)} de la population évaluable", "target", "blue")

    gauche, droite = st.columns([1, 1])
    with gauche.container(border=True, key="ta_mclp_map"):
        st.subheader("Couverture après optimisation par province")
        graphique(carte_provinces(table, sites, data.get("candidats")), 278)
    with droite.container(border=True, key="ta_mclp_chart"):
        st.subheader("Couverture avant / après par province")
        fig = go.Figure()
        for champ, label, color in [
            ("taux_avant", "Avant", "#8db7cc"), ("taux_apres", "Après", "#007f88")
        ]:
            fig.add_bar(x=table.province, y=table[champ], name=label, marker_color=color,
                        customdata=table.E, hovertemplate="%{x}<br>%{y:.2%}<br>Évaluables : %{customdata:,.0f}<extra></extra>")
        fig.update_layout(barmode="group", legend=dict(orientation="h", y=1.07))
        fig.update_yaxes(tickformat=".0%", range=[0, 1.04], title="Population évaluable")
        fig.update_xaxes(tickangle=-24)
        graphique(fig, 278)

    with st.container(border=True, key="ta_mclp_table"):
        st.subheader("Détail par province")
        presentation = table[list(COLONNES)].rename(columns=COLONNES)
        style = presentation.style.map(
            lambda gain: "color: #15803d; font-weight: 700" if gain > 0 else "",
            subset=["Gain net"],
        )
        formats = {label: st.column_config.NumberColumn(format="localized")
                   for key, label in COLONNES.items() if key not in ("province", "taux_avant", "taux_apres")}
        formats.update({
            label: st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)
            for label in ("Couverture avant", "Couverture après")
        })
        st.dataframe(style, hide_index=True, height=min(36 + len(table) * 35, 360), column_config=formats)
        st.download_button(
            "Télécharger les résultats provinciaux", table.to_csv(index=False).encode("utf-8-sig"),
            "mclp_provinces.csv", "text/csv", key=f"{cle}_csv",
        )
    with st.expander("Sites sélectionnés"):
        st.caption("Sites candidats analytiques. L’admissibilité de l’implantation reste à instruire.")
        st.dataframe(sites.drop(columns="id_scenario").rename(columns={
            "site_id": "Identifiant du site", "province": "Province", "lon": "Longitude", "lat": "Latitude",
        }), hide_index=True)
        st.download_button("Télécharger les sites", sites.to_csv(index=False).encode("utf-8-sig"),
                           "mclp_sites.csv", "text/csv", key=f"{cle}_sites_csv")


def afficher_comparaison(trajets, services, lire_tables, dossier, libelles_mclp, tableau_groupes):
    entete("Analyse comparative des provinces", "Couverture, gains d’accessibilité et population par province")
    vue = st.segmented_control("Analyse provinciale", ["Optimisation MCLP", "Accessibilité estimée"],
                               default="Optimisation MCLP", label_visibility="collapsed", key="comparaison_vue")
    if vue == "Optimisation MCLP":
        try:
            data = lire_tables(str(dossier))
        except FileNotFoundError as exc:
            st.info(f"Résultats indisponibles pour {dossier.name} · {Path(exc.filename).name}")
        else:
            afficher_scenario(data, libelles_mclp, "provinces")
        return
    with st.container(border=True):
        gauche, droite = st.columns(2)
        service = gauche.selectbox("Service", list(services), key="comparaison_service")
        seuil = droite.slider("Seuil d’éloignement (min)", 10, 120, 30, 5, key="comparaison_seuil")
    t = tableau_groupes(trajets[trajets.service.eq(services[service])], ["province_origine"], seuil)
    gauche, droite = st.columns(2)
    with gauche:
        st.subheader("Population avec une estimation")
        carte = t.rename(columns={"province_origine": "province"}).assign(taux_apres=t.couverture / 100)
        fig = carte_provinces(carte)
        for trace in fig.data:
            if trace.hovertemplate:
                trace.text = trace.text.replace("Couverture après", "Population avec une estimation")
        graphique(fig)
    with droite:
        choix = {
            "temps_moyen": "Temps moyen pondéré (min)",
            "taux_eloignement": "Population évaluable au-delà du seuil (%)",
            "couverture": "Population avec une estimation (%)",
        }
        col = st.selectbox("Indicateur", list(choix), format_func=choix.get, key="comparaison_indicateur")
        fig = px.bar(t.sort_values(col), x=col, y="province_origine", orientation="h",
                     labels={col: choix[col], "province_origine": "Province",
                             "population_indeterminee": "Population sans estimation",
                             "part_individuelle": "Origines individuelles (%)"},
                     hover_data=["population_indeterminee", "part_individuelle"],
                     color_discrete_sequence=["#007f88"])
        graphique(fig, 280)
    st.caption("Les temps et taux d’éloignement portent sur la population disposant d’une estimation.")
    st.subheader("Résultats détaillés")
    labels = {
        "province_origine": "Province", "population_totale": "Population totale",
        "population_couverte": "Population avec estimation", "population_eloignee": "Population au-delà du seuil",
        "population_indeterminee": "Population sans estimation", "temps_moyen": "Temps moyen (min)",
        "taux_eloignement": "Éloignement (%)", "couverture": "Couverture (%)",
        "douars_calcules": "Douars avec trajet", "douars_total": "Douars étudiés",
        "part_individuelle": "Origines individuelles (%)",
    }
    st.dataframe(t.rename(columns=labels).round(2), hide_index=True)
    st.download_button("Télécharger la comparaison CSV", t.to_csv(index=False).encode("utf-8-sig"),
                       "comparaison_provinces.csv", "text/csv")
