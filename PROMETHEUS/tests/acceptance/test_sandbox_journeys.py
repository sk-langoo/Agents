"""Require both replay workflows to earn authorization."""
import copy
import time

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.mark.parametrize('problem,change', [
    ('Reconcile supplier delivery commitments against production requirements', 'supplier'),
    ('Calculate machine capacity and flag overloaded work centers', 'capacity'),
])
def test_flagship_sandbox_journey(problem, change):
    with TestClient(app) as client:
        opportunity = client.post('/api/opportunities', json={'title': problem, 'annual_value': 0}).json()['id']
        run_id = client.post('/api/runs', json={'problem': problem, 'mode': 'replay'}).json()['id']
        assert client.post(f'/api/runs/{run_id}/opportunity', json={'opportunity_id': opportunity}).status_code == 200
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            run = client.get(f'/api/runs/{run_id}').json()
            if run['status'] != 'RUNNING':
                break
            time.sleep(.05)
        assert run['status'] == 'APPROVED_FOR_SANDBOX'
        assert len(run['gates']['gates']) == 16
        assert run['gates']['approved']
        assert all(g['passed'] for g in run['gates']['gates'])
        assert run['versions']
        sample_response = client.get(f'/api/runs/{run_id}/sample')
        assert sample_response.status_code == 200
        data = sample_response.json()
        before = client.post(f'/api/runs/{run_id}/execute', json={'data': data})
        assert before.status_code == 200
        modified = copy.deepcopy(data)
        if change == 'supplier':
            modified['requirements'][0]['required_quantity'] += 100
        else:
            modified['workloads'][0]['planned_hours'] += 100
        after = client.post(f'/api/runs/{run_id}/execute', json={'data': modified})
        assert after.status_code == 200
        assert before.json()['rows'] != after.json()['rows']
        for kind in ('source', 'dossier', 'tests', 'release'):
            assert client.get(f'/api/runs/{run_id}/export/{kind}').status_code == 200
