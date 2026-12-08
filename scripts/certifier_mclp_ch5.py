"""Vérifier exactement les solutions MCLP dont HiGHS laisse une borne ouverte."""

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics.export import ROOT,sha256
from src.analytics.mclp import certifier_maximin


def replace_csv(data,path):
    pending=path.with_suffix(".certification.tmp")
    data.to_csv(pending,index=False,encoding="utf-8-sig",mode="x")
    pending.replace(path)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--version",required=True)
    args=parser.parse_args()
    if not args.version.isascii() or not args.version.replace("_","").isalnum():
        parser.error("Version invalide.")
    out=ROOT/"outputs/chapitre5"/args.version
    path=out/"scenarios_mclp.csv"
    table=pd.read_csv(path)
    table["gap_certifie"]=table.gap
    table["statut_certification"]=np.where(table.gap.le(1e-8),"Optimalité HiGHS","Borne HiGHS ouverte")
    d=pd.read_parquet(out/"demande_stable.parquet").dropna(subset=["origin_node_id"])
    d=d.groupby(["origin_node_id","province"]).population.sum().reset_index()
    o=pd.read_parquet(out/"od_demande_etablissements.parquet")
    facilities=pd.read_parquet(out/"offre_admise.parquet")
    candidates=pd.read_csv(out/"mclp_candidats.csv",dtype={"destination_node_id":str,"site_id":str}).query(
        "admissible_analytique").reset_index(drop=True)
    times=pd.read_parquet(out/"mclp_od_candidats.parquet").pivot(
        index="origin_node_id",columns="destination_node_id",values="temps_s")
    time_matrix=times.reindex(index=d.origin_node_id,columns=candidates.destination_node_id).to_numpy()
    evidence=[]
    for row in table.query("gap > 1e-8 and objectif == 'maximin' and variante == 'standard'").itertuples():
        supply=facilities[facilities.service.eq(row.service)]
        good=o[o.destination_node_id.isin(supply.noeud_etab)&o.temps_s.le(row.seuil_min*60)]
        baseline=d.origin_node_id.isin(good.origin_node_id).to_numpy()
        exact=certifier_maximin(time_matrix<=row.seuil_min*60,d.population.to_numpy(),baseline,d.province.to_numpy(),int(row.p))
        if exact is None:
            continue
        equal=abs(exact["minimum"]-row.province_min)<1e-10 and exact["actual_net"]==row.gain_net
        if equal:
            table.loc[row.Index,["gap_certifie","statut_certification"]]=[0.,exact["status"]]
        evidence.append(dict(id_scenario=row.id_scenario,gap_highs=row.gap,minimum_exhaustif=exact["minimum"],
                             gain_exhaustif=exact["actual_net"],solution_publiee_certifiee=equal,
                             seconds=exact["runtime"],preuve=exact["status"]))
    replace_csv(table,path)
    replace_csv(pd.DataFrame(evidence),out/"mclp_certification.csv")
    manifest=out/"figures/figures_manifest.csv"
    figure_rows=pd.read_csv(manifest)
    figure_rows.loc[figure_rows.table_source.eq(path.name),"empreinte_table"]=sha256(path)
    replace_csv(figure_rows,manifest)
    print(pd.DataFrame(evidence).to_string(index=False))


if __name__=="__main__":
    main()
