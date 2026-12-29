"""Append-only, hash-bound application and test evidence."""
import json,time
from .qa import digest, validate_suite, runtime_fingerprint
from .runtime import validate_program

class VersionError(ValueError): pass

def init_versions(c):
    c.executescript('''
    CREATE TABLE IF NOT EXISTS application_versions(
        run_id TEXT NOT NULL, version INTEGER NOT NULL, parent_version INTEGER,
        source_json TEXT NOT NULL, source_hash TEXT NOT NULL, suite_json TEXT NOT NULL,
        suite_hash TEXT NOT NULL, report_json TEXT NOT NULL, report_hash TEXT NOT NULL,
        created REAL NOT NULL, reason TEXT NOT NULL, baseline_json TEXT, baseline_hash TEXT,
        PRIMARY KEY(run_id,version));
    CREATE TRIGGER IF NOT EXISTS versions_no_update BEFORE UPDATE ON application_versions BEGIN SELECT RAISE(ABORT,'application versions are immutable'); END;
    CREATE TRIGGER IF NOT EXISTS versions_no_delete BEFORE DELETE ON application_versions BEGIN SELECT RAISE(ABORT,'application versions are immutable'); END;
    ''')
    columns={r[1] for r in c.execute('PRAGMA table_info(application_versions)')}
    if 'baseline_json' not in columns:c.execute('ALTER TABLE application_versions ADD COLUMN baseline_json TEXT')
    if 'baseline_hash' not in columns:c.execute('ALTER TABLE application_versions ADD COLUMN baseline_hash TEXT')

def append_version(c, run_id, program, suite, report, reason, baseline=None):
    validate_program(program); validate_suite(suite)
    if report.get('runtime_hash')!=runtime_fingerprint():raise VersionError('Report runtime version is stale')
    if baseline is not None and baseline.get('source_hash')!=digest(program):raise VersionError('Baseline report source mismatch')
    if report.get('source_hash')!=digest(program) or report.get('suite_hash')!=digest(suite):raise VersionError('Report does not match source and test suite')
    previous=c.execute('SELECT version,suite_hash FROM application_versions WHERE run_id=? ORDER BY version DESC LIMIT 1',(run_id,)).fetchone()
    if previous and previous['suite_hash']!=digest(suite):raise VersionError('Frozen test suite changed during repair')
    version=previous['version']+1 if previous else 1
    c.execute('INSERT INTO application_versions(run_id,version,parent_version,source_json,source_hash,suite_json,suite_hash,report_json,report_hash,created,reason,baseline_json,baseline_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(run_id,version,version-1 if previous else None,json.dumps(program),digest(program),json.dumps(suite),digest(suite),json.dumps(report),digest(report),time.time(),reason,json.dumps(baseline) if baseline is not None else None,digest(baseline) if baseline is not None else None))
    return version

def load_versions(c,run_id):
    rows=c.execute('SELECT * FROM application_versions WHERE run_id=? ORDER BY version',(run_id,)).fetchall()
    result=[]
    for r in rows:
        v=dict(r)
        for k in ('source_json','suite_json','report_json','baseline_json'):
            value=v.pop(k);v[k[:-5]]=json.loads(value) if value is not None else None
        result.append(v)
    return result

def version_intact(v):
    return (v['source_hash']==digest(v['source']) and v['suite_hash']==digest(v['suite']) and v['report_hash']==digest(v['report']) and v['report'].get('source_hash')==v['source_hash'] and v['report'].get('suite_hash')==v['suite_hash'] and v['report'].get('runtime_hash')==runtime_fingerprint() and (v['baseline'] is None or (v['baseline_hash']==digest(v['baseline']) and v['baseline'].get('source_hash')==v['source_hash'])))
