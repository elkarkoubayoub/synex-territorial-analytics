"""Exécuter 2SFCA, contrôles de conservation et variantes."""

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.export import context
from src.analytics.metriques import concordance,enregistrer
from src.analytics.od import lire_graphe,matrice_creuse
from src.analytics.sfca import agreger_communes,calculer_2sfca,corr,courbe_lorenz,quintiles


def main():
    cfg, paths, out = context(5)
    demand=pd.read_parquet(out/"demande_stable.parquet")
    supply=pd.read_parquet(out/"offre_admise.parquet")
    pairs=pd.read_parquet(out/"od_demande_etablissements.parquet")
    minima=pd.read_parquet(out/"od_comparaison_minima.parquet").set_index(["service","id_population"]).stable_sans_limite_min
    province=gpd.read_file(paths["province_geo"]).to_crs(4326)
    edge=province.to_crs(32630).geometry.union_all().boundary
    points=gpd.GeoSeries(gpd.points_from_xy(supply.longitude_etab,supply.latitude_etab),index=supply.index,crs=4326)
    internal=supply[points.to_crs(32630).distance(edge).ge(5000)]
    municipal=demand.copy()
    municipal["origin_node_id"]=municipal.rattachement_commune_noeud.where(municipal.rattachement_commune_m.le(1000))
    municipal["mode"]=np.where(municipal.origin_node_id.notna(),"COMMUNE","NON_RATTACHE")
    graph=lire_graphe(paths["graph"])
    od_municipal=matrice_creuse(graph,sorted(municipal.origin_node_id.dropna().unique()),
                              sorted(supply.noeud_etab.unique()),cfg["od_batch_size"],cfg["od_limit_s"])
    od_municipal.to_parquet(out/"od_variante_communes.parquet",index=False)
    variants=[("stable",demand,supply,pairs,1.0,tau) for tau in cfg["thresholds_min"]]
    variants.extend([
        ("communal",municipal,supply,od_municipal,1.0,30),
        ("offre_hors_bande_5km",demand,internal,pairs,1.0,30),
        ("vitesse_plus_20pct",demand,supply,pairs,1.2,30),
        ("vitesse_moins_20pct",demand,supply,pairs,.8,30),
    ])
    individuals,communes,ratios,lorenz,summary=[],[],[],[],[]
    controls, observations=[],[]
    for variant, origins, facilities, od, speed, tau in variants:
        for service in cfg["services"]:
            offer=facilities[facilities.service.eq(service)]
            x,r=calculer_2sfca(origins,offer,od,tau*60*speed)
            x["min_stable_min"]=x.id_population.map(minima.loc[service]) if variant=="stable" else np.nan
            c=agreger_communes(x)
            for table in (x,r,c):
                table["scenario"]=variant
                table["service"]=service
                table["seuil_min"]=tau
            individuals.append(x)
            communes.append(c)
            ratios.append(r)
            weighted=float((x.score*x.population).sum())
            positive=int(r.demande.gt(0).sum())
            error=abs(weighted-positive)/max(positive,1)
            controls.append(concordance(f"{variant} · {service} · {tau} min · conservation relative",error,0,1e-9))
            evaluated=x[x.score.notna()]
            p,e=int(x.population.sum()),int(evaluated.population.sum())
            rank,share,gini=courbe_lorenz(x.score,x.population)
            if variant=="stable" and tau==30:
                lorenz.extend(dict(service=service,part_pop=a,part_acces=b) for a,b in zip(rank,share))
            score=evaluated.score
            quant=score.quantile([.1,.25,.5,.75,.9]).to_dict()
            summary.append(dict(scenario=variant,service=service,seuil_min=tau,offre_positive=positive,
                                erreur_relative=error,offre_zero=int(r.demande.eq(0).sum()),
                                offre_admise=len(r),P=p,E=e,U=p-e,moyenne_10000=weighted/e*10000 if e else None,
                                p25_10000=quant[.25]*10000,mediane_10000=quant[.5]*10000,
                                p75_10000=quant[.75]*10000,max_10000=score.max()*10000,
                                p90_sur_p10=quant[.9]/quant[.1] if quant[.1]>0 else None,
                                part_origines_zero=float(x.score.eq(0).mean()),
                                part_origines_manquantes=float(x.score.isna().mean()),part_demande_exclue=(p-e)/p,
                                gini=gini,spearman_temps=corr(x.score,x.min_stable_min)))
    scored=pd.concat(individuals,ignore_index=True)
    comm=pd.concat(communes,ignore_index=True)
    ratio=pd.concat(ratios,ignore_index=True)
    stats=pd.DataFrame(summary)
    sensitivity=[]
    baseline=comm.query("scenario == 'stable' and seuil_min == 30")
    for (variant,tau,service),group in comm.groupby(["scenario","seuil_min","service"]):
        ref=baseline[baseline.service.eq(service)]
        two=ref[["code_commune","score_10000"]].merge(group[["code_commune","score_10000"]],on="code_commune",suffixes=("_base","_variant")).dropna()
        changed=quintiles(two.score_10000_base).ne(quintiles(two.score_10000_variant))
        sensitivity.append(dict(scenario=variant,seuil_min=tau,service=service,communes_comparees=len(two),
                                spearman=corr(two.score_10000_base,two.score_10000_variant),
                                part_quintile_change=float(changed.mean()) if len(two) else None))
    sensitivity=pd.DataFrame(sensitivity)
    outputs={
        "sfca_scores.parquet":scored,"sfca_communes.csv":comm,"sfca_ratios.parquet":ratio,
        "sfca_mesures.csv":stats,"sfca_lorenz.csv":pd.DataFrame(lorenz),"sfca_sensibilite.csv":sensitivity}
    for name,tab in outputs.items():
        if name.endswith(".parquet"): tab.to_parquet(out/name,index=False)
        else: tab.to_csv(out/name,index=False,encoding="utf-8-sig")
    for source in (stats,sensitivity):
        for row in source.to_dict("records"):
            dimensions={key:row.pop(key) for key in ("scenario","service","seuil_min")}
            for key,val in row.items():
                if val is not None and pd.notna(val):
                    unit="établissements pour 10 000 habitants" if key.endswith("10000") else ("habitants" if key in ("P","E","U") else "nombre ou part")
                    observations.append(dict(**dimensions,perimetre="TTAH · population évaluable par variante",metrique=key,valeur=float(val),unite=unit))
    geo=gpd.read_file(out/"indicateurs_communes_30min.geojson")[["code_commune","geometry"]].drop_duplicates("code_commune")
    map_baseline=geo.merge(baseline,on="code_commune")
    v=comm.query("scenario == 'communal' and seuil_min == 30")
    changes=baseline[["code_commune","service","score_10000"]].merge(v[["code_commune","service","score_10000"]],
            on=["code_commune","service"],suffixes=("_base","_variante"))
    changes["change"]=np.nan
    for _, group in changes.groupby("service"):
        known=group.dropna(subset=["score_10000_base","score_10000_variante"])
        changes.loc[known.index,"change"]=quintiles(known.score_10000_base).ne(quintiles(known.score_10000_variante)).astype(float)
    map_changes=geo.merge(changes,on="code_commune")
    map_baseline.to_file(out/"sfca_carte_30min.geojson",driver="GeoJSON",engine="pyogrio")
    map_changes.to_file(out/"sfca_carte_quintiles.geojson",driver="GeoJSON",engine="pyogrio")
    figs=[
        ("F5.1_score_carte",figures.figure_carte(map_baseline,cfg["services"],"score_10000",
         "F5.1 — Accessibilité 2SFCA à 30 minutes", "Établissements pour 10 000 hab.",max(1,baseline.score_10000.max()),province),
         "sfca_carte_30min.geojson","Cartes du scénario stable avec offre unitaire."),
        ("F5.2_scores_seuils",figures.figure_sfca_boxes(scored,cfg["services"],cfg["thresholds_min"]),
         "sfca_scores.parquet","Distribution des scores sur les douars évaluables."),
        ("F5.3_lorenz",figures.figure_sfca_lorenz(outputs["sfca_lorenz.csv"],stats,cfg["services"]),
         "sfca_lorenz.csv","Concentration de l’accessibilité pondérée par la population."),
        ("F5.4_score_temps",figures.figure_sfca_relation(scored),
         "sfca_scores.parquet","Temps minimal et score 2SFCA pour la santé OSM."),
        ("F5.5_sensibilite",figures.figure_sfca_sensitivity(sensitivity,cfg["services"]),
         "sfca_sensibilite.csv","Corrélation de rang entre la référence stable à 30 minutes et les variantes."),
        ("F5.6_conservation",figures.figure_sfca_conservation(stats,cfg["services"]),
         "sfca_mesures.csv","Résidu relatif de conservation de l’offre."),
        ("F5.7_quintiles",figures.figure_carte(map_changes,cfg["services"],"change",
         "F5.7 — Changement de quintile selon l’origine", "0 = stable · 1 = changement",1,province),
         "sfca_carte_quintiles.geojson","Comparaison des origines stables et purement communales à 30 minutes."),
    ]
    for stem,fig,src,legend in figs:
        figures.sauvegarder(fig,out,stem,out/src,legend,cfg,"2sfca_offre_unitaire")
    enregistrer(out,cfg,5,"5.3","2sfca_offre_unitaire",controls,observations)
    print(stats.query("scenario == 'stable' and seuil_min == 30")[["service","E","U","offre_positive","gini","erreur_relative"]].to_string(index=False))


if __name__=="__main__":
    main()
