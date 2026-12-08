import yaml

from src.analytics.demande import demographie
from src.analytics.export import CONFIG_PATH, ROOT


def test_rgph_and_routes_reconcile():
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    inputs = config["inputs"]
    pop, routes, checks = demographie(*(ROOT / inputs[k] for k in ["rgph", "population", "routes"]), config["services"])
    assert len(pop) == 3017
    assert len(routes) == 15085
    assert all(row["population_identique"] == row["menages_identiques"] == 3017 for row in checks)
