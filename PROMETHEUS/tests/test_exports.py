import io,json,zipfile,time
from fastapi.testclient import TestClient
from backend.main import app

def test_replay_exports_are_actual_artifacts():
    with TestClient(app) as c:
        id=c.post('/api/runs',json={'problem':'Calculate capacity for machine work centers','mode':'replay'}).json()['id']
        for _ in range(100):
            r=c.get('/api/runs/'+id).json()
            if r['status']!='RUNNING':break
            time.sleep(.05)
        assert c.get(f'/api/runs/{id}/export/dossier').json()['run']['id']==id
        assert c.get(f'/api/runs/{id}/export/release').json()['approved'] is False
        assert c.get(f'/api/runs/{id}/export/tests').json()['versions'][0]['report']['passed']
        source=c.get(f'/api/runs/{id}/export/source');assert source.status_code==200
        with zipfile.ZipFile(io.BytesIO(source.content)) as z:
            assert set(z.namelist())=={'application.json','test-suite.json','validation-report.json','release-report.json','sample-inputs.json','artifact-manifest.json','manifest.json','requirements.json','input-schema.json','output-schema.json','README.txt'}
            program=json.loads(z.read('application.json'));assert program['kind']=='capacity'
            from backend.qa import digest
            assert json.loads(z.read('artifact-manifest.json'))['source_hash']==digest(program)
        assert c.get(f'/api/runs/{id}/export/../../etc/passwd').status_code==404

def test_redaction():
    from backend.exports import redact
    s='sk-'+'a'*30
    result=redact({'api_key':s,'note':'secret='+s})
    assert s not in json.dumps(result)

def test_exported_definition_executes_in_local_cli(tmp_path):
    import subprocess,sys
    from backend.fixtures import CAPACITY,sample
    (tmp_path/'application.json').write_text(json.dumps(CAPACITY))
    (tmp_path/'input.json').write_text(json.dumps(sample('capacity')))
    p=subprocess.run([sys.executable,'-m','backend.cli',str(tmp_path/'application.json'),str(tmp_path/'input.json')],capture_output=True,text=True,check=False)
    assert p.returncode==0 and json.loads(p.stdout)['rows'][0]['status']=='OVERLOADED'
