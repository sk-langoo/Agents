"""Mandatory real-browser candidate interaction tests; no mocked browser results."""
import pytest
from backend.browser_validation import browser_evidence_matches, validate_browser
from backend.design_review import requirements_artifact
from backend.fixtures import PROGRAMS
from backend.qa import digest


@pytest.mark.parametrize('kind', ['supplier_reconciliation', 'capacity'])
def test_browser_candidate_interaction(kind):
    program = PROGRAMS[kind]
    requirements_hash = digest(requirements_artifact('Validate a fictional manufacturing workflow', kind))
    evidence = validate_browser(program, kind, requirements_hash)
    assert evidence.get('passed'), evidence.get('error', 'Browser interaction failed')
    assert browser_evidence_matches(evidence, program, kind, requirements_hash)
