"""Normalisation toponymique bilingue (Arabe / Français) pour le projet TTAH.

Fonctions utilisables depuis n'importe quel script ou notebook via :
    from src.normalisation.text import norm, has_arabic, province_name, category_name
"""

from __future__ import annotations

import re
import unicodedata

import pandas as pd

# Noms génériques à signaler comme ambigus
GENERIC_NAMES: set[str] = {
    "ecole", "school", "scolaire", "etablissement",
    "college", "lycee", "universite", "faculte",
}

# Alias de provinces → nom canonique
PROVINCE_ALIASES: dict[str, str] = {
    "tanger assilah": "Tanger-Assilah",
    "tanger assila": "Tanger-Assilah",
    "tanger assilah prefecture": "Tanger-Assilah",
    "tangier assilah": "Tanger-Assilah",
    "mdiq fnideq": "M'diq-Fnideq",
    "m diq fnideq": "M'diq-Fnideq",
    "mdiq": "M'diq-Fnideq",
    "fnideq": "M'diq-Fnideq",
    "tetouan": "Tétouan",
    "fahs anjra": "Fahs-Anjra",
    "larache": "Larache",
    "al hoceima": "Al Hoceïma",
    "hoceima": "Al Hoceïma",
    "chefchaouen": "Chefchaouen",
    "chaouen": "Chefchaouen",
    "ouezzane": "Ouezzane",
    "ouazzane": "Ouezzane",
}

REGION_ALIASES: frozenset[str] = frozenset({
    "tanger tetouan al hoceima",
    "tanger tetouan al hoceima region",
    "tta", "ttah",
})


def norm(value: object) -> str:
    """Normalise une chaîne : NFKD, minuscules, suppression diacritiques, ponctuation."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    value = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", str(value)).casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch)).replace("\u2019", "'")
    return " ".join(re.sub(r"[^\w\u0600-\u06ff]+", " ", value).split())


def has_arabic(text: object) -> bool:
    """Renvoie True si le texte contient au moins un caractère arabe."""
    if not text:
        return False
    return bool(re.search(r"[\u0600-\u06ff]", str(text)))


def is_generic(name: object) -> bool:
    """Renvoie True si le nom normalisé est purement générique."""
    return norm(name) in GENERIC_NAMES


def province_name(*values: object) -> str:
    """Infère le nom canonique de la province à partir d'un ou plusieurs champs texte."""
    blob = " ".join(norm(v) for v in values if norm(v))
    for alias in sorted(PROVINCE_ALIASES, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", blob):
            return PROVINCE_ALIASES[alias]
    return ""


def category_name(value: object) -> str:
    """Renvoie la catégorie canonique : Primaire, Secondaire, Universitaire ou Non classé."""
    key = norm(value)
    if "primaire" in key or key == "primaire":
        return "Primaire"
    if any(x in key for x in ("collegial", "qualifiant", "secondaire", "lycee")):
        return "Secondaire"
    if any(x in key for x in ("universitaire", "universite", "faculte")):
        return "Universitaire"
    return "Non classé"
