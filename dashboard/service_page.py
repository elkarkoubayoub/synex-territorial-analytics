
import streamlit as st
import plotly.express as px

from data_loader import SERVICES
from indicators import calculer_indicateurs, format_valeur
from style import carte_kpi, entete, graphique, nombre
from maps import afficher_carte, afficher_carte_dynamique


def afficher_service(trajets, categorie):

    edu = categorie == "education"

    entete(
        "Accessibilité scolaire" if edu else "Accessibilité sanitaire",
        "Temps routiers estimés vers les établissements du service sélectionné.",
    )

    options = (
        list(SERVICES)[:3]
        if edu else list(SERVICES)[3:]
    )

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.4, 1, 1, 1.2], vertical_alignment="top")
        service = c1.selectbox("Service", options, key=categorie + "service")
        df = trajets[trajets.service.eq(SERVICES[service])].copy()
        province = c2.selectbox("Province", ["Toutes"] + sorted(df.province_origine.dropna().unique()),
                                key=categorie + "province")
        labels = {"Tous": "Toutes", "DOUAR": "Individuelle", "COMMUNE": "Communale", "SANS_TRAJET": "Sans estimation"}
        mode = c3.selectbox("Origine", list(labels), format_func=labels.get, key=categorie + "mode")
        seuil = c4.slider("Seuil d’éloignement (min)", 10, 120, 30, 5, key=categorie + "seuil")
    if province != "Toutes":
        df = df[df.province_origine.eq(province)]
    if mode != "Tous":
        df = df[df["mode"].eq(mode)]

    if df.empty:
        st.info("Aucune donnée pour cette sélection.")
        return

    i = calculer_indicateurs(df, seuil)
    a, b, c, d = st.columns(4)
    carte_kpi(a, "Temps moyen pondéré", format_valeur(i["temps_moyen"], "min"),
              "Parmi les trajets disponibles", "target", "blue")
    carte_kpi(b, f"Population évaluable > {seuil} min", format_valeur(i["taux_eloignement"], "%"),
              f"{nombre(i['population_eloignee'])} habitants", "pin")
    carte_kpi(c, "Douars avec trajet", f"{nombre(i['douars_calcules'])} / {nombre(i['douars_total'])}",
              "Dans la sélection", "check", "green")
    carte_kpi(d, "Population avec une estimation", format_valeur(i["couverture"], "%"),
              f"{nombre(i['population_indeterminee'])} habitants sans estimation", "people", "violet")

    st.caption(
        "Origines communales approximatives ; "
        "temps routiers hors raccordement et trafic. "
        "Les filtres modifient le dénominateur."
    )

    st.divider()

    # Cartographie
    st.subheader("Exploration cartographique")

    carte = st.segmented_control("Type de carte", ["Carte dynamique", "Fond OSM", "Carte originale"],
                                  default="Carte dynamique", label_visibility="collapsed", key=categorie + "carte")
    if carte == "Carte originale":
        st.caption("Carte originale avec ses propres filtres. Le fond et les bibliothèques cartographiques nécessitent Internet.")
        afficher_carte("carte_education.html" if edu else "carte_sante.html")
    else:
        if carte == "Fond OSM":
            st.caption("Le fond et les bibliothèques cartographiques nécessitent Internet.")
        afficher_carte_dynamique(df, categorie, fond_osm=carte == "Fond OSM")
        st.caption("Les origines sans trajet calculé sont exclues de la carte. Les losanges indiquent les origines communales de substitution.")

    st.divider()

    # Distribution des temps
    st.subheader("Distribution des temps d'accès")

    v = df[
        df.statut_trajet.eq("CALCULE")
    ].copy()

    if not v.empty:

        fig = px.histogram(
            v,
            x="minutes_reseau",
            color="mode",
            nbins=30,
            labels={
                "minutes_reseau": "Temps routier (min)",
                "mode": "Type d'origine"
            },
            color_discrete_map={
                "DOUAR": "#159A8C",
                "COMMUNE": "#D99A36"
            },
            barmode="stack"
        )

        fig.add_vline(
            x=seuil,
            line_dash="dash",
            line_color="#DC2626",
            annotation_text=f"Seuil : {seuil} min"
        )

        fig.update_yaxes(
            title="Nombre de douars"
        )

        fig.update_layout(
            height=400,
            paper_bgcolor="white",
            plot_bgcolor="white",
            legend_title="Origine",
            margin=dict(l=20, r=20, t=40, b=20)
        )

        graphique(fig, 350)

    else:
        st.info(
            "Aucun trajet calculé dans cette sélection."
        )

    st.divider()

    # Résultats détaillés
    st.subheader("Résultats détaillés")

    colonnes = [
        "douar_ar",
        "commune_ar",
        "province_origine",
        "population",
        "mode",
        "minutes_reseau",
        "distance_reseau_km",
        "nom_etab",
        "statut_trajet"
    ]

    disponibles = [
        c for c in colonnes if c in df.columns
    ]

    tableau = df[disponibles].copy()

    tableau = tableau.rename(columns={
        "douar_ar": "Douar",
        "commune_ar": "Commune",
        "province_origine": "Province",
        "population": "Population",
        "mode": "Origine",
        "minutes_reseau": "Temps (min)",
        "distance_reseau_km": "Distance (km)",
        "nom_etab": "Établissement",
        "statut_trajet": "Statut"
    })

    st.dataframe(
        tableau.round(2),
        hide_index=True,
        width="stretch"
    )

    st.download_button(
        "Télécharger les résultats CSV",
        df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"accessibilite_{categorie}.csv",
        mime="text/csv",
        key=categorie + "download"
    )
