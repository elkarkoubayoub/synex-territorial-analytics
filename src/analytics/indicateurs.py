"""Indicateurs d'accès séparant eloignement et absence d'estimation."""

import geopandas as gpd
import numpy as np
import pandas as pd


def agreger(trajets, groups, thresholds):
    records = []
    for key, group in trajets.groupby(groups, dropna=False, sort=True):
        dimensions = dict(zip(groups, key if isinstance(key, tuple) else (key,)))
        valid = group[group.minutes_reseau.notna()]
        pop, estimated = int(group.population.sum()), int(valid.population.sum())
        unknown = pop - estimated
        time = valid.minutes_reseau
        quantiles = time.quantile([.25, .5, .75, .95])
        stats = dict(zip(["p25_min", "mediane_min", "p75_min", "p95_min"], quantiles.tolist()))
        stats["moyenne_ponderee_min"] = np.average(time, weights=valid.population) if estimated else np.nan
        stats["statut_estimation"] = "COMPLET" if unknown == 0 else ("PARTIEL" if estimated else "SANS_ESTIMATION")
        for threshold in thresholds:
            late = int(valid.loc[time.gt(threshold), "population"].sum())
            records.append({**dimensions, **stats, "seuil_min": threshold, "P": pop, "E": estimated, "U": unknown,
                            "L": late, "desservie": estimated - late, "L_sur_E": late / estimated if estimated else np.nan,
                            "E_sur_P": estimated / pop if pop else np.nan, "L_sur_P": late / pop if pop else np.nan,
                            "L_U_sur_P": (late + unknown) / pop if pop else np.nan,
                            "n_douars": len(group), "n_douars_estimes": len(valid), "n_temps_nuls": int(time.eq(0).sum())})
    return pd.DataFrame(records)


def couche_communes(communes, geo_path, map_path):
    geo = gpd.read_file(geo_path)[["element", "id", "geometry"]].to_crs(4326)
    geo = geo.rename(columns={"element": "element_commune_osm", "id": "id_commune_osm"})
    geo["id_commune_osm"] = geo.id_commune_osm.astype(str)
    correspondance = pd.read_csv(map_path, dtype=str).rename(columns={"province_hcp": "province", "commune": "commune_ar"})
    geo = geo.merge(correspondance, on=["element_commune_osm", "id_commune_osm"], validate="one_to_one")
    cols = ["code_commune", "province", "commune_ar", "P"]
    codes = communes[cols].drop_duplicates()
    joined = codes.merge(geo, on=["province", "commune_ar"], how="left", validate="one_to_one")
    missing = joined[joined.geometry.isna()][cols].copy()
    return gpd.GeoDataFrame(joined[joined.geometry.notna()], geometry="geometry", crs=4326), missing
