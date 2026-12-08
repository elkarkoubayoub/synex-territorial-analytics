"""Graphiques du chapitre 5 issus des tables versionnées."""

from datetime import datetime
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .export import figure_row

COLORS = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7"]


def sauvegarder(fig, out, stem, source, description, config, scenario):
    day = datetime.now(ZoneInfo("Africa/Casablanca")).date().isoformat()
    footer = f"Source : {source.name}   |   {day}   |   Graphe {config['graph_sha256'][:12]}   |   {scenario}"
    fig.text(.02, .018, footer, fontsize=8)
    for extension in ["png", "svg"]:
        path = out / "figures" / f"{stem}.{extension}"
        with path.open("xb") as file:
            fig.savefig(file, format=extension, dpi=300, bbox_inches="tight", pad_inches=.2)
    plt.close(fig)
    figure_row(out, stem.split("_")[0], stem, source, description, config)


def figure_empreintes(table):
    counts = table.groupby(["role", "authentifie"]).size().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(7, 4))
    labels = ["Entrées historiques", "Sorties historiques"]
    found = counts[True].reindex(["entree", "sortie"]).to_numpy()
    missing = counts[False].reindex(["entree", "sortie"]).to_numpy()
    ax.bar(labels, found, color=COLORS[0], label="Empreinte identique")
    ax.bar(labels, missing, bottom=found, color="#B8B8B8", hatch="///", label="Sans copie identifiée")
    for i, value in enumerate(found):
        ax.text(i, value / 2, str(value), ha="center", color="white", fontweight="bold")
        if missing[i]:
            ax.text(i, value + missing[i] / 2, str(missing[i]), ha="center", fontweight="bold")
    ax.set(ylabel="Nombre de fichiers", title="F1.1 — Empreintes du manifeste historique\n36 lignes · scénario fiable 20261203")
    ax.legend(loc="upper right")
    fig.subplots_adjust(bottom=.18)
    return fig


def figure_flux(entrees):
    fig, ax = plt.subplots(figsize=(9.4, 3))
    ax.axis("off")
    items = [("RGPH\n3 017 douars", "rgph"), ("Origines\nExport fiable", "routes"),
             ("Graphe\nRéseau dirigé", "graph"), ("Offre\n878 admissions", "destinations")]
    for i, (label, key) in enumerate(items):
        x = .11 + i * .26
        ax.text(x, .53, f"{label}\n{entrees[key]['sha256'][:12]}", ha="center", va="center",
                bbox=dict(boxstyle="round,pad=.5", fc="#EAF4FA", ec=COLORS[0]), transform=ax.transAxes)
        if i < len(items) - 1:
            ax.annotate("", xy=(x+.17, .53), xytext=(x+.10, .53), xycoords="axes fraction",
                        arrowprops=dict(arrowstyle="->", lw=1.3))
    ax.set_title("F1.2 — Sources de la chaîne d’accessibilité\n4 entrées · empreintes SHA-256 tronquées")
    return fig


def figure_reconciliation(rows):
    fig, ax = plt.subplots(figsize=(9, 4.3))
    ax.axis("off")
    table = ax.table(cellText=[[r["metrique"], r["valeur"], r["reference"], r["statut"]] for r in rows],
                     colLabels=["Contrôle", "Mesuré", "Référence", "Statut"],
                     colWidths=[.48, .18, .18, .15], cellLoc="center", loc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.5)
    for column in range(4):
        table[0, column].set_facecolor("#D1E8F5")
    ax.set_title("F1.3 — Réconciliation aux références de l’audit\n3 017 douars · 129 communes · région TTAH")
    return fig


LABELS = {"primaire": "Primaire", "college": "Collège", "lycee": "Lycée",
          "sante": "Santé OSM", "clinique_osm": "Cliniques OSM"}


def figure_cumul(table, services):
    fig, ax = plt.subplots(figsize=(9, 5))
    for color, service in zip(COLORS, services):
        d = table[table.service.eq(service)]
        line, = ax.plot(d.seuil_min, 100 * d.desservie / d.E, color=color, label=LABELS[service])
        ax.fill_between(d.seuil_min, 100 * d.desservie / d.P,
                        100 * (d.desservie + d.U) / d.P, color=line.get_color(), alpha=.10)
    ax.set(xlabel="Seuil de trajet (min)", ylabel="Population desservie (%)", ylim=(0, 101),
           title="F2.1 — Population desservie selon le seuil\n1 382 463 habitants · traits sur E · bandes de scénarios sur P")
    ax.legend(ncols=2, loc="lower right")
    fig.subplots_adjust(bottom=.18)
    return fig


def figure_statuts(table, services):
    fig, ax = plt.subplots(figsize=(9, 5))
    d = table[table.seuil_min.eq(30)].set_index("service").loc[services]
    ax.bar(d.index.map(LABELS), d.desservie, color=COLORS[0], label="Desservie")
    ax.bar(d.index.map(LABELS), d.L, bottom=d.desservie, color=COLORS[1], label="Au-dessus de 30 min")
    ax.bar(d.index.map(LABELS), d.U, bottom=d.E, color="#BBBBBB", hatch="///", label="Sans estimation")
    ax.set(ylabel="Population (hab.)", title="F2.2 — Situation à 30 minutes\n1 382 463 habitants par service")
    ax.legend(ncols=3, loc="upper center", bbox_to_anchor=(.5, -.16))
    fig.subplots_adjust(bottom=.29)
    return fig


def figure_bornes(table, services, thresholds):
    fig, axes = plt.subplots(1, len(thresholds), figsize=(11, 4.5), sharex=True, sharey=True)
    for ax, tau in zip(axes, thresholds):
        d = table[table.seuil_min.eq(tau)].set_index("service").loc[services]
        ax.hlines(d.index.map(LABELS), d.L_sur_P*100, d.L_U_sur_P*100, color=COLORS[0], lw=2)
        ax.scatter(d.L_sur_P*100, d.index.map(LABELS), color=COLORS[0], s=16)
        ax.scatter(d.L_U_sur_P*100, d.index.map(LABELS), facecolor="white", edgecolor=COLORS[0], s=22)
        ax.set(title=f"{tau} min", xlim=(0, 100), xlabel="% de P")
    fig.suptitle("F2.3 — Bornes de la part mal desservie\nP = 1 382 463 habitants · les intervalles reflètent les temps manquants")
    fig.subplots_adjust(left=.17, bottom=.18, top=.76)
    return fig


def figure_carte(table, services, column, title, label, maximum, provinces):
    import matplotlib.colors as mcolors
    from matplotlib.cm import ScalarMappable
    from matplotlib.patches import Patch

    fig, axes = plt.subplots(2, 3, figsize=(10, 7))
    colormap = "viridis"
    for ax, service in zip(axes.flat, services):
        d = table[table.service.eq(service)]
        provinces.boundary.plot(ax=ax, color="#AAAAAA", linewidth=.45)
        d.plot(ax=ax, column=column, cmap=colormap, vmin=0, vmax=maximum, linewidth=.18,
               edgecolor="#444444", missing_kwds=dict(color="#BDBDBD", hatch="///"))
        ax.set_title(LABELS[service], fontsize=10)
        ax.set_axis_off()
        ax.annotate("N", xy=(.92,.85), xytext=(.92,.72), xycoords="axes fraction",
                    ha="center", arrowprops={"arrowstyle":"->", "lw":1}, fontsize=7)
        x, y = -6.02, 34.74
        ax.plot([x,x+.218],[y,y], color="black", lw=1)
        ax.text(x, y-.04, "≈ 20 km", fontsize=6, va="top")
    axes.flat[-1].axis("off")
    axes.flat[-1].legend(handles=[
        Patch(facecolor="#BDBDBD", hatch="///", label="Indicateur indisponible"),
        Patch(facecolor="white", edgecolor="#AAAAAA", label="Contour provincial"),
    ], loc="center", fontsize=8)
    fig.suptitle(title + "\n108/129 communes cartographiées · 21 sans polygone apparié", fontsize=12)
    cax = fig.add_axes([.25,.125,.5,.024])
    fig.colorbar(ScalarMappable(norm=mcolors.Normalize(0, maximum), cmap=colormap), cax=cax,
                 orientation="horizontal", label=label)
    fig.subplots_adjust(bottom=.23, top=.84, left=.05, right=.96, wspace=.14, hspace=.28)
    return fig


def figure_boites(trajets, services):
    fig, axes = plt.subplots(2, 3, figsize=(11, 7), sharey=True)
    provinces = sorted(trajets.province.unique())
    for ax, service in zip(axes.flat, services):
        d = trajets[trajets.service.eq(service)]
        series = [d.loc[d.province.eq(province), "minutes_reseau"].dropna() for province in provinces]
        ax.boxplot(series, tick_labels=provinces, showfliers=False, patch_artist=True,
                   boxprops=dict(facecolor="#D1E8F5"), medianprops=dict(color=COLORS[0]))
        ax.tick_params(axis="x", labelrotation=40, labelsize=6)
        ax.set(title=LABELS[service], ylim=(0, trajets.minutes_reseau.max() * 1.02), ylabel="Temps (min)")
    axes.flat[-1].axis("off")
    fig.suptitle("F2.6 — Distribution du temps minimal par province\n7 817 trajets estimés · quantiles non pondérés des douars · sans trajet exclu")
    fig.subplots_adjust(bottom=.14, top=.84, hspace=.65, wspace=.3)
    return fig


def figure_rattachements(demand, supply, services):
    fig, axes = plt.subplots(2, 3, figsize=(10, 6.6), sharex=True)
    import numpy as np
    maximum = max(demand.ecart_origine_m.max(), supply.ecart_etab_m.max())
    bins = np.linspace(0, maximum, 65)
    axes.flat[0].hist(demand.ecart_origine_m.dropna(), bins=bins, color=COLORS[0])
    axes.flat[0].set_title("Demande · 3 017 douars", fontsize=9)
    for ax, service in zip(axes.flat[1:], services):
        data = supply[supply.service.eq(service)]
        ax.hist([data[data.admis].ecart_etab_m.dropna(), data[~data.admis].ecart_etab_m.dropna()],
                bins=bins, stacked=True, color=[COLORS[2], "#B8B8B8"], label=["Admis", "Rejeté"])
        ax.set_title(f"{LABELS[service]} · {len(data)} candidats", fontsize=9)
    for ax in axes.flat:
        ax.axvline(1000, color="#222222", linestyle=":")
        ax.set(xlabel="Écart au nœud (m)", ylabel="Nombre")
    axes.flat[1].legend(fontsize=7)
    fig.suptitle("F3.1 — Rattachement au réseau · seuil de 1 000 m\nDemande unique et offre des cinq vues")
    fig.subplots_adjust(bottom=.14, top=.84, hspace=.57, wspace=.32)
    return fig


def figure_rejets(summary):
    rejected = summary[summary.scenario.eq("historique")].sort_values("motif")
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.5))
    reasons = rejected.service.map(LABELS) + " · " + rejected.motif.str.replace("_", " ").str.lower()
    for ax, col, label in zip(axes, ["douars", "population"], ["Lignes douar-service", "Habitants par vue"]):
        ax.barh(reasons, rejected[col], color="#777777", hatch="///")
        ax.set_xlabel(label)
    axes[1].tick_params(axis="y", labelleft=False)
    fig.suptitle("F3.2 — Motifs des exclusions historiques\nUn douar peut figurer dans plusieurs vues de service")
    fig.subplots_adjust(left=.38, bottom=.19, top=.80, wspace=.26)
    return fig


def figure_points_demande(demand, supply, provinces):
    fig, ax = plt.subplots(figsize=(9.5, 6))
    provinces.boundary.plot(ax=ax, color="#B8B8B8", lw=.6)
    for i, (mode, group) in enumerate(demand.groupby("mode")):
        distinct = group.drop_duplicates(["longitude","latitude"])
        ax.scatter(distinct.longitude, distinct.latitude, s=8, alpha=.6,
                   color=COLORS[i] if mode != "NON_RATTACHE" else "#777777", label=mode.replace("_"," ").title())
    for status, group in supply.drop_duplicates(["id_etablissement","admis"]).groupby("admis"):
        ax.scatter(group.longitude_etab, group.latitude_etab, s=13, alpha=.55, facecolors="none",
                   edgecolors=COLORS[3] if status else "#555555", marker="o" if status else "s",
                   label="Établissement admis" if status else "Établissement rejeté")
    ax.legend(fontsize=8, loc="upper right")
    ax.set(xlabel="Longitude (°)", ylabel="Latitude (°)",
           title="F3.3 — Origines et offre contrôlées\n3 017 douars · offre dédoublonnée entre santé et cliniques")
    ax.annotate("N", xy=(.94,.90), xytext=(.94,.80), xycoords="axes fraction", ha="center",
                arrowprops={"arrowstyle":"->"})
    ax.plot([-6.05,-5.832],[34.76,34.76],color="black",lw=2)
    ax.text(-6.05,34.73,"≈ 20 km",fontsize=8, va="top")
    fig.subplots_adjust(bottom=.17)
    return fig


def figure_offre_province(table, provinces, services):
    fig, ax = plt.subplots(figsize=(10, 5))
    x = list(range(len(provinces)))
    for i, service in enumerate(services):
        rows = table[table.service.eq(service)].set_index("province").admis.reindex(provinces, fill_value=0)
        ax.bar([j + (i-2)*.15 for j in x], rows, width=.15, color=COLORS[i], label=LABELS[service])
    ax.set_xticks(x, provinces, rotation=22, ha="right")
    ax.set(ylabel="Établissements admis (nombre)", title="F3.4 — Offre admise par province\n8 provinces · 5 vues · cliniques incluses en santé")
    ax.legend(ncols=3, fontsize=8)
    fig.subplots_adjust(bottom=.27)
    return fig


def figure_noeuds_partages(summary):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.hist(summary.douars, bins=range(1, int(summary.douars.max())+2), color=COLORS[0])
    ax.set(xlabel="Douars par nœud", ylabel="Nœuds (nombre)", yscale="log",
           title=f"F3.5 — Mutualisation des nœuds de départ\n{len(summary)} nœuds rattachés · axe vertical logarithmique")
    fig.subplots_adjust(bottom=.19)
    return fig


def figure_od_direct(direct):
    fig, ax = plt.subplots(figsize=(7.5,4.7))
    data=direct.dropna(subset=["od_s"])
    ax.scatter(data.direct_s/60,data.od_s/60,s=3,alpha=.24,color=COLORS[0])
    ax.plot([0,60],[0,60],color="#333333",lw=.8,label="y = x")
    small=ax.inset_axes([.14,.61,.33,.23])
    small.scatter(data.direct_s/60,data.ecart_min*1e12,s=2,color=COLORS[1])
    small.set_title("Résidus · ×10⁻¹² min",fontsize=7)
    small.tick_params(labelsize=6)
    ax.set(xlabel="Dijkstra direct (min)",ylabel="Matrice OD (min)",xlim=(0,61),ylim=(0,61),
           title=f"F4.1 — Correspondance des temps\n{len(data):,} paires sous 60 min sur {len(direct):,} tests stratifiés")
    ax.legend(loc="lower right")
    fig.subplots_adjust(bottom=.20)
    return fig


def figure_od_nombre(counts, services, grid):
    fig,axes=plt.subplots(2,3,figsize=(10,6),sharey=True)
    for ax,service in zip(axes.flat,services):
        data=counts[counts.service.eq(service)]
        ax.boxplot([data[data.seuil_min.eq(tau)].n_etablissements for tau in grid],tick_labels=grid,
                   showfliers=False,patch_artist=True,boxprops={"facecolor":"#D1E8F5"})
        ax.set(title=LABELS[service],xlabel="Seuil (min)",ylabel="Établissements (nombre)")
        ax.set_ylim(0,max(1,counts.n_etablissements.max()*1.04))
    axes.flat[-1].axis("off")
    fig.suptitle(f"F4.2 — Offre accessible par nœud de départ\n{counts.origin_node_id.nunique()} nœuds rattachés · zéros conservés")
    fig.subplots_adjust(bottom=.13,top=.84,hspace=.52,wspace=.33)
    return fig


def figure_od_lots(profile):
    fig,ax=plt.subplots(figsize=(8,4.8))
    ax.plot(profile.lot,profile.calc_s,marker="o",color=COLORS[0],label="Durée mesurée")
    ax.set(xlabel="Nœuds cibles par lot",ylabel="Durée du calcul (s)",ylim=(0,None))
    ax2=ax.twinx()
    ax2.plot(profile.lot,profile.memoire_processus_pic_octets/1e6,"s-",color=COLORS[1],label="Pic cumulé du processus")
    ax2.plot(profile.lot,profile.tampon_theorique_octets/1e6,"^--",color=COLORS[2],label="Taille théorique du tampon")
    ax2.set(ylabel="Mémoire (Mo décimaux)",ylim=(0,None))
    handles1,labels1=ax.get_legend_handles_labels()
    handles2,labels2=ax2.get_legend_handles_labels()
    ax.legend(handles1+handles2,labels1+labels2,fontsize=8,loc="lower center")
    fig.suptitle("F4.3 — Profilage de la matrice OD\nQuatre tailles de lot exécutées dans le même processus")
    fig.subplots_adjust(bottom=.19,right=.85,top=.82)
    return fig


def figure_od_ecarts(required):
    fig, axes=plt.subplots(1,2,figsize=(10,4.7))
    data=required.ecart_stable_od_min.dropna()
    axes[0].hist(data * 1e11,bins=36,color=COLORS[0])
    axes[0].set(xlabel="Écart OD stable − historique (×10⁻¹¹ min)",ylabel="Lignes douar-service",
                yscale="log",title=f"Lignes appariées · N = {len(data):,}")
    missing=int(required.ecart_stable_od_min.isna().sum())
    beyond=int(required.temps_historique_min.gt(60).sum())
    axes[1].bar(["OD stable absente","Historique > 60 min"],[missing,beyond],
                color=["#888888","#BDBDBD"],hatch="///")
    axes[1].set(ylabel="Lignes (nombre)",title="Deux comptes pouvant se recouper")
    axes[1].tick_params(axis="x",labelrotation=12,labelsize=8)
    fig.suptitle(f"F4.4 — Matrice à 60 minutes et minima publiés\n{len(required):,} trajets historiques · origine dépendante du service dans l’ancien scénario")
    fig.subplots_adjust(bottom=.25,top=.74,wspace=.43)
    return fig


def figure_od_spy(pairs, origins, targets):
    from scipy.sparse import csr_matrix
    import numpy as np
    row={x:i for i,x in enumerate(origins)}
    col={x:i for i,x in enumerate(targets)}
    sparse=csr_matrix((np.ones(len(pairs)),(pairs.origin_node_id.map(row),pairs.destination_node_id.map(col))),
                      shape=(len(origins),len(targets)))
    fig,ax=plt.subplots(figsize=(8,6))
    ax.spy(sparse,markersize=.34,color=COLORS[0])
    ax.xaxis.tick_bottom()
    ax.set(xlabel="Nœuds cibles (rang)",ylabel="Nœuds d’origine (rang)",
           title=f"F4.5 — Paires accessibles à 60 minutes\n{len(origins)} origines × {len(targets)} cibles · {len(pairs):,} paires")
    fig.subplots_adjust(bottom=.17,top=.83)
    return fig


def figure_sfca_boxes(scored,services,thresholds):
    fig,axs=plt.subplots(2,3,figsize=(10,6),sharey=True)
    st=scored.query("scenario == 'stable'")
    for ax,s in zip(axs.flat,services):
        ax.boxplot([st[(st.service==s)&(st.seuil_min==t)].score_10000.dropna() for t in thresholds],tick_labels=thresholds,showfliers=False)
        ax.set(title=LABELS[s],xlabel="Seuil (min)",ylabel="Établ./10 000 hab.")
    axs.flat[-1].axis("off")
    fig.suptitle("F5.2 — Scores 2SFCA par seuil · 1 590 douars évaluables par service")
    fig.subplots_adjust(bottom=.15,top=.84,hspace=.56,wspace=.34)
    return fig


def figure_sfca_lorenz(table,stats,services):
    fig,ax=plt.subplots(figsize=(7,5))
    ax.plot([0,1],[0,1],"--",color="#777777",label="Égalité")
    base=stats.query("scenario == 'stable' and seuil_min == 30").set_index("service")
    for color,s in zip(COLORS,services):
        d=table[table.service.eq(s)]
        ax.plot(d.part_pop,d.part_acces,color=color,label=f"{LABELS[s]} · Gini {base.loc[s,'gini']:.2f}")
    ax.set(xlabel="Part cumulée des habitants évalués",ylabel="Part cumulée de l’accessibilité pondérée",
           title="F5.3 — Concentration de l’accessibilité à 30 min\n793 281 habitants évaluables par service")
    ax.legend(fontsize=8)
    fig.subplots_adjust(bottom=.18)
    return fig


def figure_sfca_relation(scored):
    table=scored.query("scenario == 'stable' and service == 'sante' and seuil_min == 30").dropna(subset=["min_stable_min","score"])
    fig,ax=plt.subplots(figsize=(8,5))
    for i,(name,g) in enumerate(table.groupby("province")):
        ax.scatter(g.min_stable_min,g.score_10000,s=7,alpha=.55,label=name,color=plt.cm.tab10(i))
    ax.set(xlabel="Temps minimal (min)",ylabel="Établissements pour 10 000 hab.",
           title=f"F5.4 — Temps minimal et 2SFCA en santé OSM\n{len(table)} douars avec minimum joignable · seuil 30 min")
    ax.legend(ncols=2,fontsize=7)
    fig.subplots_adjust(bottom=.18)
    return fig


def figure_sfca_sensitivity(data,services):
    order=[f"{row.scenario} · {row.seuil_min} min" for row in data[["scenario","seuil_min"]].drop_duplicates().itertuples()]
    d=data.assign(variante=data.scenario+" · "+data.seuil_min.astype(str)+" min").pivot(index="variante",columns="service",values="spearman").reindex(index=order,columns=services)
    fig,ax=plt.subplots(figsize=(8.8,5.3))
    im=ax.imshow(d.to_numpy(float),vmin=-1,vmax=1,cmap="PuOr")
    ax.set_xticks(range(len(services)),[LABELS[s] for s in services],rotation=18)
    ax.set_yticks(range(len(d)),d.index)
    for i in range(len(d)):
        for j in range(len(services)):
            v=d.iloc[i,j]
            ax.text(j,i,"n.d." if v!=v else f"{v:.2f}",ha="center",va="center",fontsize=8,
                    color="white" if abs(v)>.7 else "black")
    ax.set_title("F5.5 — Stabilité du classement communal\nRéférence stable à 30 min · coefficient de Spearman")
    fig.colorbar(im,ax=ax,label="Corrélation")
    fig.subplots_adjust(bottom=.19,left=.30,right=.90)
    return fig


def figure_sfca_conservation(stats,services):
    fig,ax=plt.subplots(figsize=(9,4.5))
    d=stats[stats.scenario.eq("stable")]
    for i,(tau,g) in enumerate(d.groupby("seuil_min")):
        series=g.set_index("service").reindex(services)
        ax.bar([j+(i-1.5)*.18 for j in range(len(services))],series.erreur_relative*1e15,.18,label=f"{tau} min")
    ax.set_xticks(range(len(services)),[LABELS[s] for s in services])
    ax.set(ylabel="Erreur relative (×10⁻¹⁵)",title="F5.6 — Conservation de l’offre 2SFCA\n20 contrôles sur le scénario stable · cible < 10⁻⁹")
    ax.legend(ncols=4)
    fig.subplots_adjust(bottom=.18)
    return fig


def figures_typologie(grid,best,silhouette,proj,variance,model,centers,features,geo,provinces,ari,matrix,scaled,population,detour):
    import numpy as np

    figures=[]
    d=grid[grid.scenario.eq("reference")]
    n=len(proj)
    def make(nr,slug,title,src,legend,size=(8,5)):
        fig,ax=plt.subplots(figsize=size)
        fig.suptitle(f"F6.{nr} — {title}\n{n} communes classées dans la référence · 129 dans le référentiel")
        fig.subplots_adjust(bottom=.21,top=.82)
        figures.append((f"F6.{nr}_{slug}",fig,src,legend))
        return fig,ax
    _,ax=make(1,"coude","Coude de l’inertie","typologie_k.csv","Diminution de l’inertie selon le nombre de classes.")
    for name,g in grid.groupby("scenario"): ax.plot(g.k,g.inertie,"o-",label=name,alpha=.7)
    ax.axvline(best,color="#555555",ls=":")
    ax.set(xlabel="Nombre de classes k",ylabel="Inertie totale",ylim=(0,None))
    ax.legend(ncols=2,fontsize=7)
    _,ax=make(2,"silhouette_db","Silhouette et Davies–Bouldin","typologie_k.csv","Les deux critères sont utilisés avec le coude et la taille des classes.")
    ax2=ax.twinx()
    ax.plot(d.k,d.silhouette,"o-",color=COLORS[0],label="Silhouette")
    ax2.plot(d.k,d.davies_bouldin,"s--",color=COLORS[1],label="Davies–Bouldin")
    ax.axvline(best,color="#555555",ls=":")
    ax.set(xlabel="k",ylabel="Silhouette")
    ax2.set_ylabel("Davies–Bouldin")
    _,ax=make(3,"silhouette_classes","Silhouette par classe","typologie_silhouette.csv","Dispersion des scores individuels de silhouette.")
    start=0
    for cl,g in silhouette.groupby("classe"):
        ordered=sorted(g.silhouette)
        ax.barh(range(start,start+len(g)),ordered,color=plt.cm.tab10(int(cl)-1),label=f"Classe {cl}")
        start+=len(g)+1
    ax.set(xlabel="Silhouette",ylabel="Communes ordonnées")
    ax.legend(fontsize=8)
    _,ax=make(4,"acp","Projection des communes","typologie_acp.csv","Projection ACP des variables standardisées du modèle retenu.")
    for cl,g in proj.groupby("classe"):
        ax.scatter(g.axe_1,g.axe_2,label=f"Classe {cl}",color=plt.cm.tab10(int(cl)-1),s=24)
    ax.set(xlabel=f"Axe 1 · {variance[0]:.1%}",ylabel=f"Axe 2 · {variance[1]:.1%}")
    ax.legend(fontsize=8)
    labels={"moyenne_ponderee_min_primaire":"Temps primaire","moyenne_ponderee_min_sante":"Temps santé",
            "sfca_primaire":"2SFCA primaire","sfca_sante":"2SFCA santé","L_sur_E_sante":"Part > seuil santé"}
    fig,ax=make(5,"centroides_z","Centroïdes standardisés","typologie_profils.csv","Écarts des centres en unités standardisées.")
    im=ax.imshow(model.cluster_centers_,cmap="RdBu_r",vmin=-max(1,np.abs(model.cluster_centers_).max()),vmax=max(1,np.abs(model.cluster_centers_).max()),aspect="auto")
    ax.set_xticks(range(len(features)),[labels.get(x,x) for x in features],rotation=24,ha="right")
    ax.set_yticks(range(len(centers)),[f"Classe {x}" for x in centers.classe])
    fig.colorbar(im,ax=ax,label="Score z")
    fig,ax=make(6,"profils","Profils dans les unités d’origine","typologie_profils.csv","Les unités sont indiquées pour chaque variable.",(9,5))
    ax.axis("off")
    vals=[[f"{x:.1%}" if f.startswith("L_sur") else f"{x:.2f}" for x,f in zip(row,features)] for row in centers[features].to_numpy()]
    t=ax.table(cellText=vals,colLabels=[labels.get(x,x)+("\n(min)" if x.startswith("moyenne") else ("\n(établ./10 000 hab.)" if x.startswith("sfca") else "\n(%)")) for x in features],
               rowLabels=[f"Classe {x}" for x in centers.classe],loc="center",cellLoc="center")
    t.auto_set_font_size(False)
    t.set_fontsize(8)
    t.scale(1,2)
    fig,ax=make(7,"carte","Typologie territoriale","typologie_carte.geojson","Classes sur 108 polygones disponibles et statut explicite des communes non classées.")
    provinces.boundary.plot(ax=ax,color="#AAAAAA",linewidth=.7)
    for cl,g in geo[geo.classe.notna()].groupby("classe"):
        g.plot(ax=ax,color=plt.cm.tab10(int(cl)-1),edgecolor="#444444",linewidth=.2)
    unknown=geo[geo.classe.isna()]
    if len(unknown): unknown.plot(ax=ax,color="#BDBDBD",edgecolor="#555555",hatch="///",linewidth=.3)
    from matplotlib.patches import Patch
    patches=[Patch(color=plt.cm.tab10(i),label=f"Classe {i+1}") for i in range(best)]
    patches.append(Patch(facecolor="#BDBDBD",hatch="///",label="Non classée"))
    ax.legend(handles=patches,ncols=3,fontsize=8)
    ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)")
    ax.annotate("N",xy=(.95,.90),xytext=(.95,.78),xycoords="axes fraction",ha="center",arrowprops={"arrowstyle":"->"})
    ax.plot([-6.05,-5.832],[34.74,34.74],color="black",lw=1.5)
    ax.text(-6.05,34.71,"≈ 20 km",fontsize=7)
    fig,ax=make(8,"ari","Accord entre les variantes","typologie_ari.csv","Indice de Rand ajusté sur les communes classées dans les deux variantes.")
    x=ari.pivot(index="scenario_a",columns="scenario_b",values="ari")
    im=ax.imshow(x,vmin=-1,vmax=1,cmap="PuOr")
    ax.set_xticks(range(len(x)),x.columns,rotation=32,ha="right")
    ax.set_yticks(range(len(x)),x.index)
    fig.colorbar(im,ax=ax,label="ARI")
    fig.subplots_adjust(bottom=.28,left=.26)
    fig,ax=make(9,"correlations","Corrélations du jeu retenu","typologie_correlation.csv","Corrélations de Pearson préalables à la standardisation.")
    im=ax.imshow(matrix.corr(),vmin=-1,vmax=1,cmap="RdBu_r")
    names=[labels.get(x,x) for x in features]
    ax.set_xticks(range(len(names)),names,rotation=30,ha="right")
    ax.set_yticks(range(len(names)),names)
    fig.colorbar(im,ax=ax,label="Corrélation")
    fig.subplots_adjust(left=.27,bottom=.27)
    fig,ax=make(10,"standardisation","Distributions et indice de détour","typologie_standardisation.csv","Scores z des variables et séparation des ratios inévaluables au-dessous de 100 m.",(10,5))
    ax.set_visible(False)
    one=fig.add_subplot(121)
    two=fig.add_subplot(122)
    one.boxplot(scaled,tick_labels=names,showfliers=False)
    one.tick_params(axis="x",rotation=30,labelsize=7)
    one.set(ylabel="Score z",title="Variables standardisées")
    values=detour.detour.dropna().clip(upper=8)
    two.hist(values,bins=33,color=COLORS[0])
    two.set(xlabel="Ratio (≥ 8 en dernière classe)",ylabel="Trajets",title=f"Détour corrigé · {detour.detour.isna().sum()} exclus")
    fig.subplots_adjust(bottom=.28,top=.77,wspace=.32)
    _,ax=make(11,"population","Population et classes par province","typologie_population.csv","Les communes sans classe restent comptées et visibles.")
    bottom=np.zeros(len(population))
    for i,key in enumerate(population.columns):
        color="#BDBDBD" if key=="Non classée" else plt.cm.tab10(i)
        ax.bar(population.index,population[key],bottom=bottom,color=color,label=key)
        bottom+=population[key].to_numpy()
    ax.tick_params(axis="x",rotation=22,labelsize=8)
    ax.set(ylabel="Population RGPH (hab.)")
    ax.legend(fontsize=7)
    return figures


def figures_mclp(data, by_province, sites, basins, freq, geography):
    import numpy as np

    figset=[]
    s=data.query("service == 'sante' and variante == 'standard'")
    focus=s.query("seuil_min == 30 and p == 3")
    chosen=sites[sites.id_scenario.isin(focus.query("objectif == 'regional'").id_scenario)]
    def make(i,slug,title,table,legend,size=(9,5)):
        fig,ax=plt.subplots(figsize=size)
        ax.set_title(f"F7.{i} — {title}\nSanté OSM · demande évaluée {int(s.E.iloc[0]):,} habitants")
        fig.subplots_adjust(bottom=.23)
        figset.append((f"F7.{i}_{slug}",fig,table,legend))
        return fig,ax
    _,ax=make(1,"gains","Gain net selon le nombre de sites","scenarios_mclp.csv","Courbes de gain régional par seuil.")
    for (t,o),rows in s[s.objectif.ne("plancher")].groupby(["seuil_min","objectif"]):
        if o=="regional": ax.plot(rows.p,rows.gain_net,"o-",label=f"{t} min")
    ax.set(xlabel="Sites p (nombre)",ylabel="Gain net (habitants)",ylim=(0,None))
    ax.legend()
    _,ax=make(2,"efficacite_equite","Efficacité régionale et équité","scenarios_mclp.csv","Solutions par seuil à trois sites.")
    for obj,g in s[s.p.eq(3)].groupby("objectif"):
        ax.scatter(g.apres,g.province_min*100,label=obj,s=32)
    for tau,g in s[s.p.eq(3)].groupby("seuil_min"):
        ax.plot(g.apres,g.province_min*100,"--",alpha=.4)
        ax.annotate(f"{tau} min",(g.apres.iloc[0],g.province_min.iloc[0]*100),fontsize=8)
    ax.set(xlabel="Habitants couverts après implantation",ylabel="Couverture provinciale minimale (%)")
    ax.legend()
    _,ax=make(3,"provinces_avant_apres","Couverture par province à 30 min","mclp_provinces.csv","Référence et variantes d’objectif pour trois sites.")
    df=by_province.merge(focus[["id_scenario","objectif"]],on="id_scenario")
    c=df.pivot(index="province",columns="objectif",values="taux_apres")*100
    c.insert(0,"avant",df.drop_duplicates("province").set_index("province").taux_avant*100)
    c.plot.bar(ax=ax,color=COLORS[:len(c.columns)])
    ax.set(ylabel="Couverture (% de E)",xlabel="",ylim=(0,100))
    ax.tick_params(axis="x",rotation=22,labelsize=8)
    fig,ax=make(4,"sites_bassins","Sites et bassins à 30 minutes","mclp_bassins_sante.csv","Trois sites analytiques pour le scénario santé régional.")
    geography.boundary.plot(ax=ax,color="#AAAAAA",linewidth=.6)
    for i,(name,g) in enumerate(basins.groupby("etat")):
        ax.scatter(g.longitude,g.latitude,s=9,c=COLORS[i],label=name,alpha=.65)
    ax.scatter(chosen.lon,chosen.lat,s=110,c="#191919",marker="*",label="Site retenu")
    ax.legend(fontsize=8)
    ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)")
    ax.annotate("N",xy=(.95,.90),xytext=(.95,.78),xycoords="axes fraction",ha="center",arrowprops={"arrowstyle":"->"})
    ax.plot([-6.05,-5.832],[34.74,34.74],color="black",lw=1.5)
    ax.text(-6.05,34.71,"≈ 20 km",fontsize=7)
    fig,ax=make(5,"sensibilite","Gain selon le seuil et le nombre de sites","scenarios_mclp.csv","Gains nets des scénarios régionaux par seuil et budget en sites.")
    z=s.query("objectif == 'regional'").pivot(index="seuil_min",columns="p",values="gain_net")
    im=ax.imshow(z,cmap="viridis",vmin=0)
    ax.set_xticks(range(len(z.columns)),z.columns)
    ax.set_yticks(range(len(z)),z.index)
    ax.set(xlabel="Sites p (nombre)",ylabel="Seuil (min)")
    fig.colorbar(im,ax=ax,label="Gain net (habitants)")
    _,ax=make(6,"frequence","Sites sélectionnés le plus souvent","mclp_frequences.csv","Fréquence dans la grille des services, seuils et budgets.")
    g=freq.nlargest(15,"frequence").sort_values("frequence")
    ax.barh(g.site_id,g.frequence,color=COLORS[0])
    ax.set(xlabel="Sélections dans la grille (nombre)",ylabel="Code de site")
    ax.title.set_text("F7.6 — Fréquence de sélection des sites\nTous services · 15 sites les plus fréquents")
    _,ax=make(7,"residuel","Population restant à desservir","mclp_provinces.csv","Résidu à 30 minutes après trois sites régionaux.")
    g=df.query("objectif=='regional'")
    ax.bar(g.province,g.hors_seuil,label="Hors seuil",color=COLORS[1])
    ax.bar(g.province,g.U,bottom=g.hors_seuil,label="Sans estimation",color="#B8B8B8",hatch="///")
    ax.set(ylabel="Habitants")
    ax.tick_params(axis="x",rotation=22,labelsize=8)
    ax.legend()
    _,ax=make(8,"objectifs","Comparaison des objectifs à trois sites","scenarios_mclp.csv","Couverture à 30 min selon l’objectif et le plancher d’équité.")
    ax.axis("off")
    tab=ax.table(cellText=[[r.objectif,f"{r.gain_net:,}",f"{r.province_min:.1%}",f"{r.taux_apres:.1%}"] for r in focus.itertuples()],
                 colLabels=["Objectif","Gain net (hab.)","Minimum provincial","Taux régional"],loc="center",cellLoc="center")
    tab.auto_set_font_size(False);tab.set_fontsize(9);tab.scale(1,2)
    return figset


def figure_ch5_capture(path):
    bitmap=plt.imread(path)
    h,w=bitmap.shape[:2]
    fig,ax=plt.subplots(figsize=(10, min(12, 10*h/w+1)))
    ax.axis("off")
    ax.imshow(bitmap)
    fig.suptitle("F8.1 — Dashboard Streamlit · "+path.stem)
    fig.subplots_adjust(bottom=.09,top=.92,left=.02,right=.98)
    return fig


def figure_ch5_controls(data):
    fig,ax=plt.subplots(figsize=(9,4.6))
    ax.axis("off")
    cells=ax.table(cellText=data.to_numpy().tolist(),colLabels=["Étape","Statut","Contrôles au vert"],
                   cellLoc="center",colWidths=[.22,.37,.34],loc="center")
    cells.auto_set_font_size(False);cells.set_fontsize(10);cells.scale(1,1.55)
    for i,row in enumerate(data.itertuples(),1):
        cells[i,1].set_facecolor("#D8EFE7" if row.statut.startswith("OK") else "#F0D6C1")
    ax.set_title("F8.2 — Contrôles du chapitre 5\n8 étapes · le contrôle historique de l’étape 4 reste dans le journal")
    return fig


def figure_ch5_synthesis(sfca,classes,sites,outline):
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.patches import Patch

    fig,axes=plt.subplots(1,3,figsize=(12,4.5))
    for ax in axes:
        outline.boundary.plot(ax=ax,color="#AAAAAA",linewidth=.45)
        ax.set_axis_off()
        ax.annotate("N",xy=(.93,.87),xytext=(.93,.74),xycoords="axes fraction",ha="center",
                    arrowprops={"arrowstyle":"->"},fontsize=7)
        ax.plot([-6.05,-5.832],[34.74,34.74],color="black",lw=1)
        ax.text(-6.05,34.71,"≈ 20 km",fontsize=6)
    maximum=max(1,sfca.score_10000.max())
    sfca.plot(ax=axes[0],column="score_10000",cmap="viridis",vmin=0,vmax=maximum,
              missing_kwds={"color":"#BBBBBB","hatch":"///"},linewidth=.2)
    fig.colorbar(ScalarMappable(norm=Normalize(0,maximum),cmap="viridis"),ax=axes[0],
                 orientation="horizontal",fraction=.05,pad=.04,label="Établ. pour 10 000 hab.")
    for value,geo in classes[classes.classe.notna()].groupby("classe"):
        geo.plot(ax=axes[1],color=plt.cm.tab10(int(value)-1),linewidth=.3)
    unknown=classes[classes.classe.isna()]
    unknown.plot(ax=axes[1],color="#BBBBBB",hatch="///",edgecolor="#555555",linewidth=.2)
    axes[1].legend(handles=[Patch(color=plt.cm.tab10(i-1),label=str(i)) for i in sorted(classes.classe.dropna().astype(int).unique())],
                   title="Classes",fontsize=6,ncols=2,loc="lower right")
    axes[2].scatter(sites.geometry.x,sites.geometry.y,marker="*",s=80,color=COLORS[3])
    for ax,title in zip(axes,["2SFCA santé","Typologie communale","Trois sites MCLP santé"]): ax.set_title(title,fontsize=10)
    fig.suptitle("F8.3 — Indicateurs et scénarios régionaux à 30 min\n108/129 polygones appariés · hachures : score indisponible ou commune non classée")
    fig.subplots_adjust(top=.78,bottom=.16,wspace=.20)
    return fig


def figures_scientifiques(sensitivity,strata):
    import numpy as np
    fig,axes=plt.subplots(1,3,figsize=(12,5))
    for ax,col,title in zip(axes,["eloignement_pp","sfca_delta","gain_delta"],
                            ["Part éloignée (points)","2SFCA (établ. / 10 000 hab.)","Gain MCLP (hab.)"]):
        values=sensitivity[col]
        y=np.arange(len(sensitivity))
        ax.barh(y,values.fillna(0),color=[COLORS[0] if v>=0 else COLORS[3] for v in values.fillna(0)])
        for j,v in enumerate(values):
            if np.isnan(v): ax.text(0,j,"n.d.",ha="left",va="center",fontsize=8,color="#555555")
        ax.axvline(0,color="#777777",lw=.7)
        ax.set_yticks(y,sensitivity.variante if ax==axes[0] else [""]*len(y))
        ax.set_xlabel(title)
    fig.suptitle("FV.2 — Sensibilité santé OSM\nRéférence à 30 minutes · trois candidats pour le MCLP")
    fig.subplots_adjust(left=.25,bottom=.16,top=.79,wspace=.32)
    second,ax=plt.subplots(figsize=(10,5))
    mode=strata.pivot(index="province",columns="mode",values="population").fillna(0)
    mode=mode.div(mode.sum(axis=1),axis=0)*100
    mode.plot.bar(stacked=True,ax=ax,color=[COLORS[0],COLORS[2],"#B8B8B8"],edgecolor="#333333",linewidth=.25)
    ax.set(ylabel="Population provinciale du référentiel (%)",xlabel="",ylim=(0,100),
           title="FV.3 — Périmètre évalué selon la province et le mode d’origine\n1 382 463 habitants · le gris signale une absence de rattachement")
    ax.tick_params(axis="x",rotation=22,labelsize=8)
    ax.legend(fontsize=8)
    second.subplots_adjust(bottom=.28)
    return fig,second
