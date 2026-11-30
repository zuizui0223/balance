import pytest
from scripts.analyze_primula_route_population import run
def test_exact_log_decomposition():
    d=run()['population']
    for r in d['rows']:
        assert r['total_seed_lnRR']==pytest.approx(r['flower_display_lnRR']+r['fruit_per_flower_ratio_of_means_lnRR']+r['seed_per_fruit_lnRR']+r['remainder'])
    assert d['n_conversion_more_negative_than_fill']==7
    assert d['bee_minus_fly']['total_seed_lnRR']==pytest.approx(.7423404720230737)
    assert all(r['total_seed_lnRR']>0 for r in d['cross_population_pairs'])
def test_scenario_threshold():
    d=run()['route_scenario']
    assert d['equal_L_S_robber_to_syrphid_visit_ratio']==pytest.approx(30.87/18.36)
    assert d['coarse_reading_sensitivity_range'][0]<d['equal_L_S_robber_to_syrphid_visit_ratio']<d['coarse_reading_sensitivity_range'][1]
