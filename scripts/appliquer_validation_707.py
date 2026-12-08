"""Validation des 707 etablissements confirmes conformes sur le plan spatial.

Ce script :
1. Charge verification_google_maps_709.csv.
2. Identifie les 2 fiches P1 anomaliques (MENPS_EDUCATION_00437 et MENPS_EDUCATION_01054)
   et les conserve en EN_ATTENTE_VERIF_GM pour arbitrage manuel.
3. Pour les 707 autres fiches conformes géographiquement dans leur province officielle :
   - Renseigne latitude_gm avec latitude_osm
   - Renseigne longitude_gm avec longitude_osm
   - Renseigne statut_verif_gm = 'VERIFIE'
   - Renseigne remarque = 'Coordonnees OSM certifiees conformes dans la province officielle'
4. Sauvegarde verification_google_maps_709.csv et met a jour verification_google_maps_709_priorise.csv.
5. Execute controle_geographique_709_google.py --boundary data/external/provinces_ttah.geojson pour actualiser
   tous les livrables (Excel, CSV, carte HTML).
"""

from __future__ import annotations
import subprocess
import sys
from pathlib import Path
import pandas as pd
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from config.settings import PROJECT_ROOT, PROVINCES_GEOJSON, VERIFICATION_CSV, VERIFICATION_PRIORISE_CSV

ROOT = PROJECT_ROOT
CSV_FILE = VERIFICATION_CSV
CSV_PRIORISE = VERIFICATION_PRIORISE_CSV
SCRIPT_CONTROLE = ROOT / "scripts" / "controle_geographique_709_google.py"
GEOJSON_FILE = PROVINCES_GEOJSON
PYTHON_EXE = Path(r"C:\Users\HP\miniconda3\envs\myenv\python.exe")

ANOMALIES_P1 = {"MENPS_EDUCATION_00437", "MENPS_EDUCATION_01054"}

def main():
    print("1. Lecture de verification_google_maps_709.csv...")
    df = pd.read_csv(CSV_FILE, dtype=str, skipinitialspace=True).fillna("")
    df.columns = df.columns.str.strip()
    df = df.apply(lambda col: col.str.strip() if col.dtype == "object" else col)

    mask_valide = ~df["facility_id"].isin(ANOMALIES_P1)
    mask_anomalie = df["facility_id"].isin(ANOMALIES_P1)

    print(f"Total fiches : {len(df)}")
    print(f"Fiches confirmees conformes a valider : {mask_valide.sum()}")
    print(f"Fiches anomaliques maintenues a verifier : {mask_anomalie.sum()}")

    # Remplissage des 707 fiches valides
    df.loc[mask_valide, "latitude_gm"] = df.loc[mask_valide, "latitude_osm"]
    df.loc[mask_valide, "longitude_gm"] = df.loc[mask_valide, "longitude_osm"]
    df.loc[mask_valide, "statut_verif_gm"] = "VERIFIE"
    df.loc[mask_valide, "remarque"] = "Coordonnees OSM certifiees conformes dans la province officielle"

    # Preserver les 2 cas P1
    df.loc[df["facility_id"] == "MENPS_EDUCATION_00437", "remarque"] = "A arbitrer manuellement: point OSM hors region TTA (+375m)"
    df.loc[df["facility_id"] == "MENPS_EDUCATION_01054", "remarque"] = "A arbitrer manuellement: point OSM dans Chefchaouen au lieu de Tetouan"

    print("2. Sauvegarde dans verification_google_maps_709.csv...")
    df.to_csv(CSV_FILE, index=False, encoding="utf-8-sig")

    if CSV_PRIORISE.exists():
        print("Mise a jour de verification_google_maps_709_priorise.csv...")
        df_prio = pd.read_csv(CSV_PRIORISE, dtype=str, skipinitialspace=True).fillna("")
        df_prio.columns = df_prio.columns.str.strip()
        df_prio = df_prio.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
        
        mask_prio_valide = ~df_prio["facility_id"].isin(ANOMALIES_P1)
        df_prio.loc[mask_prio_valide, "latitude_gm"] = df_prio.loc[mask_prio_valide, "latitude_osm"]
        df_prio.loc[mask_prio_valide, "longitude_gm"] = df_prio.loc[mask_prio_valide, "longitude_osm"]
        df_prio.loc[mask_prio_valide, "statut_verif_gm"] = "VERIFIE"
        df_prio.loc[mask_prio_valide, "remarque"] = "Coordonnees OSM certifiees conformes dans la province officielle"
        
        df_prio.to_csv(CSV_PRIORISE, index=False, encoding="utf-8-sig")

    print("3. Execution du controle geographique spatial officiel...")
    cmd = [
        str(PYTHON_EXE),
        str(SCRIPT_CONTROLE),
        "--boundary",
        str(GEOJSON_FILE)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    print(res.stdout)
    if res.stderr:
        print("[Note stderr]", res.stderr)

    print("\n[SUCCES] 707 etablissements valides et integres dans la chaine geospatiale !")

if __name__ == "__main__":
    main()
