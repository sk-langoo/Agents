import pytest
from backend.problem_review import replay_semantic_review, REVIEWS, SUPPLIER_IDS, CAPACITY_IDS

ACCEPTED = [
    ('Reconcile supplier delivery commitments against production requirements', 'supplier_reconciliation', SUPPLIER_IDS),
    ('Calculate machine capacity and flag overloaded work centers', 'capacity', CAPACITY_IDS),
]

@pytest.mark.parametrize('problem,kind,ids', ACCEPTED)
def test_two_flagships_have_exact_semantic_evidence(problem, kind, ids):
    review = replay_semantic_review(problem, kind, mode='replay', source='fixture', requirement_ids=ids)
    assert review['approved'] and not review['blocking_findings']
    assert len(review['problem_hash']) == len(review['review_hash']) == 64
    assert review['covered_requirement_ids'] == list(ids)
    assert review['constrained_scope']

@pytest.mark.parametrize('problem,kind,ids', ACCEPTED)
def test_changed_problem_wrong_mode_source_or_requirements_fail_closed(problem, kind, ids):
    for text, mode, source, reqs in [
        (problem + ' ', 'replay', 'fixture', ids), (problem, 'live', 'fixture', ids),
        (problem, 'replay', 'custom', ids), (problem, 'replay', 'fixture', ids[:-1]),
        (problem, 'replay', 'fixture', ()),
    ]:
        assert not replay_semantic_review(text, kind, mode=mode, source=source, requirement_ids=reqs)['approved']
    assert not replay_semantic_review(problem, 'other', mode='replay', source='fixture', requirement_ids=ids)['approved']

@pytest.mark.parametrize('problem,kind,ids', [
    ('Reconcile supplier commitments and automatically pay vendors by bank transfer', 'supplier_reconciliation', SUPPLIER_IDS),
    ('capacity planning with machine-learning forecasts for next year and publish a staff roster', 'capacity', CAPACITY_IDS),
])
def test_unsupported_extra_requirements_are_not_approved(problem, kind, ids):
    assert not replay_semantic_review(problem, kind, mode='replay', source='fixture', requirement_ids=ids)['approved']

@pytest.mark.parametrize('problem,kind', [(p,k) for (p,k),v in REVIEWS.items() if v['findings']])
def test_frontend_examples_are_reviewed_but_blocked_for_unmet_scope(problem, kind):
    ids = REVIEWS[(problem,kind)]['covered_requirement_ids']
    result = replay_semantic_review(problem, kind, mode='replay', source='fixture', requirement_ids=ids)
    assert not result['approved'] and result['blocking_findings'] and result['constrained_scope']


@pytest.mark.parametrize('problem,kind,count', [
    ('Prioritize inventory shortages for upcoming material requirements', 'inventory', 4),
    ('Summarize inspection quality defects by plant', 'quality', 4),
    ('Review overdue purchase order receipts', 'purchase_order', 5),
])
def test_other_frontend_fixtures_have_exact_scoped_reviews(problem, kind, count):
    ids = [f'REQ-{n:03}' for n in range(1, count + 1)]
    result = replay_semantic_review(problem, kind, mode='replay', source='fixture', requirement_ids=ids)
    assert result['approved'] and result['constrained_scope'] and result['covered_requirement_ids'] == ids
    assert not replay_semantic_review(problem + ' and update ERP', kind, mode='replay', source='fixture', requirement_ids=ids)['approved']


def test_unreviewed_payment_request_never_receives_requirements_approval():
    import time
    from fastapi.testclient import TestClient
    from backend.main import app
    problem = 'Reconcile supplier commitments and automatically pay vendors by bank transfer'
    with TestClient(app) as client:
        run_id = client.post('/api/runs', json={'problem': problem, 'mode': 'replay'}).json()['id']
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            run = client.get('/api/runs/'+run_id).json()
            if run['status'] != 'RUNNING': break
            time.sleep(.05)
        assert run['status'] == 'NEEDS_HUMAN_REVIEW'
        gate = next(g for g in run['gates']['gates'] if g['id'] == 'G02')
        assert not gate['passed']
        assert client.get('/api/runs/'+run_id+'/sample').status_code == 403


def test_changed_requirement_text_invalidates_problem_review(monkeypatch):
    import copy
    import backend.requirements as requirements
    from backend.problem_review import replay_semantic_review, SUPPLIER_IDS
    changed = copy.deepcopy(requirements.CATALOG)
    changed['supplier_reconciliation'][0] = ('REQ-ONTIME', 'Changed meaning')
    monkeypatch.setattr(requirements, 'CATALOG', changed)
    result = replay_semantic_review('Reconcile supplier delivery commitments against production requirements', 'supplier_reconciliation', mode='replay', source='fixture', requirement_ids=SUPPLIER_IDS)
    assert not result['approved']
    assert any('changed' in x for x in result['blocking_findings'])
