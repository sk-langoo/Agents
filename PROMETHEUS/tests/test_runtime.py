import copy
import pytest
from backend.runtime import execute,validate_program
from backend.fixtures import SUPPLIER,CAPACITY,sample

def requirement(id,qty,date='2027-02-01',plant='A',priority='high'):
    return {'requirement_id':id,'work_order_id':id,'part_id':'P','part_description':'Part','required_quantity':qty,'required_date':date,'plant':plant,'priority':priority}
def commitment(id,qty,date='2027-02-01',plant='A',status='confirmed'):
    return {'commitment_id':id,'purchase_order_id':id,'supplier_id':'S','supplier_name':'Fictional supplier','part_id':'P','committed_quantity':qty,'committed_delivery_date':date,'commitment_status':status,'plant':plant}
def test_allocation_conservation_plant_and_late():
    data={'as_of_date':'2027-01-01','requirements':[requirement('r1',7),requirement('r2',7,'2027-02-02'),requirement('r3',4,plant='B')], 'commitments':[commitment('c1',10),commitment('c2',2,'2027-02-03'),commitment('c3',9,plant='B',status='cancelled')]}
    rows=execute(SUPPLIER,data)['rows']
    assert [(r['status'],r['on_time_quantity'],r['late_quantity'],r['uncommitted_quantity']) for r in rows]==[('ON_TRACK',7,0,0),('NO_COMMITMENT',0,0,4),('SHORTFALL',3,2,2)]

def test_edit_changes_result():
    d={'as_of_date':'2027-01-01','requirements':[requirement('r1',10)],'commitments':[commitment('c1',5)]}
    assert execute(SUPPLIER,d)['rows'][0]['status']=='SHORTFALL'
    d['commitments'][0]['committed_quantity']=10
    assert execute(SUPPLIER,d)['rows'][0]['status']=='ON_TRACK'

def test_late_full_coverage():
    d={'as_of_date':'2027-01-01','requirements':[requirement('r1',10)],'commitments':[commitment('c1',10,'2027-02-02')]}
    r=execute(SUPPLIER,d)['rows'][0]; assert r['status']=='LATE' and r['delay_days']==1

@pytest.mark.parametrize('change',[lambda d:d['requirements'].append(copy.deepcopy(d['requirements'][0])),lambda d:d['requirements'][0].update(required_quantity=-1),lambda d:d['commitments'][0].update(committed_delivery_date='not-a-date')])
def test_invalid_input(change):
    d=sample('supplier_reconciliation');change(d)
    with pytest.raises(ValueError): execute(SUPPLIER,d)

def test_empty(): assert execute(SUPPLIER,{'as_of_date':'2027-01-01','requirements':[],'commitments':[]})['rows']==[]
def test_capacity():
    rows=execute(CAPACITY,sample('capacity'))['rows']; assert [r['status'] for r in rows]==['OVERLOADED','ON_TRACK']
@pytest.mark.parametrize('program',[{'kind':'__import__','rules':{}},{'kind':'supplier_reconciliation','rules':{'eval':'open("/etc/passwd")'}},{'kind':'capacity','rules':{'overload_threshold':1,'overload_action':'x','normal_action':'y','network':'https://x'}},{'kind':'capacity','rules':{'overload_threshold':float('nan'),'overload_action':'x','normal_action':'y'}}])
def test_reject_unapproved_program(program):
    with pytest.raises(ValueError): validate_program(program)
def test_input_limit():
    with pytest.raises(ValueError): execute(CAPACITY,{'work_centers':[{}]*5001})
