import pytest
pytest.importorskip('numpy');pytest.importorskip('openpyxl')
import numpy as np
from scripts.analyze_keller2016_stage_isolation import decomp,fit_hand
def test_telescope_and_zero():
    x=decomp(np.array([.8,20.,10.,5.]),['fruit','seed','filled','seedling'])
    assert sum(x[:-1])==pytest.approx(x[-1])
    assert np.isnan(decomp(np.array([0.,0.,0.]),['fruit','seed','filled'])).all()
def test_paired_budget_ignores_missing_not_zero():
    rows=[]
    for p in ['p1','p2']:
        rows.extend([dict(plant=p,treatment='I',fruit=1,seed=20,filled=10),dict(plant=p,treatment='H',fruit=1,seed=10,filled=5)])
    rows.append(dict(plant='p1',treatment='H',fruit=1,seed=None,filled=None))
    d=fit_hand(rows,['fruit','seed','filled'],'H','I',np.random.default_rng(1))
    assert d['n_rows_inter']==2
    assert d['components']['filled_per_flower']['lnRR']==pytest.approx(np.log(.5))
    assert d['log_closure_error']==pytest.approx(0)
