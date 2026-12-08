import pandas as pd
import streamlit as st
import plotly.express as px
from data_loader import SERVICES
from indicators import calculer_indicateurs
from maps import afficher_carte_enclavement
from style import carte_kpi, entete, graphique, nombre

def tableau_groupes(df, colonnes, seuil):
    rows=[]
    for cle,g in df.groupby(colonnes,dropna=False):
        if not isinstance(cle,tuple): cle=(cle,)
        rows.append(dict(zip(colonnes,cle)) | calculer_indicateurs(g,seuil))
    return pd.DataFrame(rows)

def afficher_enclavement(trajets):
    entete("Enclavement territorial", "Zones mal desservies et classement des communes")
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.3, 1, 1, 1.2])
        service = c1.selectbox("Service étudié", list(SERVICES), key="enclavement_service")
        df = trajets[trajets.service.eq(SERVICES[service])]
        p = c2.selectbox("Province", ["Toutes"] + sorted(df.province_origine.dropna().unique()))
        seuil = c3.slider("Seuil (min)", 10, 120, 30, 5)
        minimum = c4.slider("Couverture minimale (%)", 0, 100, 50, 5)
    if p != "Toutes":
        df = df[df.province_origine.eq(p)]
    t = tableau_groupes(df, ["province_origine", "code_commune", "commune_ar"], seuil)
    a, b, c = st.columns(3)
    carte_kpi(a, "Population éloignée estimée", nombre(t.population_eloignee.sum()),
              f"Au-delà de {seuil} min", "pin")
    carte_kpi(b, "Population sans estimation", nombre(t.population_indeterminee.sum()),
              "Accessibilité indéterminée", "people", "violet")
    carte_kpi(c, "Communes avec plus de 50 % d’éloignement", nombre((t.taux_eloignement > 50).sum()),
              "Part de la population évaluable", "target", "blue")
    st.caption("Le classement est exploratoire. Le taux d’éloignement porte sur la population disposant d’une estimation.")
    st.subheader("Carte de l'enclavement territorial")

    fond = st.toggle("Afficher le fond OpenStreetMap (connexion requise)", key="enclavement_osm")
    afficher_carte_enclavement(t, seuil, minimum, p, fond_osm=fond)
    
    st.subheader("Classement des communes prioritaires")
    top=t[(t.couverture>=minimum)&t.taux_eloignement.notna()].sort_values(['taux_eloignement','population_eloignee'],ascending=False).head(15).copy()
    if not top.empty:
        top['territoire']=top.commune_ar+' — '+top.province_origine
        fig=px.bar(top,x='taux_eloignement',y='territoire',orientation='h',hover_data=['couverture','population_indeterminee','part_individuelle'],labels={'taux_eloignement':'Population couverte éloignée (%)','territoire':'Commune'})
        fig.update_yaxes(autorange='reversed')
        graphique(fig, 375)
    st.dataframe(t.round(2),hide_index=True,width="stretch")
    st.download_button('Exporter CSV',t.to_csv(index=False).encode('utf-8-sig'),'enclavement_communes.csv','text/csv')
