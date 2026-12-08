import hashlib
import json

import pandas as pd
import pytest

from src.analytics.export import ROOT


def test_version_chapitre5():
    base=ROOT/"outputs/chapitre5/v20261204"
    if not (base/"validation_scientifique.json").exists():
        pytest.skip("La version complète doit avoir été produite.")
    table=pd.read_csv(base/"figures/figures_manifest.csv")
    assert table.fichier.is_unique
    assert table.groupby("figure_id").size().eq(2).all()
    for row in table.itertuples():
        assert (base/row.fichier).stat().st_size>0
        assert hashlib.sha256((base/row.table_source).read_bytes()).hexdigest()==row.empreinte_table
    assert all((base/"metriques"/f"metriques_etape{step}.json").exists() for step in range(1,9))
    original=base/"metriques/metriques_etape4.json"
    decision=json.loads((base/"arbitrage_validation_etape4.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(original.read_bytes()).hexdigest()==decision["controle_initial_sha256"]
    m=pd.read_csv(base/"scenarios_mclp.csv")
    assert len(m)==185 and m.ecart_controle.eq(0).all() and m.gap_certifie.le(1e-8).all()
