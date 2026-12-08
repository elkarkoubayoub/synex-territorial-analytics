"""Scénarios de couverture régionale, équité et sensibilités."""

import itertools
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.export import context
from src.analytics.metriques import concordance,enregistrer
from src.analytics.mclp import optimiser
from src.analytics.od import lire_graphe,matrice_creuse
from src.analytics.sfca import courbe_lorenz


def main():
    cfg,paths,out=context(7)
    dem=pd.read_parquet(out/"demande_stable.parquet")
    od=pd.read_parquet(out/"od_demande_etablissements.parquet")
    supply=pd.read_parquet(out/"offre_admise.parquet")
    province_geo=gpd.read_file(paths["province_geo"]).to_crs(4326)
    possible=dem.drop_duplicates("code_commune")[["code_commune","province","longitude_commune","latitude_commune",
                    "rattachement_commune_noeud","rattachement_commune_m"]].rename(columns={
                    "code_commune":"site_id","rattachement_commune_noeud":"destination_node_id",
                    "rattachement_commune_m":"rattachement_m","longitude_commune":"lon","latitude_commune":"lat"})
    possible=possible.sort_values(["rattachement_m","site_id"])
    possible["admissible_analytique"]=possible.rattachement_m.le(1000)&~possible.destination_node_id.duplicated()
    possible["admissibilite_implantation"]="NON_INSTRUITE"
    snaps=[int(possible.rattachement_m.le(m).sum()) for m in (500,1000,2000)]
    candidates=possible[possible.admissible_analytique].reset_index(drop=True)
    geom=gpd.GeoDataFrame(possible,geometry=gpd.points_from_xy(possible.lon,possible.lat),crs=4326)
    geom.to_file(out/"mclp_candidats.geojson",driver="GeoJSON",engine="pyogrio")
    possible.to_csv(out/"mclp_candidats.csv",index=False,encoding="utf-8-sig")
    rooted=dem.dropna(subset=["origin_node_id"])
    request=rooted.groupby(["origin_node_id","province"]).population.sum().rename("population").reset_index()
    weights=request.population.to_numpy()
    provinces=request.province.to_numpy()
    regional_dem=int(weights.sum())
    totals=dem.groupby("province").population.sum()
    nodes=sorted(request.origin_node_id.unique())
    site_nodes=candidates.destination_node_id.tolist()
    graph=lire_graphe(paths["graph"])
    pair_sites=matrice_creuse(graph,nodes,site_nodes,cfg["od_batch_size"],cfg["od_limit_s"])
    pair_sites.to_parquet(out/"mclp_od_candidats.parquet",index=False)
    lookup=pair_sites.pivot(index="origin_node_id",columns="destination_node_id",values="temps_s")
    times=lookup.reindex(index=request.origin_node_id,columns=site_nodes).to_numpy()
    records=[]; local=[]; selected=[]; maps=[]
    services=cfg["services"]
    threshold_config=cfg["thresholds_min"]
    for service in services:
        print(f"Optimisation : {service}", flush=True)
        facilities=supply[supply.service.eq(service)]
        active_far=gpd.GeoSeries(gpd.points_from_xy(facilities.longitude_etab,facilities.latitude_etab),crs=4326).to_crs(32630)
        edge=province_geo.to_crs(32630).geometry.union_all().boundary
        families=[("standard",threshold,1.,-1,False) for threshold in threshold_config]
        families.extend([("raccordement_500m",30,1.,500,False),("vitesse_plus_20pct",30,1.2,-1,False),
                         ("vitesse_moins_20pct",30,.8,-1,False),("offre_hors_bande_5km",30,1.,-1,True)])
        for variant,tau,factor,snap,interior in families:
            targets=facilities.loc[active_far.distance(edge).ge(5000).to_numpy()] if interior else facilities
            active=od[od.destination_node_id.isin(targets.noeud_etab)&od.temps_s.le(tau*factor*60)]
            base=request.origin_node_id.isin(active.origin_node_id).to_numpy()
            viable=np.flatnonzero(candidates.rattachement_m.le(snap).to_numpy()) if snap>0 else np.arange(len(candidates))
            binary=times[:,viable]<=tau*factor*60
            grid=cfg["site_counts"] if variant=="standard" else [3]
            for p in grid:
                objectives=["regional","maximin"] if variant=="standard" else ["regional"]
                if variant=="standard" and p==3 and tau==30: objectives.append("plancher")
                fair_target=None
                prior_min=None
                for objective in objectives:
                    floor=None
                    if objective=="plancher": floor=(fair_target+prior_min)/2
                    try:
                        solution=optimiser(binary,weights,base,provinces,p,p,objective,floor=floor)
                    except (ValueError, AssertionError) as error:
                        raise RuntimeError(f"{service}, {variant}, {tau} min, p={p}, {objective}: {error}") from error
                    if objective=="maximin": fair_target=solution["minimum"]
                    if objective=="regional": prior_min=solution["minimum"]
                    sites=candidates.iloc[viable[solution["selected"]]]
                    identifier=f"{service}__{variant}__{tau:02}__{p:02}__{objective}"
                    after=solution["covered"]
                    # Recalcul indépendant directement sur les paires et les douars.
                    selected_pairs=pair_sites[pair_sites.destination_node_id.isin(sites.destination_node_id)&
                                              pair_sites.temps_s.le(tau*factor*60)]
                    covered_old=rooted.origin_node_id.isin(active.origin_node_id)
                    covered_new=rooted.origin_node_id.isin(selected_pairs.origin_node_id)
                    check=int(rooted.loc[covered_new&~covered_old,"population"].sum())
                    prov_rates=[]
                    for pn,total in totals.items():
                        keep=provinces==pn
                        e=int(weights[keep].sum())
                        old=int(weights[keep&base].sum())
                        new=int(weights[keep&after].sum())
                        prov_rates.append(new/e if e else np.nan)
                        local.append(dict(id_scenario=identifier,province=pn,E=e,P=int(total),U=int(total-e),
                                          avant=old,apres=new,gain_net=new-old,hors_seuil=e-new,
                                          taux_avant=old/e if e else None,taux_apres=new/e if e else None))
                    covered0=int(weights[base].sum())
                    covered1=int(weights[after].sum())
                    _,_,gini=courbe_lorenz(prov_rates,np.ones(len(prov_rates)))
                    record=dict(id_scenario=identifier,service=service,variante=variant,seuil_min=tau,p=p,
                                budget_unites_sites=p,objectif=objective,plancher= floor,population_rgph=int(dem.population.sum()),
                                E=regional_dem,U=int(dem.population.sum()-regional_dem),avant=covered0,apres=covered1,
                                taux_avant=covered0/regional_dem,taux_apres=covered1/regional_dem,hors_seuil=regional_dem-covered1,
                                gain_net=solution["actual_net"],gain_par_site=solution["actual_net"]/p,
                                province_min=solution["minimum"],province_max=solution["maximum"],
                                ecart_max_min=solution["maximum"]-solution["minimum"],gini_provinces=gini,
                                gap=solution["gap"],gap_gain=solution["gap_gain"],gap_equite=solution["gap_equite"],solve_seconds=solution["runtime"],statut_solveur=solution["status"],
                                sites_comptes=len(sites),ecart_controle=check-solution["actual_net"],faisable=True)
                    records.append(record)
                    for row in sites.itertuples():
                        selected.append(dict(id_scenario=identifier,site_id=row.site_id,province=row.province,lon=row.lon,lat=row.lat))
                    if service=="sante" and variant=="standard" and tau==30 and p==3 and objective=="regional":
                        distinct=rooted.groupby("origin_node_id").agg(longitude=("longitude","first"),latitude=("latitude","first"),
                                                                    population=("population","sum")).reset_index()
                        distinct["etat"]=np.select([distinct.origin_node_id.isin(active.origin_node_id),
                                                   distinct.origin_node_id.isin(selected_pairs.origin_node_id)],
                                                   ["Déjà couverts","Nouvellement couverts"],"Hors seuil")
                        maps.append(distinct)
    result=pd.DataFrame(records)
    result["gain_marginal_par_site_additionnel"]=np.nan
    for _,g in result.groupby(["service","variante","seuil_min","objectif"]):
        s=g.sort_values("p")
        result.loc[s.index,"gain_marginal_par_site_additionnel"]=s.gain_net.diff().fillna(s.gain_net)/s.p.diff().fillna(s.p)
    costs=result.query("variante == 'standard'").pivot(index=["service","seuil_min","p"],columns="objectif",values="gain_net").reset_index()
    costs["cout_equite"]=costs.regional-costs.maximin
    costs["cout_equite_pct"]=np.divide(costs.cout_equite.to_numpy(),costs.regional.to_numpy(),out=np.zeros(len(costs)),where=costs.regional.ne(0).to_numpy())
    sites=pd.DataFrame(selected)
    by_province=pd.DataFrame(local)
    frequency=sites.groupby(["site_id","province"]).size().rename("frequence").reset_index()
    comparisons=[]
    for _,g in result.groupby("service"):
        subset=sites[sites.id_scenario.isin(g.id_scenario)]
        chosen=subset.groupby("id_scenario").site_id.agg(set)
        for (a,x),(b,y) in itertools.combinations(chosen.items(),2):
            comparisons.append(dict(scenario_a=a,scenario_b=b,jaccard=len(x&y)/len(x|y)))
    tables={"scenarios_mclp.csv":result,"mclp_sites_selectionnes.csv":sites,"mclp_provinces.csv":by_province,
            "mclp_cout_equite.csv":costs,"mclp_frequences.csv":frequency,"mclp_jaccard.csv":pd.DataFrame(comparisons),
            "mclp_bassins_sante.csv":maps[0]}
    for n,data in tables.items(): data.to_csv(out/n,index=False,encoding="utf-8-sig")
    layer=sites.merge(result[["id_scenario","service","seuil_min","p","objectif","variante"]],on="id_scenario",validate="many_to_one")
    gpd.GeoDataFrame(layer,geometry=gpd.points_from_xy(layer.lon,layer.lat),crs=4326).to_file(
        out/"mclp_sites_selectionnes.geojson",driver="GeoJSON",engine="pyogrio")
    for stem,fig,src,caption in figures.figures_mclp(result,by_province,sites,maps[0],frequency,province_geo):
        figures.sauvegarder(fig,out,stem,out/src,caption,cfg,"mclp_budget_en_sites")
    controls=[concordance(f"Candidats à {dist} m",n,expected) for dist,n,expected in zip(
        [500,1000,2000],snaps,[24,62,101])]
    controls.extend([concordance("Écart du recalcul indépendant des gains",int(result.ecart_controle.abs().max()),0),
                 concordance("Scénarios avec budget dépassé",int(result.sites_comptes.gt(result.budget_unites_sites).sum()),0),
                 concordance("Scénarios avec cardinalité différente de p",int(result.sites_comptes.ne(result.p).sum()),0),
                 concordance("Solutions avec écart d’optimalité non documenté",int(result.gap.isna().sum()),0),
                 concordance("Coûts de l’équité négatifs",int(costs.cout_equite.lt(0).sum()),0)])
    obs=[]
    for row in result.itertuples():
        for f in ("E","U","avant","apres","gain_net","gain_par_site","gain_marginal_par_site_additionnel",
                  "hors_seuil","province_min","province_max","ecart_max_min","gini_provinces","gap","solve_seconds"):
            obs.append(dict(service=row.service,seuil_min=row.seuil_min,perimetre=row.id_scenario,metrique=f,
                            valeur=float(getattr(row,f)),unite="habitants, part ou secondes"))
    enregistrer(out,cfg,7,"5.6","mclp_budget_en_sites",controls,obs)
    print(f"{len(result)} scénarios · {len(candidates)} candidats",flush=True)
    print(result.query("variante=='standard' and seuil_min==30 and p==3")[["service","objectif","avant","apres","gain_net","province_min"]].to_string(index=False))

if __name__=="__main__":
    main()
