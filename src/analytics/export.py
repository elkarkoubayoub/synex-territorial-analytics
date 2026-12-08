"""Contrats d'entrée, répertoires de calcul et manifeste de figures."""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config/chapitre5.yaml"


def sha256(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write_json(path, content):
    with path.open("x", encoding="utf-8") as file:
        json.dump(content, file, ensure_ascii=False, allow_nan=False, indent=2)
        file.write("\n")


def context(step):
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    if not args.version.isascii() or not args.version.replace("_", "").isalnum():
        parser.error("Utiliser une version alphanumérique, avec underscores facultatifs.")
    out = ROOT / "outputs/chapitre5" / args.version
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    paths = {key: ROOT / name for key, name in config["inputs"].items()}
    paths["config"] = CONFIG_PATH
    if step == 1:
        out.mkdir(parents=True, exist_ok=False)
        (out / "metriques").mkdir()
        (out / "figures").mkdir()
    else:
        previous = out / "metriques" / f"metriques_etape{step - 1}.json"
        if json.loads(previous.read_text(encoding="utf-8"))["controle_sortie"] != "OK":
            decision = out / "arbitrage_validation_etape4.json"
            authorised = step == 5 and decision.exists() and (
                json.loads(decision.read_text(encoding="utf-8")).get("controle_initial_sha256") == sha256(previous)
            )
            if not authorised:
                raise ValueError(f"Contrôle précédent en échec : {previous}.")
        manifest = json.loads((out / "manifeste_entrees.json").read_text(encoding="utf-8"))
        for key, path in paths.items():
            if sha256(path) != manifest["entrees"][key]["sha256"]:
                raise ValueError(f"Empreinte changée depuis l'étape 1 : {path}.")
    if (out / "metriques" / f"metriques_etape{step}.json").exists():
        raise FileExistsError("Étape déjà enregistrée. Utiliser une nouvelle version.")
    return config, paths, out


def figure_row(out, figure_id, stem, source, description, config):
    manifest = out / "figures/figures_manifest.csv"
    rows = pd.DataFrame([
        {
            "figure_id": figure_id, "etape": 8 if figure_id.startswith("FV.") else int(figure_id[1]),
            "fichier": f"figures/{stem}.{ext}", "table_source": source.relative_to(out).as_posix(),
            "empreinte_table": sha256(source), "description": description,
            "graine": config["random_state"], "date": datetime.now(ZoneInfo("Africa/Casablanca")).date().isoformat(),
        }
        for ext in ["png", "svg"]
    ])
    rows.to_csv(manifest, index=False, mode="a", header=not manifest.exists(), encoding="utf-8")
