"""Rattacher les origines une fois pour l'ensemble des services."""

import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.demande import qualifier_origines
from src.analytics.export import context, write_json
from src.analytics.metriques import concordance, enregistrer
from src.analytics.od import lire_graphe


def main():
    cfg, paths, out = context(3)
    graph = lire_graphe(paths["graph"])
    trips = pd.read_csv(paths["routes"], dtype={key:str for key in ["code_douar", "code_commune", "code_commune_v5","noeud_origine"]})
    rgph = pd.read_parquet(out / "population_rgph.parquet")
    points = pd.read_csv(paths["municipal"], dtype={"code_commune": str})
    demand = qualifier_origines(trips, rgph, points, graph, cfg["snap_limit_m"])
    supply = pd.read_parquet(out / "offre_auditee.parquet")
    active = supply[supply.admis]
    a = set(active.noeud_etab)
    s = set(demand.origin_node_id.dropna())
    joined_admissions = active.groupby(["service","province_etab"]).admis.sum().rename("admis").reset_index()
    joined_admissions = joined_admissions.rename(columns={"province_etab":"province"})
    hist = trips[trips.minutes_reseau.isna()].copy()
    hist["motif"] = hist.motif_origine.str.rsplit(" | ",n=1).str[-1]
    rejets = hist.groupby(["service","motif"]).population.agg(douars="size", population="sum").reset_index()
    rejets["scenario"] = "historique"
    rejets_stables = demand[demand.origin_node_id.isna()].groupby("motif").population.agg(
        douars="size", population="sum").reset_index().assign(service=None, scenario="origine_stable")
    combined = pd.concat([rejets, rejets_stables], ignore_index=True)
    demand_path = out / "demande_stable.parquet"
    demand.to_parquet(demand_path,index=False)
    point_table = demand[["id_population","mode","longitude","latitude","ecart_origine_m"]].merge(
        supply[["id_etablissement","service","admis","longitude_etab","latitude_etab","ecart_etab_m"]], how="outer",
        left_index=True, right_index=True)
    source_points = out / "donnees_figure_origines_offre.csv"
    point_table.to_csv(source_points,index=False,encoding="utf-8-sig")
    active.to_parquet(out / "offre_admise.parquet",index=False)
    supply[~supply.admis].to_csv(out / "offre_rejetee.csv",index=False,encoding="utf-8-sig")
    reject_path = out / "journal_rejets_origines.csv"
    combined.to_csv(reject_path,index=False,encoding="utf-8-sig")
    count = joined_admissions
    provinces = sorted(demand.province.unique())
    province_path = out / "offre_admise_provinces.csv"
    count.to_csv(province_path,index=False,encoding="utf-8-sig")
    by_nodes = demand.dropna(subset=["origin_node_id"]).groupby("origin_node_id").population.agg(
        douars="size",population="sum").reset_index()
    nodes_path = out / "demande_par_noeud.csv"
    by_nodes.to_csv(nodes_path,index=False,encoding="utf-8-sig")
    controls = [concordance(label, data, ref) for label, data, ref in [
        ("Codes uniques en demande",demand.id_population.nunique(),3017), ("Population conservée",int(demand.population.sum()),1382463),
        ("IDs de nœud absents du graphe",len((a|s) - graph.index.keys()),0),
        ("Rejets de destination à plus de 1 km",int(supply.decision.eq("RATTACHEMENT_DESTINATION_SUP_1000_M").sum()),89),
        ("Points communaux liés",demand.code_commune.nunique(),129),
    ]]
    metrics = []
    for service, expected in zip(cfg["services"], [6,8,7,7,3]):
        data = active[active.service.eq(service)]
        controls.append(concordance(f"{service} · provinces avec offre",data.province_etab.nunique(),expected))
        historical_fallback = int(trips.loc[trips.service.eq(service),"methode_rattachement"]
                                    .eq("AUTRE_NOEUD_COMMUNAL_JOIGNABLE_1000_M").sum())
        controls.append(concordance(f"{service} · replis historiques",historical_fallback,4))
        for col, value, unit in [
            ("établissements partageant un nœud", int(data.noeud_etab.duplicated(keep=False).sum()), "établissements"),
            ("rattachement médian", float(data.ecart_etab_m.median()), "m"),
            ("rattachement p95", float(data.ecart_etab_m.quantile(.95)), "m"),
            ("rattachement maximum", float(data.ecart_etab_m.max()), "m"),
            ("taux ≤ 500 m", float(data.ecart_etab_m.le(500).mean()), "part"),
            ("taux ≤ 1 000 m", float(data.ecart_etab_m.le(1000).mean()), "part"),
        ]:
            metrics.append(dict(service=service, seuil_min=None,perimetre="offre admise",metrique=col,valeur=value,unite=unit))
    for mode, group in demand.groupby("mode"):
        pop = int(group.population.sum())
        for key,value,unit in [
            ("douars",len(group),"douars"), ("population",pop,"habitants"), ("part de P",pop/1382463,"part"),
            ("rattachement médian",float(group.ecart_origine_m.median()),"m"),
            ("rattachement p95",float(group.ecart_origine_m.quantile(.95)),"m"),
            ("rattachement maximum",float(group.ecart_origine_m.max()),"m"),
            ("taux ≤ 500 m",float(group.ecart_origine_m.le(500).mean()),"part"),
            ("taux ≤ 1 000 m",float(group.ecart_origine_m.le(1000).mean()),"part"),
        ]:
            metrics.append(dict(service=None, seuil_min=None, perimetre=mode, metrique=key,valeur=value,unite=unit))
    for row in combined.itertuples():
        for field, unit in [("douars","douars"),("population","habitants")]:
            metrics.append(dict(service=row.service if pd.notna(row.service) else None, seuil_min=None,
                                perimetre=row.scenario, metrique=f"{row.motif} · {field}",
                                valeur=int(getattr(row,field)), unite=unit))
    outline = gpd.read_file(paths["province_geo"]).to_crs(4326)
    scenario = "origine_stable_1000m"
    qualification = dict(
        scenario=scenario, politique=cfg["origin_policy"], rattachement_epsg=32630,
        limite_m=cfg["snap_limit_m"], interpretation="les points gris non rattachés représentent la commune",
        offre="unitaire · établissements par habitant", offre_frontaliere_externe="non documentée",
        repli_selon_service=0, controles_administratifs="identité RGPH et admissions individuelles fiables réutilisées")
    qualification_path = out / "qualification_origines_offre.json"
    if qualification_path.exists():
        if json.loads(qualification_path.read_text(encoding="utf-8")) != qualification:
            raise ValueError("Qualification précédente différente.")
    else:
        write_json(qualification_path, qualification)
    for stem,fig,source,legend in [
        ("F3.1_distances",figures.figure_rattachements(demand,supply,cfg["services"]),source_points,
         "Écarts géométriques en mètres, hors temps réseau."),
        ("F3.2_rejets",figures.figure_rejets(combined),reject_path,
         "Motifs d’absence d’estimation dans le scénario historique."),
        ("F3.3_origines_offre",figures.figure_points_demande(demand,supply,outline),source_points,
         "Les points sans rattachement représentent le point communal, lorsqu’il est disponible."),
        ("F3.4_offre_provinces",figures.figure_offre_province(count,provinces,cfg["services"]),province_path,
         "Les cinq vues restent séparées."),
        ("F3.5_noeuds_partages",figures.figure_noeuds_partages(by_nodes),nodes_path,
         "Fréquence des nœuds partagés par plusieurs douars."),
    ]:
        figures.sauvegarder(fig,out,stem,source,legend,cfg,scenario)
    enregistrer(out,cfg,3,"5.4",scenario,controls,metrics)
    print(demand.groupby("mode").population.agg(douars="size",population="sum").to_string())
    print(f"{len(by_nodes)} nœuds de demande ; {len(active)} admissions ; {len(controls)} contrôles.")

if __name__ == "__main__":
    main()
