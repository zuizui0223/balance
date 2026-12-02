import json
import pytest
from scripts.audit_primula_morph_shared import IN,META,run,contrast
def test_verified_input_and_all_cross_pair_signs():
    d=run(json.loads(IN.read_text()),json.loads(META.read_text()))
    x=d['stages']['per_flower']
    assert x['PNP_minus_BGTC_shared']['estimate']==pytest.approx(.6751378261426422)
    assert x['BGTC_minus_PNP_L_minus_S']['estimate']==pytest.approx(.14098254689107223)
    assert d['summary']['positive_cross_population_morph_contrasts_upper_working_interval']==8
    assert d['summary']['natural_seed_per_flower_L_gt_S_sites']==4
    assert set(d['summary']['opposing_conversion_fill_point_bias_sites'])=={'BGTC1','PNP1','PNP2'}
def test_covariance_bound_and_repeated_cell_cancellation():
    b=json.loads(IN.read_text())['plant_budget']
    r=contrast(b,[('BGTC1/L',1),('BGTC1/L',-1)],(0,1,1,0))
    assert r['estimate']==r['variance_Cauchy_upper_cells']==0
    r=contrast(b,[('BGTC1/L',1),('BGTC1/S',-1)],(0,1,1,0))
    assert r['variance_Cauchy_upper_cells']>=r['variance_independent_cells']
