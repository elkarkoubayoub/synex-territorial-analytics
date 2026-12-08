"""Construire la matrice communale, ajuster et comparer les typologies."""

import itertools
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Geod
from scipy.optimize import linear_sum_assignment
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score,silhouette_samples

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.export import context
from src.analytics.metriques import concordance,enregistrer
from src.analytics.od import lire_graphe
from src.analytics.typologie import fit_typologie,stabilite,vif


def construire_detour(trips,graph):
    x=trips.dropna(subset=["noeud_origine","noeud_etab","distance_reseau_km"]).copy()
    p=graph.coordinates[[graph.index[n] for n in x.noeud_origine]]
    q=graph.coordinates[[graph.index[n] for n in x.noeud_etab]]
    x["directe_km"]=Geod(ellps="WGS84").inv(p[:,0],p[:,1],q[:,0],q[:,1])[2]/1000
    x["detour"]=x.distance_reseau_km/x.directe_km.where(x.directe_km.ge(.1))
    x["detour_pondere"]=x.detour*x.population
    x["population_detour"]=x.population.where(x.detour.notna(),0)
    groups=x.groupby(["code_commune","service"])[["population_detour","detour_pondere"]].sum()
    groups["detour"]=groups.detour_pondere/groups.population_detour.where(groups.population_detour.gt(0))
    return x,groups.detour.unstack("service")


def main():
    cfg,paths,out=context(6)
    base=pd.read_csv(out/"indicateurs_communes_historiques.csv",dtype={"code_commune":str})
    sfca=pd.read_csv(out/"sfca_communes.csv",dtype={"code_commune":str})
    trips=pd.read_parquet(out/"trajets_historiques_par_douar.parquet")
    detail,detour=construire_detour(trips,lire_graphe(paths["graph"]))
    detail[["code_douar","code_commune","service","distance_reseau_km","directe_km","detour","population"]].to_parquet(
        out/"detour_geodesique.parquet",index=False)
    admin=base[["code_commune","province","commune_ar","P"]].drop_duplicates("code_commune").set_index("code_commune")
    scenarios=[("reference",30,.5,False,False),("avec_detour",30,.5,True,False),
               ("couverture_25",30,.25,False,False),("couverture_75",30,.75,False,False),
               ("seuil_45",45,.5,False,False),("imputation_secondaire",30,.5,True,True)]
    scenarios_result={}; validations=[]; grids=[]; stability=[]; edge_stats=[]
    for name,tau,coverage,with_detour,impute in scenarios:
        a=base[base.seuil_min.eq(tau)]
        s=sfca.query("scenario == 'stable' and seuil_min == @tau")
        wide=admin.copy()
        for f in ["moyenne_ponderee_min","E_sur_P","L_sur_E"]:
            wide=wide.join(a.pivot(index="code_commune",columns="service",values=f).add_prefix(f+"_"))
        wide=wide.join(s.pivot(index="code_commune",columns="service",values="score_10000").add_prefix("sfca_"))
        wide=wide.join(detour.add_prefix("detour_"))
        for col in list(wide.columns):
            if col not in admin.columns: wide["disponible_"+col]=wide[col].notna()
        raw_columns=["moyenne_ponderee_min_primaire","moyenne_ponderee_min_sante","sfca_primaire","sfca_sante","L_sur_E_sante"]
        if with_detour:
            raw_columns.extend(["detour_primaire","detour_sante"])
        sufficient=wide[["E_sur_P_primaire","E_sur_P_sante"]].min(axis=1).ge(coverage)
        filtered=wide.loc[sufficient,raw_columns].copy()
        for col in raw_columns:
            if impute and col.startswith("detour_"):
                filtered[col]=filtered[col].fillna(filtered[col].median())
        filtered=filtered.dropna()
        correlation=filtered.corr().abs()
        selected=[]
        for col in raw_columns:
            if filtered[col].nunique()>1 and all(correlation.loc[col,other]<.92 for other in selected):
                selected.append(col)
        matrix=filtered[selected]
        low,high=matrix.quantile(.01),matrix.quantile(.99)
        clipped=matrix.clip(low,high,axis=1)
        counts=matrix.ne(clipped).sum()
        best,scaler,model,measures,models=fit_typologie(clipped,cfg["n_init"],cfg["random_state"])
        chosen=measures.assign(scenario=name, retenu=measures.k.eq(best), variables="|".join(selected), communes=len(matrix))
        grids.append(chosen)
        transformed=scaler.transform(clipped)
        stable=stabilite(transformed,model.labels_,best,cfg["n_init"],cfg["random_state"]).assign(scenario=name)
        stability.append(stable)
        for variable,value in vif(matrix).items():
            edge_stats.append(dict(scenario=name,variable=variable,VIF=value,extremes=int(counts[variable]),
                                   part_extremes=float(counts[variable]/len(matrix))))
        wide["classe"]=pd.Series(pd.NA,index=wide.index,dtype="Int64")
        wide.loc[matrix.index,"classe"]=model.labels_+1
        wide["statut"]=np.select([wide.classe.notna(),~sufficient],
                                 ["CLASSEE","COUVERTURE_INSUFFISANTE"],"VARIABLES_MANQUANTES")
        wide["scenario"]=name
        validations.append(wide.reset_index())
        scenarios_result[name]=(wide, matrix, transformed, model, scaler, best, selected)
    grid=pd.concat(grids,ignore_index=True)
    samples=pd.concat(stability,ignore_index=True)
    status=pd.concat(validations,ignore_index=True)
    ari=[]
    for one,two in itertools.product(scenarios_result,repeat=2):
        a=scenarios_result[one][0].classe.dropna()
        b=scenarios_result[two][0].classe.dropna()
        intersection=a.index.intersection(b.index)
        crossing=pd.crosstab(a.loc[intersection],b.loc[intersection])
        left,right=linear_sum_assignment(crossing.to_numpy(),maximize=True)
        matched=int(crossing.to_numpy()[left,right].sum())
        ari.append(dict(scenario_a=one,scenario_b=two,n_communes=len(intersection),
                        ari=adjusted_rand_score(a.loc[intersection],b.loc[intersection]),
                        part_classe_modifiee=1-matched/len(intersection)))
    ari=pd.DataFrame(ari)
    ref,matrix,scaled,model,scaler,best,features=scenarios_result["reference"]
    centers=pd.DataFrame(scaler.inverse_transform(model.cluster_centers_),columns=features)
    centers["classe"]=range(1,best+1)
    sizes=ref.dropna(subset=["classe"]).groupby("classe").P.agg(communes="size",population="sum")
    centers=centers.merge(sizes,left_on="classe",right_index=True)
    class_silhouette=pd.DataFrame({"code_commune":matrix.index,"classe":model.labels_+1,
                                   "silhouette":silhouette_samples(scaled,model.labels_)})
    projection=PCA(n_components=2).fit(scaled)
    proj=pd.DataFrame(projection.transform(scaled),columns=["axe_1","axe_2"]).assign(classe=model.labels_+1)
    population=ref.assign(profil=ref.classe.astype(str).where(ref.classe.notna(),"Non classée")).groupby(
        ["province","profil"]).P.sum().unstack(fill_value=0)
    geo=gpd.read_file(out/"indicateurs_communes_30min.geojson")[["code_commune","geometry"]].drop_duplicates("code_commune")
    geo=geo.merge(ref[["classe","statut"]].reset_index(),on="code_commune",validate="one_to_one")
    geo.to_file(out/"typologie_carte.geojson",driver="GeoJSON",engine="pyogrio")
    outputs={"typologie_communes.csv":ref.reset_index(),"typologie_variantes.csv":status,
             "typologie_k.csv":grid,"typologie_stabilite.csv":samples,"typologie_ari.csv":ari,
             "typologie_vif_extremes.csv":pd.DataFrame(edge_stats),"typologie_profils.csv":centers,
             "typologie_population.csv":population.reset_index(),"typologie_silhouette.csv":class_silhouette,
             "typologie_acp.csv":proj,"typologie_correlation.csv":matrix.corr().reset_index(),
             "typologie_standardisation.csv":pd.DataFrame(scaled,columns=features).assign(code_commune=matrix.index)}
    for name,data in outputs.items(): data.to_csv(out/name,index=False,encoding="utf-8-sig")
    provinces=gpd.read_file(paths["province_geo"]).to_crs(4326)
    figs=figures.figures_typologie(grid,best,class_silhouette,proj,projection.explained_variance_ratio_,
                                 model,centers,features,geo,provinces,ari,matrix,scaled,population,detail)
    for stem,fig,src,caption in figs:
        figures.sauvegarder(fig,out,stem,out/src,caption,cfg,"kmeans_communes")
    controls=[concordance("Communes dans le référentiel",len(ref),129),
              concordance("Données classées incomplètes",int(matrix.isna().sum().sum()),0),
              concordance("Générations bootstrap",len(samples),30*len(scenarios)),
              concordance("Communes avec statut",int(ref.statut.notna().sum()),129)]
    observations=[]
    def note(name,val,label="référence",unit="nombre"):
        observations.append(dict(service=None,seuil_min=30,perimetre=label,metrique=name,valeur=float(val),unite=unit))
    note("K retenu",best)
    note("Communes classées",int(ref.classe.notna().sum()))
    note("Communes non classées",int(ref.classe.isna().sum()))
    note("Population non classée",int(ref.loc[ref.classe.isna(),"P"].sum()),unit="habitants")
    for row in grid.itertuples():
        for f in ("inertie","silhouette","davies_bouldin","calinski_harabasz","min_classe"):
            note(f,getattr(row,f),f"{row.scenario} · k={row.k}")
    for name,d in samples.groupby("scenario"):
        for key in ("ari_graine","ari_bootstrap_80pct"):
            note(key+" · moyenne",d[key].mean(),name)
            note(key+" · écart-type",d[key].std(),name)
    for row in ari.itertuples():
        for key in ("ari","part_classe_modifiee"):
            note(key,getattr(row,key),row.scenario_a+" × "+row.scenario_b)
    for s in ("primaire","sante"):
        xx=detail[detail.service.eq(s)]
        note("détour · médiane",xx.detour.median(),s,"ratio")
        note("détour · directs < 100 m",xx.directe_km.lt(.1).sum(),s,"douars")
    enregistrer(out,cfg,6,"5.5","kmeans_communes",controls,observations)
    print(f"k={best}; communes classées={ref.classe.notna().sum()} ; variables={features}",flush=True)
    print(centers.to_string(index=False))

if __name__=="__main__":
    main()
