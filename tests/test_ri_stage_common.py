from scripts.ri_stage_common import contrast
def test_zero_aware_direction():
    q=contrast((2,.1),(1,.9))
    assert q['upstream_sign']==1 and q['conditional_sign']==-1 and q['cumulative_reversal']
    z=contrast((2,0),(1,0))
    assert z['cumulative_sign']==0 and z['relative_cumulative_asymmetry'] is None
