import pandas as pd

from src.analytics.figures import figure_empreintes, sauvegarder


def test_png_svg_and_manifest_share_source_hash(tmp_path):
    (tmp_path / "figures").mkdir()
    source = tmp_path / "source.csv"
    data = pd.DataFrame({"role": ["entree", "entree", "sortie"], "authentifie": [True, False, True]})
    data.to_csv(source, index=False)
    sauvegarder(figure_empreintes(data), tmp_path, "F1.1_empreintes", source, "Contrôle",
                {"graph_sha256": "a" * 64, "random_state": 42}, "test")
    rows = pd.read_csv(tmp_path / "figures/figures_manifest.csv")
    assert len(rows) == 2 and rows.empreinte_table.nunique() == 1
    assert all((tmp_path / path).stat().st_size > 0 for path in rows.fichier)
