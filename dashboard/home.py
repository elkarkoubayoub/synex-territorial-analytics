
import streamlit as st
import plotly.express as px

from data_loader import SERVICES
from indicators import calculer_indicateurs
from provinces import carte_provinces
from style import carte_kpi, entete, graphique, nombre


def naviguer(page):
    st.session_state["navigation"] = page


def afficher_accueil(douars, trajets):

    entete("Vue d’ensemble", "Accessibilité scolaire et sanitaire en Tanger-Tétouan-Al Hoceïma")
    a, b, c, d = st.columns(4)
    carte_kpi(a, "Douars étudiés", nombre(len(douars)), "Référentiel RGPH 2024", "pin")
    carte_kpi(b, "Population étudiée", nombre(douars.population.sum()), "Population du périmètre rural", "people", "violet")
    carte_kpi(c, "Provinces et préfectures", nombre(douars.province.nunique()), "Périmètre régional", "target", "blue")
    carte_kpi(d, "Services étudiés", nombre(trajets.service.nunique()), "Éducation et santé", "check", "green")

    with st.expander("Carte de la région", expanded=True):
        graphique(carte_provinces(), 265)

    st.subheader("Explorer l'accessibilité")

    # Calcul dynamique des résultats
    education = calculer_indicateurs(
        trajets[trajets.service.eq("primaire")], 30
    )

    sante = calculer_indicateurs(
        trajets[trajets.service.eq("sante")], 30
    )

    def temps(valeur):
        return "N/D" if valeur is None else f"{valeur:.1f} min"

    c1, c2 = st.columns(2)

    with c1:
        with st.container(border=True):
            st.subheader("Accessibilité scolaire")
            st.metric(
                "Temps moyen estimé — Primaire",
                temps(education["temps_moyen"])
            )
            st.write(
                "Analyser l'accès aux établissements "
                "primaires, collèges et lycées."
            )
            st.button(
                "Explorer l'éducation",
                key="btn_education",
                on_click=naviguer,
                args=("Éducation",),
                width="stretch"
            )

    with c2:
        with st.container(border=True):
            st.subheader("Accessibilité sanitaire")
            st.metric(
                "Temps moyen estimé — Santé",
                temps(sante["temps_moyen"])
            )
            st.write(
                "Étudier l'accès aux établissements "
                "sanitaires recensés."
            )
            st.button(
                "Explorer la santé",
                key="btn_sante",
                on_click=naviguer,
                args=("Santé",),
                width="stretch"
            )

    c3, c4 = st.columns(2)

    with c3:
        with st.container(border=True):
            st.subheader("Enclavement territorial")
            st.write(
                "Identifier les communes présentant "
                "des difficultés d'accès aux services."
            )
            st.button(
                "Identifier les zones prioritaires",
                key="btn_enclavement",
                on_click=naviguer,
                args=("Enclavement territorial",),
                width="stretch"
            )

    with c4:
        with st.container(border=True):
            st.subheader("Comparaison des provinces")
            st.write(
                "Comparer les temps d'accès, les taux "
                "d'éloignement et la couverture."
            )
            st.button(
                "Comparer les territoires",
                key="btn_comparaison",
                on_click=naviguer,
                args=("Comparaison des provinces",),
                width="stretch"
            )

    st.caption(
        "Les temps moyens concernent uniquement "
        "la population disposant d'une estimation."
    )

    st.divider()

    # Qualité des estimations
    st.subheader("Qualité et couverture des estimations")

    with st.container(border=True):
        service = st.selectbox("Service étudié", list(SERVICES), key="home_service")

    df = trajets[
        trajets.service.eq(SERVICES[service])
    ].copy()

    counts = (
        df["mode"]
        .value_counts()
        .reindex(
            ["DOUAR", "COMMUNE", "SANS_TRAJET"],
            fill_value=0
        )
        .rename_axis("mode")
        .reset_index(name="nombre")
    )

    labels = {
        "DOUAR": "Origine individuelle",
        "COMMUNE": "Origine communale",
        "SANS_TRAJET": "Sans estimation"
    }

    counts["origine"] = counts["mode"].map(labels)

    gauche, droite = st.columns([1, 1])

    with gauche:

        fig = px.pie(
            counts,
            names="origine",
            values="nombre",
            hole=0.65,
            color="mode",
            color_discrete_map={
                "DOUAR": "#159A8C",
                "COMMUNE": "#D99A36",
                "SANS_TRAJET": "#9298A2"
            }
        )

        fig.update_traces(
            textinfo="percent",
            sort=False
        )

        fig.add_annotation(
            text=f"<b>{len(df):,}</b><br>Douars",
            x=0.5,
            y=0.5,
            showarrow=False,
            font_size=20
        )

        fig.update_layout(
            height=350,
            showlegend=False,
            paper_bgcolor="white",
            margin=dict(l=15, r=15, t=15, b=15)
        )

        graphique(fig, 320)

    with droite:

        st.markdown("### Trois niveaux d'estimation")

        for _, ligne in counts.iterrows():

            effectif = int(ligne["nombre"])

            taux = (
                effectif / len(df) * 100
                if len(df) else 0
            )

            st.write(
                f"**{ligne['origine']}** : "
                f"{effectif:,} douars — {taux:.1f} %"
            )

        st.info(
            "Une absence de trajet ne signifie pas "
            "nécessairement un enclavement. "
            "L'accessibilité reste indéterminée."
        )

    st.divider()

    st.caption(
        "Sources : HCP — RGPH 2024, OpenStreetMap "
        "et référentiels scolaires | Data-Territoires 2026"
    )
