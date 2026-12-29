"""Release gates over persisted, version-bound evidence; missing evidence blocks."""
from .qa import digest, review_suite, runtime_fingerprint
from .runtime import validate_program
from .versions import version_intact
from .contracts import validate_manifest, validate_schemas
from .design_review import requirements_findings, review_requirements, architecture_findings, review_architecture
from .security_review import review as security_review
from .browser_validation import browser_evidence_matches
from .resource_review import diagnostic_hash, CHECKS
from .problem_review import replay_semantic_review
from .fixtures import PROGRAMS


def gate_report(run, events, versions=None):
    program = run.get('program')
    artifacts = [e for e in events if isinstance(e.get('artifact'), dict)]
    def artifact(agent, message):
        return next((e['artifact'] for e in reversed(artifacts) if e['agent'] == agent and e['message'] == message), None)
    design = artifact('Design Review', 'Reviewed prototype requirements and architecture') or {}
    problem_review = artifact('Design Review', 'Problem-specific replay scope review')
    suite = artifact('Quality Assurance', 'Frozen test design before engineering')
    qa_review = artifact('Quality Assurance', 'Independent test design review')
    mutation = artifact('Quality Assurance', 'Reference defect sensitivity assessment')
    security = artifact('Security and Governance', 'Independent deterministic security review')
    m = artifact('Orchestrator', 'Validated application manifest')
    latest = versions[-1] if versions else None
    qa = latest.get('report') if latest else None
    kind, problem = run.get('kind'), run.get('problem', '')
    req, rr, ra = (design.get(x) for x in ('requirements', 'requirements_review', 'requirements_approval'))
    arch, ar, aa = (design.get(x) for x in ('architecture', 'architecture_review', 'architecture_approval'))
    req_ok = req_approved = arch_ok = False
    try:
        expected_ids = [r['id'] for r in req['functional_requirements']]
        scope = replay_semantic_review(problem, kind, mode=run.get('mode'), source='fixture' if program == PROGRAMS.get(kind) else 'custom', requirement_ids=expected_ids)
        req_ok = bool(not requirements_findings(req, problem) and problem_review == scope and scope['approved'])
        req_approved = (req_ok and rr == review_requirements(req, problem) and
                        ra['requirements_hash'] == digest(req) and ra['problem_hash'] == digest(problem) and
                        ra['review_artifact_id'] == rr['review_artifact_id'] and
                        ra['decision'] == 'APPROVED_FOR_PROTOTYPING' and not ra['blocking_findings'])
        arch_ok = (req_approved and not architecture_findings(arch, req, ra, program) and
                   ar == review_architecture(arch, req, ra, program) and
                   aa['architecture_hash'] == digest(arch) and aa['approved_requirements_hash'] == digest(req) and
                   aa['review_artifact_id'] == ar['review_artifact_id'] and
                   aa['decision'] == 'APPROVED_FOR_IMPLEMENTATION' and not aa['blocking_findings'])
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    try:
        policy = bool(program and validate_program(program))
        manifest_ok = bool(policy and m and latest and validate_manifest(m, run['id'], kind, program, latest['version']))
        schema_ok = bool(manifest_ok and validate_schemas(kind, program))
    except Exception:
        policy = manifest_ok = schema_ok = False
    intact = bool(program and qa and suite and latest and version_intact(latest) and latest.get('baseline') is not None and
                  latest['source_hash'] == digest(program) and latest['suite_hash'] == digest(suite) and latest['report_hash'] == digest(qa))
    qa_valid = False
    try:
        expected = [r['id'] for r in req['functional_requirements']]
        recomputed = review_suite(suite, kind, expected, digest(req), digest(arch))
        qa_valid = bool(req_approved and arch_ok and qa_review == recomputed and recomputed['approved'])
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    functional = bool(intact and qa_valid and qa.get('passed') and qa.get('tests') and all(x.get('status') == 'PASSED' for x in qa['tests']))
    checks = (latest.get('baseline') or {}).get('checks', []) if latest else []
    baseline = bool(intact and checks and all(x.get('passed') is True for x in checks))
    mutation_ok = bool(mutation and mutation.get('status') == 'COMPLETED' and mutation.get('passed') is True and
                       mutation.get('artifact_hash') == digest(program) and mutation.get('suite_hash') == digest(suite) and
                       mutation.get('runtime_hash') == runtime_fingerprint() and mutation.get('mutations') and
                       all(x.get('detected') is True for x in mutation['mutations']))
    security_ok = False
    try:
        resource_security = artifact('Security and Governance', 'Worker resource diagnostics')
        current = security_review(problem, kind, program, m, latest['version'], digest(req), digest(arch), design, {'baseline':run.get('tests') or [],'resources':resource_security})
        security_ok = bool(security and current['passed'] and security['passed'] and
                           all(security[k] == current[k] for k in ('source_hash','manifest_hash','requirements_hash','architecture_hash','runtime_hash','profile','review_version','findings','semantic_review','deterministic_checks_executed','security_tests_hash')))
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    interaction = artifact('Quality Assurance', 'Browser interaction validation')
    interaction_ok = bool(req_approved and browser_evidence_matches(interaction, program, kind, digest(req)))
    resources = artifact('Security and Governance', 'Worker resource diagnostics')
    workers = artifact('Orchestrator', 'Supervised worker execution evidence') or {}
    actual = workers.get('executions', [])
    resources_ok = bool(resources and resources.get('passed') is True and resources.get('runtime_hash') == runtime_fingerprint() and
                        resources.get('diagnostic_hash') == diagnostic_hash() and resources.get('checks') == list(CHECKS) and
                        any(x.get('application_hash') == digest(program) and x.get('termination_reason') == 'completed' and
                            isinstance(x.get('operation_count'), int) and x['operation_count'] <= x.get('effective_limits', {}).get('operations', -1)
                            for x in actual))
    documentation = bool(manifest_ok and latest and suite and checks and security and design)
    rows = [
        ('G01','Opportunity qualification',kind in ('supplier_reconciliation','capacity','inventory','quality','purchase_order'),'Supported low-risk operation required.'),
        ('G02','Requirements completeness',req_ok,'Declared requirements require a matching problem-specific semantic review.'),
        ('G03','Requirements approval',req_approved,'Approval and independent review must match the submitted problem and requirements.'),
        ('G04','Architecture approval',arch_ok,'Architecture review must match the approved requirements and current source.'),
        ('G05','Application validity',bool(manifest_ok and schema_ok),'Manifest and schemas must match the executable source.'),
        ('G06','Runtime policy',policy,'Candidate must pass the restricted operation allowlist.'),
        ('G07','QA validity',qa_valid,'Frozen tests must pass independent structural review and cover declared criteria.'),
        ('G08','Functional correctness',functional,'The current source must pass the frozen suite.'),
        ('G09','Domain invariants',baseline,'Current source must pass the independently authored baseline.'),
        ('G10','Mutation effectiveness',mutation_ok,'Applicable reference defects must be detected by actual test assertions.'),
        ('G11','Independent security review',security_ok,'Current security review must match source, manifest, design and runtime.'),
        ('G12','Deterministic security policy',bool(policy and manifest_ok),'Restricted source and manifest must pass policy validation.'),
        ('G13','Artifact integrity',intact,'Current source, suite, baseline and runtime hashes must match.'),
        ('G14','Interaction readiness',interaction_ok,'Browser interaction evidence is missing or stale.'),
        ('G15','Runtime resource controls',resources_ok,'Current worker execution and independent resource diagnostics are required.'),
        ('G16','Release documentation',documentation,'Current manifest, requirements, tests and security evidence must be available.')]
    return {'gates':[{'id':i,'name':name,'passed':bool(passed),'evidence':detail} for i,name,passed,detail in rows],
            'approved':all(x[2] for x in rows),'source_hash':digest(program) if program else None}
