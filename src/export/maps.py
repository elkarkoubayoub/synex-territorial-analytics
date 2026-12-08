"""Génération de cartes Folium pour les établissements TTAH."""

from __future__ import annotations

from pathlib import Path
from html import escape

import folium
import pandas as pd
from folium.plugins import MarkerCluster

# Couleurs par statut
STATUS_COLORS: dict[str, str] = {
    "VALIDE_GEO": "green",
    "VERIFIE": "blue",
    "EN_ATTENTE_VERIF_GM": "orange",
    "ANOMALIE_P1": "red",
    "HORS_REGION": "darkred",
}

CATEGORY_ICONS: dict[str, str] = {
    "Primaire": "graduation-cap",
    "Secondaire": "book",
    "Universitaire": "university",
}


def build_control_map(df: pd.DataFrame,
                       lat_col: str = "latitude_osm",
                       lon_col: str = "longitude_osm",
                       status_col: str = "statut_controle",
                       output_path: Path | str | None = None) -> folium.Map:
    """Construit une carte Folium des établissements avec clusters et popups.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame des établissements avec colonnes lat/lon et statut.
    lat_col, lon_col : str
        Colonnes de coordonnées WGS84.
    status_col : str
        Colonne de statut pour la couleur des marqueurs.
    output_path : Path or str, optional
        Si fourni, sauvegarde la carte en HTML.

    Returns
    -------
    folium.Map
    """
    center = [35.1, -5.0]
    m = folium.Map(location=center, zoom_start=8, tiles="CartoDB positron")
    cluster = MarkerCluster(name="Établissements").add_to(m)

    for _, row in df.iterrows():
        try:
            lat = float(row[lat_col])
            lon = float(row[lon_col])
        except (ValueError, TypeError):
            continue

        status = str(row.get(status_col, "")).strip()
        color = STATUS_COLORS.get(status, "gray")
        nom = escape(str(row.get("nom_officiel", "")))
        cat = escape(str(row.get("categorie", "")))
        province = escape(str(row.get("province", "")))
        fid = escape(str(row.get("facility_id", "")))
        link = str(row.get("lien_google_maps", ""))

        popup_html = (
            f"<b>{nom}</b><br>"
            f"ID: {fid}<br>"
            f"Catégorie: {cat}<br>"
            f"Province: {province}<br>"
            f"Statut: {status}<br>"
        )
        if link.startswith("http"):
            popup_html += f'<a href="{link}" target="_blank">▶ Google Maps</a>'

        folium.Marker(
            location=[lat, lon],
            popup=folium.Popup(popup_html, max_width=320),
            tooltip=nom,
            icon=folium.Icon(color=color, icon="info-sign"),
        ).add_to(cluster)

    folium.LayerControl().add_to(m)

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        m.save(str(output_path))

    return m
