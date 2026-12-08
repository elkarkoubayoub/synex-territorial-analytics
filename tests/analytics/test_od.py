from types import SimpleNamespace

import pandas as pd
from scipy.sparse import csr_matrix

from src.analytics.od import verifier_minima


def test_route_follows_origin_to_destination_direction():
    graph = SimpleNamespace(index={"a": 0, "b": 1},
                            inverse=csr_matrix(([60.], ([1], [0])), shape=(2, 2)))
    trips = pd.DataFrame([["1", "s", "p", "DOUAR", "a", "b", 1.]],
                         columns=["code_douar", "service", "province", "mode", "noeud_origine", "noeud_etab", "minutes_reseau"])
    supply = pd.DataFrame({"admis": [True], "service": ["s"], "noeud_etab": ["b"]})
    assert verifier_minima(graph, trips, supply).ecart_min.iloc[0] == 0


def test_sparse_routing_preserves_zero_and_includes_threshold():
    from src.analytics.od import matrice_creuse

    graph = SimpleNamespace(index={"a": 0, "b": 1, "c": 2},
                            inverse=csr_matrix(([60., 61.], ([1, 2], [0, 0])), shape=(3, 3)))
    actual = matrice_creuse(graph, ["a","b"], ["b","c"], 1, 60)
    assert list(actual.itertuples(index=False, name=None)) == [("a","b",60.),("b","b",0.)]
