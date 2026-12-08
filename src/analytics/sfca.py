"""Accessibilité 2SFCA sur une offre unitaire et une demande explicite."""

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


def calculer_2sfca(demand, supply, pairs, threshold_s):
    rooted = demand[demand.origin_node_id.notna()]
    people = rooted.groupby("origin_node_id").population.sum()
    service_pairs = pairs.loc[pairs.temps_s.le(threshold_s) & pairs.origin_node_id.isin(people.index)]
    links = service_pairs.merge(supply[["id_etablissement","noeud_etab"]],left_on="destination_node_id",
                                right_on="noeud_etab",validate="many_to_many")
    links["population_noeud"] = links.origin_node_id.map(people)
    ratios = supply[["id_etablissement","noeud_etab"]].copy()
    ratios["demande"] = ratios.id_etablissement.map(links.groupby("id_etablissement").population_noeud.sum()).fillna(0)
    ratios["ratio"] = np.divide(1., ratios.demande, out=np.zeros(len(ratios)), where=ratios.demande.to_numpy() > 0)
    links = links.merge(ratios[["id_etablissement","ratio"]],on="id_etablissement",validate="many_to_one")
    result = demand[["id_population","code_commune","province","mode","origin_node_id","population"]].copy()
    score = links.groupby("origin_node_id").ratio.sum().reindex(people.index,fill_value=0)
    result["score"] = result.origin_node_id.map(score)
    result["score_10000"] = result.score*10000
    result["min_accessible_min"] = result.origin_node_id.map(links.groupby("origin_node_id").temps_s.min())/60
    result["statut"] = np.select([result.score.isna(), result.score.eq(0).fillna(False)],
                                ["NON_EVALUE","ZERO"],"POSITIF")
    return result, ratios


def courbe_lorenz(scores, population):
    data=pd.DataFrame({"score":scores,"population":population}).dropna().query("population > 0").sort_values("score")
    if data.empty:
        return np.array([0.,1.]), np.array([0.,np.nan]), np.nan
    weight=data.population.to_numpy()
    benefit=weight*data.score.to_numpy()
    rank=np.r_[0.,np.cumsum(weight)/weight.sum()]
    if benefit.sum() == 0:
        return rank,rank.copy(),0.
    share=np.r_[0.,np.cumsum(benefit)/benefit.sum()]
    return rank,share,float(max(0.,1-2*np.trapezoid(share,rank)))


def agreger_communes(score):
    rows=[]
    for keys,d in score.groupby(["code_commune","province"]):
        observed=d[d.score.notna()]
        p=int(d.population.sum())
        e=int(observed.population.sum())
        rows.append(dict(code_commune=keys[0],province=keys[1],P=p,E=e,U=p-e,
                         score_10000=float(np.average(observed.score_10000,weights=observed.population)) if e else np.nan))
    return pd.DataFrame(rows)


def quintiles(data):
    return (np.ceil(data.rank(method="average", pct=True)*5)-1).clip(0,4)+1


def corr(x,y):
    x,y=np.array(x,dtype=float),np.array(y,dtype=float)
    valid=np.isfinite(x)&np.isfinite(y)
    if valid.sum()<2 or len(np.unique(x[valid]))<2 or len(np.unique(y[valid]))<2:
        return None
    return float(spearmanr(x[valid],y[valid]).statistic)
