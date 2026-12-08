"""Graphe routier orienté et validation des minima historiques."""

from dataclasses import dataclass
from math import isclose, isfinite
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


@dataclass
class Reseau:
    matrix: csr_matrix
    nodes: list
    coordinates: np.ndarray
    index: dict
    arc_count: int

    @property
    def inverse(self):
        return self.matrix.T.tocsr()


def lire_graphe(path):
    ns = "{http://graphml.graphdrawing.org/xmlns}"
    keys, points, arcs = {}, {}, {}
    originals = 0
    for event, element in ET.iterparse(path, events=("start", "end")):
        tag = element.tag.removeprefix(ns)
        if event == "start":
            if tag == "graph":
                if element.get("edgedefault") != "directed":
                    raise ValueError("Le graphe routier doit être dirigé.")
                container = element
            continue
        if tag == "key":
            keys[element.attrib["id"]] = element.attrib["attr.name"]
        if tag not in ("node", "edge"):
            continue
        data = {keys[field.get("key")]: field.text for field in element if field.tag == ns + "data"}
        if tag == "node":
            points[element.get("id")] = (float(data["x"]), float(data["y"]))
        else:
            start, end = element.get("source"), element.get("target")
            length, speed, seconds = map(float, (data["length"], data["speed_kph"], data["travel_time"]))
            vals = (length, speed, seconds)
            if not all(map(isfinite, vals)) or min(vals) <= 0 or not isclose(seconds, 3.6 * length / speed,
                                                                              rel_tol=1e-9, abs_tol=1e-8):
                raise ValueError(f"Poids incohérents pour {start} → {end}.")
            originals += 1
            key = (start, end)
            weight = (seconds, length)
            arcs[key] = min(weight, arcs.get(key, weight))
        container.remove(element)
    nodes = list(points)
    index = {node: i for i, node in enumerate(nodes)}
    row, col, weights = [], [], []
    for (start, end), (seconds, _) in arcs.items():
        row.append(index[start])
        col.append(index[end])
        weights.append(seconds)
    matrix = csr_matrix((weights, (row, col)), shape=(len(nodes), len(nodes)))
    return Reseau(matrix, nodes, np.array(list(points.values())), index, originals)


def verifier_minima(reseau, trajets, offre):
    candidates = offre[offre.admis]
    inverse = reseau.inverse
    frames = []
    for service, trips in trajets[trajets.minutes_reseau.notna()].groupby("service"):
        targets = candidates.loc[candidates.service.eq(service), "noeud_etab"].unique()
        distances = dijkstra(inverse, directed=True, indices=[reseau.index[n] for n in targets], min_only=True)
        result = trips[["code_douar", "service", "province", "mode", "noeud_origine", "noeud_etab", "minutes_reseau"]].copy()
        result["temps_rejoue_min"] = distances[[reseau.index[n] for n in trips.noeud_origine]] / 60
        result["ecart_min"] = result.temps_rejoue_min - result.minutes_reseau
        frames.append(result)
    return pd.concat(frames, ignore_index=True)


def matrice_creuse(reseau, origins, targets, batch_size, limit):
    """Une paire par identifiant de nœud, trajet en secondes et limite inclusive."""
    inverse = reseau.inverse
    starts = [reseau.index[node] for node in origins]
    frames = []
    for begin in range(0, len(targets), batch_size):
        chunk = targets[begin:begin + batch_size]
        costs = dijkstra(inverse, indices=[reseau.index[node] for node in chunk],
                         directed=True, limit=limit)[:, starts]
        j, i = np.nonzero(np.isfinite(costs))
        frames.append(pd.DataFrame({
            "origin_node_id": np.asarray(origins, dtype=str)[i],
            "destination_node_id": np.asarray(chunk, dtype=str)[j],
            "temps_s": costs[j, i],
        }))
    return pd.concat(frames, ignore_index=True)


def controle_direct(reseau, demand, supply, pairs, limit, random_state):
    origin = demand.dropna(subset=["origin_node_id"])
    lookup = pairs.set_index(["origin_node_id", "destination_node_id"]).temps_s
    frames = []
    for service, facilities in supply.groupby("service"):
        destination_ids = sorted(facilities.noeud_etab.unique())
        target = [reseau.index[node] for node in destination_ids]
        sample = origin.groupby(["province", "mode"], as_index=False).sample(n=1, random_state=random_state)
        distances = dijkstra(reseau.matrix, directed=True, indices=[reseau.index[node] for node in sample.origin_node_id])
        for row, costs in zip(sample.itertuples(), distances[:, target]):
            keys = pd.MultiIndex.from_product([[row.origin_node_id], destination_ids])
            od = lookup.reindex(keys).to_numpy()
            frames.append(pd.DataFrame({
                "id_population": row.id_population, "origin_node_id": row.origin_node_id,
                "destination_node_id": destination_ids, "service": service, "province": row.province,
                "mode": row.mode, "direct_s": costs, "od_s": od, "direct_dans_seuil": costs <= limit,
            }))
    return pd.concat(frames, ignore_index=True)


def minima_stables(reseau, demand, supply, publication, pairs):
    """Comparer les scénarios, y compris la part censurée par la limite OD."""
    origins = demand[["id_population", "origin_node_id", "mode"]].rename(columns={"mode":"mode_stable"})
    origin = origins.dropna(subset=["origin_node_id"])
    inverse = reseau.inverse
    frames = []
    for service, facilities in supply.groupby("service"):
        y = facilities.noeud_etab.unique()
        route = dijkstra(inverse, directed=True, indices=[reseau.index[n] for n in y], min_only=True)
        comparison = origins[["id_population","origin_node_id","mode_stable"]].copy()
        comparison["stable_sans_limite_min"] = np.nan
        times = route[[reseau.index[n] for n in origin.origin_node_id]] / 60
        comparison.loc[origin.index,"stable_sans_limite_min"] = np.where(np.isfinite(times),times,np.nan)
        comparison["stable_od_min"] = comparison.origin_node_id.map(
            pairs[pairs.destination_node_id.isin(y)].groupby("origin_node_id").temps_s.min()) / 60
        past = publication.loc[publication.service.eq(service), ["code_douar","noeud_origine","minutes_reseau"]].rename(
            columns={"code_douar":"id_population","noeud_origine":"noeud_historique","minutes_reseau":"temps_historique_min"})
        comparison = comparison.merge(past,on="id_population",validate="one_to_one")
        comparison["service"] = service
        frames.append(comparison)
    return pd.concat(frames, ignore_index=True)
