"""Deterministic defect-fixture sensitivity, not candidate-source mutation scoring.

Each reference variant changes a known behavior around calls to the supervised
interpreter. It is deliberately independent of model-supplied source code.
"""
import copy
from .baseline import run_baseline
from .qa import digest, run_suite, runtime_fingerprint
from .supervisor import execute

VERSION = 'reference-defects-v1'
MUTATIONS = {
    'supplier_reconciliation': ('double_count', 'ignore_plant', 'late_as_on_time', 'include_cancelled'),
    'capacity': ('ignore_downtime', 'gross_denominator', 'miss_overload', 'zero_capacity'),
    'inventory': ('reuse_inventory', 'ignore_inventory_plant'),
    'quality': ('unweighted_defect_rate', 'zero_rate_defined'),
    'purchase_order': ('include_cancelled_orders', 'include_future_receipts'),
}


def reference_variant(kind, mutation, program, data):
    """Run a deliberately defective reference fixture using supervised execution."""
    if mutation not in MUTATIONS.get(kind, ()):
        raise ValueError('Unknown reference defect')
    data = copy.deepcopy(data)
    if kind == 'supplier_reconciliation':
        # Validate the original input first, preserving negative-test semantics.
        original = execute(program, data)
        if mutation == 'double_count':
            # Reset shared pools between same-part, same-plant requirements,
            # batching independent pools into one supervised execution.
            batches = []
            key_counts = {}
            for requirement in data['requirements']:
                key = (requirement['part_id'], requirement['plant'])
                index = key_counts.get(key, 0)
                key_counts[key] = index + 1
                while len(batches) <= index:
                    batches.append([])
                batches[index].append(requirement)
            if len(batches) <= 1:
                return original
            output = []
            for batch in batches:
                isolated = copy.deepcopy(data)
                isolated['requirements'] = batch
                output.extend(execute(program, isolated)['rows'])
            order = {row['requirement_id']: index for index, row in enumerate(original['rows'])}
            output.sort(key=lambda row: order[row['requirement_id']])
            return {'rows': output, 'duration_ms': original['duration_ms']}
        if mutation in ('ignore_plant', 'late_as_on_time'):
            for c in data['commitments']:
                relevant = [r for r in data['requirements'] if r['part_id'] == c['part_id']]
                if relevant and mutation == 'ignore_plant':
                    c['plant'] = relevant[0]['plant']
                if relevant and mutation == 'late_as_on_time' and c['committed_delivery_date'] > relevant[0]['required_date']:
                    c['committed_delivery_date'] = relevant[0]['required_date']
            return execute(program, data)
        for c in data['commitments']:
            if str(c['commitment_status']).lower() == 'cancelled':
                c['commitment_status'] = 'confirmed'
        return execute(program, data)
    if kind == 'inventory':
        # Preserve validation of the original input before introducing defects.
        original = execute(program, data)
        if mutation == 'ignore_inventory_plant':
            for item in data['inventory']:
                candidates = [r for r in data['requirements'] if r['part_id'] == item['part_id']]
                if candidates:
                    item['plant'] = candidates[0]['plant']
            return execute(program, data)
        batches, counts = [], {}
        for requirement in data['requirements']:
            key = (requirement['part_id'], requirement['plant'])
            index = counts.get(key, 0)
            counts[key] = index + 1
            while len(batches) <= index:
                batches.append([])
            batches[index].append(requirement)
        if len(batches) <= 1:
            return original
        rows = []
        for batch in batches:
            isolated = copy.deepcopy(data)
            isolated['requirements'] = batch
            rows.extend(execute(program, isolated)['rows'])
        order = {r['requirement_id']: i for i, r in enumerate(original['rows'])}
        rows.sort(key=lambda row: order[row['requirement_id']])
        return {'rows': rows, 'duration_ms': original['duration_ms']}
    if kind == 'quality':
        result = execute(program, data)
        for row in result['rows']:
            if mutation == 'zero_rate_defined' and not row['inspection_quantity']:
                row['defect_rate_percent'] = 0
            elif mutation == 'unweighted_defect_rate':
                entries = [r for r in data['inspections'] if all(
                    r[k] == row[k] for k in ('plant', 'product_id', 'defect_category'))
                    and r['inspection_quantity']]
                if entries:
                    row['defect_rate_percent'] = round(sum(
                        r['defective_quantity'] / r['inspection_quantity'] * 100 for r in entries
                    ) / len(entries), 2)
        return result
    if kind == 'purchase_order':
        # Validate original records so malformed inputs never count as detection.
        execute(program, data)
        if mutation == 'include_cancelled_orders':
            for order in data['orders']:
                if str(order['order_status']).lower() == 'cancelled':
                    order['order_status'] = 'open'
        else:
            for receipt in data['receipts']:
                if receipt['receipt_date'] > data['as_of_date']:
                    receipt['receipt_date'] = data['as_of_date']
        return execute(program, data)
    if mutation == 'ignore_downtime':
        execute(program, data)  # Preserve normal validation and rejection behavior.
        for c in data.get('capacities', []):
            c['planned_downtime_hours'] = 0
        return execute(program, data)
    result = execute(program, data)
    for row in result['rows']:
        if mutation == 'gross_denominator':
            candidates = [c for c in data.get('capacities', []) if all(c[k] == row[k] for k in ('work_center_id', 'plant', 'period'))]
            if candidates and candidates[0]['available_hours']:
                row['utilization_percent'] = round(row['planned_hours'] / candidates[0]['available_hours'] * 100, 2)
        elif mutation == 'miss_overload' and row['status'] == 'OVERLOADED':
            row['status'] = 'ON_TRACK'
        elif mutation == 'zero_capacity' and row['status'] == 'NO_CAPACITY':
            row['status'] = 'ON_TRACK'
            row['utilization_percent'] = 0
    return result


def _qa_detections(control, variant):
    before = {x['test_id']: x for x in control['tests']}
    hits = []
    for case in variant['tests']:
        base = before[case['test_id']]
        # A runtime exception, missing output or unrelated pre-existing test failure
        # cannot count as detection: an actual comparison must have failed.
        if base['status'] == 'PASSED' and case['status'] == 'FAILED' and any(
            a.get('passed') is False and 'actual' in a and 'error' not in a
            for a in case['assertions']
        ):
            hits.append(case['test_id'])
    return hits


def run_mutations(kind, program, suite):
    """Return actual QA/baseline outcomes for predefined defective fixtures.

    Persistence and release decisions are the caller's responsibility. A report is
    meaningful only with its matching artifact, suite and runtime fingerprints.
    """
    if kind not in MUTATIONS:
        return {'status': 'NOT_APPLICABLE', 'passed': False, 'kind': kind,
                'definition_version': VERSION, 'artifact_hash': digest(program),
                'suite_hash': digest(suite), 'runtime_hash': runtime_fingerprint(),
                'scope': 'No designated reference defects for this family'}
    control_qa = run_suite(program, suite)
    control_baseline = run_baseline(kind, program)
    baseline_ok = {c['name'] for c in control_baseline if c['passed']}
    variants = []
    for mutation in MUTATIONS[kind]:
        def variant(p, d, mutation=mutation):
            return reference_variant(kind, mutation, p, d)
        qa = run_suite(program, suite, executor=variant)
        baseline = run_baseline(kind, program, executor=variant)
        qa_hits = _qa_detections(control_qa, qa)
        baseline_hits = [c['name'] for c in baseline if c['name'] in baseline_ok
                         and not c['passed'] and c.get('failure_type') == 'assertion']
        errors = [c['test_id'] for c in qa['tests'] if c['status'] == 'ERROR']
        detected = bool(qa_hits or baseline_hits)
        variants.append({'id': mutation, 'critical': True, 'generated_qa_detections': qa_hits,
                         'trusted_baseline_detections': baseline_hits, 'detected': detected,
                         'status': 'DETECTED' if detected else 'INVALID_OR_EQUIVALENT' if errors else 'SURVIVED',
                         'errors': errors, 'qa_outcomes': qa['tests'], 'baseline_outcomes': baseline})
    return {'status': 'COMPLETED', 'passed': control_qa['passed'] and all(c['passed'] for c in control_baseline) and all(v['detected'] for v in variants),
            'kind': kind, 'definition_version': VERSION, 'artifact_hash': digest(program),
            'suite_hash': digest(suite), 'runtime_hash': runtime_fingerprint(),
            'scope': 'Predefined defective reference fixtures; test sensitivity only, not a candidate source mutation score',
            'control_qa_passed': control_qa['passed'], 'control_baseline_passed': all(c['passed'] for c in control_baseline),
            'mutations': variants, 'surviving': [v['id'] for v in variants if v['status'] == 'SURVIVED'],
            'invalid_or_equivalent': [v['id'] for v in variants if v['status'] == 'INVALID_OR_EQUIVALENT']}
