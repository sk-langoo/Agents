"""Independently authored, exact-prompt semantic reviews for offline replay.

This is a finite collection of reviews, not a classifier or a live AI reviewer.
Unknown, changed, live, and custom-source requests receive no approval.
"""
import hashlib
import json


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()

SUPPLIER_IDS = ('REQ-ONTIME', 'REQ-LATE', 'REQ-SHORT', 'REQ-NO-DOUBLE', 'REQ-PLANT', 'REQ-CANCEL', 'REQ-INVALID', 'REQ-DUPLICATE', 'REQ-EMPTY')
CAPACITY_IDS = tuple(f'REQ-{n:03}' for n in range(1, 9))

# Exact independently reviewed catalog versions. A changed requirement text
# requires a fresh semantic review even when identifiers remain unchanged.
REVIEWED_CATALOG_HASHES = {
    'supplier_reconciliation': '36ca4338c6e1249e55ea4e8cb4c8f958b3159ff94a7df5277096e990642bd49a',
    'capacity': 'cbde5b2e0430c647160425233da3b15bf509bd57b1fa1cbe81f0b21ec69989f1',
    'inventory': '721115985b7548cd6366161efbb4457186c2c424a767c2ca676e3005f0412a49',
    'quality': '6da03267a4381b6b0252dce3ffd890704c770dde3a4a4feac1d0b923c8e830d4',
    'purchase_order': '4e953701a8de601139900278ae42d5e24b3a8f44100baed6f4343c9a108ec572',
}

REVIEWS = {
    ('Prioritize inventory shortages for upcoming material requirements', 'inventory'): {
        'covered_requirement_ids': tuple(f'REQ-{n:03}' for n in range(1, 5)),
        'scope': 'Local allocation of usable inventory to requirements in required-date and priority order, with shortage quantities for human review.',
        'unsupported': ['inventory reservations or writes', 'enterprise system integration', 'automatic purchasing'], 'findings': [],
    },
    ('Summarize inspection quality defects by plant', 'quality'): {
        'covered_requirement_ids': tuple(f'REQ-{n:03}' for n in range(1, 5)),
        'scope': 'Local summaries of inspection quantities, defects and weighted defect rates by plant, product and defect category for human review.',
        'unsupported': ['automated quality decisions', 'inspection system integration', 'corrective-action execution'], 'findings': [],
    },
    ('Review overdue purchase order receipts', 'purchase_order'): {
        'covered_requirement_ids': tuple(f'REQ-{n:03}' for n in range(1, 6)),
        'scope': 'Local review of open purchase-order lines, recorded receipts, outstanding quantities and overdue status as of a supplied date.',
        'unsupported': ['ERP integration', 'supplier follow-up automation', 'automatic purchasing or payments'], 'findings': [],
    },
    ('Reconcile supplier delivery commitments against production requirements', 'supplier_reconciliation'): {
        'covered_requirement_ids': SUPPLIER_IDS,
        'scope': 'Offline comparison of locally supplied supplier commitments with production requirements, including timing, shortages and plant-specific allocation. Results are human decision support.',
        'unsupported': ['ERP integration', 'supplier communication', 'payments', 'automatic actions'], 'findings': [],
    },
    ('We frequently miss production targets because supplier commitments change after production plans are created. Build an application that identifies supplier shortfalls and shows which commitments need attention.', 'supplier_reconciliation'): {
        'covered_requirement_ids': SUPPLIER_IDS,
        'scope': 'Offline comparison of locally supplied supplier commitments with production requirements, including timing, shortages and plant-specific allocation. Results are human decision support.',
        'unsupported': ['ERP integration', 'supplier communication', 'payments', 'automatic actions'], 'findings': [],
    },
    ('Calculate machine capacity and flag overloaded work centers', 'capacity'): {
        'covered_requirement_ids': CAPACITY_IDS,
        'scope': 'Offline calculation of net available capacity and planned workload by work center, plant and period, including overload identification. Results are human decision support.',
        'unsupported': ['schedule optimization', 'forecasting', 'system-of-record writes', 'automatic scheduling'], 'findings': [],
    },
    ('Our manufacturing engineers spend six hours every week manually reconciling supplier delivery commitments against production requirements. Can we eliminate this work?', 'supplier_reconciliation'): {
        'covered_requirement_ids': SUPPLIER_IDS,
        'scope': 'Local reconciliation calculations can assist engineers; inputs must be supplied locally and results reviewed by people.',
        'unsupported': ['enterprise data integration', 'elimination of all manual work', 'automatic actions'],
        'findings': ['The request asks to eliminate the work; local manual input and human review do not establish that outcome.'],
    },
    ('Our plant supervisors manually calculate whether planned work exceeds available machine capacity. Build a tool that identifies overloaded work centers and recommends schedules for review.', 'capacity'): {
        'covered_requirement_ids': CAPACITY_IDS,
        'scope': 'Local net capacity calculation and overload identification with a general rebalance action.',
        'unsupported': ['generation of recommended schedules', 'schedule optimization', 'system-of-record writes'],
        'findings': ['A general instruction to review and rebalance is not a recommended schedule.'],
    },
}


def replay_semantic_review(problem, kind, *, mode, source, requirement_ids):
    """Review a fixture; caller must bind mode/source to trusted run metadata.

    Recheck at approval time. The review does not attest implementation correctness.
    """
    fixture = REVIEWS.get((problem, kind))
    findings = []
    if mode != 'replay' or source != 'fixture':
        findings.append('Precomputed review is available only for replay fixture source')
    if not fixture:
        findings.append('No exact problem and category semantic review exists')
    elif list(requirement_ids) != list(fixture['covered_requirement_ids']):
        findings.append('Requirement IDs differ from the reviewed fixture')
    catalog_hash = None
    if fixture:
        from .requirements import catalog
        catalog_hash = _digest(catalog(kind))
        if catalog_hash != REVIEWED_CATALOG_HASHES.get(kind):
            findings.append('Reviewed requirement definitions have changed')
        findings.extend(fixture['findings'])
    review = {'review_type': 'PRECOMPUTED_EXACT_PROBLEM_REPLAY', 'problem_hash': _digest(problem), 'kind': kind,
              'covered_requirement_ids': list(fixture['covered_requirement_ids']) if fixture else [],
              'reviewed_catalog_hash': catalog_hash,
              'constrained_scope': fixture['scope'] if fixture else None,
              'unsupported_capabilities': list(fixture['unsupported']) if fixture else [],
              'blocking_findings': findings, 'approved': not findings,
              'limitation': 'Independent authored fixture review; not a live review or proof of implementation correctness.'}
    return {**review, 'review_hash': _digest(review)}
