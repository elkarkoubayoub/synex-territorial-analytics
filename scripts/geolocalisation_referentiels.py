"""Build traceable TTAH official facility registers from project sources.

Coordinates are assigned to an official record only for a unique, exact
name-and-administration match. All other candidates remain for human review.
No geocoder or fabricated coordinate is used.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import geopandas as gpd
import pandas as pd

REGION_NAMES = {"tanger tetouan al hoceima"}
PROVINCE_ALIASES = {
    "tetouan": "tetouan", "tetouan province": "tetouan",
    "tanger assila": "tanger assilah", "tanger-assila": "tanger assilah",
    "tanger-assilah": "tanger assilah", "tangier assilah": "tanger assilah",
    "mdi q fnideq": "mdiq fnideq", "mdiq fnideq": "mdiq fnideq",
    "m diq fnideq": "mdiq fnideq", "mdiq-fnideq": "mdiq fnideq",
    "fahs anjra": "fahs anjra", "fahs-anjra": "fahs anjra",
}
REGION_BBOX = (-6.8, -2.8, 34.3, 36.5)  # broad QA envelope only; not an administrative boundary
OUT_FIELDS = [
    "facility_id", "source_record_id", "official_source", "official_name",
    "official_name_ar", "service", "official_category", "province",
    "commune", "commune_type", "latitude", "longitude", "coordinate_source",
    "geolocation_method", "precision", "validation_status", "match_status",
    "match_score", "osm_id", "osm_name", "osm_name_fr", "osm_name_ar",
    "osm_name_en", "osm_name_latin", "osm_category", "osm_commune",
    "osm_province", "candidate_count", "verification_name_exact",
    "verification_commune_exact", "verification_province_exact",
    "verification_category_compatible", "verification_coordinate_valid",
    "verification_within_bbox", "verification_osm_id_unique",
    "verification_boundary_status", "verification_summary", "validation_note",
]


def normalize_name(value: object) -> str:
    """Conservative Unicode normalization; does not translate between scripts."""
    if value is None or pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", str(value)).casefold()).replace("ـ", "")
    chars = []
    for ch in text:
        if unicodedata.category(ch) in {"Mn", "Me"}:
            continue
        if ch in "أإآٱ":
            ch = "ا"
        elif ch in "ىئ":
            ch = "ي"
        elif ch == "ة":
            ch = "ه"
        chars.append(ch if ch.isalnum() else " ")
    return " ".join("".join(chars).split())


def normalize_province(value: object) -> str:
    key = normalize_name(value)
    key = re.sub(r"\b(province|prefecture|province de|prefecture de)\b", "", key).strip()
    return PROVINCE_ALIASES.get(key, key)


def bilingual_keys(*values: object) -> set[str]:
    """Return whole-name and per-script keys, retaining Arabic and Latin separately."""
    result: set[str] = set()
    for value in values:
        key = normalize_name(value)
        if key and any(char.isalpha() for char in key):
            result.add(key)
            latin = " ".join(re.findall(r"[a-z0-9]+", key))
            arabic = " ".join(re.findall(r"[\u0600-\u06ff]+", key))
            if latin and any(char.isalpha() for char in latin):
                result.add(latin)
            if arabic and any(char.isalpha() for char in arabic):
                result.add(arabic)
    return result


def name_similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    best = 0.0
    if a.intersection(b):
        return 100.0
    for left in a:
        left_ar = any("\u0600" <= c <= "\u06ff" for c in left)
        for right in b:
            right_ar = any("\u0600" <= c <= "\u06ff" for c in right)
            if left_ar == right_ar:
                best = max(best, 100 * difflib.SequenceMatcher(None, left, right, autojunk=False).ratio())
    return round(best, 2)


GENERIC_NAME_PARTS = {normalize_name(x) for x in {
    "ecole", "ecoles", "etablissement", "etablissements", "scolaire", "scolaires",
    "secteur", "groupe", "lycee", "collegial", "college", "primaire", "qualifiant", "annexe",
    "مدرسة", "مدرسه", "ابتدائية", "الابتدائية", "ثانوية", "اعدادية", "الإعدادية",
    "التأهيلية", "فرعية", "مجموعة", "المجموعة", "المدرسية", "مدارس", "مركز", "الصحية", "صحي",
}}


def name_signatures(keys: set[str]) -> set[str]:
    signatures = set()
    for key in keys:
        parts = [x for x in key.split() if x not in GENERIC_NAME_PARTS]
        if parts:
            signatures.add(" ".join(parts))
    return signatures or keys


def category_compatible(service: str, official_category: str, osm_category: str) -> str:
    cat = normalize_name(osm_category)
    if service == "education":
        if cat in {"school", "college"}:
            return "compatible"
        if cat == "kindergarten":
            return "incompatible"
        return "review"
    if cat in {"pharmacy", "dentist", "doctor", "doctors", "laboratory"}:
        return "incompatible"
    if cat in {"hospital", "clinic", "healthcare", "health centre", "health center"}:
        return "possible_not_equivalent"
    return "review"


def _text(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def _valid_xy(lat: object, lon: object) -> bool:
    try:
        y, x = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return -90 <= y <= 90 and -180 <= x <= 180


def _region_filter(gdf: gpd.GeoDataFrame, service: str) -> gpd.GeoDataFrame:
    col = "adm1_name" if "adm1_name" in gdf.columns else None
    if col:
        norm = gdf[col].map(normalize_name)
        mask = norm.isin({normalize_name(x) for x in REGION_NAMES})
        # Regional HOTOSM extract has one known region name in the file metadata;
        # retain exact TTAH admin rows only and report the actual match count.
        return gdf.loc[mask].copy()
    raise ValueError(f"Aucune colonne admin1 disponible pour filtrer {service} sur TTAH")


def _osm_records(gdf: gpd.GeoDataFrame, service: str) -> list[dict]:
    result = []
    point_geometries = gdf.geometry.geom_type.eq("Point")
    representative_points = {}
    for index in gdf.index[point_geometries]:
        representative_points[index] = gdf.at[index, "geometry"]
    polygon_rows = gdf.loc[~point_geometries & gdf.geometry.notna() & ~gdf.geometry.is_empty]
    if not polygon_rows.empty:
        bounds = polygon_rows.geometry.bounds
        center_longitude = (bounds["minx"] + bounds["maxx"]) / 2
        zone_for_row = center_longitude.map(lambda x: int((x + 180) // 6) + 1)
        for zone in sorted(zone_for_row.unique()):
            subset = polygon_rows.loc[zone_for_row == zone]
            projected = subset.to_crs(f"EPSG:{32600 + zone}").geometry.centroid.to_crs("EPSG:4326")
            representative_points.update(projected.items())
    for _, row in gdf.iterrows():
        geom = row.geometry
        point = representative_points.get(row.name)
        if geom is None or geom.is_empty or point is None:
            lat, lon, precision, coord_source = None, None, "", "NO_GEOMETRY"
        else:
            lat, lon = float(point.y), float(point.x)
            precision = "OSM_POINT" if geom.geom_type == "Point" else "OSM_POLYGON_CENTROID"
            coord_source = "OSM_GEOMETRY"
        if service == "education":
            osm_id = _text(row.get("id"))
            name = _text(row.get("name"))
            name_fr, name_ar = _text(row.get("name_fr")), _text(row.get("name_ar"))
            name_en, name_latin = _text(row.get("name_en")), _text(row.get("name_latin"))
            category = _text(row.get("amenity")) or _text(row.get("building"))
            admin_commune = _text(row.get("adm3_name")) or _text(row.get("adm4_name"))
            admin_province = _text(row.get("adm2_name"))
            name_fields = (row.get("name"), row.get("name_fr"), row.get("name_en"), row.get("name_ar"), row.get("name_latin"))
        else:
            osm_id = _text(row.get("id"))
            name = _text(row.get("name"))
            name_fr, name_ar = _text(row.get("name_fr")), _text(row.get("name_ar"))
            name_en, name_latin = _text(row.get("name_en")), _text(row.get("name_latin"))
            category = _text(row.get("healthcare")) or _text(row.get("amenity"))
            admin_commune = _text(row.get("adm3_name")) or _text(row.get("adm4_name"))
            admin_province = _text(row.get("adm2_name"))
            name_fields = (row.get("name"), row.get("name_fr"), row.get("name_en"), row.get("name_ar"), row.get("name_latin"))
        keys = bilingual_keys(*name_fields)
        x0, x1, y0, y1 = REGION_BBOX
        inside_bbox = bool(lat is not None and lon is not None and x0 <= lon <= x1 and y0 <= lat <= y1)
        result.append({
            "osm_id": osm_id, "osm_name": name, "osm_name_fr": name_fr,
            "osm_name_ar": name_ar, "osm_name_en": name_en, "osm_name_latin": name_latin,
            "name_keys": keys,
            "name_signatures": name_signatures(keys), "osm_category": category,
            "commune": admin_commune, "commune_key": normalize_name(admin_commune),
            "province": admin_province, "province_key": normalize_province(admin_province),
            "latitude": lat, "longitude": lon, "precision": precision,
            "coordinate_source": coord_source, "inside_bbox": inside_bbox,
            "geometry_type": row.geometry.geom_type if row.geometry is not None else "NULL",
            "source": "OpenStreetMap contributors via HOTOSM",
        })
    return result


def _candidate_search(official: dict, osm_rows: list[dict], service: str,
                      exact_global: list[dict] | None = None) -> list[dict]:
    exact_local = []
    for osm in osm_rows:
        if not official["name_keys"].intersection(osm["name_keys"]):
            continue
        compat = category_compatible(service, official["category"], osm["osm_category"])
        if compat == "incompatible":
            continue
        exact_local.append({**osm, "name_similarity": 100.0, "commune_match": True,
                            "province_match": True, "category_compatibility": compat,
                            "name_exact": True,
                            "score": 100.0 if compat != "review" else 98.0})
    if exact_local:
        return sorted(exact_local, key=lambda x: x["osm_id"])
    same_admin = []
    for osm in osm_rows:
        sim = name_similarity(official["name_signatures"], osm["name_signatures"])
        if sim >= 74:
            compat = category_compatible(service, official["category"], osm["osm_category"])
            score = min(100.0, round(0.8 * sim + 18 + (2 if compat in {"compatible", "possible_not_equivalent"} else 0), 2))
            same_admin.append({**osm, "name_similarity": sim, "commune_match": True,
                               "province_match": True, "category_compatibility": compat,
                               "name_exact": bool(official["name_keys"].intersection(osm["name_keys"])),
                               "score": score})
    if same_admin:
        return sorted(same_admin, key=lambda x: (-x["score"], x["osm_id"]))

    # A name-only exact candidate is review evidence, never a coordinate assignment.
    exact_global = exact_global or []
    output = []
    for osm in exact_global:
        c_match = bool(official["commune_key"] and osm["commune_key"] == official["commune_key"])
        p_match = bool(official["province_key"] and osm["province_key"] == official["province_key"])
        compat = category_compatible(service, official["category"], osm["osm_category"])
        output.append({**osm, "name_similarity": 100.0, "commune_match": c_match,
                       "province_match": p_match, "category_compatibility": compat,
                       "name_exact": True,
                       "score": round(80 + 10 * c_match + 8 * p_match, 2)})
    return sorted(output, key=lambda x: (-x["score"], x["osm_id"]))


def _match_one(official: dict, osm_rows: list[dict], service: str,
               exact_global: list[dict] | None = None) -> tuple[dict, list[dict]]:
    candidates = _candidate_search(official, osm_rows, service, exact_global)
    local = [c for c in candidates if c["commune_match"] and c["province_match"]]
    eligible = [c for c in local if c["category_compatibility"] != "incompatible"]
    if eligible:
        top = eligible[0]
        tied = len(eligible) > 1 and top["score"] - eligible[1]["score"] < 3
        if top.get("name_exact", False) and not tied and top["category_compatibility"] in {"compatible", "possible_not_equivalent"}:
            status = "EXACT_MATCH_NEEDS_VALIDATION"
        elif top["name_similarity"] >= 88 and not tied:
            status = "PROBABLE_NEEDS_VALIDATION"
        else:
            status = "AMBIGUOUS_NEEDS_VALIDATION" if tied or top["name_similarity"] >= 74 else "NO_MATCH"
    elif candidates:
        top = candidates[0]
        status = "AMBIGUOUS_ADMIN_OR_CATEGORY"
    else:
        top = None
        status = "NO_MATCH"
    chosen = top if status == "EXACT_MATCH_NEEDS_VALIDATION" else None
    primary = {
        "match_status": status,
        "match_score": top["score"] if top else "",
        "candidate_count": len(candidates),
        "candidate": top,
        "localized_candidate": chosen,
        "candidates": candidates[:5],
    }
    return primary, candidates[:5]


def _make_official_records(path: Path, service: str) -> list[dict]:
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    records = []
    for index, row in df.iterrows():
        if service == "education":
            name, name_ar, category = row.get("nom_fr", ""), row.get("nom_ar", ""), row.get("niveau", "")
            source = "MENPS / listes d’établissements publics"
        else:
            name, name_ar, category = row.get("nom_fr", ""), "", row.get("categorie", "")
            source = "MSPS / ESSP 2025"
        commune, province = row.get("commune", ""), row.get("province", "")
        records.append({
            "facility_id": f"{'MENPS' if service == 'education' else 'MSPS'}_{service.upper()}_{index + 1:05d}",
            "source_record_id": f"{Path(path).name}:row_{index + 2}",
            "official_source": source, "official_name": name, "official_name_ar": name_ar,
            "service": service, "category": category, "province": province,
            "province_key": normalize_province(province), "commune": commune,
            "commune_key": normalize_name(commune), "commune_type": row.get("type_commune", ""),
            "name_keys": bilingual_keys(name, name_ar),
            "name_signatures": name_signatures(bilingual_keys(name, name_ar)), "raw": row.to_dict(),
        })
    return records


def _write_geojson(records: list[dict], output: Path) -> None:
    features = []
    for r in records:
        lat, lon = r.get("latitude"), r.get("longitude")
        geom = {"type": "Point", "coordinates": [float(lon), float(lat)]} if _valid_xy(lat, lon) else None
        props = {k: v for k, v in r.items() if k not in {"latitude", "longitude"}}
        features.append({"type": "Feature", "geometry": geom, "properties": props})
    output.write_text(json.dumps({"type": "FeatureCollection", "name": output.stem,
                                  "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC::CRS84"}},
                                  "features": features}, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_csv(rows: list[dict], output: Path, fields: list[str]) -> None:
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _process_service(root: Path, out_dir: Path, service: str) -> tuple[dict, list[dict], list[dict]]:
    data = root / "data"
    official_file = data / "processed" / "official_list" / ("education_menps_ttah.csv" if service == "education" else "sante_msps_ttah.csv")
    osm_file = data / "staging" / "unzipped" / "hotosm_mar_education_facilities_osm_geojson" / "education_facilities.geojson" if service == "education" else data / "raw" / "health_facilities" / "health_facilities.geojson"
    official = _make_official_records(official_file, service)
    osm_all = gpd.read_file(osm_file)
    if osm_all.crs is None:
        raise ValueError(f"CRS absent: {osm_file}")
    osm_region = _region_filter(osm_all, service)
    osm_rows = _osm_records(osm_region.to_crs("EPSG:4326"), service)

    osm_admin_index = defaultdict(list)
    osm_name_index = defaultdict(list)
    osm_id_counts = Counter(r["osm_id"] for r in osm_rows)
    for osm in osm_rows:
        osm_admin_index[(osm["province_key"], osm["commune_key"])].append(osm)
        for key in osm["name_keys"]:
            osm_name_index[key].append(osm)

    assigned: dict[str, dict] = {}
    candidate_relations = defaultdict(list)
    candidate_rows = []
    official_out = []
    for item in official:
        local_rows = osm_admin_index.get((item["province_key"], item["commune_key"]), [])
        exact_global_map = {r["osm_id"]: r for key in item["name_keys"] for r in osm_name_index.get(key, [])}
        match, candidates = _match_one(item, local_rows, service, list(exact_global_map.values()))
        for cand in candidates:
            candidate_relations[cand["osm_id"]].append((item["facility_id"], match["match_status"], cand["score"]))
        best = match["candidate"]
        loc = match["localized_candidate"]
        if loc:
            assigned[item["facility_id"]] = loc
        for rank, cand in enumerate(candidates, 1):
            candidate_rows.append({
                "facility_id": item["facility_id"], "official_name": item["official_name"],
                "official_name_ar": item["official_name_ar"], "official_province": item["province"],
                "official_commune": item["commune"], "service": service, "candidate_rank": rank,
                "osm_id": cand["osm_id"], "osm_name": cand["osm_name"],
                "osm_name_fr": cand["osm_name_fr"], "osm_name_ar": cand["osm_name_ar"],
                "osm_name_en": cand["osm_name_en"], "osm_name_latin": cand["osm_name_latin"],
                "osm_province": cand["province"], "osm_commune": cand["commune"],
                "name_similarity": cand["name_similarity"], "commune_match": cand["commune_match"],
                "province_match": cand["province_match"], "category_compatibility": cand["category_compatibility"],
                "score": cand["score"], "suggested_status": match["match_status"],
                "coordinates": f"{cand['longitude']},{cand['latitude']}",
                "coordinates_source": cand["coordinate_source"], "review_required": "yes",
            })
        latitude = loc["latitude"] if loc else ""
        longitude = loc["longitude"] if loc else ""
        is_localized = _valid_xy(latitude, longitude)
        note = "Appariement exact unique nom + commune + province; validation cartographique humaine requise." if loc else "Aucune coordonnée officielle validée; voir le journal des candidats."
        osm_category = loc["osm_category"] if loc else (best["osm_category"] if best else "")
        evidence = loc or best
        component_name_exact = bool(evidence and evidence.get("name_exact", False))
        component_commune_exact = bool(evidence and evidence.get("commune_match", False))
        component_province_exact = bool(evidence and evidence.get("province_match", False))
        component_category_ok = bool(evidence and evidence.get("category_compatibility") in {"compatible", "possible_not_equivalent"})
        component_coord_valid = bool(loc and _valid_xy(latitude, longitude))
        component_bbox = bool(evidence and evidence.get("inside_bbox", False))
        component_id_unique = bool(evidence and osm_id_counts[evidence["osm_id"]] == 1)
        verification_summary = "PASS_AUTOMATED_PENDING_VISUAL" if (loc and component_name_exact and component_commune_exact and component_province_exact and component_category_ok and component_coord_valid and component_bbox and component_id_unique) else ("REVIEW_NAME_OR_CANDIDATE" if evidence else "NO_OSM_CANDIDATE")
        out = {
            "facility_id": item["facility_id"], "source_record_id": item["source_record_id"],
            "official_source": item["official_source"], "official_name": item["official_name"],
            "official_name_ar": item["official_name_ar"], "service": service,
            "official_category": item["category"], "province": item["province"], "commune": item["commune"],
            "commune_type": item["commune_type"], "latitude": latitude, "longitude": longitude,
            "coordinate_source": loc["coordinate_source"] if loc else "",
            "geolocation_method": "OSM_EXACT_ADMIN_NAME_MATCH" if loc else "NOT_GEOLOCATED",
            "precision": loc["precision"] if loc else "NONE",
            "validation_status": "NEEDS_VALIDATION" if loc else "NOT_LOCALIZED",
            "match_status": match["match_status"], "match_score": match["match_score"],
            "osm_id": loc["osm_id"] if loc else (best["osm_id"] if best else ""),
            "osm_name": loc["osm_name"] if loc else (best["osm_name"] if best else ""),
            "osm_name_fr": loc["osm_name_fr"] if loc else (best["osm_name_fr"] if best else ""),
            "osm_name_ar": loc["osm_name_ar"] if loc else (best["osm_name_ar"] if best else ""),
            "osm_name_en": loc["osm_name_en"] if loc else (best["osm_name_en"] if best else ""),
            "osm_name_latin": loc["osm_name_latin"] if loc else (best["osm_name_latin"] if best else ""),
            "osm_category": osm_category,
            "osm_commune": loc["commune"] if loc else (best["commune"] if best else ""),
            "osm_province": loc["province"] if loc else (best["province"] if best else ""),
            "candidate_count": match["candidate_count"],
            "verification_name_exact": component_name_exact,
            "verification_commune_exact": component_commune_exact,
            "verification_province_exact": component_province_exact,
            "verification_category_compatible": component_category_ok,
            "verification_coordinate_valid": component_coord_valid,
            "verification_within_bbox": component_bbox,
            "verification_osm_id_unique": component_id_unique,
            "verification_boundary_status": "NOT_INDEPENDENTLY_CHECKED_NO_COMPLETE_ADMIN_BOUNDARIES",
            "verification_summary": verification_summary, "validation_note": note,
        }
        official_out.append(out)

    reverse_assignments = defaultdict(list)
    for official_id, match in assigned.items():
        reverse_assignments[match["osm_id"]].append(official_id)
    multiple_assignment_ids = {osm_id for osm_id, ids in reverse_assignments.items() if len(ids) > 1}
    multiple_official_ids = {official_id for osm_id in multiple_assignment_ids for official_id in reverse_assignments[osm_id]}
    if multiple_official_ids:
        for row in official_out:
            if row["facility_id"] in multiple_official_ids:
                row.update({"latitude": "", "longitude": "", "coordinate_source": "",
                            "geolocation_method": "NOT_GEOLOCATED_MULTIPLE_OFFICIAL_CANDIDATES",
                            "precision": "NONE", "validation_status": "NEEDS_VALIDATION",
                            "match_status": "AMBIGUOUS_MULTIPLE_OFFICIAL",
                            "verification_coordinate_valid": False,
                            "verification_summary": "REVIEW_MULTIPLE_OFFICIAL_CANDIDATES", "validation_note":
                            "Le même objet OSM est candidat exact pour plusieurs lignes officielles; aucune ligne n’est localisée automatiquement."})
        for row in candidate_rows:
            if row["facility_id"] in multiple_official_ids:
                row["suggested_status"] = "AMBIGUOUS_MULTIPLE_OFFICIAL"
        for osm_id in multiple_assignment_ids:
            candidate_relations[osm_id] = [(official_id, "AMBIGUOUS_MULTIPLE_OFFICIAL", score)
                                           for official_id, _, score in candidate_relations[osm_id]]
            for official_id in reverse_assignments[osm_id]:
                assigned.pop(official_id, None)

    # Keep every OSM feature, with IDs/admin codes, separate from official registers.
    osm_to_official = defaultdict(list)
    for official_id, match in assigned.items():
        osm_to_official[match["osm_id"]].append(official_id)
    osm_out = []
    for osm in osm_rows:
        matched_ids = osm_to_official.get(osm["osm_id"], [])
        relations = candidate_relations.get(osm["osm_id"], [])
        relation_statuses = [x[1] for x in relations]
        if matched_ids:
            relation = "EXACT_MATCH_NEEDS_VALIDATION"
        elif "AMBIGUOUS_NEEDS_VALIDATION" in relation_statuses or "AMBIGUOUS_ADMIN_OR_CATEGORY" in relation_statuses:
            relation = "AMBIGUOUS_CANDIDATE"
        elif "PROBABLE_NEEDS_VALIDATION" in relation_statuses:
            relation = "PROBABLE_CANDIDATE"
        else:
            relation = "OSM_SUPPLEMENT_UNMATCHED"
        osm_out.append({
            "osm_id": osm["osm_id"], "name": osm["osm_name"], "service": service,
            "name_fr": osm["osm_name_fr"], "name_ar": osm["osm_name_ar"],
            "name_en": osm["osm_name_en"], "name_latin": osm["osm_name_latin"],
            "osm_category": osm["osm_category"], "province": osm["province"], "commune": osm["commune"],
            "latitude": osm["latitude"], "longitude": osm["longitude"],
            "coordinate_source": osm["coordinate_source"], "precision": osm["precision"],
            "osm_geometry_type": osm["geometry_type"], "osm_admin1": _text(osm_region.iloc[0].get("adm1_name")) if len(osm_region) else "",
            "osm_admin2_pcode": "", "osm_admin3_pcode": "",
            "relation_to_official": relation,
            "official_ids": ";".join(sorted(set(matched_ids + [x[0] for x in relations]))),
            "candidate_scores": ";".join(str(x[2]) for x in relations), "inside_tta_bbox": osm["inside_bbox"],
            "validation_status": "NEEDS_VALIDATION",
            "source": osm["source"],
        })
    # Restore administrative codes directly from the source rows.
    source_by_id = {str(row.get("id")): row for _, row in osm_region.iterrows()}
    for o in osm_out:
        source_row = source_by_id.get(o["osm_id"])
        if source_row is not None:
            o["osm_admin2_pcode"] = _text(source_row.get("adm2_pcode"))
            o["osm_admin3_pcode"] = _text(source_row.get("adm3_pcode"))

    prefix = "etablissements_scolaires" if service == "education" else "etablissements_sanitaires"
    _write_csv(official_out, out_dir / f"{prefix}_ttah.csv", OUT_FIELDS)
    _write_geojson(official_out, out_dir / f"{prefix}_ttah.geojson")
    osm_fields = list(osm_out[0].keys()) if osm_out else ["osm_id", "name", "service"]
    _write_csv(osm_out, out_dir / f"osm_supplement_{service}_ttah.csv", osm_fields)
    _write_geojson(osm_out, out_dir / f"osm_supplement_{service}_ttah.geojson")
    candidate_fields = ["facility_id", "official_name", "official_name_ar", "official_province", "official_commune", "service", "candidate_rank", "osm_id", "osm_name", "osm_name_fr", "osm_name_ar", "osm_name_en", "osm_name_latin", "osm_province", "osm_commune", "name_similarity", "commune_match", "province_match", "category_compatibility", "score", "suggested_status", "coordinates", "coordinates_source", "review_required"]
    _write_csv(candidate_rows, out_dir / f"candidats_appariement_{service}_ttah.csv", candidate_fields)
    if service == "education":
        _write_csv(official_out, out_dir / "verification_correspondances_scolaires_ttah.csv", OUT_FIELDS)

    anomalies = []
    for row in official_out:
        if row["match_status"] != "EXACT_MATCH_NEEDS_VALIDATION":
            anomalies.append({"service": service, "record_type": "official", "record_id": row["facility_id"],
                              "anomaly_type": row["match_status"], "name": row["official_name"],
                              "province": row["province"], "commune": row["commune"],
                              "detail": row["validation_note"]})
    for osm in osm_rows:
        if not _valid_xy(osm["latitude"], osm["longitude"]):
            anomalies.append({"service": service, "record_type": "osm", "record_id": osm["osm_id"],
                              "anomaly_type": "INVALID_OR_NULL_COORDINATES", "name": osm["osm_name"],
                              "province": osm["province"], "commune": osm["commune"], "detail": "Coordonnée absente ou hors plage lat/lon."})
        if not osm["inside_bbox"]:
            anomalies.append({"service": service, "record_type": "osm", "record_id": osm["osm_id"],
                              "anomaly_type": "OUTSIDE_BROAD_TTAH_ENVELOPE", "name": osm["osm_name"],
                              "province": osm["province"], "commune": osm["commune"], "detail": "Hors emprise de contrôle approximative; cela ne constitue pas un test de limite administrative."})
    anomaly_fields = ["service", "record_type", "record_id", "anomaly_type", "name", "province", "commune", "detail"]
    _write_csv(anomalies, out_dir / f"anomalies_controle_{service}_ttah.csv", anomaly_fields)

    exact = sum(r["match_status"] == "EXACT_MATCH_NEEDS_VALIDATION" for r in official_out)
    probable = sum(r["match_status"] == "PROBABLE_NEEDS_VALIDATION" for r in official_out)
    ambiguous = sum(r["match_status"] in {"AMBIGUOUS_NEEDS_VALIDATION", "AMBIGUOUS_ADMIN_OR_CATEGORY", "AMBIGUOUS_MULTIPLE_OFFICIAL"} for r in official_out)
    localized = sum(_valid_xy(r["latitude"], r["longitude"]) for r in official_out)
    official_keys = [(normalize_province(r["province"]), normalize_name(r["commune"]),
                      normalize_name(r["official_name"]), normalize_name(r["official_name_ar"]),
                      normalize_name(r["official_category"])) for r in official_out]
    duplicates = len(official_out) - len(set(official_keys))
    named_sites = defaultdict(set)
    for row in official_out:
        key = (normalize_province(row["province"]), normalize_name(row["commune"]), normalize_name(row["official_name"]))
        if key[2]:
            named_sites[key].add(normalize_name(row["official_category"]))
    multi_category_named_sites = sum(len(cats) > 1 for cats in named_sites.values())
    duplicate_osm_ids = len(osm_rows) - len({r["osm_id"] for r in osm_rows})
    coord_counts = Counter((r["longitude"], r["latitude"]) for r in osm_rows if _valid_xy(r["latitude"], r["longitude"]))
    repeated_coords = sum(v - 1 for v in coord_counts.values() if v > 1)
    valid_osm_coords = sum(_valid_xy(r["latitude"], r["longitude"]) for r in osm_rows)
    bbox_out = sum(not r["inside_bbox"] for r in osm_rows)
    summary = {
        "service": service, "official_input": len(official_out), "osm_national_input": len(osm_all),
        "osm_region_input": len(osm_rows), "official_localized_exact": localized,
        "official_exact_match_needs_validation": exact, "official_probable_needs_validation": probable,
        "automated_exact_identity_checks_passed": sum(r["match_status"] == "EXACT_MATCH_NEEDS_VALIDATION" and r["verification_summary"] == "PASS_AUTOMATED_PENDING_VISUAL" for r in official_out),
        "automated_exact_identity_check_failures": sum(r["match_status"] == "EXACT_MATCH_NEEDS_VALIDATION" and r["verification_summary"] != "PASS_AUTOMATED_PENDING_VISUAL" for r in official_out),
        "official_ambiguous": ambiguous,
        "official_no_match": sum(r["match_status"] == "NO_MATCH" for r in official_out),
        "osm_supplemental_unmatched": sum(r["relation_to_official"] == "OSM_SUPPLEMENT_UNMATCHED" for r in osm_out),
        "osm_exact_candidate_entities": sum(r["relation_to_official"] == "EXACT_MATCH_NEEDS_VALIDATION" for r in osm_out),
        "osm_review_candidate_entities": sum(r["relation_to_official"] in {"AMBIGUOUS_CANDIDATE", "PROBABLE_CANDIDATE"} for r in osm_out),
        "invalid_osm_coordinates": len(osm_rows) - valid_osm_coords,
        "osm_outside_broad_bbox": bbox_out, "official_duplicate_keys": duplicates,
        "same_official_name_and_location_multiple_categories": multi_category_named_sites,
        "osm_ids_claimed_by_multiple_official_records": len(multiple_assignment_ids),
        "official_records_affected_by_multiple_osm_assignment": len(multiple_official_ids),
        "automated_review_rows": len(anomalies),
        "osm_duplicate_ids": duplicate_osm_ids, "osm_repeated_coordinate_records": repeated_coords,
        "osm_geometry_type_counts": dict(Counter(r["geometry_type"] for r in osm_rows)),
        "osm_missing_name_count": sum(not r["osm_name"] for r in osm_rows),
        "osm_missing_commune_count": sum(not r["commune"] for r in osm_rows),
        "osm_missing_province_count": sum(not r["province"] for r in osm_rows),
        "official_localization_rate_pct": round(100 * localized / len(official_out), 2) if official_out else 0,
        "osm_bbox": list(REGION_BBOX), "crs_input": str(osm_all.crs),
        "source_official": str(official_file.relative_to(root)), "source_osm": str(osm_file.relative_to(root)),
    }
    return summary, official_out, osm_out


def run(project_root: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    summaries = {}
    all_osm = {}
    all_official = {}
    for service in ("education", "health"):
        summary, official, osm = _process_service(project_root, out_dir, service)
        summaries[service] = summary
        all_official[service] = official
        all_osm[service] = osm
    anomaly_rows = []
    for service in ("education", "health"):
        path = out_dir / f"anomalies_controle_{service}_ttah.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            anomaly_rows.extend(csv.DictReader(stream))
    _write_csv(anomaly_rows, out_dir / "anomalies_controle.csv",
               ["service", "record_type", "record_id", "anomaly_type", "name", "province", "commune", "detail"])
    summary = {
        "audit_date": pd.Timestamp.now(tz="Africa/Casablanca").date().isoformat(),
        "project": "Datathon Data-Territoires 2026 — TTAH",
        "crs_output": "OGC:CRS84 / WGS84 longitude-latitude (GeoJSON order: lon, lat)",
        "match_policy": "Coordinates are attached to an official record only for a unique exact name + exact commune + exact province + non-contradictory category match. Ambiguous/probable candidates are not auto-localized.",
        "regional_extent_policy": "OSM admin1 source field selects TTAH; bbox is a broad anomaly screen, not a boundary test.",
        "services": summaries,
        "totals": {
            "official_input": sum(x["official_input"] for x in summaries.values()),
            "official_localized_exact": sum(x["official_localized_exact"] for x in summaries.values()),
            "exact_match_needs_validation": sum(x["official_exact_match_needs_validation"] for x in summaries.values()),
            "probable_needs_validation": sum(x["official_probable_needs_validation"] for x in summaries.values()),
            "ambiguous": sum(x["official_ambiguous"] for x in summaries.values()),
            "no_match": sum(x["official_no_match"] for x in summaries.values()),
            "osm_region_entities": sum(x["osm_region_input"] for x in summaries.values()),
            "osm_invalid_coordinates": sum(x["invalid_osm_coordinates"] for x in summaries.values()),
            "official_localization_rate_pct": round(100 * sum(x["official_localized_exact"] for x in summaries.values()) / max(1, sum(x["official_input"] for x in summaries.values())), 2),
        },
    }
    (out_dir / "resultats_qualite.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_map(project_root, out_dir, all_osm, all_official)
    return summary


def _write_map(root: Path, out_dir: Path, all_osm: dict, all_official: dict) -> None:
    import plotly.graph_objects as go

    fig = go.Figure()
    palette = {"education": "#2563eb", "health": "#e24a33"}
    labels = {"education": "Éducation", "health": "Santé"}
    for service, records in all_osm.items():
        localized_official_osm = {r["osm_id"] for r in all_official[service] if r["osm_id"] and r["match_status"] == "EXACT_MATCH_NEEDS_VALIDATION"}
        matched = [r for r in records if r["osm_id"] in localized_official_osm]
        review = [r for r in records if r["relation_to_official"] in {"PROBABLE_CANDIDATE", "AMBIGUOUS_CANDIDATE"}]
        unmatched = [r for r in records if r["relation_to_official"] == "OSM_SUPPLEMENT_UNMATCHED"]
        for group, marker_symbol, suffix in ((matched, "star", "Appariement exact à valider"), (review, "diamond", "Candidat ambigu/probable à vérifier"), (unmatched, "circle", "OSM supplémentaire sans candidat")):
            valid = [r for r in group if _valid_xy(r["latitude"], r["longitude"])]
            if not valid:
                continue
            fig.add_trace(go.Scattergeo(
                lon=[r["longitude"] for r in valid], lat=[r["latitude"] for r in valid],
                text=[r["name"] or "Sans nom" for r in valid],
                customdata=[[r["osm_id"], r["province"], r["commune"], r["osm_category"], r["precision"]] for r in valid],
                hovertemplate="%{text}<br>ID: %{customdata[0]}<br>Province: %{customdata[1]}<br>Commune OSM: %{customdata[2]}<br>Catégorie: %{customdata[3]}<br>Précision: %{customdata[4]}<extra></extra>",
                mode="markers", name=f"{labels[service]} — {suffix}",
                marker={"size": 7 if marker_symbol == "circle" else 10, "color": palette[service], "symbol": marker_symbol, "opacity": .72 if marker_symbol == "circle" else 1},
            ))
    fig.update_layout(
        title="Établissements OSM TTAH — points, candidats et compléments (à valider)",
        geo={"scope": "africa", "projection_type": "mercator", "showland": True, "landcolor": "#eef2f5",
             "showocean": True, "oceancolor": "#dceefa", "showcoastlines": True,
             "lonaxis": {"range": [REGION_BBOX[0], REGION_BBOX[1]]},
             "lataxis": {"range": [REGION_BBOX[2], REGION_BBOX[3]]}},
        legend={"orientation": "h", "y": -0.1}, margin={"l": 10, "r": 10, "t": 55, "b": 80},
        annotations=[{"text": "Points OSM connus; les coordonnées d’un établissement officiel ne sont reprises que pour une correspondance exacte unique. L’extension visible est une emprise de contrôle, pas une limite administrative.", "xref": "paper", "yref": "paper", "x": 0, "y": -0.17, "showarrow": False, "font": {"size": 11}}],
    )
    html = fig.to_html(full_html=True, include_plotlyjs=True, config={"responsive": True, "displaylogo": False})
    target = root / "reports" / "maps" / "carte_referentiels_ttah.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    output_dir = args.output_dir or args.project_root / "data" / "processed" / "referentiels_geo"
    print(json.dumps(run(args.project_root, output_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()


