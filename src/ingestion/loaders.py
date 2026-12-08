"""Fonctions de chargement des jeux de données canoniques du projet TTAH.

Toutes les fonctions renvoient des DataFrames/GeoDataFrames avec les colonnes
garanties documentées, et lèvent FileNotFoundError si le fichier canonique est absent.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

# Import conditionnel de la config (ne pas créer de dépendance circulaire si
# le module est importé hors du projet)
try:
    from config.settings import (
        REGISTER_709_CSV,
        VERIFICATION_CSV,
        PROVINCES_GEOJSON,
        PROCESSED_DATA_DIR,
        EXTERNAL_DATA_DIR,
    )
except ImportError:
    REGISTER_709_CSV = None
    VERIFICATION_CSV = None
    PROVINCES_GEOJSON = None
    PROCESSED_DATA_DIR = None
    EXTERNAL_DATA_DIR = None


def load_register_709(path: Path | str | None = None) -> pd.DataFrame:
    """Charge le registre maître des 709 établissements scolaires TTAH.

    Filtre sur match_status == 'EXACT_MATCH_NEEDS_VALIDATION'.
    Source canonique : data/processed/referentiels_geo/etablissements_scolaires_ttah.csv
    """
    p = Path(path) if path else REGISTER_709_CSV
    if p is None or not p.exists():
        raise FileNotFoundError(f"Registre 709 introuvable : {p}")
    df = pd.read_csv(p, dtype=str, skipinitialspace=True).fillna("")
    df.columns = df.columns.str.strip()
    return df.loc[df["match_status"].eq("EXACT_MATCH_NEEDS_VALIDATION")].copy()


def load_verification_csv(path: Path | str | None = None) -> pd.DataFrame:
    """Charge le registre de vérification Google Maps (édité manuellement).

    Source canonique : data/verification_google_maps_709.csv
    """
    p = Path(path) if path else VERIFICATION_CSV
    if p is None or not p.exists():
        raise FileNotFoundError(f"Registre vérification introuvable : {p}")
    df = pd.read_csv(p, dtype=str, skipinitialspace=True).fillna("")
    df.columns = df.columns.str.strip()
    return df


def load_provinces(path: Path | str | None = None) -> gpd.GeoDataFrame:
    """Charge les limites des 8 provinces TTAH (GeoJSON WGS84).

    Source canonique : data/external/provinces_ttah.geojson
    """
    p = Path(path) if path else PROVINCES_GEOJSON
    if p is None or not p.exists():
        raise FileNotFoundError(f"GeoJSON provinces introuvable : {p}")
    return gpd.read_file(str(p))


def load_official_education(path: Path | str | None = None) -> pd.DataFrame:
    """Charge la liste officielle MENPS des établissements d'éducation TTAH.

    Source canonique : data/processed/official_list/education_menps_ttah.csv
    """
    p = Path(path) if path else (
        PROCESSED_DATA_DIR / "official_list" / "education_menps_ttah.csv"
        if PROCESSED_DATA_DIR else None
    )
    if p is None or not p.exists():
        raise FileNotFoundError(f"Liste MENPS introuvable : {p}")
    return pd.read_csv(p, dtype=str, skipinitialspace=True).fillna("")


def load_official_health(path: Path | str | None = None) -> pd.DataFrame:
    """Charge la liste officielle MSPS des établissements de santé TTAH.

    Source canonique : data/processed/official_list/sante_msps_ttah.csv
    """
    p = Path(path) if path else (
        PROCESSED_DATA_DIR / "official_list" / "sante_msps_ttah.csv"
        if PROCESSED_DATA_DIR else None
    )
    if p is None or not p.exists():
        raise FileNotFoundError(f"Liste MSPS introuvable : {p}")
    return pd.read_csv(p, dtype=str, skipinitialspace=True).fillna("")
