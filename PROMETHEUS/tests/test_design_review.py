import copy
import pytest
from backend.design_review import (design_bundle, requirements_findings, review_requirements,
                                   approve_requirements, architecture_findings, review_architecture,
                                   approve_architecture)
from backend.fixtures import PROGRAMS
from backend.qa import digest

PROBLEM = 'Reconcile supplier delivery commitments against production requirements'

@pytest.mark.parametrize('kind', list(PROGRAMS))
def test_design_approval_is_bound_to_problem_and_supported_category(kind):
    bundle = design_bundle(PROBLEM, kind, PROGRAMS[kind])
    assert bundle['requirements_approval']['requirements_hash'] == digest(bundle['requirements'])
    assert bundle['requirements_approval']['problem_hash'] == digest(PROBLEM)
    assert bundle['architecture_approval']['approved_requirements_hash'] == digest(bundle['requirements'])
    assert bundle['architecture_approval']['architecture_hash'] == digest(bundle['architecture'])
    assert bundle['requirements_review']['review_method'] == 'deterministic category review'

@pytest.mark.parametrize('key', ['target_user', 'workflow', 'functional_requirements', 'input_behavior',
                                  'output_behavior', 'acceptance_criteria', 'domain_invariants',
                                  'interaction_behavior', 'assumptions', 'unsupported_capabilities'])
def test_incomplete_requirements_are_blocked(key):
    b = design_bundle(PROBLEM, 'supplier_reconciliation', PROGRAMS['supplier_reconciliation'])
    req = copy.deepcopy(b['requirements']); req.pop(key)
    assert requirements_findings(req, PROBLEM)
    with pytest.raises(ValueError): approve_requirements(req, PROBLEM, review_requirements(req, PROBLEM))

def test_requirements_review_cannot_be_reused_after_change():
    b = design_bundle(PROBLEM, 'supplier_reconciliation', PROGRAMS['supplier_reconciliation'])
    req = copy.deepcopy(b['requirements']); req['workflow'] += ' and discuss results'
    with pytest.raises(ValueError): approve_requirements(req, PROBLEM, b['requirements_review'])
    assert requirements_findings(req, 'A different problem')

@pytest.mark.parametrize('key', ['input_schema', 'output_schema', 'business_rules', 'runtime_operation',
                                  'interactions', 'security_constraints', 'requirement_mapping'])
def test_incompatible_architecture_is_blocked(key):
    b = design_bundle(PROBLEM, 'supplier_reconciliation', PROGRAMS['supplier_reconciliation'])
    arch = copy.deepcopy(b['architecture']); arch.pop(key)
    req, approval, program = b['requirements'], b['requirements_approval'], PROGRAMS['supplier_reconciliation']
    assert architecture_findings(arch, req, approval, program)
    with pytest.raises(ValueError): approve_architecture(arch, req, approval, program, review_architecture(arch, req, approval, program))

def test_architecture_rejects_stale_approval_or_wrong_program():
    b = design_bundle(PROBLEM, 'supplier_reconciliation', PROGRAMS['supplier_reconciliation'])
    req = copy.deepcopy(b['requirements']); req['workflow'] += ' and discuss results'
    assert architecture_findings(b['architecture'], req, b['requirements_approval'], PROGRAMS['supplier_reconciliation'])
    assert architecture_findings(b['architecture'], b['requirements'], b['requirements_approval'], PROGRAMS['capacity'])
