from html import escape
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import streamlit as st

ICONS = {
    "pin": '<path d="M20 10c0 5-8 11-8 11s-8-6-8-11a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.6"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12 2.5 2.5L16 9"/>',
    "gain": '<path d="m3 17 6-6 4 4 7-8m-5 0h5v5"/>',
    "people": '<circle cx="9" cy="8" r="3"/><path d="M3 19v-2a6 6 0 0 1 12 0v2m1-14a3 3 0 1 1 0 6m1 3a4 4 0 0 1 4 4v1"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
}


def appliquer_style():
    css = Path(__file__).with_name("styles.css").read_text(encoding="utf-8")
    st.html(f"<style>{css}</style>")


def icone(nom):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="black" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
        f"{ICONS[nom]}</svg>"
    )
    return f'<span class="ta-icon" aria-hidden="true" style="--glyph:url(data:image/svg+xml,{quote(svg)})"></span>'


def entete(titre, sous_titre):
    st.html(
        f'<div class="ta-heading"><div><h1>{escape(titre)}</h1><p>{escape(sous_titre)}</p></div>'
        '<div class="ta-context"><span>Territoires Access</span><span>Décembre 2026</span></div></div>'
    )


def nombre(valeur, decimales=0):
    if pd.isna(valeur):
        return "N/D"
    return f"{valeur:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")


def pourcentage(part):
    return "N/D" if pd.isna(part) else f"{nombre(part * 100, 2)} %"


def carte_kpi(colonne, titre, valeur, detail, icone_nom, ton=""):
    colonne.html(
        f'<div class="ta-kpi ta-kpi-{ton}"><span class="ta-kpi-label">{escape(titre)}</span>'
        f'<div class="ta-kpi-value">{icone(icone_nom)}{escape(valeur)}</div>'
        f'<small>{escape(detail)}</small></div>'
    )


def graphique(fig, hauteur=330):
    fig.update_layout(
        height=hauteur, paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(family="Inter, Segoe UI, sans-serif", color="#26445c", size=12),
        margin=dict(l=12, r=16, t=16, b=12),
        separators=", ",
        hoverlabel=dict(bgcolor="#073b5c", font_color="white"),
    )
    fig.update_xaxes(gridcolor="#e8eff6", automargin=True)
    fig.update_yaxes(gridcolor="#e8eff6", automargin=True)
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
