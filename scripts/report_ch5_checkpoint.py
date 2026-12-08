"""Publier le bilan d'exécution et la galerie à partir des contrôles enregistrés."""

import argparse
import html
import json
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics.export import ROOT, sha256


def number(n):
    return f"{n:,}".replace(",", " ")


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines.extend("| " + " | ".join(str(x).replace("|", "∕") for x in row) + " |" for row in rows)
    return "\n".join(lines)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    opts=parser.parse_args()
    if not opts.version.isascii() or not opts.version.replace("_","").isalnum():
        parser.error("Version invalide.")
    out=ROOT/"outputs/chapitre5"/opts.version
    reports=ROOT/"reports"
    index=pd.read_csv(out/"figures/figures_manifest.csv")
    png=index[index.fichier.str.endswith(".png")]
    for row in index.itertuples():
        assert (out/row.fichier).is_file() and sha256(out/row.table_source)==row.empreinte_table, row.figure_id
        assert not index.fichier.duplicated().any()
    metrics={}
    for i in range(1,9):
        path=out/"metriques"/f"metriques_etape{i}.json"
        if path.is_file():
            metrics[i]=json.loads(path.read_text(encoding="utf-8"))
    controls=[]
    for step in range(1,9):
        if step in metrics:
            controls.extend(dict(etape=step,**row) for row in metrics[step]["controles"])
        else:
            controls.append(dict(etape=step,metrique="Étape en attente",valeur=None,reference=None,tolerance=None,statut="NON EXÉCUTÉ"))
    pd.DataFrame(controls).to_csv(out/"tableau_controle.csv",index=False,encoding="utf-8-sig",mode="x")
    metrics4=json.loads((out/"od_manifeste.json").read_text(encoding="utf-8"))
    region=pd.read_csv(out/"indicateurs_region_historiques.csv").query("seuil_min == 30")
    demand=pd.read_parquet(out/"demande_stable.parquet")
    basic=region[["service","P","E","U","L","moyenne_ponderee_min"]]
    details = table(["Service","P","E","U","L > 30 min","Temps moyen pondéré (min)"], [
        [r.service,*[number(getattr(r,k)) for k in ["P","E","U","L"]],f"{r.moyenne_ponderee_min:.2f}"] for r in basic.itertuples()
    ])
    groups=demand.groupby("mode").population.agg(douars="size",habitants="sum")
    stats = table(["Mode","Douars","Habitants"],[(mode,number(row.douars),number(row.habitants)) for mode,row in groups.iterrows()])
    lines=[
        "# Résultats intermédiaires du chapitre 5",
        f"Territoires Access · TTAH · version {opts.version}",
        "Les étapes 1 à 3 sont validées. La matrice origine–destination a été calculée à l’étape 4. Son contrôle interne est présenté ci-dessous. Le contrôle strict de reproduction des minima publiés à partir de cette même matrice demande une décision méthodologique.",
        "## 5.1 et 5.2 — Temps d’accès et population mal desservie",
        details,
        "P désigne la population RGPH du périmètre. E est la population avec estimation et U celle sans estimation. L compte les habitants estimés au-dessus du seuil, avec le seuil lui-même inclus dans la couverture. Les tables publient L/E, E/P, L/P et (L+U)/P pour les seuils de 10 à 120 minutes par pas de 5. Les temps depuis un point communal strict sont renseignés comme indisponibles pour le scénario historique.",
        "Les agrégats conservent les 129 communes. Les cartes utilisent les 108 communes dont le polygone est apparié et représentent les absences d’estimation par des hachures là où une géométrie existe. Les 21 communes sans géométrie sont listées dans le fichier correspondant.",
        "Les 7 817 temps historiques ont été reproduits sur les nœuds du scénario historique. Le contrôle de 80 trajets historiques dirigés évalue la cohérence avec le graphe et les poids utilisés.",
        "## 5.3 et 5.4 — Préparation du 2SFCA et matrice origine–destination",
        stats,
        f"La matrice dirigée contient **{number(metrics4['paires'])} paires** entre {number(metrics4['noeuds_origines'])} nœuds d’origine et {number(metrics4['noeuds_destinations'])} nœuds cibles avec un seuil inclusif de 3 600 secondes. L’offre prévue pour le 2SFCA est unitaire. Le score s’exprimera en établissements par habitant.",
        f"Le rejeu historique reproduit les **7 817** minima sur leurs nœuds d’origine publiés. **{number(metrics4['historiques_plus_60_min'])}** de ces minima dépassent 60 minutes. La matrice OD à origine fixe et à 60 minutes retrouve **{number(metrics4['controle_publie_matrice_stable'])}** minima. Le scénario stable sans borne reproduit **{number(metrics4['controle_publie_origine_stable_sans_limite'])}** minima historiques et **{number(metrics4['historiques_noeud_different_ou_manquant'])}** lignes historiques changent de nœud ou n’en ont plus.",
        "Une lecture à deux scénarios permet de conserver la vérification des temps publiés et de mesurer les écarts associés à la règle d’origine stable. La matrice bornée reste alors la source analytique du 2SFCA et du MCLP pour les seuils prévus.",
        "## 5.5 et 5.6 — Typologie et optimisation",
        "Les calculs de 2SFCA, l’ajustement de K-Means, les scénarios MCLP et l’intégration Streamlit attendent le passage de l’étape 4.",
        "## Limites et validations",
        "Les calculs couvrent le réseau et l’offre du projet. L’offre santé OSM couvre les hôpitaux et cliniques admis. Les 282 structures MSPS du registre local ne disposent pas de coordonnées validées. Les temps du graphe intègrent des vitesses estimées et excluent les raccordements au graphe. Aucun échantillon indépendant de temps observés n’a été intégré au contrôle. Les validations V7 et V7-B restent non vérifiées dans la copie du projet.",
        "Les points communaux ont été rapprochés sur code V5, province et commune. Le contrôle de la géolocalisation individuelle s’appuie sur les admissions historiques. La couche ADM3 historique manque et la vérification de proximité a été effectuée en UTM 30N.",
        "## Contrôles de sortie",
        table(["Étape","Statut","Contrôles OK"],[(i, metrics[i]["controle_sortie"] if i in metrics else "EN ATTENTE",
            sum(row["statut"]=="OK" for row in metrics[i]["controles"]) if i in metrics else 0) for i in range(1,9)]),
        "Les détails sont dans le tableau des contrôles et les métriques versionnées. L’écart de l’étape 4 porte sur la comparaison au scénario historique. La validation technique de la matrice porte sur les trajets directs, les poids, la limite temporelle et les minima calculés selon le même scénario.",
        "## Figures produites",
    ]
    cards=[]
    for row in png.itertuples():
        relative=Path(os.path.relpath(out/row.fichier,reports)).as_posix()
        svg=relative.removesuffix(".png")+".svg"
        lines.extend([f"### {row.figure_id} — {row.description}",f"![{row.figure_id}]({relative})"])
        cards.append(f'<figure><img loading="lazy" src="{html.escape(relative)}" alt="{row.figure_id}"><figcaption>'
                     f'<strong>{row.figure_id}</strong> {html.escape(row.description)} · <a href="{html.escape(svg)}">SVG</a></figcaption></figure>')
    with (reports/"chapitre5_resultats.md").open("x",encoding="utf-8") as file:
        file.write("\n\n".join(lines)+"\n")
    style="body{font:16px system-ui;margin:3rem auto;max-width:80rem;padding:0 1rem;color:#182431}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,31rem),1fr));gap:1.25rem}figure{margin:0;padding:1rem;border:1px solid #d7e2e9;border-radius:.6rem}img{width:100%;height:auto}"
    markup='<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    markup+='<title>Figures du chapitre 5</title><style>'+style+'</style><h1>Figures du chapitre 5</h1>'
    markup+=f'<p>Territoires Access · étapes 1 à 4 · {len(cards)} figures.</p><main>'+''.join(cards)+'</main></html>'
    with (reports/"chapitre5_galerie.html").open("x",encoding="utf-8") as file:
        file.write(markup)
    print(f"{len(controls)} contrôles et {len(cards)} figures documentés.")


if __name__=="__main__":
    main()
