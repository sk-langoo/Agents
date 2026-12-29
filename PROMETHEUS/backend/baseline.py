"""Trusted baseline assertions, authored independently of generated QA artifacts."""
import copy
from .fixtures import sample
from .runtime import validate_program
from .supervisor import execute

def run_baseline(kind,program,executor=execute):
    execute=executor
    checks=[]
    def check(name,fn):
        try:fn();checks.append({'name':name,'passed':True})
        except Exception as e:checks.append({'name':name,'passed':False,'detail':str(e)[:400],'failure_type':'assertion' if isinstance(e,AssertionError) else 'error'})
    def reject(fn):
        try:fn()
        except ValueError:return
        raise AssertionError('Expected rejection')
    def policy():validate_program(program)
    def reject_unknown():reject(lambda:validate_program({'kind':'__import__','rules':{}}))
    def sample_run():
        a=execute(program,sample(kind))['rows'];b=execute(program,sample(kind))['rows']
        assert a==b and a, 'Sample output must be nonempty and deterministic'
    def source_bounds():reject(lambda:validate_program({'kind':'x'*51000,'rules':{}}))
    def input_bounds():reject(lambda:execute(program,{'padding':'x'*2_100_000}))
    for name,fn in [('policy',policy),('reject unknown operation',reject_unknown),('sample determinism',sample_run),('source size bound',source_bounds),('input size bound',input_bounds)]:check(name,fn)
    d=sample(kind)
    if kind=='supplier_reconciliation':
        def conservation():
            for r in execute(program,d)['rows']:
                assert abs(float(r['required_quantity'])-r['on_time_quantity']-r['late_quantity']-r['uncommitted_quantity'])<1e-6
        def allocation():
            x=copy.deepcopy(d);r=copy.deepcopy(x['requirements'][0]);r['requirement_id']='EARLY';r['required_date']='2027-01-30';r['required_quantity']=80
            r2={**r,'requirement_id':'NEXT','required_date':'2027-01-31'}
            c={**x['commitments'][0],'part_id':r['part_id'],'plant':r['plant'],'committed_quantity':100,'committed_delivery_date':'2027-01-29'}
            out=execute(program,{'as_of_date':'2027-01-01','requirements':[r,r2],'commitments':[c]})['rows']
            assert out[0]['on_time_quantity']==80 and out[1]['on_time_quantity']==20 and out[1]['status']=='SHORTFALL'
        def invalid():
            x=copy.deepcopy(d);x['requirements'][0]['required_quantity']=-1;reject(lambda:execute(program,x))
        for name,fn in [('supplier conservation',conservation),('shared supply allocation',allocation),('reject negative quantity',invalid)]:check(name,fn)
    elif kind=='capacity':
        def capacity():
            x=copy.deepcopy(d);x['capacities'][0]['planned_downtime_hours']=10
            r=execute(program,x)['rows'][0];assert r['available_hours']==30 and r['planned_hours']==48 and r['status']=='OVERLOADED'
        def zero():
            x=copy.deepcopy(d);x['capacities'][0]['planned_downtime_hours']=40
            r=execute(program,x)['rows'][0];assert r['status']=='NO_CAPACITY' and r['utilization_percent'] is None
        for name,fn in [('net capacity',capacity),('zero capacity',zero)]:check(name,fn)
    elif kind=='inventory':
        def allocation():
            x=copy.deepcopy(d);r=execute(program,x)['rows'];assert r[0]['allocated_quantity']==50 and r[1]['allocated_quantity']==30 and r[1]['shortage_quantity']==20
        def reserved():
            x=copy.deepcopy(d);x['inventory'][0]['reserved_quantity']=101;reject(lambda:execute(program,x))
        for name,fn in [('inventory allocation',allocation),('reject excess reservation',reserved)]:check(name,fn)
    elif kind=='quality':
        def rate():
            r=execute(program,d)['rows'][0];assert r['inspection_quantity']==150 and r['defective_quantity']==10 and r['defect_rate_percent']==6.67
        def invalid():
            x=copy.deepcopy(d);x['inspections'][0]['defective_quantity']=101;reject(lambda:execute(program,x))
        for name,fn in [('weighted defect rate',rate),('reject invalid defect count',invalid)]:check(name,fn)
    elif kind=='purchase_order':
        def overdue():
            r=execute(program,d)['rows'][0];assert r['outstanding_quantity']==40 and r['days_overdue']==4 and r['status']=='OVERDUE'
        def orphan():
            x=copy.deepcopy(d);x['receipts'][0]['line_id']='missing';reject(lambda:execute(program,x))
        for name,fn in [('partial overdue order',overdue),('reject orphan receipt',orphan)]:check(name,fn)
    return checks
