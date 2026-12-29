import json
import time

import pytest

from backend import supervisor
from backend.fixtures import CAPACITY, sample


def test_supervised_execution_uses_real_interpreter():
    result = supervisor.execute(CAPACITY, sample('capacity'))
    assert result['rows'][0]['status'] == 'OVERLOADED'


def test_invalid_input_is_rejected():
    with pytest.raises(ValueError):
        supervisor.execute(CAPACITY, {'work_centers': [{}]})


def test_worker_environment_excludes_credentials(tmp_path, monkeypatch):
    worker = tmp_path / 'inspect_environment.py'
    worker.write_text("import json,os,sys\nsys.stdin.read()\nprint(json.dumps({'ok':True,'result':{'has_secret': 'OPENAI_API_KEY' in os.environ}}))\n")
    monkeypatch.setattr(supervisor, 'WORKER', worker)
    monkeypatch.setenv('OPENAI_API_KEY', 'do-not-inherit')
    assert supervisor.execute(CAPACITY, {}) == {'has_secret': False}


def test_parent_terminates_worker_at_deadline(tmp_path, monkeypatch):
    worker = tmp_path / 'slow.py'
    worker.write_text('import time\ntime.sleep(30)\n')
    monkeypatch.setattr(supervisor, 'WORKER', worker)
    monkeypatch.setattr(supervisor, 'WALL_SECONDS', .2)
    start = time.monotonic()
    with pytest.raises(ValueError, match='wall-clock'):
        supervisor.execute(CAPACITY, {})
    assert time.monotonic() - start < 3


def test_invalid_worker_output_fails_closed(tmp_path, monkeypatch):
    worker = tmp_path / 'bad.py'
    worker.write_text("print('not json')\n")
    monkeypatch.setattr(supervisor, 'WORKER', worker)
    with pytest.raises(ValueError, match='invalid JSON'):
        supervisor.execute(CAPACITY, {})


def test_workflow_cancel_remains_responsive_during_qa(monkeypatch):
    import threading
    from fastapi.testclient import TestClient
    import backend.main as main

    started = threading.Event()
    release = threading.Event()
    original = main.run_suite

    def delayed_suite(program, suite):
        started.set()
        release.wait(3)
        return original(program, suite)

    monkeypatch.setattr(main, 'run_suite', delayed_suite)
    try:
        with TestClient(main.app) as client:
            run_id = client.post('/api/runs', json={
                'problem': 'Calculate capacity for work centers', 'mode': 'replay'
            }).json()['id']
            assert started.wait(5)
            response = client.post(f'/api/runs/{run_id}/cancel')
            assert response.status_code == 200
            assert response.json()['status'] == 'CANCELLED'
    finally:
        release.set()


def test_cancel_group_kills_reaps_and_prevents_queued_workers(tmp_path, monkeypatch):
    import contextvars
    import os
    import threading
    from concurrent.futures import ThreadPoolExecutor

    worker = tmp_path / 'hang.py'
    pid_file = tmp_path / 'pids'
    worker.write_text(f"import os,time\nwith open({str(pid_file)!r},'a') as f: f.write(str(os.getpid())+'\\n')\ntime.sleep(30)\n")
    monkeypatch.setattr(supervisor, 'WORKER', worker)
    def run():
        with pytest.raises(ValueError, match='cancelled'):
            supervisor.execute(CAPACITY, {})
    with supervisor.execution_group('cancellation-test'):
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = [pool.submit(contextvars.copy_context().run, run) for _ in range(3)]
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if pid_file.exists() and len(pid_file.read_text().splitlines()) == 2:
                    break
                time.sleep(.02)
            pids = [int(p) for p in pid_file.read_text().splitlines()]
            assert len(pids) == 2
            outcome = supervisor.cancel_group('cancellation-test')
            assert outcome == {'found': True, 'terminated': 2, 'reaped': True}
            for future in futures:
                future.result(timeout=3)
            assert len(pid_file.read_text().splitlines()) == 2
            for pid in pids:
                with pytest.raises(ProcessLookupError):
                    os.kill(pid, 0)
            evidence = supervisor.group_evidence('cancellation-test')
            assert sorted(e['termination_reason'] for e in evidence) == ['cancelled', 'cancelled', 'cancelled_while_queued']
            assert all(e['isolation_profile'] == 'restricted_local_worker' for e in evidence)
    supervisor.forget_group('cancellation-test')


def test_worker_crash_fails_closed_and_records_evidence(tmp_path, monkeypatch):
    worker = tmp_path / 'crash.py'
    worker.write_text('import os\nos._exit(17)\n')
    monkeypatch.setattr(supervisor, 'WORKER', worker)
    with supervisor.execution_group('crash-test'):
        with pytest.raises(ValueError, match='Worker process failed'):
            supervisor.execute(CAPACITY, {})
        evidence = supervisor.group_evidence('crash-test')
        assert evidence[0]['exit_status'] == 17
        assert evidence[0]['termination_reason'] == 'worker_failed'
        assert evidence[0]['runtime_hash']
    supervisor.forget_group('crash-test')


def test_oversized_input_rejected_before_start(monkeypatch):
    def never_start(*args, **kwargs):
        raise AssertionError('Worker must not start')
    monkeypatch.setattr(supervisor.subprocess, 'Popen', never_start)
    with pytest.raises(ValueError, match='Input exceeds'):
        supervisor.execute(CAPACITY, {'padding': 'x' * 2_000_001})


def test_supplier_join_expansion_rejected_before_allocation():
    from backend.fixtures import SUPPLIER
    requirements = [{'requirement_id': str(i), 'work_order_id':'w', 'part_id':'p',
                     'part_description':'p', 'required_quantity':1, 'required_date':'2027-01-01',
                     'plant':'A', 'priority':'high'} for i in range(1001)]
    commitments = [{'commitment_id':str(i), 'purchase_order_id':'o', 'supplier_id':'s',
                    'supplier_name':'s', 'part_id':'p', 'committed_quantity':1,
                    'committed_delivery_date':'2027-01-01', 'commitment_status':'open', 'plant':'A'}
                   for i in range(1000)]
    with pytest.raises(ValueError, match='Join iteration limit exceeded'):
        supervisor.execute(SUPPLIER, {'as_of_date':'2027-01-01', 'requirements':requirements, 'commitments':commitments})


def test_pipeline_rejects_output_expansion_during_construction():
    pipeline = {'kind': 'pipeline', 'rules': {'base': CAPACITY,
        'outputs': {f'copy_{i}': {'concat': [{'field': 'work_center'}, {'literal': 'x'}]} for i in range(20)}}}
    data = {'work_centers': [{'id': str(i), 'work_center': 'x' * 300,
                              'available_hours': 1, 'planned_hours': 1} for i in range(1000)]}
    with pytest.raises(ValueError, match='Output limit exceeded'):
        supervisor.execute(pipeline, data)


def test_worker_output_file_is_kernel_bounded_before_exit(tmp_path, monkeypatch):
    pytest.importorskip('resource')
    import resource
    if not hasattr(resource, 'RLIMIT_FSIZE'):
        pytest.skip('OS file size resource limit unavailable')
    worker = tmp_path / 'spam.py'
    worker.write_text("import sys\nwhile True:\n sys.stdout.write('x'*4096); sys.stdout.flush()\n")
    monkeypatch.setattr(supervisor, 'WORKER', worker)
    monkeypatch.setattr(supervisor, 'MAX_RESPONSE', 32768)
    with supervisor.execution_group('output-limit-test'):
        with pytest.raises(ValueError, match='Worker process failed'):
            supervisor.execute(CAPACITY, {})
        evidence = supervisor.group_evidence('output-limit-test')[0]
        assert evidence['output_bytes'] == 32768
        assert evidence['termination_reason'] == 'worker_failed'
    supervisor.forget_group('output-limit-test')


def test_real_worker_reports_effective_file_size_limit():
    with supervisor.execution_group('limit-evidence-test'):
        supervisor.execute(CAPACITY, sample('capacity'))
        limits = supervisor.group_evidence('limit-evidence-test')[0]['effective_limits']
        if supervisor._file_limit() is not None:
            assert limits['worker_file_size_bytes'] == supervisor._file_limit()
    supervisor.forget_group('limit-evidence-test')


def test_operation_budget_covers_all_families_and_pipeline():
    from backend.fixtures import PROGRAMS
    from backend.limits import operation_budget
    from backend.runtime import execute
    for kind, program in PROGRAMS.items():
        with operation_budget(limit=1) as budget:
            with pytest.raises(ValueError, match='Operation limit exceeded'):
                execute(program, sample(kind))
            assert budget.count == 2
    pipeline = {'kind':'pipeline', 'rules': {'base': CAPACITY, 'outputs': {
        'score': {'add': [{'field':'planned_hours'}, {'literal':1}]}}}}
    # The same budget covers base execution and expression evaluation.
    with operation_budget(limit=10) as budget:
        with pytest.raises(ValueError, match='Operation limit exceeded'):
            execute(pipeline, sample('capacity'))
        assert budget.count == 11


def test_worker_enforces_and_reports_actual_operation_budget():
    from backend.fixtures import SUPPLIER
    from backend.limits import MAX_OPERATIONS
    requirements = [{'requirement_id': str(i), 'work_order_id':'w', 'part_id':'p',
                     'part_description':'p', 'required_quantity':1, 'required_date':'2027-01-01',
                     'plant':'A', 'priority':'high'} for i in range(1000)]
    commitments = [{'commitment_id':str(i), 'purchase_order_id':'o', 'supplier_id':'s',
                    'supplier_name':'s', 'part_id':'p', 'committed_quantity':0,
                    'committed_delivery_date':'2027-01-01', 'commitment_status':'open', 'plant':'A'}
                   for i in range(1000)]
    with supervisor.execution_group('operation-limit-test'):
        with pytest.raises(ValueError, match='Operation limit exceeded'):
            supervisor.execute(SUPPLIER, {'as_of_date':'2027-01-01', 'requirements':requirements, 'commitments':commitments})
        evidence = supervisor.group_evidence('operation-limit-test')[0]
        assert evidence['operation_count'] == MAX_OPERATIONS + 1
        assert evidence['effective_limits']['operations'] == MAX_OPERATIONS
    supervisor.forget_group('operation-limit-test')


def test_worker_reports_successful_operation_count():
    with supervisor.execution_group('operation-count-test'):
        supervisor.execute(CAPACITY, sample('capacity'))
        assert supervisor.group_evidence('operation-count-test')[0]['operation_count'] > 0
    supervisor.forget_group('operation-count-test')
