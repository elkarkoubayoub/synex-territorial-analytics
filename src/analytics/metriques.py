"""Mesures machine-lisibles et contrôles bloquants."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from .export import write_json


def concordance(label, value, reference, tolerance=0):
    equal = value == reference if tolerance == 0 else abs(value - reference) <= tolerance
    return dict(metrique=label, valeur=value, reference=reference, tolerance=tolerance,
                statut="OK" if equal else "ÉCART")


def enregistrer(out, config, step, section, scenario, controles, mesures=()):
    status = "OK" if all(row["statut"] == "OK" for row in controles) else "ÉCART"
    rows = [
        dict(etape=step, section=section, service=None, seuil_min=None, perimetre="TTAH",
             unite="nombre", version_graphe=config["graph_sha256"], scenario=scenario, **row)
        for row in controles
    ]
    for row in mesures:
        filled = dict(etape=step, section=section, version_graphe=config["graph_sha256"], scenario=scenario)
        filled.update(row)
        rows.append(filled)
    payload = dict(controle_sortie=status, controles=controles, observations=list(mesures), graine=config["random_state"],
                   date=datetime.now(ZoneInfo("Africa/Casablanca")).isoformat(timespec="seconds"),
                   manifeste_entrees="../manifeste_entrees.json")
    directory = out / "metriques"
    write_json(directory / f"metriques_etape{step}.json", payload)
    long = directory / "metriques_chapitre5.csv"
    columns = ["etape", "section", "service", "seuil_min", "perimetre", "metrique", "valeur", "unite",
               "version_graphe", "scenario", "reference", "tolerance", "statut"]
    pd.DataFrame(rows).reindex(columns=columns).to_csv(long, index=False, mode="a", header=not long.exists())
    if status != "OK":
        raise ValueError("Écart mesuré au contrôle de sortie, voir les métriques.")
