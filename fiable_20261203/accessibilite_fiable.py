"""Accessibilité hybride DataThon sur le graphe local du scénario fiable."""
import argparse
from collections import Counter
from hashlib import file_digest
import json
import math
from pathlib import Path
import pickle
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from cartes_fiable import map_html

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
PROCESSED = ROOT / "data/processed"
AUDIT = PROCESSED / "audit_fiable/audit_20261203"
V5 = PROCESSED / "accessibilite_hybride/v5_20261203"
BASE = PROCESSED / "fiable"
OPT = BASE / "accessibility/accessibility/optimized"
NETWORK = BASE / "geolocation/network/ttah_road_network.graphml"
POP = ROOT / "data/raw/population/douars_ttah_rgph2024.csv"
EXTERNAL = ROOT / "data/external"
COMMUNES = EXTERNAL / "communes_ttah_adm3_20261126.geojson"
PROVINCES = EXTERNAL / "provinces_ttah.geojson"
NATIONAL = POP.parent / "accessibilite-services-douars-ruraux-maroc-rgph-2024.geojson"
REFS = PROCESSED / "referentiels_geo"
OFFICIAL_HEALTH = REFS / "etablissements_sanitaires_ttah.csv"
OPT_TIMES = OPT / "douars_accessibilite_optimized.csv"
QUALIFIED = BASE / "douars_fiables.csv"
THRESHOLD = 1000
UTM = Transformer.from_crs(4326,32630,always_xy=True)
SERVICES = {
    "primaire":"Écoles primaires",
    "college":"Collèges",
    "lycee":"Lycées",
    "sante":"Santé · offre locale admissible",
    "clinique_osm":"Cliniques OSM",
}
sys.path.insert(0,str(AUDIT))
from auditer_fiable import covers_batch, index_unique, norm, numeric, oid, read
from reseau_audit import cost_to_destinations, graphml


def require(ok, message):
    if not ok:
        raise ValueError(message)


def num(value):
    try:
        value = float(value)
    except (TypeError,ValueError):
        return math.nan
    return value if math.isfinite(value) else math.nan


def fingerprint(path):
    with path.open("rb") as stream:
        return path.stat().st_size,file_digest(stream,"sha256").hexdigest()


def save(table, name):
    pd.DataFrame(table).to_csv(OUT/name,index=False,encoding="utf-8-sig",float_format="%.12g")


def valid_polygons(path):
    frame = gpd.read_file(path)
    require(frame.crs is not None,f"CRS inconnu dans {path.name}")
    frame = frame.to_crs(4326)
    return frame.loc[frame.geom_type.isin(["Polygon","MultiPolygon"]) & frame.geometry.is_valid
                     & ~frame.geometry.is_empty].reset_index(drop=True)


def area_matches(xy, frame, category):
    require(np.isfinite(xy).all(),"Coordonnées invalides pour le contrôle spatial")
    points = gpd.points_from_xy(xy[:,0],xy[:,1],crs=4326)
    attrs = frame[category].tolist()
    return [[attrs[j] for j in members] for members in covers_batch(frame,points)]


def point_is_valid(lon,lat):
    return -6.6 <= lon <= -2.8 and 34 <= lat <= 36.1


def snapping(xy, tree):
    if not len(xy):
        return np.array([]),np.array([],dtype=int)
    return tree.query(np.column_stack(UTM.transform(xy[:,0],xy[:,1])))


def valid_origin(key, guesses, point, id_counts, coordinate_counts, places_p, places_c, distance):
    if not guesses:
        return "ABSENT_EXPORT_FIABLE"
    if not point_is_valid(*point):
        return "COORDONNEES_ABSENTES_OU_HORS_DOMAINE"
    if guesses["confiance"] not in {"Exact","Forte"} or guesses["geolocalise"] != "True":
        return "STATUT_NON_QUALIFIE"
    osm = (guesses["element"],oid(guesses["id"]))
    if not all(osm) or id_counts[osm]!=1 or coordinate_counts[point]!=1:
        return "IDENTITE_OU_POSITION_OSM_NON_UNIVOQUE"
    if places_p != [key[0]]:
        return "PROVINCE_HORS_OU_AMBIGUE"
    if places_c != [key]:
        return "COMMUNE_HORS_OU_AMBIGUE"
    return "ADMIS" if distance<=THRESHOLD else "DOUAR_RATTACHEMENT_SUP_1000_M"


def spatial_origins(reference, guesses, optimized, provinces, communes, tree):
    geo_sources = {
        (norm(row.province),norm(row.commune_ar)): row for row in reference.itertuples()
    }
    require(len(geo_sources)==reference.code_commune.nunique()==129,"Identité communale RGPH ambiguë")
    candidate = [(code,(num(record["longitude"]),num(record["latitude"]))) for code,record in guesses.items()]
    candidate = [(code,xy) for code,xy in candidate if point_is_valid(*xy)]
    xy = np.array([point for _,point in candidate])
    distances,indices = snapping(xy,tree)
    plist = area_matches(xy,provinces,"cle")
    clist = area_matches(xy,communes,"cle")
    geo = {code:(point,dist,int(j),p,c) for (code,point),dist,j,p,c in zip(candidate,distances,indices,plist,clist)}
    identity = Counter((r.element,oid(r.id)) for r in optimized.itertuples() if r.element and r.id)
    positions = Counter((num(r.longitude),num(r.latitude)) for r in optimized.itertuples()
                        if point_is_valid(num(r.longitude),num(r.latitude)))
    outcome = {}
    for r in reference.itertuples():
        info = guesses.get(r.Index)
        point,distance,node,pp,cc = geo.get(r.Index,((math.nan,math.nan),math.nan,None,[],[]))
        key = norm(r.province),norm(r.commune_ar)
        status = valid_origin(key,info,point,identity,positions,pp,cc,distance)
        outcome[r.Index] = dict(code_douar=r.Index,longitude_douar=point[0],latitude_douar=point[1],
                                statut_origine_douar=status,ecart_douar_m=distance,
                                objet_osm_douar=f"{info['element']}/{oid(info['id'])}" if info else "",
                                confiance_douar=info["confiance"] if info else "",
                                node=node)
    v5 = read(V5/"origines_communales.csv")
    v5["cle"] = list(zip(v5.province.map(norm),v5.commune_ar.map(norm)))
    v5_by_key = index_unique(v5,"cle").to_dict("index")
    require(set(v5_by_key)==set(geo_sources),"Origines communales V5 et couples province–commune RGPH divergents")
    national = valid_polygons(NATIONAL)
    national["cle"] = list(zip(national.province.map(norm),national.commune_ar.map(norm)))
    municipal = {}
    for key, rgph in geo_sources.items():
        old = v5_by_key[key]
        require(rgph.code_commune in {old["code_commune"],old["code_commune"]+"2"},
                f"Jointure communale incohérente : {rgph.code_commune} / {old['code_commune']}")
        lon,lat = num(old["longitude"]),num(old["latitude"])
        require(point_is_valid(lon,lat),f"Origine V5 hors domaine : {rgph.code_commune}")
        g = gpd.points_from_xy([lon],[lat],crs=4326)[0]
        actual_p = area_matches(np.array([[lon,lat]]),provinces,"cle")[0]
        layer = national if old["source"]=="POINT_REPRESENTATIF_POLYGONE_NATIONAL" else communes
        expected_c = layer.loc[layer.cle.map(lambda v:v==key)]
        geo_ok = old["statut_origine"]=="ORIGINE_ADMISE" and actual_p==[key[0]] and len(expected_c)==1 and expected_c.geometry.iloc[0].covers(g)
        distance,index = snapping(np.array([[lon,lat]]),tree)
        if not geo_ok:
            status = "POINT_COMMUNAL_V5_NON_CONFIRME"
        else:
            status = "ADMIS" if distance[0]<=THRESHOLD else "COMMUNE_RATTACHEMENT_SUP_1000_M"
        municipal[rgph.code_commune] = dict(longitude=lon,latitude=lat,source="V5/"+old["source"],code_source=old["code_commune"],
                                             nearest=int(index[0]),snap=float(distance[0]),status=status)
    return outcome,municipal


def destinations(provinces, tree, ids, audit_inputs,before):
    v5 = read(V5/"destinations_controlees.csv")
    edu_ref = index_unique(read(REFS/"etablissements_scolaires_ttah.csv"),"facility_id")
    clinics_ref = index_unique(read(REFS/"osm_supplement_health_ttah.csv"),"osm_id")
    official = index_unique(read(OFFICIAL_HEALTH),"facility_id")
    counts_official = int((numeric(official.latitude).notna() & numeric(official.longitude).notna()
                           & official.validation_status.isin(["VALIDATED","VERIFIED","CORRECT"])).sum())
    province_names = dict(zip(provinces.cle,provinces.province))
    items = []
    status = {}
    replay = {}
    for service in SERVICES:
        path = OPT/f"destinations_{service}.csv"
        local = read(path)
        legacy = len(local)>0
        selected = []
        if legacy:
            ref = clinics_ref if service=="clinique_osm" else official if service=="sante" else edu_ref
            source_id = "osm_id" if service=="clinique_osm" else "facility_id"
            for row in local.to_dict("records"):
                source_key = row.get(source_id,"")
                r = ref.loc[source_key] if source_key in ref.index else {}
                category = "CLINIQUE_OSM" if service=="clinique_osm" else "MSPS" if service=="sante" else f"MENPS_{service.upper()}_APPARIE_OSM"
                selected.append(dict(service=service,id_etab=row["destination_id"],id_origine_etab=source_key,
                                     nom_etab=row.get("official_name") or row.get("name") or row["destination_id"],
                                     longitude_etab=num(r.get("longitude")),latitude_etab=num(r.get("latitude")),
                                     province_attendue=row.get("province",""),categorie_etab=category,
                                     source_destination="FIABLE/"+path.name,node_legacy=oid(row.get("node","")),
                                     snap_legacy=num(row.get("snap_m"))))
        else:
            if service=="sante":
                mask = v5.secteur.eq("sante") & v5.niveau.isin(["clinic","hospital"])
            elif service=="clinique_osm":
                mask = v5.secteur.eq("sante") & v5.niveau.eq("clinic")
            else:
                mask = v5.secteur.eq("education") & v5.niveau.eq(service)
            for row in v5[mask & v5.statut_destination.eq("ADMIS")].itertuples(index=False):
                kind = {"clinic":"CLINIQUE_OSM","hospital":"HOPITAL_OSM"}.get(row.niveau,f"{service.upper()}_OSM")
                selected.append(dict(service=service,id_etab=row.id_etab,id_origine_etab=row.id_etab,
                                     nom_etab=row.nom or row.id_etab,longitude_etab=num(row.longitude),
                                     latitude_etab=num(row.latitude),province_attendue=row.province,
                                     categorie_etab=kind,source_destination="V5/"+row.source,
                                     node_legacy="",snap_legacy=math.nan))
        unique = {r["id_etab"] for r in selected}
        require(len(unique)==len(selected),f"Identifiant destination répété pour {service}")
        valid = [i for i,r in enumerate(selected) if point_is_valid(r["longitude_etab"],r["latitude_etab"])]
        coords = np.array([(selected[i]["longitude_etab"],selected[i]["latitude_etab"]) for i in valid]).reshape(-1,2)
        dist,nodes = snapping(coords,tree)
        membership = area_matches(coords,provinces,"cle") if len(coords) else []
        check_geo = {i:(float(d),int(n),p) for i,d,n,p in zip(valid,dist,nodes,membership)}
        exact_matches = 0
        for i,row in enumerate(selected):
            d,n,actual = check_geo.get(i,(math.nan,None,[]))
            province = province_names.get(actual[0],"") if len(actual)==1 else ""
            expected = province_names.get(norm(row["province_attendue"]),row["province_attendue"])
            exact_snap = n is not None and str(ids[n])==row["node_legacy"] and abs(d-row["snap_legacy"])<=0.01
            exact_matches += int(exact_snap)
            if n is None:
                decision = "DESTINATION_SANS_COORDONNEES_EXPLOITABLES"
            elif not legacy and (len(actual)!=1 or norm(province)!=norm(expected)):
                decision = "PROVINCE_DESTINATION_V5_NON_CONFIRME"
            elif d>THRESHOLD:
                decision = "RATTACHEMENT_DESTINATION_SUP_1000_M"
            else:
                decision = "ADMIS"
            row.update(province_etab=province or expected,ecart_etab_m=d,noeud_etab="" if n is None else str(ids[n]),
                       index_node=n,decision=decision,snap_export_reproduit=exact_snap,
                       concordance_province=(len(actual)==1 and norm(province)==norm(expected)))
        items.extend(selected)
        status[service] = dict(export_fiable=len(local),candidats=len(selected),admis=sum(r["decision"]=="ADMIS" for r in selected),
                               origine="FIABLE" if legacy else "V5",
                               categories=dict(Counter(r["categorie_etab"] for r in selected if r["decision"]=="ADMIS")))
        audited_paths = [NETWORK,OPT_TIMES,path,REFS/("osm_supplement_health_ttah.csv" if service=="clinique_osm" else "etablissements_scolaires_ttah.csv")]
        matches = all(audit_inputs.get(p.relative_to(ROOT).as_posix())==before[p][1] for p in audited_paths)
        replay[service] = (legacy and service in {"primaire","clinique_osm"} and matches
                           and exact_matches==len(selected)
                           and all((r["decision"]=="ADMIS")== (r["snap_legacy"]<=THRESHOLD) for r in selected))
    return items,status,replay,counts_official,len(official)


def choose_targets(rows):
    targets = {}
    ordered = sorted((r for r in rows if r["decision"]=="ADMIS"),key=lambda r:(r["ecart_etab_m"],r["id_etab"]))
    for r in ordered:
        targets.setdefault(r["index_node"],r)
    return targets


def route_service(service, rows, reference, optimized, individual, communes, graph, tree, projected, reuse_scenario):
    ids, xy, idx, forward, reverse, lengths, scc, graph_stats = graph
    target = choose_targets(rows)
    checks = []
    all_routes = []
    if target:
        time, metres, selected, parent = cost_to_destinations(reverse,lengths,sorted(target))
    else:
        time = np.full(len(ids),np.inf)
        metres,selected,parent = None,None,None
    municipal_routes = {}
    for code, origin in communes.items():
        index, dist = origin["nearest"],origin["snap"]
        method = "NOEUD_COMMUNAL_LE_PLUS_PROCHE"
        if target and origin["status"]=="ADMIS" and not np.isfinite(time[index]):
            neighbors = tree.query_ball_point(projected[index],THRESHOLD+dist)
            x,y = UTM.transform(origin["longitude"],origin["latitude"])
            eligible = [(float(np.hypot(*(projected[n]-[x,y]))),str(ids[n]),n)
                        for n in neighbors if np.isfinite(time[n])]
            if eligible:
                possible,_,other = min(eligible)
                if possible<=THRESHOLD:
                    index,dist,method = other,possible,"AUTRE_NOEUD_COMMUNAL_JOIGNABLE_1000_M"
        municipal_routes[code] = (index,dist,method,origin)

    for r in reference.itertuples():
        code = r.Index
        point = individual[code]
        commune_idx,commune_snap,commune_method,commune = municipal_routes[r.code_commune]
        local_status = point["statut_origine_douar"]
        local_idx = point["node"]
        mode, reason = "SANS_TRAJET","AUCUNE_DESTINATION_ADMISSIBLE"
        destination_idx = None
        row = dict(code_douar=code,service=service,province=r.province,province_ar=r.province_ar,code_commune=r.code_commune,
                   code_commune_v5=commune["code_source"],
                   commune_ar=r.commune_ar,douar_ar=r.douar_ar,population=int(r.population),
                   **{k:v for k,v in point.items() if k not in {"code_douar","node"}},
                   distance_rgph_primaire_km=num(r.dist_primaire_km),distance_rgph_college_km=num(r.dist_college_km),
                   distance_rgph_lycee_km=num(r.dist_lycee_km),distance_rgph_sante_km=num(r.dist_sante_km),
                   distance_rgph_route_goudronnee_km=num(r.dist_route_goudronnee_km),
                   distance_rgph_route_carrossable_km=num(r.dist_route_carrossable_km),
                   statut_origine_commune=commune["status"],ecart_commune_noeud_proche_m=commune["snap"],
                   longitude_commune_v5=commune["longitude"],latitude_commune_v5=commune["latitude"],
                   source_temps="",source_distance="",motif_temps="",noeud_origine="",source_origine="",
                   longitude_origine=None,latitude_origine=None,ecart_origine_m=None,
                   minutes_reseau=None,distance_reseau_km=None,id_etab="",nom_etab="",categorie_etab="",
                   source_destination="",noeud_etab="",longitude_etab=None,latitude_etab=None,ecart_etab_m=None,
                   province_etab="",scc_origine=None,scc_etab=None,methode_rattachement="")
        if target:
            if local_status=="ADMIS" and np.isfinite(time[local_idx]):
                mode,reason = "DOUAR","DOUAR_ADMIS_ET_JOIGNABLE"
                destination_idx = local_idx
                lon,lat,snap,method,source = (point["longitude_douar"],point["latitude_douar"],point["ecart_douar_m"],
                                              "NOEUD_DOUAR_LE_PLUS_PROCHE","DOUAR_FIABLE_CONTROLE_GEOGRAPHIQUE")
            else:
                reason = "DOUAR_SANS_CHEMIN" if local_status=="ADMIS" else local_status
                if commune["status"]=="ADMIS" and np.isfinite(time[commune_idx]):
                    mode = "COMMUNE"
                    destination_idx = commune_idx
                    lon,lat,snap,method,source = (commune["longitude"],commune["latitude"],commune_snap,
                                                  commune_method,commune["source"])
                else:
                    why = "COMMUNE_SANS_CHEMIN_DANS_LE_SEUIL" if commune["status"]=="ADMIS" else commune["status"]
                    reason += " | " + why
        if destination_idx is not None:
            arrival = int(selected[destination_idx])
            place = target[arrival]
            cost = float(time[destination_idx]/60)
            original = optimized.loc[code]
            observed = num(original.get(f"temps_{service}_min"))
            aligned = (mode=="DOUAR" and reuse_scenario and str(ids[destination_idx])==oid(original.node)
                       and math.isclose(lon,num(original.longitude),rel_tol=0,abs_tol=1e-8)
                       and math.isclose(lat,num(original.latitude),rel_tol=0,abs_tol=1e-8)
                       and math.isclose(snap,num(original.snap_m),rel_tol=0,abs_tol=0.01))
            reusable = aligned and math.isclose(cost,observed,rel_tol=0,abs_tol=1e-6)
            row.update(source_temps="EXPORT_AUDITE_REJOUE" if reusable else "DIJKSTRA_NOUVEAU",
                       source_distance="SOMME_LONGUEURS_ARCS_DIJKSTRA",
                       motif_temps=("CODE_POINT_NOEUD_GRAPHE_DESTINATIONS_CONCORDANTS" if reusable else
                                    "ORIGINE_COMMUNALE" if mode=="COMMUNE" else
                                    "SCENARIO_OU_TEMPS_HISTORIQUE_NON_CONCORDANT"),
                       minutes_reseau=observed if reusable else cost,distance_reseau_km=float(metres[destination_idx]/1000),
                       source_origine=source,longitude_origine=lon,latitude_origine=lat,
                       noeud_origine=str(ids[destination_idx]),ecart_origine_m=snap,methode_rattachement=method,
                       scc_origine=int(scc[destination_idx]),scc_etab=int(scc[arrival]))
            for k in ("id_etab","nom_etab","categorie_etab","source_destination","noeud_etab","longitude_etab",
                      "latitude_etab","ecart_etab_m","province_etab"):
                row[k] = place[k]
        all_routes.append(dict(row,mode=mode,motif_origine=reason))
    result = pd.DataFrame(all_routes)
    chosen = result[result["mode"].ne("SANS_TRAJET")]
    for row in chosen.sort_values("code_douar").groupby(["province","mode"]).head(1).itertuples(index=False):
        start = idx[int(row.noeud_origine)]
        end = idx[int(row.noeud_etab)]
        direct = dijkstra(forward,directed=True,indices=start)
        fastest = float(direct[list(target)].min())
        require(math.isclose(fastest/60,row.minutes_reseau,rel_tol=0,abs_tol=1e-6) and
                math.isclose(direct[end],fastest,rel_tol=0,abs_tol=1e-6),
                f"Dijkstra direct discordant : {row.code_douar}/{service}")
        arc_sum = 0.
        node = start
        steps = 0
        while node!=end:
            step = parent[node]
            require(step>=0 and steps<len(ids),"Chaîne d'arcs interrompue ou cyclique")
            arc_sum += lengths[step,node]
            node = step
            steps += 1
        require(math.isclose(arc_sum/1000,row.distance_reseau_km,rel_tol=0,abs_tol=1e-7),"Longueur d'itinéraire discordante")
        checks.append(dict(code_douar=row.code_douar,service=service,mode=row.mode,province=row.province,
                           noeud_origine=row.noeud_origine,noeud_etab=row.noeud_etab,minutes_direct=fastest/60,
                           minutes_export=row.minutes_reseau,longueur_km_controlee=arc_sum/1000,arcs=steps))
    return result,checks


def report(routes, dest_status, stats, individual, municipal, checks, audited, official_n, official_total):
    total = routes.code_douar.nunique()
    geo = sum(o["statut_origine_douar"] in {"ADMIS","DOUAR_RATTACHEMENT_SUP_1000_M"} for o in individual.values())
    eligible = sum(o["statut_origine_douar"]=="ADMIS" for o in individual.values())
    commune_ok = sum(o["status"]=="ADMIS" for o in municipal.values())
    lines = ["# Accessibilité hybride à partir de fiable · DataThon TTAH","",
             f"**{total:,} douars RGPH et {len(routes):,} lignes douar × service.**".replace(","," "),
             "", "| Service | DOUAR | COMMUNE | SANS_TRAJET | Temps audités repris | Destinations admises |",
             "|---|---:|---:|---:|---:|---:|"]
    for key,label in SERVICES.items():
        sub = routes[routes.service.eq(key)]
        sizes = sub["mode"].value_counts()
        reused = sub.source_temps.eq("EXPORT_AUDITE_REJOUE").sum()
        lines.append(f"| {label} | {sizes.get('DOUAR',0)} | {sizes.get('COMMUNE',0)} | "
                     f"{sizes.get('SANS_TRAJET',0)} | {reused} | {dest_status[key]['admis']} |")
    lines += ["","## Origines et rattachement","",
              f"Les codes RGPH ont été lus comme des chaînes. Sur les {sum(o['statut_origine_douar']!='ABSENT_EXPORT_FIABLE' for o in individual.values())} propositions "
              f"de douars_fiables.csv, **{geo}** passent les contrôles d'identité et d'inclusion et **{eligible}** passent aussi le rattachement à 1 000 m. "
              "L'inclusion doit être unique dans les polygones valides de la commune et de la province attendues. "
              "Les objets OSM et les paires de coordonnées partagées sont examinés sur l'export complet. "
              "Les coordonnées OSM obtenues par appariement restent des propositions.",
              "",f"Les {len(municipal)} origines V5 ont été jointes sur les couples normalisés province–commune, puis revérifiées par code et par position. "
              f"{sum(code!=v['code_source'] for code,v in municipal.items())} codes RGPH comportent un suffixe 2 absent de V5. "
              "Les deux formes d'identifiants sont conservées dans le CSV. "
              f"{commune_ok} sont à 1 000 m ou moins du graphe retenu. L'origine issue du polygone national à Bni Abdellah "
              "relève du même contrôle provincial. Le seuil de 1 000 m est aussi appliqué aux origines communales dans cette mission. "
              "Si le nœud communal le plus proche ne permet aucun chemin dirigé, le calcul prend le plus proche nœud joignable dans le même seuil, "
              "avec le même point communal. Les origines individuelles emploient le nœud le plus proche.",
              "", "## Destinations", "",
              "| Service | Export fiable | Candidats après choix de source | Admis après contrôle | Source | Catégories admises |",
              "|---|---:|---:|---:|---|---|"]
    for key,r in dest_status.items():
        labels = ", ".join(f"{k} ({v})" for k,v in r["categories"].items())
        lines.append(f"| {SERVICES[key]} | {r['export_fiable']} | {r['candidats']} | {r['admis']} | {r['origine']} | {labels} |")
    lines += ["",f"Le registre officiel MSPS local contient {official_total} lignes et {official_n} coordonnées documentées avec statut de validation retenu. "
              "La santé principale reprend l'offre V5 d'hôpitaux et de cliniques OSM selon les catégories exportées. "
              "Le service « cliniques OSM » reste une mesure distincte. Les nœuds de V5 sont recalculés en UTM 30N sur le graphe fiable, "
              "après vérification de la province. Pour les destinations auditées, la concordance du nœud et de l'écart historiques préserve le périmètre du rejeu. "
              "Les catégories OSM n'établissent pas une couverture des centres de soins de base du MSPS.",
              "","## Calcul, réutilisation et contrôles","",
              f"Le graphe dirigé fiable contient {stats['noeuds']} nœuds, {stats['arcs']} arcs et {stats['scc']} composantes fortes. "
              "Dijkstra minimise travel_time en secondes. La distance en kilomètres est la somme des longueurs des arcs de ce même itinéraire. "
              "Le calcul respecte le sens douar ou commune vers établissement. À nœud d'arrivée égal, le plus petit écart de rattachement "
              "puis l'identifiant de l'établissement déterminent le point choisi.",
              "",f"Scénarios reconnus par empreintes de l'audit et contrôle des destinations : {', '.join(k for k,v in audited.items() if v)}. "
              "Un temps est repris lorsque le code, le point, le nœud, l'écart de rattachement, le graphe, les destinations et le temps recalculé concordent. "
              "L'établissement choisi et la distance sont reconstruits dans tous les cas. Les écarts au graphe restent séparés des coûts routiers. "
              "Les valeurs RGPH d'origine figurent dans les champs distance_rgph_*.",
              "", f"{len(checks)} trajets ont été contrôlés par Dijkstra direct et vérification de la somme des longueurs des arcs. "
              "Chaque code RGPH apparaît une fois par service. Les cartes HTML locales correspondent au CSV et les empreintes des entrées "
              "ont été comparées avant et après.",
              "", "Sources OSM © OpenStreetMap contributors, ODbL. Temps de réseau dépendants des vitesses du graphe local.",
              "", "Commande de reproduction depuis la racine du projet","",
              '`& "C:/Users/HP/miniconda3/envs/myenv/python.exe" -B data/processed/accessibilite_hybride/fiable_20261203/accessibilite_fiable.py`', ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-local",action="store_true",help="Réutiliser le graphe temporaire de cette exécution, vérifié par SHA-256")
    args = parser.parse_args()
    audit_manifest = AUDIT/"manifest_sha256.csv"
    source_paths = [ROOT/"AGENTS.md",ROOT/"CLAUDE.md",POP,COMMUNES,PROVINCES,NATIONAL,OPT_TIMES,QUALIFIED,NETWORK,
                    BASE/"geolocation/geolocation/douars_fiables.csv",
                    BASE/"geolocation/accessibility/optimized/douars_accessibilite_optimized.csv",
                    AUDIT/"rapport_audit_fiable.md",audit_manifest,AUDIT/"reseau_audit.py",AUDIT/"auditer_fiable.py",
                    V5/"origines_communales.csv",V5/"destinations_controlees.csv",V5/"trajets_hybrides.csv",
                    V5/"manifest_integrite.csv",
                    REFS/"etablissements_scolaires_ttah.csv",REFS/"osm_supplement_health_ttah.csv",OFFICIAL_HEALTH]
    source_paths += [OPT/f"destinations_{service}.csv" for service in SERVICES]
    before = {p:fingerprint(p) for p in source_paths}
    print(f"{len(before)} entrées protégées vérifiées avant calcul.",flush=True)
    audit_inputs = read(audit_manifest).set_index("fichier").sha256_apres.to_dict()
    copies_identical = (before[QUALIFIED][1]==before[BASE/"geolocation/geolocation/douars_fiables.csv"][1],
                        before[OPT_TIMES][1]==before[BASE/"geolocation/accessibility/optimized/douars_accessibilite_optimized.csv"][1])
    require(all(copies_identical),"Des copies du scénario fiable divergent. La source canonique doit être réexaminée.")
    stable_cache = OUT/".graphe_temporaire.pkl"
    if args.cache_local and stable_cache.exists():
        with stable_cache.open("rb") as stream:
            pre,graph = pickle.load(stream)
        require(pre==before[NETWORK][1],"Graphe historique modifié depuis création du cache")
    else:
        graph = graphml(NETWORK)
    ids, xy, index, forward, reverse, lengths, scc, stats = graph
    require(not stats.get("arcs_cout_ou_longueur_invalide",0),"Graphe local avec un coût ou une longueur non valide")
    projected = np.column_stack(UTM.transform(xy[:,0],xy[:,1]))
    tree = cKDTree(projected)
    provinces = valid_polygons(PROVINCES)
    provinces["cle"] = provinces.province.map(norm)
    province_labels = provinces.set_index("cle").province.to_dict()
    require(len(province_labels)==8,"Périmètre provincial incohérent")
    communes = valid_polygons(COMMUNES)
    communes["cle"] = list(zip(communes.province_fr_rgph.map(norm),communes.name_ar.map(norm)))
    reference = index_unique(read(POP),"code_douar")
    require(len(reference)==3017 and reference.index.str.fullmatch(r"\d{11,}").all(),"Identifiants RGPH incohérents")
    reference["province"] = reference.province.map(lambda x:province_labels.get(norm(x),""))
    require(reference.province.ne("").all(),"Libellé de province RGPH non reconnu")
    require(numeric(reference.population).notna().all() and numeric(reference.population).ge(0).all(),"Population RGPH invalide")
    optimized = index_unique(read(OPT_TIMES),"code_douar")
    guesses = index_unique(read(QUALIFIED),"code_douar").to_dict("index")
    require(set(optimized.index)==set(reference.index) and set(guesses)<=set(reference.index),"Univers RGPH/export incohérents")
    individual, municipal = spatial_origins(reference,guesses,optimized,provinces,communes,tree)
    print("Origines individuelles",Counter(r["statut_origine_douar"] for r in individual.values()),flush=True)
    print("Origines communales",Counter(r["status"] for r in municipal.values()),flush=True)
    dest,dest_status,reuse,official_n,official_total = destinations(provinces,tree,ids,audit_inputs,before)
    print("Destinations et réutilisation",dest_status,reuse,flush=True)
    all_results, checks = [],[]
    for service in SERVICES:
        calculated,verified = route_service(service,[r for r in dest if r["service"]==service],reference,optimized,
                                             individual,municipal,graph,tree,projected,reuse[service])
        all_results.append(calculated)
        checks.extend(verified)
        print(service,calculated["mode"].value_counts().to_dict(),
              f"réutilisés={calculated.source_temps.eq('EXPORT_AUDITE_REJOUE').sum()}",flush=True)
    routes = pd.concat(all_results,ignore_index=True)
    require(not routes.duplicated(["code_douar","service"]).any() and len(routes)==3017*len(SERVICES),
            "Cardinalité douar × service invalide")
    require(routes.groupby("service").population.sum().eq(numeric(reference.population).sum()).all(),
            "Dénominateur de population incohérent")
    accepted = routes["mode"].ne("SANS_TRAJET")
    require(routes.minutes_reseau.notna().eq(accepted).all() and routes.distance_reseau_km.notna().eq(accepted).all(),
            "Trajets et résultats incohérents")
    require((routes.loc[accepted,["ecart_origine_m","ecart_etab_m"]]<=THRESHOLD).all().all(),
            "Rattachement de trajet hors seuil")
    provinces_groups = routes.groupby(["province","service"],sort=True)
    accum = []
    for (p,s), group in provinces_groups:
        for mode in ("DOUAR","COMMUNE","SANS_TRAJET"):
            registered = group[group["mode"].eq(mode)]
            accum.append(dict(province=p,service=s,mode=mode,douars=len(registered),douars_total=len(group),
                              population=registered.population.sum(),population_totale=group.population.sum(),
                              pct_douars=100*len(registered)/len(group),pct_population=100*registered.population.sum()/group.population.sum(),
                              mediane_minutes=registered.minutes_reseau.median() if len(registered) and mode!="SANS_TRAJET" else None,
                              mediane_km=registered.distance_reseau_km.median() if len(registered) and mode!="SANS_TRAJET" else None,
                              temps_audites_repris=registered.source_temps.eq("EXPORT_AUDITE_REJOUE").sum()))
    require(pd.DataFrame(accum).groupby("service").douars.sum().eq(3017).all(),"Dénominateurs statistiques discordants")
    dest_df = pd.DataFrame(dest).drop(columns="index_node")
    targets = dest_df[dest_df.decision.eq("ADMIS")]
    map_definitions = {"carte_education.html":("Éducation",["primaire","college","lycee"]),
                       "carte_sante.html":("Santé",["sante","clinique_osm"])}
    for name,(title,services) in map_definitions.items():
        subset = routes[routes.service.isin(services)]
        points = map_html(OUT/name,f"Accessibilité hybride fiable · {title}",subset,targets[targets.service.isin(services)],
                          provinces.to_crs(32630),{k:SERVICES[k] for k in services},UTM)
        for service in services:
            expected = subset.loc[subset.service.eq(service)&subset["mode"].ne("SANS_TRAJET")]
            for mode in ("DOUAR","COMMUNE"):
                mark = [p for p in points if p["s"]==service and p["m"]==mode]
                count = int(expected["mode"].eq(mode).sum())
                require(sum(p["c"] for p in mark)==count and len({p["k"] for p in mark})==len(mark),
                        f"Carte/CSV incohérents {service}/{mode}")
            require(sum(p["s"]==service and p["m"]=="ETABLISSEMENT" for p in points)==len(targets[targets.service.eq(service)]),
                    f"Carte des établissements incohérente : {service}")
    after = {p:fingerprint(p) for p in before}
    require(before==after,"Une entrée protégée a été modifiée")
    save(routes,"trajets_hybrides_fiable.csv")
    save(accum,"statistiques_provinces.csv")
    save(dest_df,"destinations_controlees.csv")
    save(checks,"controle_dijkstra_direct.csv")
    (OUT/"rapport_accessibilite_fiable.md").write_text(report(routes,dest_status,stats,individual,municipal,checks,
                                                             reuse,official_n,official_total),encoding="utf-8")
    manifest = [dict(role="entree",fichier=p.relative_to(ROOT).as_posix(),octets=v[0],sha256_avant=v[1],
                     sha256_apres=after[p][1]) for p,v in before.items()]
    output_names = ("trajets_hybrides_fiable.csv","statistiques_provinces.csv","destinations_controlees.csv",
                    "controle_dijkstra_direct.csv","rapport_accessibilite_fiable.md","carte_education.html","carte_sante.html",
                    "accessibilite_fiable.py","cartes_fiable.py")
    for name in output_names:
        path = OUT/name
        size,digest = fingerprint(path)
        manifest.append(dict(role="sortie",fichier=path.relative_to(ROOT).as_posix(),octets=size,sha256_apres=digest))
    save(manifest,"manifest_sha256.csv")
    print(f"{len(routes)} lignes, {len(checks)} vérifications directes, {len(before)} entrées intègres.",flush=True)


if __name__=="__main__":
    main()
