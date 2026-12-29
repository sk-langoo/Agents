"""Independent, deterministic security review for the restricted local profile.

This is an automated prototype review, not a human or third-party assessment.
"""
from pathlib import Path
import time

from .contracts import validate_manifest
from .qa import digest, runtime_fingerprint
from .runtime import validate_program

REVIEW_VERSION = 'local-security-review-v1'
PROFILE = 'restricted-local-worker'
PROHIBITED = ('machinery', 'plc', 'industrial control', 'safety-critical',
              'financial transaction', 'surveillance', 'credentials', 'secret',
              'system of record', 'production deployment')


# Authored independently against these exact replay artifacts.  These hashes are
# intentionally literals: changing a fixture cannot silently approve new source.
# The source is a closed data-only program, not an executable Python file.
SEMANTIC_REVIEW_VERSION = 'fixture-semantic-review-v1'
_REVIEWED = {
    'supplier_reconciliation': {
        'source_hash': '2dc4d9e774b4d94f1ce641f62e3d5ed4ba624f0400a6069fd198c30ed826bdc0',
        'business_misuse': 'Recommendations are advisory; do not place orders or contact suppliers. Preserve plant boundaries and exclude cancelled supply.',
        'data_handling': 'Supplier identifiers and delivery records may be sensitive; use synthetic data for the local demonstration.',
    },
    'capacity': {
        'source_hash': '92045251cc4257ad88e5a0898f08b2f29b06267dea202a6d0f18b2871c67afff',
        'business_misuse': 'Overload is flagged for schedule review; zero or missing capacity is not an instruction to operate equipment. Do not control machinery.',
        'data_handling': 'Workload and plant data can be sensitive; use synthetic data for the local demonstration.',
    },
    'inventory': {
        'source_hash': '02a81d71837d1990a9a106adbfbf552b4d21f1c70dd44e32c7291bd73bb04708',
        'business_misuse': 'Treat shortages as advisory; respect reserved stock and plant boundaries. Do not update inventory or initiate procurement.',
        'data_handling': 'Inventory and plant data can be sensitive; use synthetic data for the local demonstration.',
    },
    'quality': {
        'source_hash': '113d93d88a8ba8254f12b92c7d92d27d024881fb523538925fa670a626ea40bc',
        'business_misuse': 'Inspection results prompt investigation only. Do not release material, bypass inspection, or make safety decisions automatically.',
        'data_handling': 'Inspection records may be sensitive; use synthetic data for the local demonstration.',
    },
    'purchase_order': {
        'source_hash': '959a87bd047aac600ff9c09afbd5506fa63a6edb7a607693da0a24ba52928c9b',
        'business_misuse': 'Exclude cancelled lines and future receipts; flag over-receipts. Do not create or change orders or send messages.',
        'data_handling': 'Purchase orders and supplier identifiers may be sensitive; use synthetic data for the local demonstration.',
    },
}


def semantic_review(kind, program):
    """Return a precomputed source-bound fixture review, or None for unknown source."""
    entry = _REVIEWED.get(kind)
    source_hash = digest(program)
    if entry is None or source_hash != entry['source_hash']:
        return None
    review = {
        'review_version': SEMANTIC_REVIEW_VERSION,
        'review_origin': 'PRECOMPUTED_REPLAY_FIXTURE',
        'source_hash': source_hash,
        'kind': kind,
        'profile': PROFILE,
        'assessments': {
            'unsupported_capabilities': 'The reviewed JSON selects a fixed interpreter family and contains no network, filesystem, shell, arbitrary code, or enterprise write operation.',
            'unauthorized_access': 'The local API has no user authentication; only use a trusted local environment, not a shared or exposed service.',
            'credential_exposure': 'The supervisor constructs a minimal worker environment rather than forwarding backend credentials; do not enter credentials as application data.',
            'unsafe_data_handling': entry['data_handling'],
            'unsafe_ui_content': 'Application data is untrusted; use the escaped React rendering path and avoid executable markup or spreadsheet formula execution.',
            'resource_consumption': 'Use the supervised interpreter and current bounded execution controls; do not treat them as a complete denial-of-service guarantee.',
            'operational_misuse': entry['business_misuse'],
            'runtime_limitations': 'The worker has host-user privileges and no operating-system filesystem or network isolation.',
            'production_readiness': 'This replay review is for synthetic-data local prototypes only; no human or third-party security sign-off or production approval is implied.',
        },
        'decision': 'ACCEPTABLE_FOR_RESTRICTED_LOCAL_PROTOTYPE',
    }
    return {**review, 'artifact_hash': digest(review)}


def review(problem, kind, program, manifest, version, requirements_hash, architecture_hash, design=None, security_tests=None):
    """Review the actual source and manifest, never just an engineering description."""
    findings = []
    semantic = semantic_review(kind, program)

    def finding(severity, evidence, affected, blocking):
        findings.append({'severity': severity, 'evidence': evidence, 'affected_artifact': affected,
                         'blocking': blocking, 'resolution_status': 'OPEN'})

    if semantic is None:
        finding('HIGH', 'No precomputed semantic review matches the exact source and application family; a fresh semantic review is required.', 'source', True)
    try:
        validate_program(program)
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        finding('CRITICAL', 'Restricted program policy rejected candidate: ' + str(exc)[:300], 'source', True)
    try:
        if not validate_manifest(manifest, manifest.get('application_id'), kind, program, version):
            finding('HIGH', 'Application manifest does not match the candidate.', 'manifest', True)
    except (ValueError, TypeError, KeyError, AttributeError):
        finding('HIGH', 'Application manifest is missing or invalid.', 'manifest', True)
    if any(term in problem.lower() for term in PROHIBITED):
        finding('CRITICAL', 'Problem requests a capability outside the prototype policy.', 'problem', True)
    try:
        from .design_review import requirements_findings, architecture_findings
        req, arch, approval = design['requirements'], design['architecture'], design['requirements_approval']
        if (digest(req) != requirements_hash or digest(arch) != architecture_hash or
            requirements_findings(req, problem) or architecture_findings(arch, req, approval, program)):
            raise ValueError('Design is incomplete, incompatible or stale')
    except (ValueError, TypeError, KeyError, AttributeError):
        finding('HIGH', 'Current requirements and architecture cannot be independently checked.', 'build contract', True)
    if (not isinstance(security_tests, dict) or not (security_tests.get('resources') or {}).get('passed') or
        not security_tests.get('baseline') or not all(x.get('passed') is True for x in security_tests['baseline'])):
        finding('HIGH', 'Current baseline and resource security test evidence is missing or failed.', 'security tests', True)
    renderer = (Path(__file__).resolve().parent.parent / 'frontend/src/main.jsx').read_text()
    if 'dangerouslySetInnerHTML' in renderer or 'eval(' in renderer or 'new Function(' in renderer:
        finding('HIGH', 'Renderer contains an unsafe dynamic content primitive.', 'renderer', True)
    finding('MEDIUM', 'Worker has host user privileges; OS filesystem and network isolation are not provided.', 'runtime profile', False)
    finding('MEDIUM', 'Synthetic or explicitly approved demonstration data only; human review is required for production.', 'data and operation', False)
    return {'review_version': REVIEW_VERSION, 'review_type': 'PRECOMPUTED_SEMANTIC_REVIEW_AND_FRESH_DETERMINISTIC_CHECKS',
            'semantic_review': semantic, 'deterministic_checks_executed': True,
            'source_hash': digest(program), 'manifest_hash': digest(manifest),
            'requirements_hash': requirements_hash, 'architecture_hash': architecture_hash,
            'security_tests_hash': digest(security_tests) if security_tests is not None else None,
            'runtime_hash': runtime_fingerprint(), 'profile': PROFILE,
            'findings': findings, 'passed': not any(f['blocking'] for f in findings),
            'reviewed_at': time.time(), 'limitations': ['No human or third-party security sign-off',
             'No operating-system filesystem or network sandbox',
             'Precomputed semantic findings are limited to the exact reviewed fixture; checks do not infer unstated requirements']}
