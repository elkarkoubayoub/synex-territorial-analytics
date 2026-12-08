"""Indicateurs aux trois échelles et rejeu du scénario historique."""

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.demande import demographie
from src.analytics.export import context
from src.analytics.indicateurs import agreger, couche_communes
from src.analytics.metriques import concordance, enregistrer
from src.analytics.od import lire_graphe, verifier_minima


def main():
    cfg, paths, out = context(2)
    services = cfg["services"]
    _, trips, _ = demographie(paths["rgph"], paths["population"], paths["routes"], services)
    supply = pd.read_parquet(out / "offre_auditee.parquet")
    graph = lire_graphe(paths["graph"])
    replay = verifier_minima(graph, trips, supply)
    replay.to_parquet(out / "rejeu_minima_historiques.parquet", index=False)
    canonical = trips[["code_douar", "code_commune", "province", "commune_ar", "service", "mode", "population",
                       "minutes_reseau", "distance_reseau_km", "noeud_origine", "noeud_etab", "motif_origine"]]
    trips_path = out / "trajets_historiques_par_douar.parquet"
    canonical.to_parquet(trips_path, index=False)
    a, b, step = cfg["sensitivity_grid_min"]
    thresholds = list(range(a, b + 1, step))
    communal = agreger(trips, ["code_commune", "commune_ar", "province", "service"], thresholds)
    communal["temps_communal_strict_min"] = np.nan
    communal["statut_temps_communal_strict"] = "NON_DISPONIBLE_DANS_LE_SCENARIO_HISTORIQUE"
    provincial = agreger(trips, ["province", "service"], thresholds)
    regional = agreger(trips, ["service"], thresholds)
    summaries = {}
    for name, tab in [("communes", communal), ("provinces", provincial), ("region", regional)]:
        summaries[name] = out / f"indicateurs_{name}_historiques.csv"
        tab.to_csv(summaries[name], index=False, encoding="utf-8-sig")
    zero = communal.query("E == 0 and seuil_min == 30")
    zero[["code_commune","province","commune_ar","service","P","U"]].to_csv(
        out / "communes_sans_estimation.csv", index=False, encoding="utf-8-sig")
    geo, missing = couche_communes(communal, paths["commune_geo"], paths["commune_map"])
    missing.to_csv(out / "communes_sans_polygone.csv", index=False, encoding="utf-8-sig")
    mapped = geo.drop(columns="P").merge(communal.query("seuil_min == 30"),
                                        on=["code_commune","commune_ar","province"], validate="one_to_many")
    mapped["couverture_pct"] = 100 * mapped.E_sur_P
    mapped["part_eloignee_pct"] = 100 * mapped.L_sur_E
    map_path = out / "indicateurs_communes_30min.geojson"
    mapped.to_file(map_path, driver="GeoJSON", engine="pyogrio")
    tol = 1e-9
    controls = [concordance(label, data, ref) for label, data, ref in [
        ("Nombre de nœuds", len(graph.nodes), 60688), ("Nombre d’arcs", graph.arc_count, 163027),
        ("Couples orientés", graph.matrix.nnz, 161965),
        ("Minima individuels reproduits", int(replay.ecart_min.abs().lt(tol).sum()), 7817),
        ("Communes sans polygone", len(missing), 21), ("Population sans polygone", int(missing.P.sum()), 172066),
    ]]
    controls.append(concordance("Écart maximal en minutes", float(replay.ecart_min.abs().max()), 0, tol))
    ref = [(784007, 97, [285399,153759,101404,69253]), (784007,70,[306666,102186,42605,0]),
           (783814,20,[336933,147343,92456,61195]), (783814,0,[576386,330458,206504,129502]),
           (783814,0,[746051,633166,545815,458280])]
    obs = []
    for service, (expected_e, times0, counts) in zip(services, ref):
        base = regional[regional.service.eq(service)].set_index("seuil_min")
        local = communal.query("service == @service and seuil_min == 30")
        for label, data, expected in [
            ("E", base.loc[30,"E"], expected_e), ("Zéros", base.loc[30,"n_temps_nuls"], times0),
            ("Communes estimées", local.E.gt(0).sum(), 100),
            ("Communes à 50 % ou plus", local.E_sur_P.ge(.5).sum(), 64),
            ("Communes à 100 %", local.E_sur_P.eq(1).sum(), 62),
        ]:
            controls.append(concordance(f"{service} · {label}", int(data), expected))
        for tau, n in zip(cfg["thresholds_min"], counts):
            controls.append(concordance(f"{service} · L à {tau} min", int(base.loc[tau,"L"]), n))
        for tau, row in base.iterrows():
            for field, unit, denominator in [
                ("P","habitants","P"), ("E","habitants","P"), ("U","habitants","P"), ("L","habitants","E"),
                ("L_sur_E","part","E"), ("E_sur_P","part","P"), ("L_sur_P","part","P"), ("L_U_sur_P","part","P"),
                ("moyenne_ponderee_min","min","E"), ("p25_min","min","douars estimés"),
                ("mediane_min","min","douars estimés"), ("p75_min","min","douars estimés"),
                ("p95_min","min","douars estimés"),
            ]:
                obs.append(dict(service=service, seuil_min=tau, perimetre="TTAH · " + denominator,
                                metrique=field, valeur=float(row[field]), unite=unit))
        for coverage in (.5, 1.):
            subset = local[local.E_sur_P.ge(coverage)]
            obs.append(dict(service=service, seuil_min=None, perimetre=f"Communes E/P ≥ {coverage:.0%}",
                            metrique="population des communes", valeur=int(subset.P.sum()), unite="habitants"))
    province_geo = gpd.read_file(paths["province_geo"]).to_crs(4326)
    scenario = "historique_fiable"
    figureset = [
        ("F2.1_couverture_cumulee", figures.figure_cumul(regional, services), summaries["region"],
         "Parts desservies estimées et bornes rapportées à la population RGPH."),
        ("F2.2_statuts_30min", figures.figure_statuts(regional, services), summaries["region"],
         "Population desservie, éloignée et sans estimation à 30 minutes."),
        ("F2.3_bornes_eloignement", figures.figure_bornes(regional, services, cfg["thresholds_min"]), summaries["region"],
         "Intervalles par service et seuil, exprimés en pourcentage de P."),
        ("F2.4_temps_communal", figures.figure_carte(mapped, services, "moyenne_ponderee_min",
          "F2.4 — Temps moyen pondéré au sein des communes", "Minutes · population estimée", 250, province_geo),
         map_path, "Moyenne du trajet hybride, pondérée sur les habitants estimés."),
        ("F2.5_couverture_commune", figures.figure_carte(mapped, services, "couverture_pct",
          "F2.5 — Couverture des estimations communales", "Population estimée E/P (%)", 100, province_geo),
         map_path, "Part de la population disposant d’un temps estimé."),
        ("F2.6_distribution_province", figures.figure_boites(trips, services), trips_path,
         "Distribution des trajets calculés par province et service."),
        ("F2.7_population_eloignee", figures.figure_carte(mapped, services, "part_eloignee_pct",
          "F2.7 — Population estimée à plus de 30 minutes", "Population éloignée L/E (%)", 100, province_geo),
         map_path, "Part éloignée parmi les habitants dont le trajet est estimé."),
    ]
    for stem, fig, source, legend in figureset:
        figures.sauvegarder(fig, out, stem, source, legend, cfg, scenario)
    enregistrer(out, cfg, 2, "5.1–5.2", scenario, controls, obs)
    print(regional.query("seuil_min == 30")[["service","P","E","U","L","moyenne_ponderee_min"]].to_string(index=False))
    print(f"Contrôle : {len(controls)} mesures de concordance OK.")


if __name__ == "__main__":
    main()
