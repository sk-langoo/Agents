import sqlite3
import pytest
from backend.release import ReleaseError, certificate_current, init_releases, issue_certificate, latest_certificate


def connection():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    init_releases(c)
    return c


def test_missing_evidence_never_issues_certificate():
    c = connection()
    run = {'id':'r', 'problem':'Reconcile supplier commitments', 'kind':'supplier_reconciliation', 'program':None}
    with pytest.raises(ReleaseError, match='gates'):
        issue_certificate(c, run, [], [])
    assert latest_certificate(c, 'r') is None
    assert not certificate_current(c, {**run, 'status':'APPROVED_FOR_SANDBOX'}, [], [])


def test_certificate_rows_are_append_only():
    c = connection()
    c.execute("INSERT INTO sandbox_certificates(run_id,payload_json,payload_hash,created) VALUES('r','{}','bad',1)")
    assert latest_certificate(c, 'r') is None
    with pytest.raises(sqlite3.IntegrityError): c.execute('DELETE FROM sandbox_certificates')
    with pytest.raises(sqlite3.IntegrityError): c.execute("UPDATE sandbox_certificates SET payload_json='tampered'")
