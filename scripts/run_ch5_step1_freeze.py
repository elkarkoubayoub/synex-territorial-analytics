"""Exécution de la réconciliation et du gel des entrées."""

import importlib
import importlib.util
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analytics import figures
from src.analytics.demande import demographie
from src.analytics.export import ROOT, context, sha256, write_json
from src.analytics.metriques import concordance, enregistrer
from src.analytics.offre import lire_offre


def historical_copies(path):
    history = pd.read_csv(path, dtype=str)
    candidates = {}
    names = {Path(name).name for name in history.fichier}
    for directory in ["data", "fiable_20261203", "v5_20261203", "reports", "scripts", "docs"]:
        for file in (ROOT / directory).rglob("*"):
            if file.name in names and file.is_file():
                candidates.setdefault(file.name, []).append(file)
    cache = {}
    for row in history.itertuples():
        original = ROOT / row.fichier
        options = dict.fromkeys([original, *sorted(candidates.get(original.name, ()))])
        matched = []
        for file in options:
            if file.is_file() and file.stat().st_size == int(row.octets):
                if file not in cache:
                    cache[file] = sha256(file)
                if cache[file] == row.sha256_apres:
                    matched.append(file.relative_to(ROOT).as_posix())
        history.loc[row.Index, "copies_authentifiees"] = "|".join(matched)
    history["authentifie"] = history.copies_authentifiees.ne("")
    return history


def main():
    if not sys.flags.no_user_site:
        raise RuntimeError("Exécuter avec Python -s pour isoler les paquets Conda.")
    config, paths, out = context(1)
    inputs = {key: dict(chemin=path.relative_to(ROOT).as_posix(), octets=path.stat().st_size, sha256=sha256(path))
              for key, path in paths.items()}
    modules = ["numpy", "pandas", "scipy", "sklearn", "geopandas", "shapely", "pyproj",
               "pyarrow", "matplotlib", "openpyxl", "yaml", "pytest", "psutil"]
    versions = {}
    for name in modules:
        module = importlib.import_module(name)
        versions[name] = {"version": module.__version__, "fichier": module.__file__}
    optional = {}
    for name in ["streamlit", "streamlit_folium", "pulp", "ortools"]:
        spec = importlib.util.find_spec(name)
        optional[name] = spec.origin if spec else None
    rgph, trips, sheets = demographie(paths["rgph"], paths["population"], paths["routes"], config["services"])
    facilities = lire_offre(paths["destinations"])
    history = historical_copies(paths["historical"])
    hist_path = out / "empreintes_historiques.csv"
    history.to_csv(hist_path, index=False, encoding="utf-8-sig")
    controls = [concordance(label, value, ref) for label, value, ref in [
        ("Codes RGPH", len(rgph), 3017), ("Population RGPH", int(rgph.population.sum()), 1382463),
        ("Ménages RGPH", int(rgph.menages.sum()), 320093), ("Communes et préfixes", rgph.code_commune.nunique(), 129),
        ("Provinces", rgph.province.nunique(), 8), ("Codes à 12 caractères", int(rgph.code_douar.str.len().eq(12).sum()), 559),
        ("Codes à 13 caractères", int(rgph.code_douar.str.len().eq(13).sum()), 2458),
        ("Doublons douar–service", int(trips.duplicated(["code_douar", "service"]).sum()), 0),
        ("Entrées historiques authentifiées", int(history.query("role == 'entree'").authentifie.sum()), 18),
        ("Sorties historiques authentifiées", int(history.query("role == 'sortie'").authentifie.sum()), 9),
        ("Offre admise, vues séparées", int(facilities.admis.sum()), 878),
        ("Empreinte du graphe identique", int(inputs["graph"]["sha256"] == config["graph_sha256"]), 1),
    ]]
    controls.extend(concordance(f"Réconciliation {field} · onglet {i}", row[field], 3017)
                    for i, row in enumerate(sheets, 1) for field in ("codes", "menages_identiques", "population_identique"))
    manifest = out / "manifeste_entrees.json"
    write_json(manifest, dict(entrees=inputs, python=sys.version, executable=sys.executable, ignore_site_user=True,
                             modules=versions, options=optional, graine=config["random_state"], rgph_onglets=sheets,
                             scenario="sources_fiables_20261203", offre="unitaire · établissements par habitant",
                             validation_v7="NON_VÉRIFIÉ", validation_v7_b="NON_VÉRIFIÉ"))
    rgph = rgph.rename(columns={"code_douar": "id_population"})
    rgph.to_parquet(out / "population_rgph.parquet", index=False)
    facilities.to_parquet(out / "offre_auditee.parquet", index=False)
    key = "sources_fiables_20261203"
    figures.sauvegarder(figures.figure_empreintes(history), out, "F1.1_empreintes", hist_path,
                        "Entrées et sorties du manifeste historique avec copie identique.", config, key)
    figures.sauvegarder(figures.figure_flux(inputs), out, "F1.2_flux", manifest,
                        "Empreintes de la chaîne d’accessibilité.", config, key)
    metrics_path = out / "metriques/metriques_etape1.json"
    enregistrer(out, config, 1, "5.4", key, controls)
    figures.sauvegarder(figures.figure_reconciliation(controls[:12]), out, "F1.3_reconciliation", metrics_path,
                        "Contrôles mesurés et références du RGPH et du réseau.", config, key)
    print(f"{out}: {len(controls)} contrôles d'entrée OK.")


if __name__ == "__main__":
    main()
