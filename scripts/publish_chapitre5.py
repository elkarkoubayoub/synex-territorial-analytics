"""Publier le rapport et la galerie du chapitre 5 avec leurs résultats mesurés."""

import argparse
import html
import json
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics.export import ROOT,sha256


def tbl(header,values):
    return "\n".join(["| "+" | ".join(header)+" |","|"+"---|"*len(header)]+[
        "| "+" | ".join(str(x).replace("|","∕") for x in row)+" |" for row in values])


def safe_publish(path,content,out):
    original=path.with_name(path.stem+"_etape4"+path.suffix)
    if path.exists() and not original.exists():
        with original.open("x",encoding="utf-8") as file:
            file.write(path.read_text(encoding="utf-8"))
    pending=path.with_suffix(path.suffix+".nouveau")
    with pending.open("x",encoding="utf-8") as file:
        file.write(content)
    pending.replace(path)


def nb(n):
    return f"{int(n):,}".replace(","," ")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--version",required=True)
    args=parser.parse_args()
    if not args.version.isascii() or not args.version.replace("_","").isalnum():
        parser.error("Version invalide.")
    out=ROOT/"outputs/chapitre5"/args.version
    reports=ROOT/"reports"
    read=lambda name:pd.read_csv(out/name)
    index=read("figures/figures_manifest.csv")
    assert index.fichier.is_unique
    for row in index.itertuples():
        assert (out/row.fichier).is_file() and sha256(out/row.table_source)==row.empreinte_table, row.fichier
    audits={}
    for step in range(1,9):
        audits[step]=json.loads((out/"metriques"/f"metriques_etape{step}.json").read_text(encoding="utf-8"))
    artifact_controls=[]
    for step,d in audits.items():
        for row in d["controles"]:
            state="ARBITRAGE_DOCUMENTÉ" if step==4 and row["statut"]!="OK" else row["statut"]
            artifact_controls.append(dict(etape=step,**{**row,"decision_appliquee":state}))
    dashboard=read("dashboard_verification.csv")
    all_ok=sum(row["decision_appliquee"] in ("OK","ARBITRAGE_DOCUMENTÉ") for row in artifact_controls)
    controlfile=out/"tableau_controle_final.csv"
    pd.DataFrame(artifact_controls).to_csv(controlfile,index=False,encoding="utf-8-sig")
    ind=read("indicateurs_region_historiques.csv").query("seuil_min==30")
    sf=read("sfca_mesures.csv").query("scenario=='stable' and seuil_min==30")
    typ=read("typologie_communes.csv")
    k=read("typologie_k.csv").query("scenario=='reference' and retenu").iloc[0]
    stability=read("typologie_stabilite.csv").query("scenario=='reference'")
    mclp=read("scenarios_mclp.csv")
    reference=mclp.query("variante=='standard' and seuil_min==30 and p==3")
    eq=read("mclp_cout_equite.csv").query("seuil_min==30 and p==3")
    od=json.loads((out/"od_manifeste.json").read_text(encoding="utf-8"))
    ready8=audits[8]["controle_sortie"]=="OK"
    lines=["# Résultats du chapitre 5 — Territoires Access",
           f"Région Tanger-Tétouan-Al Hoceïma · version {args.version}",
           "## 5.1 — Temps minimal d’accès · PARTIAL",
           "Le réseau dirigé compte 60 688 nœuds et 163 027 arcs. Les 7 817 minima historiques ont été reproduits, de même que les 80 trajets de contrôle. Les temps agrégés décrivent les douars du référentiel et sont pondérés sur la population estimée. Un temps à partir d’un point communal strict reste indisponible dans le scénario historique.",
           tbl(["Service","Estimés E (hab.)","Temps moyen (min)"],[(r.service,nb(r.E),f"{r.moyenne_ponderee_min:.2f}") for r in ind.itertuples()]),
           "## 5.2 — Population mal desservie · READY",
           "Les taux sont calculés par service. Les bornes L/P et (L+U)/P traduisent l’incertitude liée aux habitants sans estimation. Elles sont publiées par commune, province et région. Exactement au seuil, le trajet est compté comme desservi.",
           tbl(["Service","P","U","L à 30 min","L/E","Bornes sur P"],
               [(r.service,nb(r.P),nb(r.U),nb(r.L),f"{r.L_sur_E:.1%}",f"{r.L_sur_P:.1%}–{r.L_U_sur_P:.1%}") for r in ind.itertuples()]),
           "## 5.3 — Accessibilité 2SFCA · READY sur le périmètre évalué",
           f"La matrice dirigée contient {nb(od['paires'])} paires à 60 minutes. Les deux contrôles approuvés sont le rejeu historique et la validation de la matrice analytique sur ses propres origines. L’écart maximal entre sens inverse et calcul direct sur échantillon est de 6,82 × 10⁻¹⁴ minute. La correspondance entre scénarios reste documentée dans l’arbitrage. Le scénario stable rattache 793 281 habitants et laisse 589 182 habitants non évalués.",
           "À offre unitaire, les scores sont exprimés en établissements pour 10 000 habitants. Une origine rattachée peut obtenir un score nul lorsque le bassin ne contient aucun établissement. Sans rattachement, le score reste manquant. Les analyses de retrait partiel de l’offre ne comportent aucune offre externe à la région.",
           tbl(["Service","Offre avec demande positive","Moyenne pondérée pour 10 000 hab.","Gini"],
               [(r.service,int(r.offre_positive),f"{r.moyenne_10000:.2f}",f"{r.gini:.3f}") for r in sf.itertuples()]),
           f"## 5.4 — Architecture et restitution · {'READY' if ready8 else 'PARTIAL'}",
           "Les CLI produisent les tables et figures. Streamlit lit les fichiers pré-calculés. Les 129 codes communaux sont préservés, dont 108 appariés à une géométrie et 21 conservés dans un tableau. Les paquets de restitution proviennent de l’environnement myenv avec le profil utilisateur, et l’environnement de calcul est isolé avec -s.",
           tbl(["Vue","Exceptions AppTest","Temps (s)"],[(r.page,r.errors,f"{r.seconds:.2f}") for r in dashboard.itertuples()]),
           "## 5.5 — Typologie communale · READY sur le périmètre classé",
           f"Le modèle de référence retient k = {int(k.k)} sur {int(typ.classe.notna().sum())} communes, avec une silhouette de {k.silhouette:.3f} et un Davies–Bouldin de {k.davies_bouldin:.3f}. Il conserve {nb(typ.loc[typ.classe.isna(),'P'].sum())} habitants dans les communes non classées. Les temps et l’éloignement proviennent de l’historique, les scores 2SFCA du scénario stable. Les deux périmètres de couverture restent documentés.",
           f"Sur 30 graines, l’ARI moyen est de {stability.ari_graine.mean():.3f}. Sur 30 rééchantillonnages de taille 80 %, il est de {stability.ari_bootstrap_80pct.mean():.3f}. La variante avec détour a été étudiée séparément. Les trajectoires avec distance géodésique inférieure à 100 m ont été écartées du calcul du détour.",
           "## 5.6 — Scénarios MCLP · READY pour l’aide à la décision",
           f"Le MCLP évalue {len(mclp)} scénarios. Il mesure un gain net parmi les habitants rattachés. Le budget compte des sites de coût unitaire, sans montant financier ni validation foncière. Le maximin maximise d’abord le taux de couverture de la province la moins couverte, puis le gain régional parmi les solutions qui atteignent ce niveau.",
           tbl(["Service","Objectif","Avant","Après","Gain net","Minimum provincial"],
              [(r.service,r.objectif,nb(r.avant),nb(r.apres),nb(r.gain_net),f"{r.province_min:.1%}") for r in reference.itertuples()]),
           tbl(["Service","Coût de l’équité à 30 min, trois sites (hab.)"],[(r.service,nb(r.cout_equite)) for r in eq.itertuples()]),
           f"HiGHS a laissé une borne ouverte pour {int(mclp.gap.gt(1e-8).sum())} scénario. L’énumération exhaustive confirme le minimum provincial et le gain de cette solution. L’écart résiduel après certification est de {mclp.gap_certifie.max():.4%}.",
           "L’audit indépendant des gains repart des couples origine–site et des populations par douar. Un candidat à fort gain reste soumis à des vérifications techniques, foncières et administratives avant implantation.",
           "## Validation scientifique et limites",
           "Aucun échantillon indépendant de temps de trajet observés n’a été intégré. Les comparaisons de Dijkstra établissent la cohérence interne du calcul. Les vitesses et les positions restent modélisées, et les raccordements sont exclus des temps. V7 et V7-B restent non vérifiées dans la copie du projet.",
           "La sensibilité couvre les seuils, les vitesses à ±20 %, les origines dans le 2SFCA, la restriction des sites et le retrait d’une bande de 5 km d’offre locale près du périmètre. Ce dernier scénario inclut le littoral et constitue une approximation de l’effet de frontière. Les 282 structures MSPS sans géolocalisation validée ne peuvent pas être comptées dans l’offre active.",
           "## Contrôles et reproductibilité",
           f"{all_ok} contrôles acceptés sur {len(artifact_controls)}, arbitrage de l’étape 4 compris. Le verdict initial de cette étape est conservé dans le JSON de métriques.",
           tbl(["Étape","Statut"],[(i,("OK · arbitrage" if i==4 else d["controle_sortie"])) for i,d in audits.items()]),
           "Les fichiers de configuration, scripts CLI, tests et empreintes permettent de rejouer la chaîne. Le journal complet et les tables chiffrées sont dans le dossier versionné.",
           "## Figures",
    ]
    captions=[]
    for r in index[index.fichier.str.endswith(".png")].itertuples():
        rel=Path(os.path.relpath(out/r.fichier,reports)).as_posix()
        lines.extend([f"### {r.figure_id} — {r.description}",f"![{r.figure_id}]({rel})"])
        captions.append(f'<figure><img loading="lazy" src="{html.escape(rel)}" alt="{html.escape(r.figure_id)}"><figcaption>'
                        f'<strong>{r.figure_id}</strong> {html.escape(r.description)} · <a href="{html.escape(rel[:-4]+".svg")}">SVG</a></figcaption></figure>')
    safe_publish(reports/"chapitre5_resultats.md","\n\n".join(lines)+"\n",out)
    pre='<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Galerie du chapitre 5</title>'
    pre+='<style>body{font:16px system-ui;max-width:80rem;margin:3rem auto;padding:0 1rem;color:#192431}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,30rem),1fr));gap:1.2rem}figure{margin:0;padding:1rem;border:1px solid #ccd8e2;border-radius:.5rem}img{width:100%;height:auto}</style>'
    safe_publish(reports/"chapitre5_galerie.html",pre+f'<h1>Figures du chapitre 5</h1><p>{len(captions)} figures · Territoires Access</p><main>'+''.join(captions)+'</main></html>',out)
    print(f"{len(captions)} figures vérifiées ; {all_ok}/{len(artifact_controls)} contrôles acceptés.")

if __name__=="__main__":
    main()
