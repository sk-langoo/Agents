import copy
import pytest
from backend.browser_validation import _fixture, validate_browser, browser_evidence_matches
from backend.fixtures import PROGRAMS


def test_fixture_is_deterministic_and_scoped():
    a = _fixture('supplier_reconciliation'); b = _fixture('supplier_reconciliation')
    assert a == b and len(a['requirements']) == 2 and len(a['commitments']) == 4
    assert a['requirements'][0]['required_quantity'] == 500
    assert a['commitments'][0]['committed_quantity'] == 250
    a['requirements'][0]['required_quantity'] = 0
    assert b['requirements'][0]['required_quantity'] == 500
    capacity = _fixture('capacity')
    assert capacity['capacities'][0]['available_hours'] == 100
    assert capacity['capacities'][0]['planned_downtime_hours'] == 20
    assert capacity['workloads'][0]['planned_hours'] == 100


def test_other_categories_and_candidate_mismatches_fail_closed():
    with pytest.raises(ValueError): _fixture('unsupported')
    with pytest.raises(ValueError): validate_browser(PROGRAMS['capacity'], 'supplier_reconciliation', 'a'*64)
    with pytest.raises(ValueError): validate_browser(PROGRAMS['capacity'], 'capacity', 'x'*64)
    assert not browser_evidence_matches({'passed': True}, PROGRAMS['capacity'], 'capacity', 'a'*64)


def test_build_metadata_binds_source_and_output(tmp_path, monkeypatch):
    import json
    import backend.browser_validation as browser
    frontend = tmp_path / 'frontend'; source = frontend / 'src'; dist = frontend / 'dist'
    source.mkdir(parents=True); dist.mkdir()
    (source / 'app.js').write_text('source one')
    for name in ('index.html', 'package.json', 'package-lock.json', 'vite.config.js'):
        (frontend / name).write_text(name)
    (dist / 'index.html').write_text('compiled one')
    metadata = dist / '.prometheus-build.json'
    monkeypatch.setattr(browser, 'ROOT', tmp_path); monkeypatch.setattr(browser, 'SOURCE', source)
    monkeypatch.setattr(browser, 'DIST', dist); monkeypatch.setattr(browser, 'METADATA', metadata)
    metadata.write_text(json.dumps({'schema_version': 1, 'source_hash': browser._file_hash(browser._source_files()),
                                    'dist_hash': browser._file_hash([dist / 'index.html'])}))
    assert browser._verified_build()['schema_version'] == 1
    (source / 'app.js').write_text('source changed')
    with pytest.raises(ValueError, match='stale'): browser._verified_build()
    (source / 'app.js').write_text('source one')
    (dist / 'index.html').write_text('compiled changed')
    with pytest.raises(ValueError, match='stale'): browser._verified_build()


@pytest.mark.parametrize('kind,dataset,field,new_value,initial_status,initial_field,initial_value,updated_status,updated_value', [
    ('inventory','inventory','available_quantity',120,'SHORTAGE','shortage_quantity',20,'ON_TRACK',0),
    ('quality','inspections','defective_quantity',0,'REVIEW','defect_rate_percent',5,'ON_TRACK',0),
    ('purchase_order','receipts','received_quantity',100,'OVERDUE','outstanding_quantity',40,'ON_TRACK',0),
])
def test_added_scenarios_execute_through_supervised_runtime(kind,dataset,field,new_value,initial_status,initial_field,initial_value,updated_status,updated_value):
    from backend.supervisor import execute
    data = _fixture(kind)
    initial = execute(PROGRAMS[kind], data)['rows'][0]
    assert initial['status'] == initial_status and initial[initial_field] == initial_value
    data[dataset][0][field] = new_value
    updated = execute(PROGRAMS[kind], data)['rows'][0]
    assert updated['status'] == updated_status and updated[initial_field] == updated_value
