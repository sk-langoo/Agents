import sqlite3
import pytest
from backend.versions import init_versions,append_version,load_versions,version_intact,VersionError
from backend.fixtures import CAPACITY,qa_fixture
from backend.qa import run_suite

@pytest.fixture
def conn():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row;init_versions(c);yield c;c.close()
def test_immutable_version_history(conn):
    suite=qa_fixture('capacity');report=run_suite(CAPACITY,suite)
    assert append_version(conn,'run',CAPACITY,suite,report,'initial')==1
    assert append_version(conn,'run',CAPACITY,suite,report,'repair')==2
    versions=load_versions(conn,'run');assert all(version_intact(x) for x in versions) and versions[1]['parent_version']==1
    with pytest.raises(sqlite3.IntegrityError):conn.execute("UPDATE application_versions SET reason='tampered'")
    with pytest.raises(sqlite3.IntegrityError):conn.execute('DELETE FROM application_versions')
def test_changed_suite_and_stale_report_rejected(conn):
    suite=qa_fixture('capacity');report=run_suite(CAPACITY,suite);append_version(conn,'run',CAPACITY,suite,report,'initial')
    changed=qa_fixture('capacity');changed['cases'][0]['name']='Changed test'
    with pytest.raises(VersionError):append_version(conn,'run',CAPACITY,changed,run_suite(CAPACITY,changed),'repair')
    altered={'kind':'capacity','rules':{**CAPACITY['rules'],'overload_threshold':1.2}}
    with pytest.raises(VersionError):append_version(conn,'other',altered,suite,report,'initial')

def test_runtime_or_baseline_tampering_invalidates_evidence(conn):
    from backend.qa import digest
    suite=qa_fixture('capacity');report=run_suite(CAPACITY,suite)
    baseline={'source_hash':digest(CAPACITY),'checks':[{'name':'example','passed':True}]}
    append_version(conn,'run',CAPACITY,suite,report,'initial',baseline)
    v=load_versions(conn,'run')[0];assert version_intact(v)
    v['report']['runtime_hash']='0'*64
    assert not version_intact(v)
    v=load_versions(conn,'run')[0];v['baseline']['checks'][0]['passed']=False
    assert not version_intact(v)

def test_migrates_existing_version_table_without_deleting_rows():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE application_versions(run_id TEXT, version INTEGER, parent_version INTEGER, source_json TEXT, source_hash TEXT, suite_json TEXT, suite_hash TEXT, report_json TEXT, report_hash TEXT, created REAL, reason TEXT, PRIMARY KEY(run_id,version))')
    c.execute("INSERT INTO application_versions VALUES('old',1,NULL,'{}','x','{}','x','{}','x',1,'initial')")
    init_versions(c)
    assert c.execute('SELECT COUNT(*) FROM application_versions').fetchone()[0]==1
    assert {'baseline_json','baseline_hash'} <= {x[1] for x in c.execute('PRAGMA table_info(application_versions)')}
    c.close()
