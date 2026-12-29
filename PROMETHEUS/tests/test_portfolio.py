from fastapi.testclient import TestClient
from backend.main import app

def test_deduplicate_opportunities_and_ignore_duplicate_runs():
    with TestClient(app) as c:
        a=c.post('/api/opportunities',json={'title':'Alpha','annual_value':10000,'benefit_group':'shared','overlap':1}).json()['id']
        b=c.post('/api/opportunities',json={'title':'Beta','annual_value':8000,'benefit_group':'shared','overlap':1}).json()['id']
        for _ in range(2):
            run=c.post('/api/runs',json={'problem':'Reconcile supplier delivery commitments','mode':'replay'}).json()['id']
            assert c.post(f'/api/runs/{run}/opportunity',json={'opportunity_id':a}).status_code==200
        p=c.get('/api/portfolio').json();assert p['count']==2 and p['gross_annual_capacity_value']==18000 and p['deduplicated_annual_capacity_value']==10000
        assert len(next(x for x in p['opportunities'] if x['id']==a)['runs'])==2

def test_bad_overlap_rejected():
    with TestClient(app) as c:
        assert c.post('/api/opportunities',json={'title':'A','annual_value':10,'overlap':1.1}).status_code==422
