from src.analytics.metriques import concordance


def test_concordance_declares_tolerance():
    assert concordance("erreur", 0.0001, 0, 0.001)["statut"] == "OK"
    assert concordance("erreur", 0.001, 0, 0.0001)["statut"] == "ÉCART"
