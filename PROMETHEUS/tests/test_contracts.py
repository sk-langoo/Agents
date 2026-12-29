import pytest
from backend.contracts import manifest,validate_manifest,validate_schemas
from backend.fixtures import PROGRAMS

@pytest.mark.parametrize('kind',list(PROGRAMS))
def test_five_family_contracts(kind):
    p=PROGRAMS[kind];m=manifest('run',kind,p)
    assert validate_manifest(m,'run',kind,p)
    assert validate_schemas(kind,p)['schema_checked']
    m['source_hash']='stale';assert not validate_manifest(m,'run',kind,p)

def test_wrong_operation_cannot_claim_category():
    with pytest.raises(ValueError):manifest('run','quality',PROGRAMS['capacity'])

@pytest.mark.parametrize('kind',list(PROGRAMS))
def test_curated_requirement_ids_match_independent_qa_target(kind):
    from backend.fixtures import qa_fixture
    from backend.requirements import catalog
    assert set(qa_fixture(kind)['requirements'])=={r['id'] for r in catalog(kind)['requirements']}
    assert all(r['description'] and r['critical'] for r in catalog(kind)['requirements'])

def test_schema_rejects_invalid_input_and_status():
    from backend.contracts import schemas
    from backend.fixtures import sample
    from jsonschema import Draft202012Validator,FormatChecker,ValidationError
    from backend.runtime import execute
    ins,outs=schemas('supplier_reconciliation');data=sample('supplier_reconciliation')
    data['requirements'][0]['required_date']='invalid'
    with pytest.raises(ValidationError):Draft202012Validator(ins,format_checker=FormatChecker()).validate(data)
    data=sample('supplier_reconciliation');result=execute(PROGRAMS['supplier_reconciliation'],data);result['rows'][0]['status']='UNSUPPORTED'
    with pytest.raises(ValidationError):Draft202012Validator(outs).validate(result)
