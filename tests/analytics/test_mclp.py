import numpy as np
from src.analytics.mclp import optimiser


def test_mclp_gain_only_counts_new_coverage():
    m=np.array([[True,False],[False,True],[True,False]])
    baseline=[True,False,False]
    weights=[10,40,30]
    for mode in ("regional","maximin"):
        actual=optimiser(m,weights,baseline,["a","b","a"],1,1,mode)
        assert actual["selected"].tolist()==[1]
        assert actual["actual_net"]==40


def test_exhaustive_certificate_matches_optimiser():
    from src.analytics.mclp import certifier_maximin
    accessible=np.array([[1,0,1],[1,0,0],[0,1,0],[0,1,1]],dtype=bool)
    pop=[1,5,3,4]
    base=[False]*4
    provinces=["a","a","b","b"]
    explicit=certifier_maximin(accessible,pop,base,provinces,1)
    model=optimiser(accessible,pop,base,provinces,1,1,"maximin")
    assert explicit["minimum"]==model["minimum"]
    assert explicit["actual_net"]==model["actual_net"]
