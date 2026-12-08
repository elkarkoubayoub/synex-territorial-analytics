import pandas as pd
import geopandas as gpd
import json
import re
import unicodedata
from shapely.geometry import Point
from pathlib import Path
import sys
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from config.settings import PROJECT_ROOT, PROVINCES_GEOJSON, VERIFICATION_CSV

ROOT = PROJECT_ROOT
CSV_FILE = VERIFICATION_CSV
GEOJSON_FILE = PROVINCES_GEOJSON

df = pd.read_csv(CSV_FILE, dtype=str, skipinitialspace=True).fillna("")
df.columns = df.columns.str.strip()
df = df.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
print(f"Total fiches: {len(df)}")
print("Categories:", df["categorie"].value_counts().to_dict())
print("Provinces:", df["province"].value_counts().to_dict())

def norm(text):
    if not text: return ""
    text = unicodedata.normalize("NFKD", str(text).casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).replace("’", "'")
    return " ".join(re.sub(r"[^\w\u0600-\u06ff]+", " ", text).split())

generic_names = {"ecole", "school", "scolaire", "etablissement", "college", "lycee", "universite", "faculte"}
df["osm_generique"] = df["nom_osm_precedent"].apply(lambda x: norm(x) in generic_names)
print(f"Candidats OSM generiques: {df['osm_generique'].sum()}")

# Spatiale
provinces_gdf = gpd.read_file(GEOJSON_FILE)
valid_coords = df["latitude_osm"].str.strip().ne("") & df["longitude_osm"].str.strip().ne("")
print(f"Fiches avec coords OSM: {valid_coords.sum()}")

geoms = [Point(float(r["longitude_osm"]), float(r["latitude_osm"])) if r["latitude_osm"] and r["longitude_osm"] else Point(0, 0) for _, r in df.iterrows()]
gdf_points = gpd.GeoDataFrame(df, geometry=geoms, crs="EPSG:4326")

joined = gpd.sjoin(gdf_points, provinces_gdf[["province", "geometry"]], how="left", predicate="within")
prov_detected = joined.groupby(level=0)["province_right"].first().fillna("")

df["prov_osm_detectee"] = prov_detected
df["osm_dans_region"] = prov_detected.ne("")
df["osm_bonne_prov"] = df["prov_osm_detectee"].apply(norm) == df["province"].apply(norm)

print("OSM dans region TTA:", df["osm_dans_region"].sum())
print("OSM bonne province:", df["osm_bonne_prov"].sum())
print("OSM province incoherente:", (df["osm_dans_region"] & ~df["osm_bonne_prov"]).sum())
print("OSM hors region:", (~df["osm_dans_region"]).sum())

# Similarite de nom entre nom_officiel et nom_osm_precedent
def similarity_level(row):
    no = norm(row["nom_officiel"])
    nosm = norm(row["nom_osm_precedent"])
    if not nosm: return "SANS_NOM_OSM"
    if nosm in generic_names: return "OSM_GENERIQUE"
    # check tokens overlap
    tok_o = set(no.split()) - generic_names
    tok_osm = set(nosm.split()) - generic_names
    if not tok_o or not tok_osm:
        return "FAIBLE"
    inter = tok_o & tok_osm
    if len(inter) >= max(1, min(len(tok_o), len(tok_osm)) * 0.5):
        return "FORTE"
    return "PARTIELLE" if len(inter) > 0 else "FAIBLE"

df["similarite_nom"] = df.apply(similarity_level, axis=1)
print("Distribution similarite nom:", df["similarite_nom"].value_counts().to_dict())

print("\n--- Cas Hors Région ---")
print(df.loc[~df["osm_dans_region"], ["facility_id", "nom_officiel", "province", "latitude_osm", "longitude_osm"]])

print("\n--- Cas Province Incohérente ---")
print(df.loc[df["osm_dans_region"] & ~df["osm_bonne_prov"], ["facility_id", "nom_officiel", "province", "prov_osm_detectee", "latitude_osm", "longitude_osm"]])

