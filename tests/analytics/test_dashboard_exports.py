import importlib.util
from pathlib import Path
import sys

import pytest

pytestmark = pytest.mark.skipif(importlib.util.find_spec("streamlit") is None, reason="Streamlit requires the user site")
def test_loader_reads_final_outputs():
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"dashboard"))
    from chapitre5 import dossier_chapitre5,lire_tables
    folder=dossier_chapitre5()
    if not (folder/"indicateurs_communes.csv").exists():
        pytest.skip("Exporter les tables avant le test de lecture.")
    result=lire_tables(str(folder))
    assert result["indicateurs"].code_commune.nunique()==129
    assert result["typologie"].code_commune.nunique()==129
    assert result["sans_polygone"].code_commune.nunique()==21
