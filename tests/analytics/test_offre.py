from src.analytics.export import ROOT
from src.analytics.offre import lire_offre


def test_offre_admise_unique_dans_chaque_vue():
    table = lire_offre(ROOT / "fiable_20261203/destinations_controlees.csv")
    assert table.admis.sum() == 878
    assert (~table.admis).sum() == 89
    assert table[table.admis].noeud_etab.nunique() < 878
