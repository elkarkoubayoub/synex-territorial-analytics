"""Codes de statut et règles de validation géographique pour les 709 établissements TTAH."""

from __future__ import annotations

# Codes de statut utilisés dans les colonnes statut_verif_gm / statut_controle
STATUS_PENDING      = "EN_ATTENTE_VERIF_GM"
STATUS_GEO_OK       = "VALIDE_GEO"
STATUS_VERIFIED     = "VERIFIE"
STATUS_ANOMALY_P1   = "ANOMALIE_P1"
STATUS_ANOMALY_P2   = "ANOMALIE_P2"
STATUS_OUT_OF_REGION = "HORS_REGION"

# IDs des 2 anomalies P1 identifiées et en attente d'arbitrage humain
P1_ANOMALIES = {
    "MENPS_EDUCATION_00437",  # OULED BOURBIAA CENTRE, Larache — point OSM 375 m au sud de la frontière
    "MENPS_EDUCATION_01054",  # SS IFARTEN TOUGHNATEN, Tétouan — point OSM physiquement dans Chefchaouen
}


def classify_geo_status(in_boundary: bool, facility_id: str) -> str:
    """Renvoie le statut géographique d'un établissement.

    Parameters
    ----------
    in_boundary:
        True si le point OSM tombe dans un polygone de province TTAH.
    facility_id:
        Identifiant unique de l'établissement (ex. MENPS_EDUCATION_00437).
    """
    if facility_id in P1_ANOMALIES:
        return STATUS_ANOMALY_P1
    return STATUS_GEO_OK if in_boundary else STATUS_OUT_OF_REGION
