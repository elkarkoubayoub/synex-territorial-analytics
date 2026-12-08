import streamlit as st

from chapitre5 import SERVICES as SERVICES_MCLP, afficher_chapitre5, dossier_chapitre5, lire_tables
from data_loader import SERVICES, load_data
from enclavement import afficher_enclavement, tableau_groupes
from home import afficher_accueil
from provinces import afficher_comparaison
from service_page import afficher_service
from style import appliquer_style, entete, icone

PAGES = {
    "Vue générale": ("Vue d’ensemble", ":material/dashboard:"),
    "Éducation": ("Accessibilité scolaire", ":material/school:"),
    "Santé": ("Accessibilité sanitaire", ":material/local_hospital:"),
    "Enclavement territorial": ("Enclavement territorial", ":material/terrain:"),
    "Comparaison des provinces": ("Analyse comparative des provinces", ":material/leaderboard:"),
    "Intelligence territoriale": ("Intelligence territoriale", ":material/insights:"),
    "Méthodologie": ("Méthodologie", ":material/menu_book:"),
}


def naviguer(page):
    st.session_state["navigation"] = page


st.set_page_config(page_title="Territoires Access", layout="wide")
appliquer_style()

if "navigation" not in st.session_state:
    st.session_state["navigation"] = "Intelligence territoriale" if st.query_params.get("vue_ch5") else "Vue générale"

page = st.session_state["navigation"]
with st.sidebar:
    st.html(
        f'<div class="ta-brand">{icone("pin")}<div><strong>Territoires Access</strong>'
        '<small>Data-Territoires 2026</small></div></div>'
    )
    for nom, (libelle, symbole) in PAGES.items():
        st.button(
            libelle, key=f"nav_{nom}", icon=symbole, width="stretch",
            type="primary" if page == nom else "secondary", on_click=naviguer, args=(nom,),
        )
    st.html(
        '<div class="ta-footer"><strong>Région Tanger-Tétouan-Al Hoceïma</strong><br>'
        'Observatoire de l’accessibilité territoriale</div>'
    )

data = load_data()
trajets = data["trajets"]
if page == "Vue générale":
    afficher_accueil(data["douars"], trajets)
elif page == "Éducation":
    afficher_service(trajets, "education")
elif page == "Santé":
    afficher_service(trajets, "sante")
elif page == "Enclavement territorial":
    afficher_enclavement(trajets)
elif page == "Comparaison des provinces":
    afficher_comparaison(trajets, SERVICES, lire_tables, dossier_chapitre5(), SERVICES_MCLP, tableau_groupes)
elif page == "Intelligence territoriale":
    afficher_chapitre5()
else:
    entete("Méthodologie et limites", "Sources, hypothèses et interprétation des indicateurs")

    st.subheader("1. Sources de données")

    st.markdown("""
    - RGPH 2024 — Haut-Commissariat au Plan.
    - OpenStreetMap.
    - Référentiels scolaires.
    """)

    st.subheader("2. Géolocalisation des douars")

    st.markdown("""
    Appariement des noms et contrôles administratifs
    des coordonnées proposées.
    """)

    st.subheader("3. Réseau routier")

    a, b, c = st.columns(3)

    a.metric("Nœuds", "60 688")
    b.metric("Arcs", "163 027")
    c.metric("Rattachement maximal", "1 000 m")

    st.subheader("4. Calcul des itinéraires")

    st.write(
        "Dijkstra minimise le temps routier. "
        "80 trajets ont été contrôlés directement "
        "selon le rapport d'Ayoub."
    )

    st.subheader("5. Approche hybride")

    st.markdown("""
    - **DOUAR** : origine individuelle proposée
      et contrôlée.
    - **COMMUNE** : origine communale de substitution
      lorsqu'un trajet est disponible.
    - **SANS_TRAJET** : accessibilité indéterminée.
    """)

    st.subheader("6. Limites de l'étude")

    st.warning("""
    - Absence de validation terrain des coordonnées.
    - Temps routiers hors trafic et raccordement.
    - Origines communales approximatives.
    - Santé : hôpitaux et cliniques OSM, sans
      couverture officielle des centres de soins de base.
    - Seuils de 30 minutes et 50 % : hypothèses
      analytiques, non réglementaires.
    """)

    st.caption(
        "© OpenStreetMap contributors — ODbL"
    )
