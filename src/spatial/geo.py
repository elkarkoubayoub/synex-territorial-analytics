"""Opérations géospatiales réutilisables : chargement frontières, jointure spatiale, distance.

EPSG:26191 — Merchich Nord (Lambert Conforme Conique) pour les mesures de distance au Maroc Nord.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point


WGS84 = "EPSG:4326"
PROJECTED = "EPSG:26191"  # Merchich Nord — calculs de distance en mètres


def load_boundary(geojson_path: Path | str) -> gpd.GeoDataFrame:
    """Charge un GeoJSON de limites administratives et le reprojette en WGS84."""
    gdf = gpd.read_file(str(geojson_path))
    if gdf.crs is None or gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(WGS84)
    return gdf


def points_to_geodataframe(df: pd.DataFrame, lon_col: str = "longitude_osm",
                            lat_col: str = "latitude_osm") -> gpd.GeoDataFrame:
    """Convertit un DataFrame avec colonnes lat/lon en GeoDataFrame WGS84."""
    df = df.copy()
    mask = df[lon_col].astype(str).str.strip().ne("") & df[lat_col].astype(str).str.strip().ne("")
    geom = [
        Point(float(row[lon_col]), float(row[lat_col])) if mask.loc[i] else None
        for i, row in df.iterrows()
    ]
    return gpd.GeoDataFrame(df, geometry=geom, crs=WGS84)


def spatial_join_province(gdf: gpd.GeoDataFrame, boundary: gpd.GeoDataFrame,
                           province_col: str = "shapeName") -> gpd.GeoDataFrame:
    """Joint spatialement les points avec les polygones de provinces.

    Returns le GeoDataFrame avec une colonne supplémentaire `province_boundary`
    indiquant la province issue de la couche administrative.
    """
    boundary_sel = boundary[[province_col, "geometry"]].copy()
    joined = gpd.sjoin(gdf, boundary_sel, how="left", predicate="within")
    # Éviter la duplication si province_col déjà présent
    if province_col + "_right" in joined.columns:
        joined = joined.rename(columns={province_col + "_right": "province_boundary"})
        joined = joined.drop(columns=[province_col + "_left"], errors="ignore")
    elif province_col in joined.columns and "index_right" in joined.columns:
        joined = joined.rename(columns={province_col: "province_boundary"})
    joined = joined.drop(columns=["index_right"], errors="ignore")
    return joined


def calculate_distance_m(lon1: float, lat1: float, lon2: float, lat2: float,
                          epsg: int = 26191) -> float:
    """Distance en mètres entre deux points WGS84, calculée en projection EPSG:26191."""
    p1 = gpd.GeoSeries([Point(lon1, lat1)], crs=WGS84).to_crs(epsg=epsg)
    p2 = gpd.GeoSeries([Point(lon2, lat2)], crs=WGS84).to_crs(epsg=epsg)
    return round(float(p1.distance(p2).iloc[0]), 1)
