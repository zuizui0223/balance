import json,pytest
from scripts.audit_primula_attrition import run,SOURCE,gap
def test_original_summary_bounds():
    d=json.loads(SOURCE.read_text());r=run(d)
    assert r['retained']==1485
    assert r['retained_by_arm']=={'open':739,'supplemented':746}
    assert gap(d['rows'],2)==pytest.approx([.44469103038164715,1.0228707262795997])
    assert gap(d['rows'],5)[0]>0 and gap(d['rows'],10)[0]<0
    assert gap(d['rows'],r['group_mean_tipping_M'])[0]==pytest.approx(0,abs=1e-12)
