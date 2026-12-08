"""Vérifier et régénérer les captures des vues locales du chapitre 5."""

import argparse
import json
from pathlib import Path
import sys

import pandas as pd
import yaml

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.export import CONFIG_PATH,ROOT,sha256
from scripts.run_ch5_step8_export import captures_dashboard,read_dashboard,validation_scientifique


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--version",required=True)
    args=parser.parse_args()
    if not args.version.isascii() or not args.version.replace("_","").isalnum():
        parser.error("Version invalide.")
    out=ROOT/"outputs/chapitre5"/args.version
    cfg=yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    if not (out/"validation_scientifique.json").exists():
        validation_scientifique(out,cfg)
    loaded=read_dashboard(out)
    if int(loaded.errors.sum()):
        raise RuntimeError(loaded.to_string(index=False))
    loaded.to_csv(out/"dashboard_verification.csv",index=False,encoding="utf-8-sig")
    pictures=captures_dashboard(out)
    assert len(pictures)==5
    path=out/"figures/figures_manifest.csv"
    manifest=pd.read_csv(path,encoding="utf-8-sig")
    for i,picture in enumerate(pictures,1):
        f=figures.figure_ch5_capture(picture)
        f.text(.02,.018,f"Source : {picture.name} | 2026-12-04 | Graphe {cfg['graph_sha256'][:12]} | streamlit_local",fontsize=8)
        stem=f"F8.1.{i}_capture_{picture.stem}"
        for ext in ["png","svg"]:
            dest=out/"figures"/f"{stem}.{ext}"
            pending=dest.with_suffix(".tmp")
            f.savefig(pending,format=ext,dpi=300,bbox_inches="tight",pad_inches=.2)
            pending.replace(dest)
        manifest.loc[manifest.figure_id.eq(f"F8.1.{i}"),"empreinte_table"]=sha256(picture)
    manifest.to_csv(path,index=False,encoding="utf-8-sig")
    path=out/"dashboard_manifeste.json"
    payload=json.loads(path.read_text(encoding="utf-8"))
    payload["tables"]["scenarios_mclp.csv"]=sha256(out/"scenarios_mclp.csv")
    payload["solution_cartographique"]="Axes longitude/latitude et géométries locales dans Plotly, sans fond externe pour le chapitre 5"
    payload["capture_error"]=None
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(loaded.to_string(index=False))


if __name__=="__main__":
    main()
