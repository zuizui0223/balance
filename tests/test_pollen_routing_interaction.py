import math,pytest
np=pytest.importorskip('numpy')
pytest.importorskip('scipy');pytest.importorskip('openpyxl')
from scripts.audit_pollen_routing_interaction import coords,macro,threshold,fit_two
def test_common_supply_and_exposure_cancel():
    a=coords(3,2,5,7)
    # A recipient exposure rA; B recipient exposure rB; donor supplies sA,sB.
    b=coords(3*11*19,2*11*13,5*17*13,7*17*19)
    assert a['D']==pytest.approx(b['D'])
    assert a['asymmetry_B_minus_A']!=pytest.approx(b['asymmetry_B_minus_A'])
def test_macro_and_self_sensitivity():
    d=macro()
    assert d['population']['D_negative']==43
    assert d['population']['asymmetry_positive_D_negative']==38
    assert d['species']['D_positive']==9
    a=-2.0;s=threshold(a)
    assert a-2*math.log1p(-s)==pytest.approx(0)
def test_zero_not_replaced_and_bootstrap():
    with pytest.raises(ValueError):coords(0,1,2,3)
    q=fit_two([[4,1],[4,1]],[[6,2],[6,2]],np.random.default_rng(1))
    assert q['D']==pytest.approx(math.log(12))
    assert q['bootstrap95_D']==pytest.approx([math.log(12)]*2)
