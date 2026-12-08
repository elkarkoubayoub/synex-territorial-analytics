"""Calcul et vérification technique de la matrice OD, puis contrôle de l'audit."""

import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
import psutil

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.export import context, sha256, write_json
from src.analytics.metriques import concordance, enregistrer
from src.analytics.od import controle_direct, lire_graphe, matrice_creuse, minima_stables


def main():
    cfg, paths, out = context(4)
    scenario = "origine_stable_1000m"
    limit = cfg["od_limit_s"]
    demand_path = out / "demande_stable.parquet"
    supply_path = out / "offre_admise.parquet"
    demand = pd.read_parquet(demand_path)
    supply = pd.read_parquet(supply_path)
    history = pd.read_parquet(out / "trajets_historiques_par_douar.parquet")
    replay = pd.read_parquet(out / "rejeu_minima_historiques.parquet")
    graph = lire_graphe(paths["graph"])
    origins = sorted(demand.origin_node_id.dropna().unique())
    targets = sorted(supply.noeud_etab.unique())
    profile = []
    pair_counts = []
    process = psutil.Process()
    for batch in (16,32,64,128):
        start = perf_counter()
        result = matrice_creuse(graph, origins, targets, batch, limit)
        elapsed = perf_counter() - start
        memory = process.memory_info()
        peak = getattr(memory, "peak_wset", memory.rss)
        profile.append(dict(lot=batch, calc_s=elapsed, memoire_processus_pic_octets=int(peak),
                            tampon_theorique_octets=batch*len(graph.nodes)*8, paires=len(result)))
        pair_counts.append(len(result))
        if batch == cfg["od_batch_size"]:
            pairs = result
    od_path = out / "od_demande_etablissements.parquet"
    pairs.assign(scenario=scenario,version_graphe=cfg["graph_sha256"]).to_parquet(od_path,index=False)
    pd.DataFrame(profile).to_csv(out / "od_profil.csv",index=False)
    direct = controle_direct(graph,demand,supply,pairs,limit,cfg["random_state"])
    direct["concorde_joignabilite"] = direct.direct_dans_seuil.eq(direct.od_s.notna())
    direct["ecart_min"] = (direct.od_s - direct.direct_s) / 60
    direct_path = out/"od_controle_direct.parquet"
    direct.to_parquet(direct_path,index=False)
    compare = minima_stables(graph,demand,supply,history,pairs)
    compare["ecart_stable_od_min"] = compare.stable_od_min - compare.temps_historique_min
    compare["ecart_stable_sans_limite_min"] = compare.stable_sans_limite_min - compare.temps_historique_min
    compare["meme_noeud"] = compare.origin_node_id.eq(compare.noeud_historique).fillna(False)
    compare_path = out/"od_comparaison_minima.parquet"
    compare.to_parquet(compare_path,index=False)
    required = compare[compare.temps_historique_min.notna()]
    expected = len(required)
    past_beyond_limit = int(required.temps_historique_min.gt(limit/60).sum())
    strict_equal = int(required.ecart_stable_od_min.abs().lt(1e-9).sum())
    stable_equal = int(required.ecart_stable_sans_limite_min.abs().lt(1e-9).sum())
    node_change = int((~required.meme_noeud).sum())
    inner = compare.stable_sans_limite_min.le(limit/60)
    analytical = compare[inner].stable_od_min.sub(compare[inner].stable_sans_limite_min).abs()
    historical_direct = pd.read_csv(paths["controls"],dtype={"code_douar":str,"noeud_origine":str,"noeud_etab":str})
    historical_errors = []
    from scipy.sparse.csgraph import dijkstra
    for row in historical_direct.itertuples():
        result = dijkstra(graph.matrix, indices=graph.index[row.noeud_origine], directed=True)
        historical_errors.append(abs(result[graph.index[row.noeud_etab]]/60-row.minutes_direct))
    control_values = [concordance(label,value,reference,tolerance) for label,value,reference,tolerance in [
        ("Minima historiques valides remis en contrôle",expected,7817,0),
        ("Minima historiques reproduits au même scénario",int(replay.ecart_min.abs().lt(1e-9).sum()),7817,0),
        ("Trajets directs du contrôle fiable reproduits",sum(bool(error<1e-9) for error in historical_errors),80,0),
        ("Lots avec cardinalité divergente",len(set(pair_counts))-1,0,0),
        ("Paires dupliquées",int(pairs.duplicated(["origin_node_id","destination_node_id"]).sum()),0,0),
        ("Temps hors seuil ou négatifs",int((~pairs.temps_s.between(0,limit)).sum()),0,0),
        ("Discordances de joignabilité sur l’échantillon",int((~direct.concorde_joignabilite).sum()),0,0),
        ("Écart maximal inverse/direct en minutes",float(direct.ecart_min.abs().max()),0.,1e-9),
        ("Minima stables à 60 min absents de la matrice",int(analytical.isna().sum()),0,0),
        ("Écart maximal matrice et minima stables sur le même scénario",float(analytical.max()),0.,1e-9),
        ("Minima historiques retrouvés dans OD stable à 60 min",strict_equal,7817,0),
    ]]
    diagnostics = dict(
        matrice="OD dirigée · 3 600 s · enregistrement d'un zéro lorsque le nœud est partagé",
        scenario=scenario, version_graphe=cfg["graph_sha256"], seuil_max_sec=limit,
        validation_same_scenario_ok=bool(analytical.notna().all() and analytical.lt(1e-9).all()),
        controle_publie_rejoue=7817, controle_publie_matrice_stable=strict_equal,
        controle_publie_origine_stable_sans_limite=stable_equal, historiques_plus_60_min=past_beyond_limit,
        historiques_noeud_different_ou_manquant=node_change,
        paires=len(pairs), noeuds_origines=len(origins), noeuds_destinations=len(targets),
        estimation_origine="jointure de la matrice à demande_stable.parquet ; route absente = hors seuil ou inaccessible",
        offre="unitaire · établissements par habitant", profils=profile,
        sources={p.name:sha256(p) for p in (demand_path,supply_path)}, origine_invalide="id de nœud manquant")
    write_json(out/"od_manifeste.json",diagnostics)
    observations=[]
    def note(metric,value,unit="nombre",service=None,tau=None,perimeter="TTAH · origine stable"):
        observations.append(dict(service=service,seuil_min=tau,perimetre=perimeter,metrique=metric,valeur=value,unite=unit))
    errors=direct.ecart_min.dropna()
    for label,val,unit in [
        ("paires",len(pairs),"paires"), ("densité",len(pairs)/(len(origins)*len(targets)),"part des paires"),
        ("paires OD à coût nul",int(pairs.temps_s.eq(0).sum()),"paires"),
        ("MAE direct",float(errors.abs().mean()),"min"), ("RMSE direct",float(np.sqrt(np.square(errors).mean())),"min"),
        ("origines service échantillonnées",int(direct[["service","id_population"]].drop_duplicates().shape[0]),"origines-service"),
        ("minima publiés au-delà de 60 min",past_beyond_limit,"lignes douar-service"),
        ("nœud historique différent ou absent",node_change,"lignes douar-service"),
        ("concordance unbounded origine stable",stable_equal,"lignes douar-service"),
        ("taille Parquet",od_path.stat().st_size,"octets"),
    ]:
        note(label,val,unit)
    distribution=[]
    for service,data in supply.groupby("service"):
        joined = pairs.merge(data[["id_etablissement","noeud_etab"]],left_on="destination_node_id",
                            right_on="noeud_etab",validate="many_to_many")
        for tau in cfg["thresholds_min"]:
            bounded=joined[joined.temps_s.le(tau*60)]
            counts=bounded.groupby("origin_node_id").id_etablissement.nunique().reindex(origins,fill_value=0)
            for node,m in counts.items():
                distribution.append(dict(service=service,seuil_min=tau,origin_node_id=node,n_etablissements=m))
            note("paires nœud-établissement",len(bounded),"paires",service,tau)
            note("origines sans établissement",int(counts.eq(0).sum()),"nœuds",service,tau)
            note("établissements sans demande",int(len(data)-bounded.id_etablissement.nunique()),"établissements",service,tau)
    counts = pd.DataFrame(distribution)
    counts_path = out/"od_etablissements_accessibles.csv"
    counts.to_csv(counts_path,index=False)
    perf = pd.DataFrame(profile)
    for row in perf.itertuples():
        note(f"durée lot {row.lot}",row.calc_s,"s")
        note(f"pic processus cumulé lot {row.lot}",row.memoire_processus_pic_octets,"octets")
    for stem, figure, source, caption in [
        ("F4.1_direct",figures.figure_od_direct(direct),direct_path,"Concordance des paires joignables sur l’échantillon stratifié."),
        ("F4.2_offre_accessible",figures.figure_od_nombre(counts,cfg["services"],cfg["thresholds_min"]),counts_path,"Distribution des établissements accessibles à chaque nœud stable."),
        ("F4.3_lots",figures.figure_od_lots(perf),out/"od_profil.csv","Temps de calcul, pic de processus et mémoire théorique par lot."),
        ("F4.4_ecarts_minima",figures.figure_od_ecarts(required),compare_path,"Différences de minima sur les lignes communes, et absences dans l’OD bornée."),
        ("F4.5_matrice_creuse",figures.figure_od_spy(pairs,origins,targets),od_path,"Paires accessibles dans la matrice creuse à 60 minutes."),
    ]:
        figures.sauvegarder(figure,out,stem,source,caption,cfg,scenario)
    print(diagnostics,flush=True)
    enregistrer(out,cfg,4,"5.3–5.4",scenario,control_values,observations)


if __name__=="__main__":
    main()
