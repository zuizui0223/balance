import pytest
from scripts.analyze_reciprocal_yield_scale import run,h,summary
def test_inverse_and_zero():
    assert h(0)==1 and h(1)==0
    z=summary([dict(a=0,b=0)])
    assert z['relative_asymmetry'] is None and z['absolute_gap']==0
def test_empirical_group_contrast():
    d=run()
    p=d['phlox']['different_minus_same']
    assert p['mean']<0<p['absolute_gap']
    assert d['phlox']['rounded_bounds']['different_minus_same']['absolute_gap'][0]>0
    for v in d['arabis'].values():
        assert v['different_minus_same']['best']<0 and v['different_minus_same']['worst']<0
        assert v['different_minus_same']['absolute_gap']<0
        assert v['both_directions_decline']['different']==9
