import numpy as np
from src.analytics.typologie import fit_typologie,stabilite


def test_selection_and_repeatability():
    rng=np.random.default_rng(42)
    sample=np.r_[rng.normal(0,.1,(16,2)),rng.normal(5,.1,(16,2))]
    best,scaler,model,grid,_=fit_typologie(sample,4,42)
    assert best==2 and len(grid)==9
    stable=stabilite(scaler.transform(sample),model.labels_,best,4,42,n=3)
    assert stable.ari_graine.min()>.9
