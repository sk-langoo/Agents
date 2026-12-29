import pytest
from backend.runtime import execute

I={'kind':'inventory','rules':{'alert_action':'Review shortage','normal_action':'Monitor'}}
Q={'kind':'quality','rules':{'alert_action':'Investigate','normal_action':'Monitor','recurrence_count':2}}
P={'kind':'purchase_order','rules':{'alert_action':'Review receipt','normal_action':'Monitor'}}
def test_inventory_allocation_no_double_count_and_plant():
    data={'as_of_date':'2027-01-01','inventory':[{'part_id':'P','plant':'A','available_quantity':12,'reserved_quantity':2,'inventory_date':'2027-01-01'}],'requirements':[{'requirement_id':'R1','part_id':'P','plant':'A','required_quantity':8,'required_date':'2027-01-02','priority':'high'},{'requirement_id':'R2','part_id':'P','plant':'A','required_quantity':8,'required_date':'2027-01-03','priority':'high'},{'requirement_id':'R3','part_id':'P','plant':'B','required_quantity':2,'required_date':'2027-01-03','priority':'high'}]}
    rows=execute(I,data)['rows'];assert [x['shortage_quantity'] for x in rows]==[0,6,2]
    data['inventory'][0]['reserved_quantity']=13
    with pytest.raises(ValueError):execute(I,data)
def test_quality_weighted_rate_and_zero_denominator():
    def r(i,n,d,cat='scratch'):return {'inspection_id':i,'inspection_date':'2027-01-01','plant':'A','product_id':'P','inspection_quantity':n,'defective_quantity':d,'defect_category':cat,'severity':'low'}
    rows=execute(Q,{'inspections':[r('1',10,1),r('2',90,9),r('3',0,0,'other')]})['rows']
    result={x['defect_category']:x for x in rows};assert result['scratch']['defect_rate_percent']==10 and result['scratch']['status']=='REVIEW' and result['other']['defect_rate_percent'] is None
    with pytest.raises(ValueError):execute(Q,{'inspections':[r('1',1,2)]})
def test_purchase_order_receipts_and_unknown_line():
    order={'purchase_order_id':'PO','line_id':'1','supplier_id':'S','supplier_name':'Apex','part_id':'P','ordered_quantity':10,'promised_delivery_date':'2027-01-01','order_status':'open','plant':'A'}
    receipt={'receipt_id':'R','purchase_order_id':'PO','line_id':'1','received_quantity':4,'receipt_date':'2027-01-01'}
    data={'as_of_date':'2027-01-03','orders':[order],'receipts':[receipt]};row=execute(P,data)['rows'][0]
    assert (row['status'],row['outstanding_quantity'],row['days_overdue'])==('OVERDUE',6,2)
    receipt['line_id']='missing'
    with pytest.raises(ValueError):execute(P,data)

def test_capacity_groups_downtime_and_missing_capacity():
    from backend.fixtures import CAPACITY,sample
    d=sample('capacity');d['capacities'][0]['planned_downtime_hours']=10
    d['workloads'].append({'work_order_id':'WO-3','work_center_id':'WC-1','plant':'Northstar','period':'2027-W01','planned_hours':2,'priority':'critical'})
    d['workloads'].append({'work_order_id':'WO-4','work_center_id':'WC-X','plant':'Northstar','period':'2027-W01','planned_hours':1,'priority':'high'})
    rows=execute(CAPACITY,d)['rows'];assert rows[0]['available_hours']==30 and rows[0]['planned_hours']==50 and rows[0]['overload_hours']==20 and rows[0]['priority']=='critical'
    assert rows[-1]['status']=='MISSING_CAPACITY' and rows[-1]['utilization_percent'] is None

def test_capacity_zero_and_exactly_full():
    from backend.fixtures import CAPACITY,sample
    d=sample('capacity');d['capacities'][0]['planned_downtime_hours']=40;d['workloads'][1]['planned_hours']=40
    rows=execute(CAPACITY,d)['rows'];assert rows[0]['status']=='NO_CAPACITY' and rows[0]['utilization_percent'] is None and rows[1]['status']=='ON_TRACK'

def test_baselines_pass_for_all_reference_programs():
    from backend.fixtures import PROGRAMS
    from backend.baseline import run_baseline
    for kind,program in PROGRAMS.items():
        checks=run_baseline(kind,program)
        assert checks and all(c['passed'] for c in checks),(kind,checks)
