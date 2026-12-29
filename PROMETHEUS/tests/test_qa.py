import copy
import pytest
from backend.qa import validate_suite,run_suite
from backend.fixtures import CAPACITY,sample

@pytest.fixture
def suite():return {'requirements':['REQ-001'],'cases':[{'test_id':'QA-001','name':'Detect overload','requirement_ids':['REQ-001'],'inputs':sample('capacity'),'assertions':[{'operator':'equals','path':'/rows/0/status','expected':'OVERLOADED'},{'operator':'equals','path':'/rows/0/utilization_percent','expected':120}]}]}
def test_actual_assertions_and_hashes(suite):
    r=run_suite(CAPACITY,suite);assert r['passed'] and len(r['source_hash'])==64 and r['tests'][0]['assertions'][0]['actual']=='OVERLOADED'
def test_failure_reports_actual(suite):
    suite['cases'][0]['assertions'][0]['expected']='ON_TRACK';r=run_suite(CAPACITY,suite);assert not r['passed'] and r['tests'][0]['assertions'][0]['actual']=='OVERLOADED'
def test_reject_uncovered(suite):
    suite['requirements'].append('REQ-002')
    with pytest.raises(ValueError):validate_suite(suite)
def test_reject_unknown_requirement(suite):
    suite['cases'][0]['requirement_ids']=['REQ-999']
    with pytest.raises(ValueError):validate_suite(suite)
def test_reject_duplicate(suite):
    suite['cases'].append(copy.deepcopy(suite['cases'][0]))
    with pytest.raises(ValueError):validate_suite(suite)
def test_reject_executable_operator(suite):
    suite['cases'][0]['assertions'][0]['operator']='eval'
    with pytest.raises(ValueError):validate_suite(suite)

def test_expected_invalid_input_is_tested(suite):
    suite['cases'][0]['inputs']['capacities'][0]['available_hours']=-1
    suite['cases'][0]['assertions']=[];suite['cases'][0]['expected_error']='available_hours'
    assert run_suite(CAPACITY,suite)['passed']

def test_unexpected_success_does_not_pass(suite):
    suite['cases'][0]['assertions']=[];suite['cases'][0]['expected_error']='available_hours'
    assert not run_suite(CAPACITY,suite)['passed']

def test_cannot_remove_approved_requirement(suite):
    with pytest.raises(ValueError):validate_suite(suite,['REQ-001','REQ-002'])

def test_reject_duplicate_functional_test(suite):
    duplicate=copy.deepcopy(suite['cases'][0]);duplicate['test_id']='QA-002';suite['cases'].append(duplicate)
    with pytest.raises(ValueError):validate_suite(suite)

def test_reject_lookalike_path(suite):
    suite['cases'][0]['assertions'][0]['path']='/rowsExtra'
    with pytest.raises(ValueError):validate_suite(suite)

def test_reject_schema_invalid_input_and_unknown_output(suite):
    suite['cases'][0]['inputs']['capacities'][0].pop('plant')
    with pytest.raises(ValueError,match='input'):validate_suite(suite,['REQ-001'],'capacity')
    suite['cases'][0]['inputs']=sample('capacity')
    suite['cases'][0]['assertions'][0]['path']='/rows/0/imaginary'
    with pytest.raises(ValueError,match='undeclared'):validate_suite(suite,['REQ-001'],'capacity')

def test_independent_review_rejects_vacuous_coverage():
    from backend.fixtures import qa_fixture
    from backend.qa import review_suite
    value=qa_fixture('capacity')
    result=review_suite(value,'capacity',value['requirements'],'a'*64,'b'*64)
    assert result['approved'], result['findings']
    value['cases'][0]['assertions']=[{'operator':'field_exists','path':'/rows/0/status'}]
    result=review_suite(value,'capacity',value['requirements'],'a'*64,'b'*64)
    assert not result['approved'] and any('vacuous' in x for x in result['findings'])


def test_independent_review_requires_artifact_binding():
    from backend.fixtures import qa_fixture
    from backend.qa import review_suite
    value=qa_fixture('capacity')
    assert not review_suite(value,'capacity',value['requirements'],'','b'*64)['approved']
