"""Deterministic, version-bound reviews of the constrained prototype design.

These checks cover declared scope, not unstated user needs. No live review is
claimed, and human discovery is still needed before production.
"""
from datetime import datetime, timezone
from copy import deepcopy
from .contracts import DATASETS, OUTPUTS, schemas
from .qa import digest
from .requirements import catalog
from .runtime import validate_program

INTERACTIONS = ['edit', 'execute', 'csv_export']
EXCLUSIONS = ['enterprise integration', 'system-of-record writes', 'autonomous actions', 'production deployment']
SECURITY = ['data-only allowlisted operations', 'supervised local worker', 'no production deployment']


def requirements_artifact(problem, kind):
    if not isinstance(problem, str) or not problem.strip() or len(problem) > 4000:
        raise ValueError('A business problem is required')
    reqs = catalog(kind)['requirements']
    return {'schema_version': 1, 'category': kind, 'business_problem': problem,
            'target_user': 'Operational planner reviewing exceptions',
            'workflow': 'Edit local sample data, execute analysis, review results and export CSV',
            'functional_requirements': reqs,
            'input_behavior': {'datasets': deepcopy(DATASETS[kind]), 'invalid_input': 'Reject invalid data with an explanatory error'},
            'output_behavior': {'fields': OUTPUTS[kind][:]},
            'acceptance_criteria': [{'requirement_id': r['id'], 'criterion': r['description']} for r in reqs],
            'domain_invariants': [r['description'] for r in reqs], 'interaction_behavior': INTERACTIONS[:],
            'assumptions': ['The curated category criteria define prototype scope; unstated needs require human discovery.',
                            'Inputs are local, manually supplied data; results are decision support only.'],
            'unsupported_capabilities': EXCLUSIONS[:]}


def requirements_findings(artifact, problem):
    if not isinstance(artifact, dict): return ['Requirements artifact must be an object']
    kind = artifact.get('category')
    if kind not in DATASETS: return ['Unsupported requirements category']
    findings = []
    if not isinstance(problem, str) or not problem.strip() or artifact.get('business_problem') != problem:
        findings.append('Business problem does not match the submitted problem')
    for key in ('target_user', 'workflow'):
        if not isinstance(artifact.get(key), str) or not artifact[key].strip(): findings.append('Missing ' + key)
    required = catalog(kind)['requirements']
    reqs = artifact.get('functional_requirements')
    if not isinstance(reqs, list) or any(r not in reqs for r in required): findings.append('Mandatory functional requirements missing or changed')
    if artifact.get('input_behavior') != {'datasets': deepcopy(DATASETS[kind]), 'invalid_input': 'Reject invalid data with an explanatory error'}:
        findings.append('Input or invalid input behavior missing or incompatible')
    if artifact.get('output_behavior') != {'fields': OUTPUTS[kind]}: findings.append('Output behavior missing or incompatible')
    expected = [{'requirement_id': r['id'], 'criterion': r['description']} for r in required]
    criteria = artifact.get('acceptance_criteria')
    if not isinstance(criteria, list) or any(c not in criteria for c in expected): findings.append('Mandatory acceptance criteria missing or changed')
    invariants = artifact.get('domain_invariants')
    if not isinstance(invariants, list) or any(r['description'] not in invariants for r in required): findings.append('Domain invariants missing or changed')
    if artifact.get('interaction_behavior') != INTERACTIONS: findings.append('Required interaction behavior missing or incompatible')
    assumptions = artifact.get('assumptions')
    if not isinstance(assumptions, list) or not assumptions or any(not isinstance(x, str) or not x.strip() for x in assumptions):
        findings.append('Material assumptions missing')
    exclusions = artifact.get('unsupported_capabilities')
    if not isinstance(exclusions, list) or any(x not in exclusions for x in EXCLUSIONS): findings.append('Unsupported capabilities not excluded')
    return findings


def review_requirements(artifact, problem):
    review = {'reviewer_role': 'independent requirements reviewer', 'review_method': 'deterministic category review',
              'artifact_hash': digest(artifact), 'problem_hash': digest(problem), 'blocking_findings': requirements_findings(artifact, problem),
              'limitations': ['Checks declared prototype scope only; does not establish semantic coverage of unstated user needs.']}
    return {**review, 'review_artifact_id': digest(review)}


def approve_requirements(artifact, problem, review):
    findings = requirements_findings(artifact, problem)
    if review != review_requirements(artifact, problem): findings.append('Requirements review is missing, stale or inconsistent')
    if findings: raise ValueError('Requirements approval blocked: ' + '; '.join(findings))
    return {'requirements_artifact_id': digest(artifact), 'requirements_hash': digest(artifact), 'problem_hash': digest(problem),
            'review_artifact_id': review['review_artifact_id'], 'completeness_passed': True, 'blocking_findings': [],
            'decision': 'APPROVED_FOR_PROTOTYPING', 'approval_type': 'AUTONOMOUS_SANDBOX_REVIEW',
            'approved_at': datetime.now(timezone.utc).isoformat()}


def architecture_artifact(requirements, approval):
    kind = requirements['category']; ins, outs = schemas(kind)
    return {'schema_version': 1, 'category': kind, 'approved_requirements_hash': approval['requirements_hash'],
            'input_schema': ins, 'output_schema': outs,
            'business_rules': [r['description'] for r in requirements['functional_requirements']],
            'runtime_operation': kind, 'interactions': INTERACTIONS[:], 'security_constraints': SECURITY[:],
            'requirement_mapping': {r['id']: {'operation': kind, 'acceptance_criterion': r['description']} for r in requirements['functional_requirements']}}


def architecture_findings(architecture, requirements, approval, program):
    if not all(isinstance(x, dict) for x in (architecture, requirements, approval)):
        return ['Architecture, requirements and approval are required']
    kind = requirements.get('category')
    if kind not in DATASETS: return ['Unsupported architecture category']
    findings = []
    if approval.get('decision') != 'APPROVED_FOR_PROTOTYPING' or approval.get('requirements_hash') != digest(requirements):
        findings.append('Approved requirements are missing or stale')
    if architecture.get('approved_requirements_hash') != digest(requirements) or architecture.get('category') != kind:
        findings.append('Architecture references different requirements')
    ins, outs = schemas(kind)
    if architecture.get('input_schema') != ins: findings.append('Input schema is incompatible')
    if architecture.get('output_schema') != outs: findings.append('Output schema is incompatible')
    reqs = requirements.get('functional_requirements', [])
    if not isinstance(reqs, list): return findings + ['Functional requirements missing']
    rules = architecture.get('business_rules')
    if not isinstance(rules, list) or any(r.get('description') not in rules for r in reqs if isinstance(r, dict)):
        findings.append('Business rules incomplete')
    expected = {r['id']: {'operation': kind, 'acceptance_criterion': r['description']} for r in reqs if isinstance(r, dict) and 'id' in r and 'description' in r}
    if architecture.get('requirement_mapping') != expected or not expected: findings.append('Requirement-to-architecture mapping incomplete')
    if architecture.get('runtime_operation') != kind: findings.append('Unsupported runtime operation')
    if architecture.get('interactions') != INTERACTIONS: findings.append('Required interactions missing')
    if architecture.get('security_constraints') != SECURITY: findings.append('Security constraints incomplete')
    try:
        validate_program(program)
        actual = program['rules']['base']['kind'] if program['kind'] == 'pipeline' else program['kind']
        if actual != kind: findings.append('Program is incompatible with architecture')
    except (ValueError, KeyError, TypeError): findings.append('Program is not supported by the restricted runtime')
    return findings


def review_architecture(architecture, requirements, approval, program):
    review = {'reviewer_role': 'independent architecture reviewer', 'review_method': 'deterministic compatibility review',
              'artifact_hash': digest(architecture), 'requirements_hash': digest(requirements), 'program_hash': digest(program),
              'blocking_findings': architecture_findings(architecture, requirements, approval, program)}
    return {**review, 'review_artifact_id': digest(review)}


def approve_architecture(architecture, requirements, approval, program, review):
    findings = architecture_findings(architecture, requirements, approval, program)
    if review != review_architecture(architecture, requirements, approval, program): findings.append('Architecture review is missing, stale or inconsistent')
    if findings: raise ValueError('Architecture approval blocked: ' + '; '.join(findings))
    return {'architecture_artifact_id': digest(architecture), 'architecture_hash': digest(architecture),
            'approved_requirements_hash': digest(requirements), 'review_artifact_id': review['review_artifact_id'],
            'compatibility_passed': True, 'blocking_findings': [], 'decision': 'APPROVED_FOR_IMPLEMENTATION',
            'approved_at': datetime.now(timezone.utc).isoformat()}


def design_bundle(problem, kind, program):
    """Return the six artifacts; caller must persist and pass them downstream."""
    req = requirements_artifact(problem, kind)
    req_review = review_requirements(req, problem)
    req_approval = approve_requirements(req, problem, req_review)
    arch = architecture_artifact(req, req_approval)
    arch_review = review_architecture(arch, req, req_approval, program)
    arch_approval = approve_architecture(arch, req, req_approval, program, arch_review)
    return {'requirements': req, 'requirements_review': req_review, 'requirements_approval': req_approval,
            'architecture': arch, 'architecture_review': arch_review, 'architecture_approval': arch_approval}
