"""Configuration centralisée pour le projet géospatial TTAH (HCP / MENPS / MSPS).

Toutes les constantes de chemins, projections et entités administratives sont
définies ici. Les scripts et modules src/ importent depuis ce fichier.

Usage :
    from config.settings import REGISTER_709_CSV, PROVINCES_GEOJSON, PROJECTED_DISTANCE_EPSG
"""

from pathlib import Path

# ─── Racines du projet ────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# ─── Données ──────────────────────────────────────────────────────────────────
DATA_DIR          = PROJECT_ROOT / "data"
RAW_DATA_DIR      = DATA_DIR / "raw"
INTERIM_DATA_DIR  = DATA_DIR / "interim"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
EXTERNAL_DATA_DIR = DATA_DIR / "external"

# ─── Sorties ──────────────────────────────────────────────────────────────────
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
MAPS_DIR    = OUTPUTS_DIR / "maps"
TABLES_DIR  = OUTPUTS_DIR / "tables"
REPORTS_DIR = PROJECT_ROOT / "reports"
DOCS_DIR    = PROJECT_ROOT / "docs"

# ─── Données canoniques actives ───────────────────────────────────────────────
# Registre maître (source du pipeline 709)
REGISTER_709_CSV  = PROCESSED_DATA_DIR / "referentiels_geo" / "etablissements_scolaires_ttah.csv"

# Registre de vérification Google Maps (édité manuellement par le vérificateur)
VERIFICATION_CSV  = DATA_DIR / "verification_google_maps_709.csv"
VERIFICATION_PRIORISE_CSV = DATA_DIR / "verification_google_maps_709_priorise.csv"

# Résultat du contrôle géographique
CONTROLE_GEO_CSV  = DATA_DIR / "controle_geographique_709.csv"
CONTROLE_GEO_XLSX = TABLES_DIR / "controle_geographique_709.xlsx"
CONTROLE_GEO_MAP  = MAPS_DIR / "carte_controle_709.html"

# Limites administratives des 8 provinces TTAH
PROVINCES_GEOJSON = EXTERNAL_DATA_DIR / "provinces_ttah.geojson"

# Cache Nominatim (intermédiaire régénérable)
NOMINATIM_CACHE   = INTERIM_DATA_DIR / "cache_nominatim.json"
GEOCODING_CACHE_CSV = INTERIM_DATA_DIR / "geocoding_cache_tta.csv"
ETABLISSEMENTS_A_VERIFIER_CSV = INTERIM_DATA_DIR / "etablissements_a_verifier_tta.csv"
NON_VALIDES_GOOGLE_MAPS_CSV = INTERIM_DATA_DIR / "non_valides_google_maps.csv"
RAPPORT_COMPARAISON_TTA_XLSX = TABLES_DIR / "rapport_comparaison_tta.xlsx"
DOSSIER_VALIDATION_709_XLSX = TABLES_DIR / "dossier_validation_709_priorise.xlsx"
RAPPORT_AUDIT_PRIORISATION_MD = REPORTS_DIR / "rapport_audit_priorisation_709.md"

# ─── Listes officielles ───────────────────────────────────────────────────────
EDUCATION_MENPS_CSV  = PROCESSED_DATA_DIR / "official_list" / "education_menps_ttah.csv"
SANTE_MSPS_CSV       = PROCESSED_DATA_DIR / "official_list" / "sante_msps_ttah.csv"
POPULATION_CSV       = PROCESSED_DATA_DIR / "official_list" / "population_communes_rurales.csv"

# OSM traité
OSM_EDUCATION_CSV    = PROCESSED_DATA_DIR / "OSM" / "education_ttah.csv"
OSM_SANTE_CSV        = PROCESSED_DATA_DIR / "OSM" / "sante_ttah.csv"

# Référentiels géo finaux
REFERENTIEL_SCOLAIRE_CSV   = PROCESSED_DATA_DIR / "referentiels_geo" / "etablissements_scolaires_ttah.csv"
REFERENTIEL_SANITAIRE_CSV  = PROCESSED_DATA_DIR / "referentiels_geo" / "etablissements_sanitaires_ttah.csv"

# Données raw
RAW_EDUCATION_DIR    = RAW_DATA_DIR / "education"
RAW_EDUCATION_VERIFICATION_DIR = RAW_EDUCATION_DIR / "verification"
RAW_SANTE_DIR        = RAW_DATA_DIR / "sante"
RAW_HEALTH_OSM_DIR   = RAW_DATA_DIR / "health_facilities"

# ─── Paramètres géodésiques ───────────────────────────────────────────────────
DEFAULT_WGS84_EPSG       = 4326
PROJECTED_DISTANCE_EPSG  = 26191   # Merchich Nord (Lambert Conforme Conique)

# ─── Entités administratives cibles ───────────────────────────────────────────
REGION_NAME = "Tanger-Tétouan-Al Hoceïma"

PROVINCES_MAP: dict[str, str] = {
    "tanger assilah":            "Tanger-Assilah",
    "tanger assila":             "Tanger-Assilah",
    "tanger assilah prefecture": "Tanger-Assilah",
    "tangier assilah":           "Tanger-Assilah",
    "mdiq fnideq":               "M'diq-Fnideq",
    "m diq fnideq":              "M'diq-Fnideq",
    "mdiq":                      "M'diq-Fnideq",
    "fnideq":                    "M'diq-Fnideq",
    "tetouan":                   "Tétouan",
    "fahs anjra":                "Fahs-Anjra",
    "larache":                   "Larache",
    "al hoceima":                "Al Hoceïma",
    "hoceima":                   "Al Hoceïma",
    "chefchaouen":               "Chefchaouen",
    "chaouen":                   "Chefchaouen",
    "ouezzane":                  "Ouezzane",
    "ouazzane":                  "Ouezzane",
}

# ─── Anomalies P1 (arbitrage humain requis) ───────────────────────────────────
# Ces deux établissements ont un point OSM hors-frontière TTAH.
# Ne pas modifier leur statut sans arbitrage métier explicite.
P1_ANOMALIES: set[str] = {
    "MENPS_EDUCATION_00437",  # OULED BOURBIAA CENTRE, Larache — point 375 m au sud
    "MENPS_EDUCATION_01054",  # SS IFARTEN TOUGHNATEN, Tétouan — point dans Chefchaouen
}
