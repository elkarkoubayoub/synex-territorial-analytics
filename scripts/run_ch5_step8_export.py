"""Exporter les résultats et contrôler leur restitution dans Streamlit."""

import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.export import ROOT,context,sha256,write_json
from src.analytics.metriques import concordance,enregistrer


PAGES = ["overview", "map", "commune", "simulation", "method"]


def read_dashboard(out):
    from streamlit.testing.v1 import AppTest

    sys.path.insert(0,str(ROOT/"dashboard"))
    os.environ["TERRITOIRES_CH5_VERSION"]=out.name
    measures=[]
    for view in PAGES:
        start=time.perf_counter()
        app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=30)
        app.query_params["vue_ch5"]=view
        app.run()
        measures.append(dict(page=view,errors=len(app.exception),seconds=time.perf_counter()-start,
                             message=" | ".join(str(error.message) for error in app.exception)))
    return pd.DataFrame(measures)


def captures_dashboard(out):
    from playwright.sync_api import sync_playwright

    with socket.socket() as listener:
        listener.bind(("127.0.0.1",0))
        port=listener.getsockname()[1]
    base_url=f"http://127.0.0.1:{port}"
    with tempfile.TemporaryFile() as log:
        command=[sys.executable,"-B","-m","streamlit","run",str(ROOT/"dashboard/app.py"),
                 "--server.headless","true","--server.address","127.0.0.1","--server.port",str(port),
                 "--server.fileWatcherType","none","--browser.gatherUsageStats","false"]
        server=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=log,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            for _ in range(40):
                try:
                    with urlopen(base_url+"/_stcore/health",timeout=.7) as response:
                        if response.status==200: break
                except (URLError,TimeoutError):
                    if server.poll() is not None: break
                    time.sleep(.5)
            else:
                raise RuntimeError("Le serveur Streamlit local ne répond pas.")
            if server.poll() is not None:
                log.seek(0)
                raise RuntimeError(log.read().decode("utf-8",errors="replace"))
            chromium=Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
            edge=Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
            executable=chromium if chromium.exists() else edge
            screenshots=out/"captures"
            screenshots.mkdir(exist_ok=True)
            with sync_playwright() as playwright:
                browser=playwright.chromium.launch(executable_path=str(executable),headless=True,
                                                    args=["--disable-gpu","--disable-background-networking"])
                page=browser.new_page(viewport={"width":1440,"height":1080},device_scale_factor=1.4)
                page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base_url) else route.abort())
                for key,title in zip(PAGES,["Vue d’ensemble","Carte 2SFCA","Fiche communale","Simulation MCLP","Méthodologie"]):
                    page.goto(f"{base_url}/?vue_ch5={key}",wait_until="domcontentloaded",timeout=30000)
                    page.get_by_role("heading",name=title,exact=True).wait_for(timeout=25000)
                    if key == "map":
                        page.locator(".js-plotly-plot .scatterlayer").wait_for(timeout=20000)
                    if key in ("overview","commune","simulation"):
                        page.get_by_test_id("stDataFrame").first.wait_for(timeout=15000)
                    page.wait_for_timeout(2500)
                    assert not page.locator('[data-testid="stException"]').count()
                    page.screenshot(path=screenshots/f"{key}.png",full_page=True,animations="disabled")
                browser.close()
        finally:
            server.terminate()
            try: server.wait(timeout=5)
            except subprocess.TimeoutExpired: server.kill();server.wait()
    return sorted(screenshots.glob("*.png"))



def validation_scientifique(out,cfg):
    mclp=pd.read_csv(out/"scenarios_mclp.csv").query("service=='sante' and p==3 and objectif=='regional'")
    sfca=pd.read_csv(out/"sfca_mesures.csv").query("service=='sante'")
    a=mclp.query("variante=='standard' and seuil_min==30").iloc[0]
    b=sfca.query("scenario=='stable' and seuil_min==30").iloc[0]
    cases=[("Seuil 15 min","standard","stable",15),("Seuil 45 min","standard","stable",45),
           ("Seuil 60 min","standard","stable",60),("Vitesse −20 %","vitesse_moins_20pct","vitesse_moins_20pct",30),
           ("Vitesse +20 %","vitesse_plus_20pct","vitesse_plus_20pct",30),
           ("Bande frontalière 5 km","offre_hors_bande_5km","offre_hors_bande_5km",30),
           ("Origine communale","communal","communal",30),("Sites à ≤ 500 m","raccordement_500m","stable",30)]
    rows=[]
    for label,v,w,tau in cases:
        move=mclp[mclp.variante.eq(v)&mclp.seuil_min.eq(tau)]
        score=sfca[sfca.scenario.eq(w)&sfca.seuil_min.eq(tau)]
        step=move.iloc[0] if len(move) else None
        rows.append(dict(variante=label,eloignement_pp=(a.taux_avant-step.taux_avant)*100 if step is not None else np.nan,
                         sfca_delta=score.moyenne_10000.iloc[0]-b.moyenne_10000 if len(score) else np.nan,
                         gain_delta=step.gain_net-a.gain_net if step is not None else np.nan))
    effects=pd.DataFrame(rows)
    effects.to_csv(out/"validation_sensibilite_sante.csv",index=False,encoding="utf-8-sig")
    origins=pd.read_parquet(out/"demande_stable.parquet")
    strata=origins.groupby(["province","mode"]).population.agg(population="sum",douars="size").reset_index()
    strata.to_csv(out/"validation_strates_origines.csv",index=False,encoding="utf-8-sig")
    first,second=figures.figures_scientifiques(effects,strata)
    figures.sauvegarder(first,out,"FV.2_sensibilite",out/"validation_sensibilite_sante.csv",
                        "Écarts au scénario de référence santé, par hypothèse modifiée.",cfg,"validation_transverse")
    figures.sauvegarder(second,out,"FV.3_strates",out/"validation_strates_origines.csv",
                        "Répartition provinciale des modes de localisation et de la demande non rattachée.",cfg,"validation_transverse")
    write_json(out/"validation_scientifique.json",dict(
        echantillon_externe="INDISPONIBLE", comparaison_terrain="NON_VÉRIFIÉ", figure_FV1="NON_PRODUITE",
        biais_terrain=None,mae_terrain=None,v7="NON_VÉRIFIÉ",v7_b="NON_VÉRIFIÉ",
        limite_bande_frontaliere="retrait d’offre locale à 5 km du périmètre provincial agrégé, littoral inclus",
        mclp_demande_commune="non calculé pour le MCLP ; différence d’origine étudiée pour 2SFCA"))


def main():
    cfg,paths,out=context(8)
    old=pd.read_csv(out/"indicateurs_communes_historiques.csv",dtype={"code_commune":str})
    sfca=pd.read_csv(out/"sfca_communes.csv",dtype={"code_commune":str}).query("scenario=='stable'")
    keys=["code_commune","province","service","seuil_min"]
    sfca=sfca[keys+["E","U","score_10000"]].rename(columns={"E":"E_sfca","U":"U_sfca"})
    indicators=old[old.seuil_min.isin(cfg["thresholds_min"])].merge(sfca,on=keys,validate="one_to_one")
    indicators["confiance_couverture"]=np.select([indicators.E_sur_P.eq(1),indicators.E_sur_P.ge(.5),indicators.E.gt(0)],
                                  ["COMPLET","AU_MOINS_50_PCT","MOINS_DE_50_PCT"],"SANS_ESTIMATION")
    indicators.to_csv(out/"indicateurs_communes.csv",index=False,encoding="utf-8-sig")
    indicators.to_parquet(out/"indicateurs_communes.parquet",index=False)
    gis=gpd.read_file(out/"indicateurs_communes_30min.geojson")[["code_commune","geometry"]].drop_duplicates("code_commune")
    layer=gis.merge(indicators,on="code_commune")
    layer.to_file(out/"indicateurs_ch5.geojson",driver="GeoJSON",engine="pyogrio")
    check_csv=pd.read_csv(out/"indicateurs_communes.csv",dtype={"code_commune":str})
    check_parquet=pd.read_parquet(out/"indicateurs_communes.parquet")
    cross=check_csv.groupby(["service","seuil_min"])[["P","E","U","L"]].sum()
    other=check_parquet.groupby(["service","seuil_min"])[["P","E","U","L"]].sum()
    app=read_dashboard(out)
    apps_path=out/"dashboard_verification.csv"
    app.to_csv(apps_path,index=False,encoding="utf-8-sig")
    screenshots=[]
    issue=None
    try: screenshots=captures_dashboard(out)
    except Exception as error:
        issue=str(error)
        print(f"Captures navigateur indisponibles : {issue}",flush=True)
    for i,picture in enumerate(screenshots,1):
        fig=figures.figure_ch5_capture(picture)
        stem=f"F8.1.{i}_capture_{picture.stem}"
        figures.sauvegarder(fig,out,stem,picture,"Capture réelle du dashboard Streamlit.",cfg,"streamlit_local")
    state=[]
    for i in range(1,8):
        version=json.loads((out/f"metriques/metriques_etape{i}.json").read_text(encoding="utf-8"))
        original=version["controle_sortie"]
        effective="OK · arbitrage" if i==4 and (out/"arbitrage_validation_etape4.json").exists() else original
        state.append(dict(etape=i,statut=effective,mesure=sum(row["statut"]=="OK" for row in version["controles"])))
    controls=[concordance("Cellules démographiques CSV et Parquet divergentes",int(np.count_nonzero(cross.to_numpy()!=other.to_numpy())),0),
              concordance("Nombre de lignes communales",len(indicators),129*5*len(cfg["thresholds_min"])),
              concordance("Communes cartographiables",gis.code_commune.nunique(),108),
              concordance("Vues Streamlit chargées sans exception",int(app.errors.eq(0).sum()),5),
              concordance("Captures réelles des vues Streamlit",len(screenshots),5)]
    state.append(dict(etape=8,statut="OK" if all(x["statut"]=="OK" for x in controls) else "ÉCART",
                      mesure=sum(x["statut"]=="OK" for x in controls)))
    tbl=pd.DataFrame(state);tbl.to_csv(out/"controle_synthese.csv",index=False,encoding="utf-8-sig")
    outline=gpd.read_file(paths["province_geo"]).to_crs(4326)
    sf=gpd.read_file(out/"sfca_carte_30min.geojson").query("service=='sante'")
    classes=gpd.read_file(out/"typologie_carte.geojson")
    sites=gpd.read_file(out/"mclp_sites_selectionnes.geojson").query(
        "service=='sante' and seuil_min==30 and p==3 and objectif=='regional' and variante=='standard'")
    figures.sauvegarder(figures.figure_ch5_controls(tbl),out,"F8.2_controles",out/"controle_synthese.csv",
                        "Contrôles techniques et statut des huit étapes.",cfg,"restitution")
    synth=out/"synthese_sources.json"
    write_json(synth,{n:sha256(out/n) for n in ["sfca_carte_30min.geojson","typologie_carte.geojson","mclp_sites_selectionnes.geojson"]})
    figures.sauvegarder(figures.figure_ch5_synthesis(sf,classes,sites,outline),out,"F8.3_synthese",synth,
                        "Mise en regard du 2SFCA, de la typologie et des candidats santé.",cfg,"restitution")
    validation_scientifique(out,cfg)
    from importlib.metadata import version
    payload=dict(python=sys.version, versions={key:version(key) for key in ["streamlit","plotly","playwright","folium"]}, application=str(ROOT/"dashboard/app.py"),streamlit_folium_disponible=bool(importlib.util.find_spec("streamlit_folium")),
                 solution_cartographique="Folium HTML dans les vues historiques, Plotly dans le chapitre 5",
                 capture_error=issue,environnement_restitution="myenv avec paquets utilisateur pour Streamlit et Plotly",
                 tables={name:sha256(out/name) for name in ["indicateurs_communes.csv","typologie_communes.csv","scenarios_mclp.csv"]})
    write_json(out/"dashboard_manifeste.json",payload)
    obs=[dict(service=None,seuil_min=None,perimetre=r.page,metrique="Chargement AppTest",valeur=r.seconds,unite="s")
         for r in app.itertuples()]
    enregistrer(out,cfg,8,"5.4","restitution",controls,obs)
    print(app.to_string(index=False))


if __name__=="__main__":
    main()
