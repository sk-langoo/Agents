#!/usr/bin/env python3
"""Prepare or inspect real replay runs using the normal local HTTP API."""
import copy
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / 'data'
PROBLEMS = {'supplier_reconciliation':'Reconcile supplier delivery commitments against production requirements',
            'capacity':'Calculate machine capacity and flag overloaded work centers'}


def request(base, path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(base + '/api' + path, data=body, headers={'Content-Type':'application/json'} if body else {})
    try:
        with urlopen(req, timeout=40) as response:
            content = response.read()
            return json.loads(content) if 'json' in response.headers.get('Content-Type','') else content
    except HTTPError as exc:
        raise RuntimeError(f'{path}: HTTP {exc.code}: {exc.read(500).decode(errors="replace")}') from exc


def server():
    base = 'http://127.0.0.1:' + os.getenv('BACKEND_PORT', '18000')
    # Always validate against a fresh backend by default. Reusing a backend
    # left running by `make demo` can mix code/build versions and invalidate
    # the renderer evidence hash. Opt in only when intentionally checking a
    # running service.
    if os.getenv('PROMETHEUS_DEMO_USE_RUNNING_BACKEND') == '1' and not os.getenv('PROMETHEUS_DATABASE'):
        try:
            health = request(base, '/health')
            if health.get('runtime') == 'restricted DSL': return base, None, None
            print('Default API port belongs to another service; using a temporary local port.')
        except (URLError, RuntimeError):
            pass
    db = Path(os.getenv('PROMETHEUS_DATABASE',str(DATA / 'prometheus.sqlite3'))).expanduser()
    if db.exists():
        with sqlite3.connect(f'file:{db}?mode=ro', uri=True) as c:
            try: active = c.execute("SELECT count(*) FROM runs WHERE status='RUNNING'").fetchone()[0]
            except sqlite3.OperationalError: active = 0
        if active: raise RuntimeError('A run is active in the database. Use the running backend or wait before preparation.')
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    log = (DATA / 'demo-server.log').open('a')
    process = subprocess.Popen([str(ROOT/'.venv/bin/python'),'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',str(port)], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            if process.poll() is not None: raise RuntimeError('Temporary backend exited; inspect data/demo-server.log')
            try:
                if request(base,'/health').get('runtime') == 'restricted DSL': return base, process, log
            except URLError: time.sleep(.1)
        raise RuntimeError('Temporary backend did not start; inspect data/demo-server.log')
    except BaseException:
        process.terminate(); process.wait(timeout=5); log.close(); raise


def inspect(base, run):
    run_id = run['id']
    actual = request(base,'/runs/'+run_id)
    if actual['status'] != 'APPROVED_FOR_SANDBOX' or not actual.get('certificate') or not actual['gates']['approved']:
        failures = [g['id']+': '+g['name'] for g in actual.get('gates',{}).get('gates',[]) if not g['passed']]
        detail = ''
        if any(f.startswith('G14:') for f in failures):
            browser = next((e.get('artifact') for e in actual.get('events', [])
                            if e.get('message') == 'Browser interaction validation'), None)
            if browser:
                detail = f"; G14 detail: {browser.get('error') or 'browser evidence did not pass'}"
                failed_checks = [c.get('name') for c in browser.get('checks', []) if not c.get('passed')]
                if failed_checks: detail += '; failed checks: ' + ', '.join(failed_checks)
                if browser.get('passed') is True and not failed_checks: detail += '; evidence hash or freshness validation failed'
                if browser.get('url'): detail += f"; URL: {browser['url']}"
        raise RuntimeError(f"{actual.get('kind')} {run_id}: {actual['status']}; blocked gates: {', '.join(failures) or actual.get('error','unknown')}{detail}")
    data = request(base,'/runs/'+run_id+'/sample')
    before = request(base,'/runs/'+run_id+'/execute',{'data':data})['rows'][0]
    changed = copy.deepcopy(data)
    if actual['kind']=='supplier_reconciliation':
        changed['commitments'][0]['committed_delivery_date']='2027-02-03'
        after = request(base,'/runs/'+run_id+'/execute',{'data':changed})['rows'][0]
        assert (before['status'],before['on_time_quantity'],after['status'],after['on_time_quantity']) == ('LATE',400,'LATE',150)
        outcome = 'eligible on-time allocation 400 → 150 after a commitment date change'
    else:
        changed['capacities'][0]['planned_downtime_hours']=0
        after = request(base,'/runs/'+run_id+'/execute',{'data':changed})['rows'][0]
        assert (before['status'],before['overload_hours'],after['status'],after['overload_hours']) == ('OVERLOADED',20,'ON_TRACK',0)
        outcome = 'CNC downtime recovery removes 20 hours of overload'
    for kind in ('dossier','source','tests','release'):
        if not request(base,'/runs/'+run_id+'/export/'+kind): raise RuntimeError(kind+' export is empty')
    print(f"PASS {actual['kind']}: {run_id}; certificate, normal execution, {outcome}, dossier/source/test/release exports")
    return actual


def main():
    mode = sys.argv[1] if len(sys.argv)>1 else ''
    if mode not in ('prepare','preflight'): raise ValueError('Use prepare or preflight')
    DATA.mkdir(exist_ok=True)
    base, process, log = server()
    failures=[]
    try:
        print('Backend health: PASS')
        database = Path(os.getenv('PROMETHEUS_DATABASE', str(DATA / 'prometheus.sqlite3'))).expanduser()
        with sqlite3.connect(f'file:{database}?mode=ro', uri=True) as connection:
            if connection.execute('PRAGMA quick_check').fetchone()[0] != 'ok': raise RuntimeError('Database integrity check failed')
        print('Database integrity: PASS')
        from backend.browser_validation import _verified_build
        _verified_build()
        print('Frontend production build integrity: PASS (run make demo to start the frontend)')
        print('Replay uses local fixtures and does not request OpenAI inference.')
        for kind, problem in PROBLEMS.items():
            try:
                if mode=='prepare':
                    run_id=request(base,'/runs',{'problem':problem,'mode':'replay'})['id']
                    print(f'Validating {kind}: {run_id}', flush=True)
                    deadline=time.monotonic()+240
                    while True:
                        run=request(base,'/runs/'+run_id)
                        if run['status']!='RUNNING': break
                        if time.monotonic()>=deadline: raise RuntimeError(f'{kind} workflow timed out')
                        time.sleep(.5)
                else:
                    candidates=[x for x in request(base,'/runs') if x['kind']==kind and x['status']=='APPROVED_FOR_SANDBOX']
                    if not candidates: raise RuntimeError(f'No approved {kind} application found')
                    errors=[]
                    for candidate in candidates:
                        try:
                            inspect(base, candidate)
                            break
                        except (RuntimeError, URLError, AssertionError, KeyError, IndexError) as exc:
                            errors.append(str(exc))
                    else:
                        raise RuntimeError('No current authorized application: ' + '; '.join(errors))
                    continue
                inspect(base,run)
            except (RuntimeError, URLError, AssertionError, KeyError, IndexError) as exc:
                failures.append(f'{kind}: {exc}'); print('FAIL',failures[-1],flush=True)
        if failures: return 1
        print('Validated replay applications are saved. Start with make demo and open http://localhost:' + os.getenv('FRONTEND_PORT', '5173') + '.')
        print('Browser CSV download is verified by the recorded interaction evidence.')
        return 0
    finally:
        if process:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()
        if log: log.close()


if __name__=='__main__':
    try: sys.exit(main())
    except (RuntimeError, URLError, OSError, ValueError) as exc:
        print('FAIL:',exc,file=sys.stderr); sys.exit(1)
