import csv,math,pytest
from scripts.analyze_costa_macro import SOURCE,run,signs
def test_macro_counts_and_identity():
    with SOURCE.open() as f:d=run(list(csv.DictReader(f,delimiter='|')))
    assert d['population']['n']==55 and d['species_equal_population']['n']==26
    assert d['population']['ranking']['1']['L_quantity_S_compatible']==22
    assert d['population']['ranking']['1']['S_quantity_L_compatible']==1
    assert d['species_equal_population']['means']['compatible']==pytest.approx(d['species_equal_population']['means']['quantity']+d['species_equal_population']['means']['allocation'])
    assert d['family_equal_species']['n']==11
def test_tie_deadband():
    assert signs(-.01,.4,math.log(1.1))=='within_deadband'
