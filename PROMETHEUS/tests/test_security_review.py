import copy
from backend.contracts import manifest
from backend.fixtures import SUPPLIER
from backend.security_review import review
from backend.design_review import design_bundle
from backend.qa import digest


def check(program=SUPPLIER, problem='Reconcile supplier commitments', app_manifest=None):
    design = design_bundle(problem, 'supplier_reconciliation', SUPPLIER)
    return review(problem, 'supplier_reconciliation', program,
                  app_manifest or manifest('test', 'supplier_reconciliation', SUPPLIER), 1, digest(design['requirements']), digest(design['architecture']), design, {'baseline':[{'passed':True}],'resources':{'passed':True}})


def test_review_binds_source_and_reports_limitations():
    result = check()
    assert result['passed'] and result['source_hash'] and result['runtime_hash']
    assert any('filesystem' in f['evidence'] for f in result['findings'])


def test_review_blocks_unsafe_program_and_unsupported_problem():
    bad = copy.deepcopy(SUPPLIER)
    bad['rules']['network'] = True
    assert not check(bad)['passed']
    assert not check(problem='Control industrial machinery automatically')['passed']


def test_review_blocks_stale_manifest():
    m = manifest('test', 'supplier_reconciliation', SUPPLIER)
    m['source_hash'] = 'tampered'
    assert not check(app_manifest=m)['passed']



def test_all_five_exact_fixtures_have_source_bound_semantic_review():
    from backend.fixtures import PROGRAMS
    from backend.qa import digest
    expected = {'unsupported_capabilities', 'unauthorized_access', 'credential_exposure',
                'unsafe_data_handling', 'unsafe_ui_content', 'resource_consumption',
                'operational_misuse', 'runtime_limitations', 'production_readiness'}
    for kind, program in PROGRAMS.items():
        problem='Analyze synthetic manufacturing data'
        design=design_bundle(problem, kind, program)
        result = review(problem, kind, program, manifest('test', kind, program), 1, digest(design['requirements']), digest(design['architecture']), design, {'baseline':[{'passed':True}],'resources':{'passed':True}})
        assert result['passed'], result
        assert result['deterministic_checks_executed'] is True
        semantic = result['semantic_review']
        assert semantic['source_hash'] == digest(program)
        assert semantic['review_origin'] == 'PRECOMPUTED_REPLAY_FIXTURE'
        assert set(semantic['assessments']) == expected
        body = {k:v for k,v in semantic.items() if k != 'artifact_hash'}
        assert semantic['artifact_hash'] == digest(body)


def test_valid_but_changed_fixture_needs_fresh_semantic_review():
    from backend.fixtures import CAPACITY
    changed = copy.deepcopy(CAPACITY)
    changed['rules']['overload_action'] = 'Ignore overload and keep running at full capacity'
    result = review('Analyze production capacity', 'capacity', changed,
                    manifest('test', 'capacity', changed), 1, 'requirements', 'architecture')
    assert not result['passed']
    assert result['semantic_review'] is None
    assert any(f['blocking'] and 'semantic review' in f['evidence'] for f in result['findings'])


def test_custom_pipeline_has_no_unearned_fixture_review():
    from backend.fixtures import CAPACITY
    program = {'kind': 'pipeline', 'rules': {'base': CAPACITY,
               'outputs': {'score': {'add': [{'field': 'planned_hours'}, {'literal': 1}]}}}}
    result = review('Analyze production capacity', 'capacity', program,
                    manifest('test', 'capacity', program), 1, 'requirements', 'architecture')
    assert not result['passed']
    assert result['semantic_review'] is None
