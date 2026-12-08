import pandas as pd

from src.analytics.indicateurs import agreger


def test_exact_threshold_and_missing_have_distinct_counts():
    data = pd.DataFrame({"service":["s"]*3,"minutes_reseau":[30.,31.,None],"population":[10,20,30]})
    result = agreger(data, ["service"], [30]).iloc[0]
    assert (result.P, result.E, result.U, result.L, result.desservie) == (60,30,30,20,10)
    assert result.L_sur_E == 20/30
    assert result.L_U_sur_P == 50/60
