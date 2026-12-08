"""Carte Folium des établissements scolaires de Tanger-Tétouan-Al Hoceïma.

Usage (depuis la racine du projet):
    python scripts/carte_etablissements_tta.py

Les fichiers Excel/CSV de data/raw/education/verification sont lus automatiquement.
Le géocodeur Nominatim est volontairement limité à une requête/seconde et
met en cache les résultats dans geocoding_cache_tta.csv.
"""
from __future__ import annotations

import re
import sys
import time
import unicodedata
from html import escape
from pathlib import Path

import folium
import pandas as pd
from folium.plugins import MarkerCluster
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderServiceError, GeocoderTimedOut
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from config.settings import (
    ETABLISSEMENTS_A_VERIFIER_CSV, GEOCODING_CACHE_CSV, MAPS_DIR,
    RAW_EDUCATION_VERIFICATION_DIR, REFERENTIEL_SCOLAIRE_CSV,
)

ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR = RAW_EDUCATION_VERIFICATION_DIR
OUTPUT = MAPS_DIR / "carte_tta.html"
CACHE = GEOCODING_CACHE_CSV
REPORT = ETABLISSEMENTS_A_VERIFIER_CSV
LOCAL_REGISTER = REFERENTIEL_SCOLAIRE_CSV
PROVINCES = {
    "tanger assilah": "Tanger-Assilah", "tanger assila": "Tanger-Assilah",
    "mdiq fnideq": "M'diq-Fnideq", "mdiq-fnideq": "M'diq-Fnideq",
    "tetouan": "Tétouan", "fahs anjra": "Fahs-Anjra",
    "larache": "Larache", "al hoceima": "Al Hoceïma", "hoceima": "Al Hoceïma",
    "chefchaouen": "Chefchaouen", "ouezzane": "Ouezzane", "ouazzane": "Ouezzane",
}
COLS = {
    "name": ["Etablissement", "Établissement", "NOM_ETABLISSENTFR", "NOM_ETABLISSENTAR", "NOM_ETABLISSEMENT", "Nom"],
    "address": ["Adresse", "ADRESSEFR", "ADRESSE", "Address"],
    "city": ["Ville", "COMMUNE", "Commune", "LOCALITE", "Localité"],
    "province": ["PROVINCE", "Préfecture", "Prefecture", "Province"],
    "region": ["REGION", "Région", "Region"],
}


def norm(value) -> str:
    s = unicodedata.normalize("NFKD", str(value or "").casefold())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).replace("’", "'").split())


def col(df, candidates):
    lookup = {norm(c): c for c in df.columns}
    return next((lookup[norm(c)] for c in candidates if norm(c) in lookup), None)


def category_for(path: Path, frame: pd.DataFrame) -> str:
    hint = norm(path.stem)
    if "universit" in hint or "universit" in " ".join(map(norm, frame.columns)):
        return "Universitaire"
    if "primaire" in hint:
        return "Primaire"
    if any(x in hint for x in ("qualifiant", "collegial", "bts", "cpge", "secondaire")):
        return "Secondaire"
    # Source/type fields override filename when the source is not self-describing.
    for c in frame.columns:
        if any(k in norm(c) for k in ("type", "niveau", "cycle", "categorie")):
            values = " ".join(frame[c].dropna().astype(str).head(50).map(norm))
            if "universit" in values: return "Universitaire"
            if "primaire" in values: return "Primaire"
            if any(k in values for k in ("secondaire", "college", "lycee", "qualifiant")): return "Secondaire"
    return "Secondaire"


def detected_province(text: str) -> str:
    value = norm(text)
    # Longest terms first; tolerate punctuation and accents.
    for alias in sorted(PROVINCES, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", value):
            return PROVINCES[alias]
    return ""


def load_records() -> pd.DataFrame:
    records = []
    for path in sorted(INPUT_DIR.iterdir()):
        if path.suffix.lower() not in {".xlsx", ".xls", ".csv"}:
            continue
        try:
            sheets = pd.read_excel(path, sheet_name=None, dtype=str) if path.suffix.lower() != ".csv" else {"csv": pd.read_csv(path, dtype=str, sep=None, engine="python")}
        except Exception as exc:
            print(f"Fichier ignoré ({path.name}): {exc}")
            continue
        for frame in sheets.values():
            if frame.empty: continue
            name_c, addr_c, city_c, prov_c, reg_c = (col(frame, COLS[k]) for k in ("name", "address", "city", "province", "region"))
            if not name_c: continue
            category = category_for(path, frame)
            for _, row in frame.iterrows():
                name = str(row.get(name_c, "") or "").strip()
                if not name or name.casefold() == "nan": continue
                addr = str(row.get(addr_c, "") or "").strip() if addr_c else ""
                city = str(row.get(city_c, "") or "").strip() if city_c else ""
                province = str(row.get(prov_c, "") or "").strip() if prov_c else ""
                region = str(row.get(reg_c, "") or "").strip() if reg_c else ""
                loc_text = " ".join((province, city, region, addr))
                found = detected_province(province) or detected_province(city) or detected_province(loc_text)
                region_ok = not region or any(x in norm(region) for x in ("tanger tetouan al hoceima", "tanger-tetouan-al-hoceima", "tta"))
                # When an explicit province field exists, require a match there; if it is blank,
                # use locality/address evidence as requested.
                if not found or not region_ok: continue
                records.append({"nom": name, "categorie": category, "province": found,
                                "ville": city, "adresse": addr, "region_source": region,
                                "fichier_source": path.name})
    df = pd.DataFrame(records)
    if not df.empty:
        df = df.drop_duplicates(subset=["nom", "categorie", "province", "ville", "adresse"])
    return df


def geocode(df: pd.DataFrame) -> pd.DataFrame:
    # Reuse existing project coordinates only for unique exact name matches.
    # These coordinates are still marked for human validation in the source register.
    local_points = {}
    if LOCAL_REGISTER.exists():
        register = pd.read_csv(LOCAL_REGISTER, dtype=str).fillna("")
        for _, item in register.iterrows():
            if item.get("match_status") != "EXACT_MATCH_NEEDS_VALIDATION":
                continue
            try:
                lat, lon = float(item["latitude"]), float(item["longitude"])
                if not (-90 <= lat <= 90 and -180 <= lon <= 180): continue
            except (TypeError, ValueError):
                continue
            local_points[(norm(item.get("official_name", "")), norm(item.get("province", "")))] = (lat, lon)
    cache = pd.read_csv(CACHE, dtype=str).fillna("") if CACHE.exists() else pd.DataFrame(columns=["query", "latitude", "longitude", "status"])
    if "status" not in cache.columns: cache["status"] = ""
    cache = cache.drop_duplicates("query", keep="last").set_index("query") if not cache.empty else cache.set_index("query")
    # Explicitly identify the application and observe Nominatim's one-request/second limit.
    locator = Nominatim(user_agent="tta-school-map (contact: ayoub21nahiri@gmail.com)", timeout=20)
    results = []
    coord_sources = []
    service_blocked = False
    for _, row in df.iterrows():
        local_match = local_points.get((norm(row.nom), norm(row.province)))
        # Some source rows repeat the province inside the address; remove duplicate parts.
        parts = []
        for raw in (row.adresse, row.ville, row.province, "Tanger-Tétouan-Al Hoceïma", "Maroc"):
            part = re.sub(r"\s+", " ", str(raw or "")).strip(" ,;")
            if part and norm(part) not in {norm(existing) for existing in parts}:
                parts.append(part)
        query = ", ".join(parts)
        lat = lon = None
        if local_match:
            lat, lon = local_match
            coord_sources.append("Registre local — correspondance exacte, à valider")
        elif query in cache.index:
            try:
                if cache.loc[query, "latitude"] and cache.loc[query, "longitude"]:
                    lat, lon = float(cache.loc[query, "latitude"]), float(cache.loc[query, "longitude"])
            except (TypeError, ValueError): pass
            coord_sources.append("Cache Nominatim" if lat is not None else "Nominatim sans résultat / refus antérieur")
        elif not service_blocked:
            try:
                time.sleep(1.1)  # Do not exceed Nominatim's public service rate.
                place = locator.geocode(query, exactly_one=True, addressdetails=False)
                if place: lat, lon = place.latitude, place.longitude
                cache.loc[query, ["latitude", "longitude", "status"]] = [str(lat) if lat is not None else "", str(lon) if lon is not None else "", "ok" if place else "not_found"]
            except GeocoderServiceError as exc:
                # 629 means Nominatim is refusing this client: stop immediately, no retry loop.
                print(f"Nominatim refuse les requêtes ({exc}). Arrêt du géocodage; les autres lignes restent au rapport.")
                service_blocked = True
                cache.loc[query, ["latitude", "longitude", "status"]] = ["", "", "service_refused"]
            except GeocoderTimedOut as exc:
                print(f"Délai dépassé pour {row.nom}; ligne conservée sans coordonnées ({exc}).")
                cache.loc[query, ["latitude", "longitude", "status"]] = ["", "", "timeout"]
            cache.reset_index().to_csv(CACHE, index=False, encoding="utf-8-sig")
            coord_sources.append("Nominatim" if lat is not None else "Nominatim — non géocodé")
        else:
            coord_sources.append("Nominatim indisponible — non géocodé")
        results.append((lat, lon))
    df = df.copy()
    df["latitude"] = [p[0] for p in results]
    df["longitude"] = [p[1] for p in results]
    df["source_coordonnees"] = coord_sources
    return df


def make_map(df: pd.DataFrame):
    # OpenStreetMap tiles do not require a Carto API key.
    m = folium.Map(location=[35.5, -5.5], zoom_start=8, tiles="OpenStreetMap")
    palette = {"Primaire": "green", "Secondaire": "blue", "Universitaire": "purple"}
    # Layers are grouped by category and province: both dimensions remain independently toggleable.
    clusters = {}
    for category in palette:
        for province in PROVINCES.values():
            key = (category, province)
            group = folium.FeatureGroup(name=f"{category} — {province}", show=True)
            cluster = MarkerCluster(name="Établissements").add_to(group)
            group.add_to(m)
            clusters[key] = cluster
    valid = df.dropna(subset=["latitude", "longitude"])
    for _, row in valid.iterrows():
        if not (-90 <= float(row.latitude) <= 90 and -180 <= float(row.longitude) <= 180): continue
        popup = "<b>{}</b><br>Catégorie : {}<br>Province : {}<br>Ville : {}<br>Adresse : {}".format(
            *[escape(str(row.get(k, "") or "")) for k in ("nom", "categorie", "province", "ville", "adresse")])
        folium.Marker([float(row.latitude), float(row.longitude)], popup=folium.Popup(popup, max_width=350),
                      tooltip=str(row.nom), icon=folium.Icon(color=palette[row.categorie], icon="education", prefix="fa")).add_to(clusters[(row.categorie, row.province)])
    folium.LayerControl(collapsed=False).add_to(m)
    return m


def main():
    records = load_records()
    if records.empty:
        raise SystemExit(f"Aucun établissement TTAH détecté dans {INPUT_DIR}")
    located = geocode(records)
    # Conservative coordinate sanity envelope; without an administrative boundary this is a QA flag only.
    located["statut_geocodage"] = "Géocodé — contrôle administratif à confirmer"
    missing = located.latitude.isna() | located.longitude.isna()
    located.loc[missing, "statut_geocodage"] = "Non géocodé"
    outside = (~missing) & ~located.apply(lambda r: -6.8 <= float(r.longitude) <= -2.8 and 34.3 <= float(r.latitude) <= 36.5, axis=1)
    located.loc[outside, "statut_geocodage"] = "Hors enveloppe TTAH — à vérifier"
    located.to_csv(REPORT, index=False, encoding="utf-8-sig")
    make_map(located.loc[~missing & ~outside]).save(OUTPUT)
    print(f"Carte : {OUTPUT}\nRapport : {REPORT}\nÉtablissements retenus : {len(located)} ; géocodés : {(~missing).sum()} ; à vérifier : {(missing | outside).sum()}")


if __name__ == "__main__":
    main()
