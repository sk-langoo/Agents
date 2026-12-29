import copy
import pytest
from backend.fixtures import CAPACITY, SUPPLIER, qa_fixture
from backend.mutation import MUTATIONS, reference_variant, run_mutations
from backend.qa import run_suite

@pytest.mark.parametrize('kind,program', [('supplier_reconciliation', SUPPLIER), ('capacity', CAPACITY)])
def test_designated_reference_defects_are_actually_detected(kind, program):
    suite = qa_fixture(kind)
    report = run_mutations(kind, program, suite)
    assert report['passed'], [(x['id'], x['status']) for x in report['mutations']]
    assert len(report['mutations']) == 4
    assert all(x['generated_qa_detections'] or x['trusted_baseline_detections'] for x in report['mutations'])
    assert 'not a candidate source mutation score' in report['scope']


def test_unrelated_execution_error_is_not_detection():
    from backend.mutation import _qa_detections
    control = {'tests': [{'test_id':'QA-001','status':'PASSED'}]}
    variant = {'tests': [{'test_id':'QA-001','status':'ERROR','assertions':[{'passed':False,'error':'process failed'}]}]}
    assert _qa_detections(control, variant) == []


def test_unsupported_family_is_not_claimed_as_passing():
    report = run_mutations('unknown', CAPACITY, qa_fixture('capacity'))
    assert report['status'] == 'NOT_APPLICABLE' and not report['passed']


def test_double_count_batches_independent_pools_without_losing_defect(monkeypatch):
    import backend.mutation as mutation
    from backend.fixtures import sample
    data = sample('supplier_reconciliation')
    first = data['requirements'][0]
    # Three requirements share one pool, while 29 independent pools can run
    # alongside them. The intentionally defective variant resets that pool.
    for i in range(2):
        row = copy.deepcopy(first)
        row['requirement_id'] = f'REPEATED-{i}'
        data['requirements'].append(row)
    original_execute = mutation.execute
    calls = []
    def counted(program, inputs):
        calls.append(len(inputs['requirements']))
        return original_execute(program, inputs)
    monkeypatch.setattr(mutation, 'execute', counted)
    result = mutation.reference_variant('supplier_reconciliation', 'double_count', SUPPLIER, data)
    assert len(calls) == 4  # validation plus three batches, not 33 workers
    repeated = [r for r in result['rows'] if r['requirement_id'].startswith('REPEATED-')]
    assert len(repeated) == 2 and all(r['on_time_quantity'] == 100 for r in repeated)


@pytest.mark.parametrize('kind', ['inventory', 'quality', 'purchase_order'])
def test_remaining_families_have_actual_reference_defect_detections(kind):
    from backend.fixtures import PROGRAMS
    report = run_mutations(kind, PROGRAMS[kind], qa_fixture(kind))
    assert report['passed'], [(x['id'], x['status']) for x in report['mutations']]
    assert len(report['mutations']) == 2
    assert all(item['generated_qa_detections'] or item['trusted_baseline_detections'] for item in report['mutations'])
    assert all(item['qa_outcomes'] and item['baseline_outcomes'] for item in report['mutations'])
