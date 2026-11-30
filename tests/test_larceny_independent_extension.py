import pytest
pytest.importorskip('scipy')
from scripts.audit_larceny_independent_extension import screen, stage_items
def test_conservative_screen_and_new_species():
    z=[{'species':'Plant_a','reference':'Smith et al., 2000'}]
    l=[{'study':'Smith_2001','sp_plant':'Plant_b'},{'study':'Other_2004','sp_plant':'Plant_a'},{'study':'New_2004','sp_plant':'Plant_c'}]
    r=screen(z,l)
    assert not r['Smith_2001']['eligible_author_year_disjoint']
    assert r['Other_2004']['eligible_author_year_disjoint'] and not r['Other_2004']['eligible_taxon_and_author_year_disjoint']
    assert r['New_2004']['eligible_taxon_and_author_year_disjoint']
def test_no_cross_species_stage_pairing():
    l=[{'study':'X','sp_plant':'A','Type_of_metric':'nectar','sample':'1','yi':'-1','vi':'.1'},
       {'study':'X','sp_plant':'B','Type_of_metric':'female','sample':'2','yi':'-.2','vi':'.1'}]
    assert stage_items(l,'nectar','female')=={}
    l[1]['sp_plant']='A'
    assert stage_items(l,'nectar','female')['X']['y']==pytest.approx(.8)
