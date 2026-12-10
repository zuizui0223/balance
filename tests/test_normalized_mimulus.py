import pytest
np=pytest.importorskip('numpy')
pytest.importorskip('openpyxl')
from scripts.analyze_normalized_mimulus import build
from scripts.analyze_mimulus_reciprocal_budgets import budget
def test_baseline_equal_father_weight_and_self_exclusion():
    rows=[dict(s='C',t='C',mat='a',pat=p,total=t,viable=v) for p,t,v in [('a',90,90),('b',10,5),('b',10,5),('c',30,15)]]
    assert build(rows,False)['a']['mean']==[20.,10.]
    assert build(rows,True)['a']['mean']==pytest.approx([130/3,110/3])
def test_normalized_rank_reversal_without_pseudocount():
    x=np.array([100,1])/np.array([50,40]);y=np.array([50,20])/np.array([100,80])
    q=budget(x,y)
    assert q['total_sign']==1 and q['viable_sign']==-1
    assert q['log_total']+q['log_fraction']==pytest.approx(q['log_viable'])
