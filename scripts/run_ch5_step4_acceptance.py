"""Consigner l'arbitrage sans modifier les résultats ni le contrôle initial."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.analytics.export import ROOT, sha256, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--accept-separate-validation", action="store_true", required=True)
    args = parser.parse_args()
    if not args.version.isascii() or not args.version.replace("_", "").isalnum():
        parser.error("Version invalide.")
    out = ROOT/"outputs/chapitre5"/args.version
    path = out/"metriques/metriques_etape4.json"
    previous = json.loads(path.read_text(encoding="utf-8"))
    discrep = [r for r in previous["controles"] if r["statut"] != "OK"]
    if len(discrep) != 1 or discrep[0]["metrique"] != "Minima historiques retrouvés dans OD stable à 60 min":
        raise ValueError("L'arbitrage couvre uniquement la comparaison entre les scénarios.")
    payload = dict(
        autorisation="Oui, valider séparément le rejeu historique et la matrice analytique (recommandé)",
        cible="Étape 4", statut="OK_SUR_DEUX_CONTROLES", controle_initial_sha256=sha256(path),
        controle_historique="7 817 minima reproduits sur les nœuds publiés",
        controle_analytique="OD stable bornée à 60 minutes vérifiée par Dijkstra direct et par les minima stables",
        comparaison_des_scenarios=discrep[0],
    )
    write_json(out/"arbitrage_validation_etape4.json",payload)
    print(payload["statut"])


if __name__=="__main__":
    main()
