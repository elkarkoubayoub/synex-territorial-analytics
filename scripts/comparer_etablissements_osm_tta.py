"""Compare official education registers with local OSM extracts for TTA.

No Google API is called. Google Maps links are generated only for manual review.

Run from the repository root:
    python scripts/comparer_etablissements_osm_tta.py

Optional paths:
    python scripts/comparer_etablissements_osm_tta.py \
        --official-dir data/raw/education/verification \\
        --osm data/processed/OSM/education_ttah.csv
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
from rapidfuzz import fuzz
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from config.settings import (
    INTERIM_DATA_DIR, NON_VALIDES_GOOGLE_MAPS_CSV, OSM_EDUCATION_CSV,
    RAPPORT_COMPARAISON_TTA_XLSX, RAW_EDUCATION_VERIFICATION_DIR, TABLES_DIR,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OFFICIAL = RAW_EDUCATION_VERIFICATION_DIR
DEFAULT_OSM = OSM_EDUCATION_CSV
DEFAULT_OUT = RAPPORT_COMPARAISON_TTA_XLSX
DEFAULT_CSV = NON_VALIDES_GOOGLE_MAPS_CSV
REGION = "Tanger-Tétouan-Al Hoceïma"
PROVINCES = {
    "tanger assilah": "Tanger-Assilah", "tanger assila": "Tanger-Assilah",
    "tanger assilah prefecture": "Tanger-Assilah", "tanger assila prefecture": "Tanger-Assilah",
    "mdiq fnideq": "M'diq-Fnideq", "mdiq fnideq prefecture": "M'diq-Fnideq",
    "mdiq fnideq prefecture de": "M'diq-Fnideq", "mdiq": "M'diq-Fnideq", "fnideq": "M'diq-Fnideq",
    "tetouan": "Tétouan", "tetouan province": "Tétouan", "tanger": "Tanger-Assilah", "tangier": "Tanger-Assilah",
    "mdiq": "M'diq-Fnideq", "m diq": "M'diq-Fnideq", "fahs anjra": "Fahs-Anjra", "anjra": "Fahs-Anjra",
    "larache": "Larache", "al hoceima": "Al Hoceïma", "hoceima": "Al Hoceïma",
    "chefchaouen": "Chefchaouen", "chaouen": "Chefchaouen", "ouezzane": "Ouezzane", "ouazzane": "Ouezzane",
}
REGION_ALIASES = {"tanger tetouan al hoceima", "tanger tetouan al hoceima region", "tta", "ttah"}


def norm(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", str(value)).casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).replace("’", "'")
    # Harmonize common school abbreviations before punctuation is removed.
    for pattern, replacement in [
        (r"\bsec\b", "secondaire"), (r"\bqual\b", "qualifiant"),
        (r"\blyc\b", "lycee"), (r"\bfac\b", "faculte"), (r"\buniv\b", "universite"),
        (r"\becole\b", "ecole"),
    ]:
        text = re.sub(pattern, replacement, text)
    text = re.sub(r"[^\w\u0600-\u06ff]+", " ", text)
    return " ".join(text.split())


def canonical_province(*values: object) -> str:
    text = " ".join(norm(v) for v in values if norm(v))
    for alias in sorted(PROVINCES, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", text):
            return PROVINCES[alias]
    return ""


def column(df: pd.DataFrame, options: list[str]) -> str | None:
    lookup = {norm(c): c for c in df.columns}
    return next((lookup[norm(x)] for x in options if norm(x) in lookup), None)


def text(row: pd.Series | dict, col: str | None) -> str:
    if not col:
        return ""
    value = row.get(col, "")
    return "" if pd.isna(value) else str(value).strip()


def source_category(path: Path, row: pd.Series | dict | None = None) -> str:
    stem = norm(path.stem)
    if "universit" in stem or "faculte" in stem:
        return "Universitaire"
    if "primaire" in stem:
        return "Primaire"
    if any(x in stem for x in ("qualifiant", "collegial", "secondaire", "cpge", "bts")):
        return "Secondaire"
    if row is not None:
        for c in row.keys() if isinstance(row, dict) else row.index:
            if any(k in norm(c) for k in ("niveau", "cycle", "type", "categorie")):
                v = norm(row.get(c, ""))
                if "primaire" in v: return "Primaire"
                if any(k in v for k in ("secondaire", "collegial", "qualifiant", "lycee", "cpge", "bts")): return "Secondaire"
                if "universit" in v or "faculte" in v: return "Universitaire"
    # Keep opaque education lists in secondary for explicit review in the report.
    return "Secondaire"


def read_table(path: Path) -> list[pd.DataFrame]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return [pd.read_csv(path, dtype=str, sep=None, engine="python").fillna("")]
    if suffix in {".xls", ".xlsx"}:
        sheets = pd.read_excel(path, sheet_name=None, dtype=str)
        return [frame.fillna("") for frame in sheets.values() if not frame.empty]
    return []


def official_records(folder: Path) -> pd.DataFrame:
    records = []
    extensions = {".csv", ".xls", ".xlsx"}
    for path in sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in extensions):
        try:
            frames = read_table(path)
        except Exception as exc:
            print(f"[AVERTISSEMENT] Lecture impossible {path.name}: {exc}")
            continue
        for frame in frames:
            name_col = column(frame, ["Etablissement", "Établissement", "NOM_ETABLISSENTFR", "NOM_ETABLISSEMENT", "NOM_ETABLISSENTAR", "nom_fr", "Nom", "name"])
            name_ar_col = column(frame, ["NOM_ETABLISSENTAR", "nom_ar", "name_ar"])
            address_col = column(frame, ["Adresse", "ADRESSEFR", "ADRESSE", "adresse_fr", "Address"])
            city_col = column(frame, ["Ville", "COMMUNE", "Commune", "LOCALITE", "Localité", "city"])
            province_col = column(frame, ["PROVINCE", "Province", "Préfecture", "Prefecture", "adm2_name"])
            region_col = column(frame, ["REGION", "Région", "Region", "adm1_name"])
            if not name_col:
                continue
            # itertuples avoids costly per-row dtype conversion, especially with
            # Arrow-backed strings in recent pandas versions.
            needed = list(dict.fromkeys(c for c in (name_col, name_ar_col, address_col, city_col, province_col, region_col) if c))
            for values in frame[needed].itertuples(index=False, name=None):
                row = dict(zip(needed, values))
                name = text(row, name_col)
                if not name:
                    continue
                province_raw, city, region = text(row, province_col), text(row, city_col), text(row, region_col)
                address = text(row, address_col)
                province = canonical_province(province_raw, city, address)
                region_key = norm(region)
                region_ok = not region or any(alias in region_key for alias in REGION_ALIASES)
                if not province or not region_ok:
                    continue
                category = source_category(path, row)
                records.append({
                    "nom_officiel": name, "nom_officiel_ar": text(row, name_ar_col),
                    "categorie": category, "province": province, "ville": city,
                    "region": REGION, "adresse": address, "fichier_officiel": path.name,
                    "_nom_norm": norm(" ".join((name, text(row, name_ar_col)))),
                })
    df = pd.DataFrame(records)
    if df.empty:
        return df
    return df.drop_duplicates(["nom_officiel", "categorie", "province", "ville", "adresse"]).reset_index(drop=True)


def read_osm(path: Path, boundary_path: Path | None = None) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix in {".geojson", ".json", ".shp", ".gpkg", ".kml"}:
        import geopandas as gpd
        gdf = gpd.read_file(path)
        if gdf.crs is None:
            gdf = gdf.set_crs("EPSG:4326")
        gdf = gdf.to_crs("EPSG:4326")
        geom = gdf.geometry
        gdf["_lon"] = geom.representative_point().x
        gdf["_lat"] = geom.representative_point().y
        frame = pd.DataFrame(gdf.drop(columns=[gdf.geometry.name]))
    elif suffix in {".csv", ".xls", ".xlsx"}:
        frames = read_table(path)
        if not frames:
            return pd.DataFrame()
        frame = pd.concat(frames, ignore_index=True)
    else:
        raise ValueError(f"Format OSM non pris en charge : {suffix}")
    name_col = column(frame, ["name", "name_fr", "nom", "nom_fr", "Etablissement", "official_name"])
    name_ar_col = column(frame, ["name_ar", "nom_ar"])
    province_col = column(frame, ["province", "adm2_name", "osm_province", "PROVINCE"])
    city_col = column(frame, ["addr_city", "city", "commune", "adm3_name", "adm4_name", "osm_commune", "Ville"])
    region_col = column(frame, ["adm1_name", "region", "REGION"])
    lat_col = column(frame, ["lat", "latitude", "_lat"])
    lon_col = column(frame, ["lon", "lng", "longitude", "_lon"])
    if not name_col:
        raise ValueError(f"Colonne de nom OSM introuvable dans {path}")
    # Map known OSM fields into a stable internal structure.
    osm = pd.DataFrame({
        "nom_osm": frame[name_col].fillna("").astype(str),
        "nom_osm_ar": frame[name_ar_col].fillna("").astype(str) if name_ar_col else "",
        "province_osm_brute": frame[province_col].fillna("").astype(str) if province_col else "",
        "ville_osm": frame[city_col].fillna("").astype(str) if city_col else "",
        "region_osm": frame[region_col].fillna("").astype(str) if region_col else "",
        "categorie_osm": frame[column(frame, ["amenity", "building", "type", "category"])].fillna("").astype(str) if column(frame, ["amenity", "building", "type", "category"]) else "",
        "osm_id": frame[column(frame, ["osm_id", "id", "etab_id"])].fillna("").astype(str) if column(frame, ["osm_id", "id", "etab_id"]) else "",
        "latitude_osm": pd.to_numeric(frame[lat_col], errors="coerce") if lat_col else pd.NA,
        "longitude_osm": pd.to_numeric(frame[lon_col], errors="coerce") if lon_col else pd.NA,
    })
    osm["province_osm"] = [canonical_province(p, c) for p, c in zip(osm.province_osm_brute, osm.ville_osm)]
    osm["_nom_norm"] = [norm(" ".join((n, a))) for n, a in zip(osm.nom_osm, osm.nom_osm_ar)]
    if boundary_path:
        import geopandas as gpd
        from shapely.geometry import Point
        boundary = gpd.read_file(boundary_path)
        if boundary.crs is None: boundary = boundary.set_crs("EPSG:4326")
        boundary = boundary.to_crs("EPSG:4326")
        region_geom = boundary.geometry.union_all()
        valid_xy = osm.latitude_osm.notna() & osm.longitude_osm.notna()
        inside = pd.Series(False, index=osm.index)
        inside.loc[valid_xy] = [region_geom.covers(Point(x, y)) for x, y in zip(osm.loc[valid_xy, "longitude_osm"], osm.loc[valid_xy, "latitude_osm"])]
        osm = osm.loc[inside].copy()
    else:
        prov_known = osm.province_osm.ne("")
        region_known = osm.region_osm.map(norm).isin({norm(x) for x in REGION_ALIASES})
        # An explicitly regional extract (e.g. education_ttah.csv) is already spatially scoped.
        prefiltered = any(tag in norm(path.stem) for tag in ("tta", "ttah", "regional"))
        if prefiltered:
            # The filename identifies a regional extract; keep records with no admin tag,
            # but exclude explicitly identified records from provinces outside TTAH.
            osm = osm.loc[~prov_known | osm.province_osm.isin(set(PROVINCES.values()))].copy()
        elif prov_known.any():
            osm = osm.loc[prov_known & osm.province_osm.isin(set(PROVINCES.values()))].copy()
        elif region_known.any():
            osm = osm.loc[region_known].copy()
        elif not prefiltered:
            raise ValueError("Le fichier OSM ne contient ni région/province reconnue ni limite régionale. Fournissez --boundary ou un extrait TTAH.")
        # Fill province from a known TTAH city name when present; otherwise retain unknown and do not
        # treat it as a contradictory admin value during matching.
    osm["_osm_row_id"] = range(len(osm))
    return osm.reset_index(drop=True)


def category_compatible(official: str, osm_type: str) -> bool:
    value = norm(osm_type)
    if not value:
        return True
    if official == "Primaire":
        return any(k in value for k in ("school", "ecole", "primaire", "education"))
    if official == "Universitaire":
        return any(k in value for k in ("university", "universite", "college", "faculty", "faculte"))
    return any(k in value for k in ("school", "ecole", "college", "lycee", "education", "university", "universite"))


def compare(official: pd.DataFrame, osm: pd.DataFrame, threshold: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    if official.empty:
        return pd.DataFrame(), osm.copy()
    result_rows, matched_osm = [], set()
    osm_records = osm.to_dict(orient="records")
    for off in official.to_dict(orient="records"):
        candidates = []
        for item in osm_records:
            # Score Latin/Arabic text and use province agreement as a hard gate when both are known.
            if off["province"] and item["province_osm"] and norm(off["province"]) != norm(item["province_osm"]):
                continue
            direct = fuzz.token_set_ratio(off["_nom_norm"], item["_nom_norm"])
            # A known city match is useful evidence; disagreement is reported and not validated.
            city_off, city_osm = norm(off["ville"]), norm(item["ville_osm"])
            city_ok = not city_off or not city_osm or city_off == city_osm or city_off in city_osm or city_osm in city_off
            cat_ok = category_compatible(off["categorie"], item["categorie_osm"])
            candidates.append((direct, city_ok, cat_ok, item))
        candidates.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        if candidates:
            score, city_ok, cat_ok, best = candidates[0]
            province_ok = not off["province"] or not best["province_osm"] or norm(off["province"]) == norm(best["province_osm"])
            valid = score >= threshold and city_ok and province_ok and cat_ok
            reason = "Correspondance normalisée" if valid else "; ".join(x for x, yes in [
                (f"score inférieur au seuil ({score:.0f} < {threshold})", score < threshold),
                ("ville/commune incohérente", not city_ok), ("province incohérente", not province_ok),
                ("catégorie OSM incompatible", not cat_ok)] if yes)
            matched_osm.add(int(best["_osm_row_id"])) if valid else None
            row = {**off, "nom_osm": best["nom_osm"], "categorie_osm": best["categorie_osm"],
                   "province_osm": best["province_osm"] or best["province_osm_brute"], "ville_osm": best["ville_osm"],
                   "latitude_osm": best["latitude_osm"], "longitude_osm": best["longitude_osm"],
                   "osm_id": best["osm_id"], "score_similarite": round(float(score), 1),
                   "coherence_province": province_ok, "coherence_ville": city_ok,
                   "coherence_categorie": cat_ok, "statut": "VALIDE" if valid else "NON_VALIDE",
                   "motif_non_validation": "" if valid else reason}
        else:
            row = {**off, "nom_osm": "", "categorie_osm": "", "province_osm": "", "ville_osm": "",
                   "latitude_osm": pd.NA, "longitude_osm": pd.NA, "osm_id": "", "score_similarite": 0,
                   "coherence_province": False, "coherence_ville": False, "coherence_categorie": False,
                   "statut": "NON_VALIDE", "motif_non_validation": "Aucune correspondance OSM dans la province"}
        query = " ".join(x for x in (row.get("nom_officiel", ""), row.get("province", ""), row.get("ville", ""), REGION, "Maroc") if x)
        row["lien_google_maps"] = "https://www.google.com/maps/search/?api=1&" + urlencode({"query": query}) if row["statut"] == "NON_VALIDE" else ""
        row["verif_manuelle"] = "" if row["statut"] == "NON_VALIDE" else ""
        result_rows.append(row)
    result = pd.DataFrame(result_rows)
    audit = osm.loc[~osm._osm_row_id.isin(matched_osm)].copy()
    audit["motif_audit"] = "Entité OSM sans correspondance officielle validée"
    return result, audit


def write_excel(path: Path, sheets: dict[str, pd.DataFrame]) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for sheet, frame in sheets.items():
            out = frame.drop(columns=[c for c in frame.columns if c.startswith("_")], errors="ignore")
            out.to_excel(writer, sheet_name=sheet, index=False)
    # Turn Google Maps URLs into clickable links in the non-valid sheet.
    from openpyxl import load_workbook
    book = load_workbook(path)
    ws = book["Non_Valides_Google_Maps"]
    headers = {cell.value: cell.column for cell in ws[1]}
    col = headers.get("lien_google_maps")
    if col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row=row, column=col)
            if cell.value:
                cell.hyperlink = cell.value
                cell.style = "Hyperlink"
    book.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official-dir", type=Path, default=DEFAULT_OFFICIAL)
    parser.add_argument("--osm", type=Path, default=DEFAULT_OSM)
    parser.add_argument("--boundary", type=Path, default=None, help="Limite GeoJSON/shapefile régionale optionnelle")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--csv-output", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--threshold", type=int, default=86, help="Seuil RapidFuzz 0-100; défaut 86")
    args = parser.parse_args()
    if not args.official_dir.exists(): parser.error(f"Dossier officiel introuvable: {args.official_dir}")
    if not args.osm.exists(): parser.error(f"Fichier OSM introuvable: {args.osm}")
    official = official_records(args.official_dir)
    osm = read_osm(args.osm, args.boundary)
    result, osm_unmatched = compare(official, osm, args.threshold)
    valid = result.loc[result.statut.eq("VALIDE")].copy()
    invalid = result.loc[result.statut.eq("NON_VALIDE")].copy()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.csv_output.parent.mkdir(parents=True, exist_ok=True)
    invalid.drop(columns=[c for c in invalid.columns if c.startswith("_")], errors="ignore").to_csv(args.csv_output, index=False, encoding="utf-8-sig")
    write_excel(args.output, {"Etablissements_Valides": valid,
                              "Non_Valides_Google_Maps": invalid,
                              "OSM_Hors_Officiel": osm_unmatched})
    print(f"Officiels TTAH analysés : {len(official)}")
    print(f"OSM TTAH analysés : {len(osm)}")
    print(f"Valides : {len(valid)} | Non valides : {len(invalid)} | OSM hors officiel : {len(osm_unmatched)}")
    print(f"Excel : {args.output}\nCSV : {args.csv_output}")


if __name__ == "__main__":
    main()


