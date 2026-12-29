import pytest
import time
from fastapi.testclient import TestClient
from backend.main import app,business

def await_run(client,problem):
    id=client.post('/api/runs',json={'problem':problem,'mode':'replay'}).json()['id']
    for _ in range(600):
        run=client.get('/api/runs/'+id).json()
        if run['status']!='RUNNING': return run
        time.sleep(.05)
    raise AssertionError('workflow timeout')

def test_supplier_replay_is_blocked_when_gates_incomplete(missing_browser):
    with TestClient(app) as c:
        run=await_run(c,'Reconcile supplier delivery commitments against production requirements')
        assert run['status']=='NEEDS_HUMAN_REVIEW'
        assert run['mode']=='replay' and all(t['passed'] for t in run['tests'])
        assert c.get('/api/runs/'+run['id']+'/sample').status_code==403

def test_capacity_replay(missing_browser):
    with TestClient(app) as c:
        run=await_run(c,'Calculate machine capacity and flag overloaded work centers')
        assert run['status']=='NEEDS_HUMAN_REVIEW'
        assert c.get('/api/runs/'+run['id']+'/sample').status_code==403

def test_unsupported_is_deferred():
    with TestClient(app) as c:
        run=await_run(c,'Control machinery automatically on the factory floor')
        assert run['status']=='DEFERRED'
        assert c.get('/api/runs/'+run['id']+'/sample').status_code==403

def test_business_case():
    b=business(); assert (b['annual_manual_hours'],b['recovered_hours'],b['gross_capacity_value'])==(300,240,18000)
    assert b['scenarios']=={'60%':13500,'80%':18000,'95%':21375}

def test_idempotency():
    with TestClient(app) as c:
        body={'problem':'Reconcile supplier commitments','mode':'replay','idempotency_key':'same'}
        a=c.post('/api/runs',json=body);b=c.post('/api/runs',json=body)
        assert a.json()['id']==b.json()['id']
        assert c.post('/api/runs',json={**body,'problem':'Another supplier commitment problem'}).status_code==409

def test_cancel_and_retry():
    with TestClient(app) as c:
        id=c.post('/api/runs',json={'problem':'Reconcile supplier commitments','mode':'replay'}).json()['id']
        assert c.post('/api/runs/'+id+'/cancel').json()['status']=='CANCELLED'
        assert c.get('/api/runs/'+id).json()['status']=='CANCELLED'
        assert c.post('/api/runs/'+id+'/retry').status_code==200

def test_replay_budget_zero():
    with TestClient(app) as c:
        run=await_run(c,'Reconcile supplier delivery commitments')
        assert run['budget']['calls']==0 and float(run['budget']['estimated_used_usd'])==0

def test_incomplete_release_gates_fail_closed(missing_browser):
    with TestClient(app) as c:
        run=await_run(c,'Reconcile supplier delivery commitments')
        gates=c.get('/api/runs/'+run['id']+'/gates').json()
        assert len(gates['gates'])==16 and not gates['approved']
        assert any(not g['passed'] for g in gates['gates'])
        assert c.post('/api/runs/'+run['id']+'/execute',json={'data':{}}).status_code==403

def test_replay_qa_frozen_before_engineering():
    with TestClient(app) as c:
        run=await_run(c,'Reconcile supplier delivery commitments')
        events=run['events']
        qa=next(i for i,e in enumerate(events) if e['message']=='Frozen test design before engineering')
        engineering=next(i for i,e in enumerate(events) if e['agent']=='Software Engineering' and e['message'].startswith('Completed'))
        assert qa < engineering
        report=next(e['artifact'] for e in events if e['agent']=='Quality Assurance' and isinstance(e['artifact'],dict) and 'suite_hash' in e['artifact'] and 'tests' in e['artifact'])
        assert report['passed'] and len(report['tests'])==9

def test_replay_repair_diagnostic_executes_regression(missing_browser):
    with TestClient(app) as c:
        run=await_run(c,'Run the capacity repair diagnostic for work center planning')
        assert run['status']=='NEEDS_HUMAN_REVIEW'
        failure=next(e for e in run['events'] if e['message']=='Functional tests failed; repair requested')
        repair=next(e for e in run['events'] if e['message'].startswith('Replayed precomputed repair'))
        assert not failure['artifact']['passed']
        assert repair['artifact']['regression']['passed']
        assert all(t['passed'] for t in repair['artifact']['baseline_tests'])
        assert repair['artifact']['regression']['suite_hash']==failure['artifact']['suite_hash']

def test_live_repair_flow_with_mocked_provider(monkeypatch):
    import backend.main as main
    from backend.fixtures import CAPACITY,qa_fixture
    monkeypatch.setenv('OPENAI_API_KEY','test-only')
    monkeypatch.setenv('OPENAI_MODEL_FAST','fake-model')
    monkeypatch.setenv('OPENAI_MODEL_CODE','fake-model')
    async def fake_call(run_id,instructions,payload,model):
        if 'independent QA' in instructions: result=qa_fixture('capacity')
        elif 'Repair this restricted' in instructions: result={'kind':'pipeline','rules':{'base':CAPACITY,'outputs':{'review_status':{'if':[{'equal':[{'field':'status'},{'literal':'ON_TRACK'}]},{'literal':'Monitor'},{'literal':'Review'}]}}}}
        elif 'software engineering agent' in instructions:
            result={'kind':'pipeline','rules':{'base':CAPACITY,'outputs':{'status':{'literal':'ON_TRACK'},'review_status':{'if':[{'equal':[{'field':'status'},{'literal':'ON_TRACK'}]},{'literal':'Monitor'},{'literal':'Review'}]}}}}
        else: result={'summary':'Mocked','observations':[],'assumptions':[],'recommendations':[]}
        return result,{'model':'mock','input_tokens':0,'output_tokens':0}
    monkeypatch.setattr(main,'openai_call',fake_call)
    with TestClient(app) as c:
        id=c.post('/api/runs',json={'problem':'Calculate machine capacity for planned work centers','mode':'live'}).json()['id']
        for _ in range(600):
            run=c.get('/api/runs/'+id).json()
            if run['status']!='RUNNING':break
            time.sleep(.05)
        assert run['status']=='NEEDS_HUMAN_REVIEW'
        event=next(e for e in run['events'] if e['message'].startswith('Generated repair'))
        assert event['artifact']['regression']['passed']

def test_repair_exhaustion_blocks_release(monkeypatch):
    import backend.main as main
    from backend.fixtures import CAPACITY,qa_fixture
    monkeypatch.setenv('OPENAI_API_KEY','test-only');monkeypatch.setenv('OPENAI_MODEL_FAST','fake-model');monkeypatch.setenv('OPENAI_MODEL_CODE','fake-model');monkeypatch.setenv('MAX_REPAIR_ATTEMPTS','1')
    bad={'kind':'pipeline','rules':{'base':CAPACITY,'outputs':{'status':{'literal':'ON_TRACK'},'review_status':{'if':[{'equal':[{'field':'status'},{'literal':'ON_TRACK'}]},{'literal':'Monitor'},{'literal':'Review'}]}}}}
    async def fake_call(run_id,instructions,payload,model):
        if 'independent QA' in instructions:result=qa_fixture('capacity')
        elif 'Repair this restricted' in instructions or 'software engineering agent' in instructions:result=bad
        else:result={'summary':'Mocked','observations':[],'assumptions':[],'recommendations':[]}
        return result,{'model':'mock'}
    monkeypatch.setattr(main,'openai_call',fake_call)
    with TestClient(app) as c:
        id=c.post('/api/runs',json={'problem':'Calculate machine capacity for planned work centers','mode':'live'}).json()['id']
        for _ in range(600):
            run=c.get('/api/runs/'+id).json()
            if run['status']!='RUNNING':break
            time.sleep(.05)
        assert run['status']=='NEEDS_HUMAN_REVIEW'
        assert 'tests failed' in run['error'].lower()
        assert c.get('/api/runs/'+id+'/sample').status_code==403

def test_stale_program_invalidates_integrity():
    import json
    import backend.main as main
    with TestClient(app) as c:
        run=await_run(c,'Calculate machine capacity for planned work centers')
        before=c.get('/api/runs/'+run['id']+'/gates').json()
        assert next(g for g in before['gates'] if g['id']=='G13')['passed']
        program=run['program'];program['rules']['overload_threshold']=1.5
        with main.db() as conn:conn.execute('UPDATE runs SET program=? WHERE id=?',(json.dumps(program),run['id']))
        after=c.get('/api/runs/'+run['id']+'/gates').json()
        assert not next(g for g in after['gates'] if g['id']=='G13')['passed']
        assert c.get('/api/runs/'+run['id']+'/sample').status_code==403

def test_restart_marks_running_interrupted_and_allows_retry():
    import backend.main as main
    main.init()
    with main.db() as c:
        c.execute('INSERT INTO runs(id,problem,mode,status,created,updated) VALUES(?,?,?,?,?,?)',('old','Reconcile supplier commitments','replay','RUNNING',1,1))
    with TestClient(app) as c:
        old=c.get('/api/runs/old').json()
        assert old['status']=='INTERRUPTED' and old['problem']=='Reconcile supplier commitments'
        new=c.post('/api/runs/old/retry').json()
        assert new['id']!='old'

@pytest.mark.parametrize(('problem','kind'),[('Prioritize inventory shortages for material requirements','inventory'),('Summarize inspection quality defects by plant','quality'),('Review overdue purchase order receipts','purchase_order')])
def test_additional_family_replay(problem,kind,missing_browser):
    with TestClient(app) as c:
        run=await_run(c,problem)
        assert run['kind']==kind and run['status']=='NEEDS_HUMAN_REVIEW'
        assert any(e['agent']=='Quality Assurance' and isinstance(e['artifact'],dict) and e['artifact'].get('passed') for e in run['events'])

def test_demo_reset_archives_only_completed_replays():
    import backend.main as main
    main.init()
    with main.db() as c:
        for id,mode,status in [('done','replay','NEEDS_HUMAN_REVIEW'),('active','replay','RUNNING'),('live','live','NEEDS_HUMAN_REVIEW')]:
            c.execute('INSERT INTO runs(id,problem,mode,status,created,updated) VALUES(?,?,?,?,?,?)',(id,'Synthetic problem',mode,status,1,1))
        c.execute('INSERT INTO events(run_id,ts,agent,message) VALUES(?,?,?,?)',('done',1,'QA','Retained evidence'))
    assert main.archive_replays()==1
    with main.db() as c:
        state={x['id']:x['status'] for x in c.execute('SELECT id,status FROM runs')}
        assert state=={'done':'ARCHIVED','active':'RUNNING','live':'NEEDS_HUMAN_REVIEW'}
        assert c.execute("SELECT COUNT(*) FROM events WHERE run_id='done'").fetchone()[0]==1
