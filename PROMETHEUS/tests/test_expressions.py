import copy,pytest
from backend.runtime import execute,validate_program,PolicyError
from backend.fixtures import CAPACITY,sample

PIPE={'kind':'pipeline','rules':{'base':CAPACITY,'outputs':{'overload_hours':{'if':[{'greater':[{'field':'planned_hours'},{'field':'available_hours'}]},{'subtract':[{'field':'planned_hours'},{'field':'available_hours'}]},{'literal':0}]},'review':{'if':[{'greater':[{'field':'utilization_percent'},{'literal':110}]},{'literal':'Escalate'},{'literal':'Monitor'}]}}}}
def test_generated_composition_changes_with_inputs():
    d=sample('capacity');r=execute(PIPE,d)['rows'];assert r[0]['overload_hours']==8 and r[0]['review']=='Escalate'
    d['workloads'][0]['planned_hours']=35;r=execute(PIPE,d)['rows'];assert r[0]['overload_hours']==0 and r[0]['review']=='Monitor'
def test_reject_unapproved_expression_and_field_traversal():
    p=copy.deepcopy(PIPE);p['rules']['outputs']['review']={'__import__':{'literal':'os'}}
    with pytest.raises(PolicyError):validate_program(p)
    p=copy.deepcopy(PIPE);p['rules']['outputs']['review']={'field':'__class__.__mro__'}
    with pytest.raises(PolicyError):validate_program(p)
def test_divide_zero_and_unknown_field_fail():
    p=copy.deepcopy(PIPE);p['rules']['outputs']={'result':{'divide':[{'literal':1},{'literal':0}]}}
    with pytest.raises(ValueError):execute(p,sample('capacity'))
    p['rules']['outputs']={'result':{'field':'nonexistent'}}
    with pytest.raises(ValueError):execute(p,sample('capacity'))
def test_nested_pipeline_rejected():
    p=copy.deepcopy(PIPE);p['rules']['base']=copy.deepcopy(PIPE)
    with pytest.raises(PolicyError):validate_program(p)

def test_reject_passthrough_only_pipeline():
    p=copy.deepcopy(PIPE);p['rules']['outputs']={'review':{'field':'status'}}
    with pytest.raises(PolicyError):validate_program(p)

def test_string_numeric_input_is_usable():
    d=sample('capacity');d['workloads'][0]['planned_hours']='48';d['capacities'][0]['available_hours']='40'
    assert execute(PIPE,d)['rows'][0]['overload_hours']==8
