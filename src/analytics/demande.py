"""Réconciliation démographique avec les onglets du RGPH."""

import pandas as pd
from openpyxl import load_workbook


def demographie(workbook, population, routes, services):
    rgph = pd.read_csv(population, dtype={"code_douar": str})
    if rgph.code_douar.duplicated().any() or not rgph.code_douar.str.fullmatch(r"\d{12,13}").all():
        raise ValueError("Codes RGPH non uniques ou hors format.")
    ref = rgph.set_index("code_douar")[["menages", "population"]].sort_index()
    if (ref < 0).any().any() or ref.isna().any().any():
        raise ValueError("Effectifs RGPH invalides.")
    wb = load_workbook(workbook, read_only=True, data_only=True)
    checks = []
    try:
        for sheet in wb.worksheets[:2]:
            rows = [
                (str(row[0]), row[8], row[9])
                for row in sheet.values if str(row[0]).isdigit()
            ]
            tab = pd.DataFrame(rows, columns=["code_douar", "menages", "population"])
            other = tab.set_index("code_douar").sort_index()
            if not other.index.is_unique or not ref.index.equals(other.index):
                raise ValueError(f"Codes incompatibles dans {sheet.title}.")
            checks.append({
                "onglet": sheet.title, "codes": len(other),
                "population_identique": int(ref.population.eq(other.population).sum()),
                "menages_identiques": int(ref.menages.eq(other.menages).sum()),
            })
    finally:
        wb.close()
    if any(row["population_identique"] != len(ref) or row["menages_identiques"] != len(ref) for row in checks):
        raise ValueError("Valeurs démographiques divergentes entre les sources.")
    t = pd.read_csv(routes, dtype={"code_douar": str, "code_commune": str, "id_etab": str,
                                  "noeud_origine": str, "noeud_etab": str})
    if t.duplicated(["code_douar", "service"]).any() or set(t.service) != set(services):
        raise ValueError("Cardinalité douar-service invalide.")
    if not t.groupby("code_douar").service.nunique().eq(len(services)).all():
        raise ValueError("Services manquants dans les trajets.")
    if not t.code_douar.map(ref.population).eq(t.population).all() or set(t.code_douar) != set(ref.index):
        raise ValueError("Population différente dans les trajets.")
    if not all(code.startswith(commune) for code, commune in zip(t.code_douar, t.code_commune)):
        raise ValueError("Préfixes communaux invalides.")
    admin = t[["code_douar", "code_commune", "province", "commune_ar"]].drop_duplicates()
    if admin.code_douar.duplicated().any():
        raise ValueError("Rattachements administratifs contradictoires.")
    return rgph.merge(admin, on="code_douar", validate="one_to_one", suffixes=("_rgph", "")), t, checks


def qualifier_origines(trajets, population, points, reseau, limite):
    """Affecter une origine avant routage, sans choisir le nœud selon le service."""
    import numpy as np
    from pyproj import Transformer
    from scipy.spatial import cKDTree

    cols = ["code_douar", "code_commune", "code_commune_v5", "province", "commune_ar",
            "longitude_douar", "latitude_douar", "statut_origine_douar"]
    base = trajets[cols].drop_duplicates()
    if base.code_douar.duplicated().any():
        raise ValueError("Valeurs administratives ou coordonnées individuelles dépendantes du service.")
    municipal = points[["code_commune", "province", "commune_ar", "longitude", "latitude"]].rename(
        columns={"code_commune": "code_commune_v5", "longitude": "longitude_commune", "latitude": "latitude_commune"})
    base = base.merge(municipal, on=["code_commune_v5", "province", "commune_ar"], how="left", validate="many_to_one")
    base = base.rename(columns={"code_douar": "id_population"}).merge(
        population[["id_population", "population", "menages"]], on="id_population", validate="one_to_one")
    if base[["longitude_commune","latitude_commune"]].isna().any().any():
        raise ValueError("Rapprochement des points communaux incomplet.")
    proj = Transformer.from_crs(4326, 32630, always_xy=True)
    routable = cKDTree(np.column_stack(proj.transform(*reseau.coordinates.T)))
    for label in ["douar", "commune"]:
        x, y = base[f"longitude_{label}"], base[f"latitude_{label}"]
        valid = x.notna() & y.notna()
        distances, indexes = routable.query(np.column_stack(proj.transform(x[valid].to_numpy(), y[valid].to_numpy())))
        base[f"rattachement_{label}_m"] = np.nan
        base[f"rattachement_{label}_noeud"] = pd.Series(pd.NA, index=base.index, dtype="string")
        base.loc[valid, f"rattachement_{label}_m"] = distances
        base.loc[valid, f"rattachement_{label}_noeud"] = [reseau.nodes[i] for i in indexes]
    individual = base.statut_origine_douar.eq("ADMIS") & base.rattachement_douar_m.le(limite)
    communal = ~individual & base.rattachement_commune_m.le(limite)
    base["mode"] = np.select([individual, communal], ["DOUAR", "COMMUNE"], "NON_RATTACHE")
    base["origin_node_id"] = base.rattachement_douar_noeud.where(individual, base.rattachement_commune_noeud).where(individual | communal)
    base["ecart_origine_m"] = base.rattachement_douar_m.where(individual, base.rattachement_commune_m)
    for key in ["longitude", "latitude"]:
        base[key] = base[f"{key}_douar"].where(individual, base[f"{key}_commune"])
    base["motif"] = np.select([individual, communal], ["DOUAR_ADMIS", "POINT_COMMUNAL_UTM30N"],
                             "POINT_COMMUNAL_AU_DELA_DU_SEUIL")
    return base
