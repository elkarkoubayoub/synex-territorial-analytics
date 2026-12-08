"""Utilitaires de normalisation toponymique bilingue (Arabe / Français)."""

import re
import unicodedata

GENERIC_NAMES = {"ecole", "school", "scolaire", "etablissement", "college", "lycee", "universite", "faculte"}

def normalize_text(text: object) -> str:
    """Normalise une chaîne de caractères (suppression accents, casse minuscule, ponctuation)."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFKD", str(text).casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).replace("’", "'")
    return " ".join(re.sub(r"[^\w\u0600-\u06ff]+", " ", text).split())

def has_arabic(text: object) -> bool:
    """Détecte la présence de caractères arabes."""
    if not text:
        return False
    return bool(re.search(r"[\u0600-\u06ff]", str(text)))
