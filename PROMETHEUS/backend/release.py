"""Persist internal release certificates only after current gates pass."""
import json
import time
from .qa import digest, runtime_fingerprint

class ReleaseError(ValueError): pass


def init_releases(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS sandbox_certificates(
        id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, payload_json TEXT NOT NULL,
        payload_hash TEXT NOT NULL, created REAL NOT NULL);
        CREATE TRIGGER IF NOT EXISTS certificates_no_update BEFORE UPDATE ON sandbox_certificates
        BEGIN SELECT RAISE(ABORT,'sandbox certificates are immutable'); END;
        CREATE TRIGGER IF NOT EXISTS certificates_no_delete BEFORE DELETE ON sandbox_certificates
        BEGIN SELECT RAISE(ABORT,'sandbox certificates are immutable'); END;''')


def _artifact(events, agent, message):
    return next((e['artifact'] for e in reversed(events) if e.get('agent') == agent and e.get('message') == message and isinstance(e.get('artifact'), dict)), None)


def certificate_payload(run, events, versions):
    from .gates import gate_report
    report = gate_report(run, events, versions)
    if not report['approved']:
        raise ReleaseError('Mandatory release gates have not passed')
    if not versions:
        raise ReleaseError('Application version is missing')
    version = versions[-1]
    design = _artifact(events, 'Design Review', 'Reviewed prototype requirements and architecture')
    security = _artifact(events, 'Security and Governance', 'Independent deterministic security review')
    mutation = _artifact(events, 'Quality Assurance', 'Reference defect sensitivity assessment')
    browser = _artifact(events, 'Quality Assurance', 'Browser interaction validation')
    worker = _artifact(events, 'Orchestrator', 'Supervised worker execution evidence')
    resources = _artifact(events, 'Security and Governance', 'Worker resource diagnostics')
    if not all((design, security, mutation, browser, worker, resources)):
        raise ReleaseError('Required release evidence is missing')
    return {'application_id': run['id'], 'application_version': version['version'],
            'source_hash': version['source_hash'], 'suite_hash': version['suite_hash'],
            'report_hash': version['report_hash'], 'baseline_hash': version['baseline_hash'],
            'requirements_hash': digest(design['requirements']), 'architecture_hash': digest(design['architecture']),
            'security_hash': digest(security), 'mutation_hash': digest(mutation), 'interaction_hash': digest(browser),
            'worker_evidence_hash': digest(worker), 'resource_diagnostics_hash': digest(resources), 'renderer_hash': browser['renderer_hash'],
            'runtime_hash': runtime_fingerprint(), 'execution_profile': 'restricted-local-worker',
            'gate_outcomes': report['gates'], 'limitations': ['Internal prototype approval only',
              'Worker is not an operating-system filesystem or network sandbox', 'No production approval']}


def issue_certificate(c, run, events, versions):
    payload = certificate_payload(run, events, versions)
    now = time.time()
    payload['approved_at'] = now
    c.execute('INSERT INTO sandbox_certificates(run_id,payload_json,payload_hash,created) VALUES(?,?,?,?)',
              (run['id'], json.dumps(payload, sort_keys=True), digest(payload), now))
    return payload


def latest_certificate(c, run_id):
    row = c.execute('SELECT payload_json,payload_hash FROM sandbox_certificates WHERE run_id=? ORDER BY id DESC LIMIT 1', (run_id,)).fetchone()
    if not row: return None
    try:
        payload = json.loads(row['payload_json'])
        return payload if digest(payload) == row['payload_hash'] else None
    except (ValueError, TypeError, KeyError): return None


def certificate_current(c, run, events, versions):
    if run.get('status') != 'APPROVED_FOR_SANDBOX': return False
    certificate = latest_certificate(c, run['id'])
    if not certificate: return False
    try:
        expected = certificate_payload(run, events, versions)
        return {k:v for k,v in certificate.items() if k != 'approved_at'} == expected
    except (ReleaseError, ValueError, KeyError, TypeError):
        return False
