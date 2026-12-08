"""Identifiants d'offre indépendants des nœuds routiers."""

import pandas as pd


def lire_offre(path):
    table = pd.read_csv(path, dtype={key: str for key in ["id_etab", "id_origine_etab", "noeud_etab"]})
    table["id_etablissement"] = table["id_origine_etab"]
    table["admis"] = table.decision.eq("ADMIS")
    active = table[table.admis]
    required = ["id_etablissement", "noeud_etab", "longitude_etab", "latitude_etab", "ecart_etab_m"]
    if active[required].isna().any().any() or active.duplicated(["service", "id_etablissement"]).any():
        raise ValueError("Offre admise sans identifiant ou rattachement unique dans le service.")
    if not active.ecart_etab_m.between(0, 1000).all():
        raise ValueError("Offre admise au-delà du seuil de rattachement.")
    if not set(active.loc[active.service.eq("clinique_osm"), "id_etablissement"]) <= set(
        active.loc[active.service.eq("sante"), "id_etablissement"]
    ):
        raise ValueError("Les cliniques doivent être incluses dans le service santé.")
    return table
