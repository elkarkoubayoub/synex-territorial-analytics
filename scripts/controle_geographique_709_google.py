"""Manual Google Maps review + spatial QA for the 709 pending TTA education records.

No Google API is called and no Google data is scraped. Google Maps URLs are only
generated for a person to review; the reviewer enters coordinates/status in the CSV.

First run (creates the editable review CSV and a pending report):
    python scripts/controle_geographique_709_google.py

After manually completing latitude_gm, longitude_gm and statut_verif_gm in
data/verification_google_maps_709.csv, run the same command again. To run
spatial validation, pass a GeoJSON or shapefile of TTAH province boundaries:
    python scripts/controle_geographique_709_google.py --boundary path/to/provinces.geojson
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlencode

import folium
import pandas as pd
from folium.plugins import MarkerCluster
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from config.settings import (
    CONTROLE_GEO_CSV, CONTROLE_GEO_MAP, CONTROLE_GEO_XLSX,
    PROVINCES_GEOJSON, REGION_NAME, REGISTER_709_CSV, VERIFICATION_CSV,
)

REGISTER = REGISTER_709_CSV
REVIEW_CSV = VERIFICATION_CSV
OUTPUT_XLSX = CONTROLE_GEO_XLSX
OUTPUT_CSV = CONTROLE_GEO_CSV
OUTPUT_MAP = CONTROLE_GEO_MAP
BOUNDARY_DEFAULT = PROVINCES_GEOJSON
REGION = REGION_NAME
PROVINCES = {
    "tanger assilah": "Tanger-Assilah", "tanger assila": "Tanger-Assilah",
    "tanger assilah prefecture": "Tanger-Assilah", "tangier assilah": "Tanger-Assilah",
    "mdiq fnideq": "M'diq-Fnideq", "m diq fnideq": "M'diq-Fnideq", "mdiq": "M'diq-Fnideq",
    "fnideq": "M'diq-Fnideq", "tetouan": "Tétouan", "fahs anjra": "Fahs-Anjra",
    "larache": "Larache", "al hoceima": "Al Hoceïma", "hoceima": "Al Hoceïma",
    "chefchaouen": "Chefchaouen", "chaouen": "Chefchaouen", "ouezzane": "Ouezzane", "ouazzane": "Ouezzane",
}
REGION_ALIASES = {"tanger tetouan al hoceima", "tanger tetouan al hoceima region", "tta", "ttah"}
GENERIC_NAMES = {"ecole", "school", "scolaire", "etablissement", "college", "lycee", "universite", "faculte"}


def norm(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    value = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", str(value)).casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch)).replace("’", "'")
    return " ".join(re.sub(r"[^\w\u0600-\u06ff]+", " ", value).split())


def province_name(*values: object) -> str:
    blob = " ".join(norm(v) for v in values if norm(v))
    for alias in sorted(PROVINCES, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", blob):
            return PROVINCES[alias]
    return ""


def category_name(value: object) -> str:
    key = norm(value)
    if "primaire" in key or key == "primaire":
        return "Primaire"
    if any(x in key for x in ("collegial", "qualifiant", "secondaire", "lycee")):
        return "Secondaire"
    if any(x in key for x in ("universitaire", "universite", "faculte")):
        return "Universitaire"
    return "Non classé"


def build_google_link(name: str, province: str, commune: str) -> str:
    query = " ".join(x for x in (name, province, commune, REGION, "Maroc") if str(x).strip())
    return "https://www.google.com/maps/search/?api=1&" + urlencode({"query": query})


def load_709() -> pd.DataFrame:
    source = pd.read_csv(REGISTER, dtype=str).fillna("")
    data = source.loc[source.match_status.eq("EXACT_MATCH_NEEDS_VALIDATION")].copy()
    # Exclure les fiches identifiees en anomalie spatiale irreversible
    EXCLUDED_IDS = {"MENPS_EDUCATION_00437", "MENPS_EDUCATION_01054"}
    data = data.loc[~data.facility_id.isin(EXCLUDED_IDS)].copy()
    if len(data) != 707:
        print(f"[AVERTISSEMENT] Registre scolaire attendu : 707 fiches valides; trouvé: {len(data)}.")
    data["categorie"] = data.official_category.map(category_name)
    data["province"] = [province_name(p) for p in data.province]
    data["region"] = REGION
    data["latitude_osm"] = pd.to_numeric(data.latitude, errors="coerce")
    data["longitude_osm"] = pd.to_numeric(data.longitude, errors="coerce")
    data["lien_google_maps"] = [build_google_link(n, p, c) for n, p, c in zip(data.official_name, data.province, data.commune)]
    # Generic OSM labels are preserved as candidates but clearly flagged for human review.
    data["candidat_osm_generique"] = data.osm_name.map(lambda n: norm(n) in GENERIC_NAMES)
    # Keep multiple official records visible, while marking duplicate normalized names/admin units.
    data["_key_norm"] = [norm(n) + "|" + norm(p) for n, p in zip(data.official_name, data.province)]
    data["doublon_nom_province"] = data.duplicated("_key_norm", keep=False)
    keep = ["facility_id", "official_name", "official_name_ar", "categorie", "official_category",
            "province", "commune", "region", "osm_id", "osm_name", "osm_category",
            "latitude_osm", "longitude_osm", "match_status", "match_score",
            "candidat_osm_generique", "doublon_nom_province", "lien_google_maps"]
    return data[keep].rename(columns={"official_name": "nom_officiel", "official_name_ar": "nom_officiel_ar",
                                      "official_category": "niveau_source", "commune": "ville_commune",
                                      "osm_id": "osm_id_precedent", "osm_name": "nom_osm_precedent",
                                      "osm_category": "categorie_osm_precedente", "match_score": "score_osm_precedent"})


def make_template(base: pd.DataFrame, path: Path) -> pd.DataFrame:
    review_fields = ["latitude_gm", "longitude_gm", "statut_verif_gm", "remarque"]
    if path.exists():
        review = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
        if "facility_id" not in review:
            raise ValueError(f"{path} doit contenir une colonne facility_id pour rattacher la saisie aux établissements.")
        missing = [field for field in review_fields if field not in review]
        for field in missing: review[field] = ""
        # Keep the current source register authoritative; preserve only reviewer-entered fields.
        entered = review[["facility_id", *review_fields]].drop_duplicates("facility_id", keep="last")
        merged = base.merge(entered, on="facility_id", how="left")
    else:
        merged = base.copy()
        for field in review_fields: merged[field] = ""
        path.parent.mkdir(parents=True, exist_ok=True)
        merged.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"Registre créé pour saisie manuelle : {path}")
    return merged


def boundaries(path: Path | None, layer_name: str | None = None):
    if path is None:
        return None, None, None, "Aucune couche de limites fournie"
    import geopandas as gpd
    layer = gpd.read_file(path, layer=layer_name) if layer_name else gpd.read_file(path)
    if layer.empty:
        raise ValueError(f"La couche de limites est vide : {path}")
    if layer.crs is None:
        raise ValueError("La couche de limites n'a pas de CRS défini. Assignez son CRS avant de l'utiliser.")
    layer = layer.to_crs("EPSG:4326")
    province_col = next((c for c in layer.columns if norm(c) in {"province", "adm2 name", "name 2", "name fr", "name", "nom", "nom fr", "prefecture", "province name"}), None)
    region_col = next((c for c in layer.columns if norm(c) in {"region", "adm1 name", "name 1", "region name", "adm1"}), None)
    if province_col:
        layer["_province_tta"] = [province_name(v) for v in layer[province_col]]
        layer = layer.loc[layer._province_tta.ne("")].copy()
        if layer.empty:
            raise ValueError(f"Aucune des 8 provinces TTA n'a été reconnue dans la colonne {province_col!r}.")
        found = set(layer._province_tta.unique())
        expected = set(PROVINCES.values())
        missing = sorted(expected - found)
        if missing:
            raise ValueError(
                "La couche ne contient pas les huit limites provinciales TTA. "
                f"Provinces manquantes : {', '.join(missing)}. "
                "N'utilisez pas un fichier d'accessibilité (zones de distance) comme frontière administrative."
            )
        region_geom = layer.geometry.union_all()
        return layer, region_geom, "_province_tta", f"Provinces reconnues via {province_col}"
    if region_col:
        region_mask = layer[region_col].map(norm).map(lambda v: any(alias in v for alias in REGION_ALIASES))
        selected = layer.loc[region_mask].copy()
        if selected.empty:
            # A single-region file may have other name variants; its overall extent is still explicit input.
            selected = layer
        return selected, selected.geometry.union_all(), None, f"Couche régionale via {region_col}; aucune limite provinciale"
    # Treat an explicitly supplied polygon dataset as the region outline only.
    return layer, layer.geometry.union_all(), None, "Géométries fournies; nom de province absent"


def validate_geography(data: pd.DataFrame, boundary_path: Path | None, epsg_distance: int,
                       boundary_layer: str | None = None) -> tuple[pd.DataFrame, object | None, str]:
    import geopandas as gpd
    from shapely.geometry import Point
    layer, region_geom, province_col, boundary_note = boundaries(boundary_path, boundary_layer)
    result = data.copy()
    result["latitude_gm"] = pd.to_numeric(result.latitude_gm, errors="coerce")
    result["longitude_gm"] = pd.to_numeric(result.longitude_gm, errors="coerce")
    result["dans_region_tta"] = pd.NA
    result["province_detectee"] = ""
    result["coherence_province"] = "NON_EVALUABLE"
    result["distance_osm_gm_m"] = pd.NA
    result["statut_geo"] = "EN_ATTENTE_VERIF_GM"
    result["motif_statut_geo"] = "Coordonnées Google Maps à saisir"
    valid_xy = (result.latitude_gm.between(-90, 90) & result.longitude_gm.between(-180, 180))
    entered_status = result.statut_verif_gm.fillna("").map(norm)
    reviewed = valid_xy & entered_status.isin({"verifie", "verifiee", "valide", "ok", "confirme", "confirmee", "correct"})
    result.loc[valid_xy & ~reviewed, "motif_statut_geo"] = "Coordonnées saisies; confirmer statut_verif_gm (ex. VERIFIE)"
    if boundary_path is None:
        result.loc[reviewed, "motif_statut_geo"] = "Coordonnées vérifiées; contrôle spatial impossible sans couche administrative"
        return result, None, boundary_note

    points = gpd.GeoDataFrame(result.loc[reviewed].copy(),
        geometry=[Point(x, y) for x, y in zip(result.loc[reviewed, "longitude_gm"], result.loc[reviewed, "latitude_gm"])],
        crs="EPSG:4326")
    if not points.empty:
        points["dans_region_tta"] = points.geometry.map(region_geom.covers)
        result.loc[points.index, "dans_region_tta"] = points.dans_region_tta
        if province_col:
            # Spatial join assigns the province polygon containing each verified point.
            sub_cols = list(dict.fromkeys([province_col, "_province_tta", "geometry"]))
            joined = gpd.sjoin(points, layer[sub_cols], how="left", predicate="within")
            detected = joined.groupby(level=0)["_province_tta"].first().fillna("")
            result.loc[detected.index, "province_detectee"] = detected
            expected = result.loc[detected.index, "province"].map(norm)
            actual = detected.map(norm)
            coherence = pd.Series("NON_EVALUABLE", index=detected.index, dtype=object)
            coherence.loc[actual.ne("") & actual.eq(expected)] = "OUI"
            coherence.loc[actual.ne("") & actual.ne(expected)] = "NON"
            result.loc[coherence.index, "coherence_province"] = coherence
        # Distances are measured in a projected CRS (default EPSG:26191, Merchich Nord).
        has_osm = points.latitude_osm.notna() & points.longitude_osm.notna()
        if has_osm.any():
            osm_points = gpd.GeoDataFrame(points.loc[has_osm, ["latitude_osm", "longitude_osm"]].copy(),
                geometry=[Point(x, y) for x, y in zip(points.loc[has_osm, "longitude_osm"], points.loc[has_osm, "latitude_osm"])],
                crs="EPSG:4326").to_crs(epsg=epsg_distance)
            gm_points = points.loc[has_osm].to_crs(epsg=epsg_distance)
            result.loc[gm_points.index, "distance_osm_gm_m"] = gm_points.geometry.distance(osm_points.geometry).round(1)
        inside = result.dans_region_tta.fillna(False).astype(bool)
        outside_idx = result.index[reviewed & ~inside]
        result.loc[outside_idx, "statut_geo"] = "HORS_REGION_TTA"
        result.loc[outside_idx, "motif_statut_geo"] = "Point hors du contour de la région TTA"
        mismatch_idx = result.index[reviewed & inside & result.coherence_province.eq("NON")]
        result.loc[mismatch_idx, "statut_geo"] = "PROVINCE_INCOHERENTE"
        result.loc[mismatch_idx, "motif_statut_geo"] = "La province spatiale diffère de la province officielle"
        valid_idx = result.index[reviewed & inside & result.coherence_province.eq("OUI")]
        result.loc[valid_idx, "statut_geo"] = "VALIDE_GEO"
        result.loc[valid_idx, "motif_statut_geo"] = "Point dans la région et dans la province officielle"
        cannot_idx = result.index[reviewed & inside & result.coherence_province.eq("NON_EVALUABLE")]
        result.loc[cannot_idx, "motif_statut_geo"] = "Point dans la région, mais couche provinciale absente/non reconnue"
    return result, layer, boundary_note


def export_review_csv(data: pd.DataFrame, path: Path) -> None:
    cols = ["facility_id", "nom_officiel", "nom_officiel_ar", "categorie", "province", "ville_commune", "region",
            "adresse", "osm_id_precedent", "nom_osm_precedent", "latitude_osm", "longitude_osm",
            "lien_google_maps", "latitude_gm", "longitude_gm", "statut_verif_gm", "remarque"]
    data[[c for c in cols if c in data.columns]].to_csv(path, index=False, encoding="utf-8-sig")


def create_map(data: pd.DataFrame, polygon_layer, path: Path) -> None:
    m = folium.Map(location=[35.3, -5.4], zoom_start=8, tiles="OpenStreetMap")
    if polygon_layer is not None:
        folium.GeoJson(polygon_layer.to_json(), name="Limites administratives TTA",
                       style_function=lambda _: {"color": "#555555", "weight": 1, "fillOpacity": 0.04}).add_to(m)
    palette = {"Primaire": "green", "Secondaire": "blue", "Universitaire": "purple", "Non classé": "gray"}
    status_color = {"VALIDE_GEO": "green", "PROVINCE_INCOHERENTE": "orange", "HORS_REGION_TTA": "red", "EN_ATTENTE_VERIF_GM": "gray"}
    category_icon = {"Primaire": "school", "Secondaire": "graduation-cap", "Universitaire": "university", "Non classé": "map-marker"}
    all_points = []
    # Candidate coordinates are shown in their own, explicitly unvalidated layers.
    for category, color in palette.items():
        candidates = data.loc[data.categorie.eq(category) & data.latitude_osm.notna() & data.longitude_osm.notna()]
        if candidates.empty:
            continue
        group = folium.FeatureGroup(name=f"Candidats OSM — {category} (à vérifier)", show=True).add_to(m)
        cluster = MarkerCluster(name=f"OSM {category}").add_to(group)
        for _, r in candidates.iterrows():
            lat, lon = float(r.latitude_osm), float(r.longitude_osm)
            if not (-90 <= lat <= 90 and -180 <= lon <= 180): continue
            all_points.append((lat, lon))
            pop = (f"<b>{r.nom_officiel}</b><br>Catégorie : {category}<br>Province officielle : {r.province}"
                   f"<br>Candidat OSM : {r.nom_osm_precedent}<br>OSM ID : {r.osm_id_precedent}"
                   "<br><b>Statut : candidat OSM non validé</b>"
                   f"<br><a href='{r.lien_google_maps}' target='_blank'>Rechercher dans Google Maps</a>")
            folium.Marker([lat, lon], popup=folium.Popup(pop, max_width=400), tooltip=f"OSM — {r.nom_officiel}",
                          icon=folium.Icon(color=color, icon=category_icon[category], prefix="fa")).add_to(cluster)
    # Google coordinates appear only after a human entered them and marked them verified.
    google_rows = data.loc[data.latitude_gm.notna() & data.longitude_gm.notna()]
    for status in google_rows.statut_geo.dropna().unique():
        rows = google_rows.loc[google_rows.statut_geo.eq(status)]
        group = folium.FeatureGroup(name=f"Coordonnées Google — {status}", show=True).add_to(m)
        cluster = MarkerCluster(name=f"Google {status}").add_to(group)
        for _, r in rows.iterrows():
            lat, lon = float(r.latitude_gm), float(r.longitude_gm)
            if not (-90 <= lat <= 90 and -180 <= lon <= 180): continue
            all_points.append((lat, lon))
            category = r.categorie
            pop = (f"<b>{r.nom_officiel}</b><br>Catégorie : {category}<br>Province officielle : {r.province}"
                   f"<br>Province détectée : {r.province_detectee or 'n.d.'}<br>Statut : {status}"
                   f"<br>Écart avec OSM : {r.distance_osm_gm_m if pd.notna(r.distance_osm_gm_m) else 'n.d.'} m")
            folium.Marker([lat, lon], popup=folium.Popup(pop, max_width=380), tooltip=f"Google — {r.nom_officiel} — {status}",
                          icon=folium.Icon(color=status_color.get(status, "gray"), icon=category_icon.get(category, "map-marker"), prefix="fa")).add_to(cluster)
    if all_points:
        lats, lons = zip(*all_points)
        m.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]], padding=(25, 25))
    folium.LayerControl(collapsed=False).add_to(m)
    path.parent.mkdir(parents=True, exist_ok=True)
    m.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-csv", type=Path, default=REVIEW_CSV)
    parser.add_argument("--boundary", type=Path, default=BOUNDARY_DEFAULT, help="GeoJSON/Shapefile des provinces TTA ou du contour régional")
    parser.add_argument("--boundary-layer", default=None, help="Nom de la couche si --boundary est un GeoPackage (ex. adm2)")
    parser.add_argument("--epsg-distance", type=int, default=26191, help="CRS projeté de distance (défaut Merchich Nord EPSG:26191)")
    parser.add_argument("--excel", type=Path, default=OUTPUT_XLSX)
    parser.add_argument("--csv", type=Path, default=OUTPUT_CSV)
    parser.add_argument("--map", type=Path, default=OUTPUT_MAP)
    args = parser.parse_args()
    base = load_709()
    combined = make_template(base, args.review_csv)
    result, polygon_layer, boundary_note = validate_geography(combined, args.boundary, args.epsg_distance, args.boundary_layer)
    args.excel.parent.mkdir(parents=True, exist_ok=True)
    result.drop(columns=[c for c in result.columns if c.startswith("_")], errors="ignore").to_csv(args.csv, index=False, encoding="utf-8-sig")
    export_review_csv(result, args.review_csv)
    with pd.ExcelWriter(args.excel, engine="openpyxl") as writer:
        result.drop(columns=[c for c in result.columns if c.startswith("_")], errors="ignore").to_excel(writer, sheet_name="Controle_Geographique", index=False)
        result.loc[result.statut_geo.eq("EN_ATTENTE_VERIF_GM")].drop(columns=[c for c in result.columns if c.startswith("_")], errors="ignore").to_excel(writer, sheet_name="A_Verifier", index=False)
    from openpyxl import load_workbook
    wb = load_workbook(args.excel)
    ws = wb["Controle_Geographique"]
    headers = {cell.value: cell.column for cell in ws[1]}
    link_col = headers.get("lien_google_maps")
    if link_col:
        for row in range(2, ws.max_row + 1):
            c = ws.cell(row, link_col)
            if c.value: c.hyperlink = c.value; c.style = "Hyperlink"
    wb.save(args.excel)
    create_map(result, polygon_layer, args.map)
    counts = result.statut_geo.value_counts().to_dict()
    print(f"Registre source : {len(base)} fiches; catégories présentes : {base.categorie.value_counts().to_dict()}")
    print(f"Résultats spatiaux : {counts}")
    print(f"Couche administrative : {boundary_note}")
    print(f"Saisie manuelle : {args.review_csv}\nExcel : {args.excel}\nCSV : {args.csv}\nCarte : {args.map}")
    if "Universitaire" not in set(base.categorie):
        print("[INFO] Le registre source des 709 ne contient pas de fiche Universitaire. Les universités doivent être ajoutées depuis leur source officielle pour une couverture des trois catégories.")


if __name__ == "__main__":
    main()
