import numpy as np
import pandas as pd

from src.analytics.sfca import calculer_2sfca,courbe_lorenz


def test_shared_node_keeps_two_establishments_and_missing():
    demand=pd.DataFrame({"id_population":["a","b","c"],"code_commune":["x"]*3,"province":["p"]*3,
                         "mode":["DOUAR"]*3,"origin_node_id":["n","m",None],"population":[100,50,20]})
    supply=pd.DataFrame({"id_etablissement":["s","t","u"],"noeud_etab":["n","n","z"]})
    pairs=pd.DataFrame({"origin_node_id":["n","n"],"destination_node_id":["n","z"],"temps_s":[0,60]})
    result, ratios=calculer_2sfca(demand,supply,pairs,59)
    assert list(result.statut)==["POSITIF","ZERO","NON_EVALUE"]
    assert (result.score*result.population).sum()==2
    assert ratios.demande.to_list()==[100,100,0]
    assert np.isclose(courbe_lorenz([1,1],[10,30])[2],0)
