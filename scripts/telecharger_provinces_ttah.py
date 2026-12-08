"""Téléchargement et extraction du découpage officiel des 8 provinces de Tanger-Tétouan-Al Hoceïma.

Ce script télécharge les frontières administratives ADM2 (provinces/préfectures) du Maroc
depuis la source ouverte de référence geoBoundaries (ou HDX/OCHA), extrait exactement
les 8 divisions de la région Tanger-Tétouan-Al Hoceïma, normalise les noms pour
assurer une compatibilité à 100% avec le script controle_geographique_709_google.py,
et exporte le résultat sous data/external/provinces_ttah.geojson.
"""

from __future__ import annotations

import json
import urllib.request
import re
import unicodedata
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from config.settings import PROJECT_ROOT, PROVINCES_GEOJSON

ROOT = PROJECT_ROOT
OUTPUT_GEOJSON = PROVINCES_GEOJSON

# Dictionnaire de correspondance stricte pour les 8 provinces/préfectures
PROVINCES_CIBLES = {
    "tanger assilah": "Tanger-Assilah",
    "tanger assila": "Tanger-Assilah",
    "tangier assilah": "Tanger-Assilah",
    "mdiq fnideq": "M'diq-Fnideq",
    "m diq fnideq": "M'diq-Fnideq",
    "tetouan": "Tétouan",
    "fahs anjra": "Fahs-Anjra",
    "larache": "Larache",
    "al hoceima": "Al Hoceïma",
    "hoceima": "Al Hoceïma",
    "chefchaouen": "Chefchaouen",
    "chaouen": "Chefchaouen",
    "ouezzane": "Ouezzane",
    "ouazzane": "Ouezzane"
}

def norm(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text).casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).replace("’", "'")
    return " ".join(re.sub(r"[^\w\u0600-\u06ff]+", " ", text).split())

def match_province(name_str: str) -> str | None:
    n = norm(name_str)
    for alias, standard in PROVINCES_CIBLES.items():
        if alias in n:
            return standard
    return None

def download_and_extract() -> None:
    # URL de l'API geoBoundaries pour le Maroc au niveau ADM2
    url_api = "https://www.geoboundaries.org/api/current/gbOpen/MAR/ADM2/"
    headers = {"User-Agent": "Antigravity-Geospatial-QA/1.0"}
    
    print(f"1. Requête de métadonnées auprès de geoBoundaries ({url_api})...")
    req = urllib.request.Request(url_api, headers=headers)
    with urllib.request.urlopen(req) as resp:
        meta = json.loads(resp.read().decode("utf-8"))
    
    geojson_url = meta.get("gjDownloadURL")
    if not geojson_url:
        raise RuntimeError("Impossible de récupérer l'URL de téléchargement du GeoJSON.")
        
    print(f"2. Téléchargement du GeoJSON ADM2 Maroc ({geojson_url})...")
    req_gj = urllib.request.Request(geojson_url, headers=headers)
    with urllib.request.urlopen(req_gj) as resp:
        full_geojson = json.loads(resp.read().decode("utf-8"))
        
    features = full_geojson.get("features", [])
    print(f"Total features ADM2 Maroc trouvées : {len(features)}")
    
    selected_features = []
    found_provinces = {}
    
    for feat in features:
        props = feat.get("properties", {})
        shape_name = props.get("shapeName", "") or props.get("NAME_2", "") or props.get("ADM2_FR", "") or props.get("shapeGroup", "")
        
        matched = match_province(shape_name)
        if matched and matched not in found_provinces:
            # Nettoyer et normaliser les attributs pour controle_geographique_709_google.py
            feat["properties"]["province"] = matched
            feat["properties"]["region"] = "Tanger-Tétouan-Al Hoceïma"
            selected_features.append(feat)
            found_provinces[matched] = shape_name
            print(f"  [+] Identifié : {matched} (Source: {shape_name})")
            
    print(f"\n3. Bilan : {len(selected_features)} / 8 provinces identifiées.")
    expected = set(set(PROVINCES_CIBLES.values()))
    missing = expected - set(found_provinces.keys())
    
    if missing:
        print(f"[ATTENTION] Provinces manquantes : {missing}")
    else:
        print("[SUCCÈS] Les 8 provinces et préfectures sont complètes !")
        
    out_geojson = {
        "type": "FeatureCollection",
        "crs": {
            "type": "name",
            "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}
        },
        "features": selected_features
    }
    
    OUTPUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_GEOJSON, "w", encoding="utf-8") as f:
        json.dump(out_geojson, f, ensure_ascii=False, indent=2)
        
    print(f"4. Couche sauvegardée avec succès sous : {OUTPUT_GEOJSON}")

if __name__ == "__main__":
    download_and_extract()

