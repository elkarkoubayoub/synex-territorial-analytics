"""Calculs géométriques et mesures euclidiennes projetées."""

import geopandas as gpd
from shapely.geometry import Point

def calculate_projected_distance(lon1, lat1, lon2, lat2, epsg=26191) -> float:
    """Calcule la distance en mètres entre deux points WGS84 dans la projection Merchich Nord (EPSG:26191)."""
    p1 = gpd.GeoSeries([Point(lon1, lat1)], crs="EPSG:4326").to_crs(epsg=epsg)
    p2 = gpd.GeoSeries([Point(lon2, lat2)], crs="EPSG:4326").to_crs(epsg=epsg)
    return round(float(p1.distance(p2).iloc[0]), 1)
