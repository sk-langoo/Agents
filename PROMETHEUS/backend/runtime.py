"""A closed, data-only application DSL. No Python supplied by a model is executed."""
from datetime import date
import json, math, time, re
from .limits import active_budget, consume, operation_budget

MAX_ROWS = 5000
MAX_BYTES = 2_000_000
MAX_JOIN_ITERATIONS = 1_000_000
MAX_AGGREGATE_SUPPLIER_TEXT = 3_000_000

class PolicyError(ValueError): pass

def validate_program(program):
    if len(json.dumps(program).encode()) > 50_000: raise PolicyError('Program exceeds 50 KB')
    if not isinstance(program, dict) or set(program) != {'kind', 'rules'}: raise PolicyError('Invalid program contract')
    kind, rules = program['kind'], program['rules']
    if not isinstance(rules, dict): raise PolicyError('Rules must be an object')
    if kind == 'supplier_reconciliation':
        allowed = {'exclude_status', 'risk_labels', 'actions'}
        if set(rules) != allowed or rules['exclude_status'] != 'cancelled': raise PolicyError('Unsupported reconciliation policy')
        keys = {'ON_TRACK', 'LATE', 'SHORTFALL', 'NO_COMMITMENT'}
        for key in ('risk_labels', 'actions'):
            if not isinstance(rules[key], dict) or set(rules[key]) != keys or any(not isinstance(v, str) or len(v) > 160 for v in rules[key].values()): raise PolicyError('Invalid classification or action rules')
    elif kind == 'capacity':
        if set(rules) != {'overload_threshold', 'overload_action', 'normal_action'}: raise PolicyError('Invalid capacity policy')
        threshold = rules['overload_threshold']
        if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0.5 <= threshold <= 2: raise PolicyError('Invalid threshold')
        if any(not isinstance(rules[x], str) or len(rules[x]) > 160 for x in ('overload_action','normal_action')): raise PolicyError('Invalid action')
    elif kind=='pipeline':
        from .expressions import validate_pipeline
        validate_pipeline(rules)
    elif kind in ('inventory','quality','purchase_order'):
        from .operations import validate_extra
        validate_extra(kind,rules)
    else: raise PolicyError('Unsupported operation')
    return program

def number(value, name):
    try: n = float(value)
    except (ValueError, TypeError): raise ValueError(f'{name} must be a number')
    if not math.isfinite(n) or n < 0 or n > 1e9: raise ValueError(f'{name} must be between 0 and 1 billion')
    return n

def day(value, name):
    try:
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(value)): raise ValueError()
        return date.fromisoformat(str(value))
    except (ValueError, TypeError): raise ValueError(f'{name} must be an ISO date (YYYY-MM-DD)')

def records(data, key, fields, idkey):
    rows = data.get(key)
    if not isinstance(rows, list) or len(rows) > MAX_ROWS: raise ValueError(f'{key} must be a list of at most {MAX_ROWS} rows')
    seen = set()
    for i, row in enumerate(rows):
        consume()
        if not isinstance(row, dict) or any(row.get(f) is None or not str(row.get(f, '')).strip() for f in fields): raise ValueError(f'{key} row {i+1}: missing required field')
        ident = str(row[idkey])
        if ident in seen: raise ValueError(f'{key}: duplicate {idkey} {ident}')
        seen.add(ident)
    return rows

def execute(program, data):
    if active_budget() is None:
        with operation_budget():
            return _execute(program, data)
    return _execute(program, data)

def _execute(program, data):
    consume()
    start = time.monotonic(); validate_program(program)
    if len(json.dumps(data).encode()) > MAX_BYTES: raise ValueError('Input exceeds 2 MB')
    if not isinstance(data, dict): raise ValueError('Input must be an object')
    if program['kind']=='pipeline':
        from .expressions import apply_pipeline
        base=execute(program['rules']['base'],data)
        result=apply_pipeline(base['rows'],program['rules']['outputs'],start)
    elif program['kind'] in ('inventory','quality','purchase_order'):
        from .operations import execute_extra
        result=execute_extra(program['kind'],program['rules'],data)
    elif program['kind'] == 'capacity' and 'capacities' in data:
        from .operations import execute_capacity
        result=execute_capacity(program['rules'],data)
    elif program['kind'] == 'capacity':
        rows = records(data, 'work_centers', ['id','work_center','available_hours','planned_hours'], 'id')
        result=[]
        for r in rows:
            consume()
            available=number(r['available_hours'],'available_hours'); planned=number(r['planned_hours'],'planned_hours')
            if available == 0: raise ValueError('available_hours must be greater than zero')
            ratio=planned/available; risk='OVERLOADED' if ratio > program['rules']['overload_threshold'] else 'ON_TRACK'
            result.append({**r,'available_hours':available,'planned_hours':planned,'utilization_percent':round(ratio*100,2),'status':risk,'action':program['rules']['overload_action' if risk == 'OVERLOADED' else 'normal_action']})
    else:
        day(data.get('as_of_date'), 'as_of_date')
        req=records(data,'requirements',['requirement_id','work_order_id','part_id','part_description','required_quantity','required_date','plant','priority'],'requirement_id')
        supply=records(data,'commitments',['commitment_id','purchase_order_id','supplier_id','supplier_name','part_id','committed_quantity','committed_delivery_date','commitment_status','plant'],'commitment_id')
        groups={}
        for c in supply:
            consume()
            qty=number(c['committed_quantity'],'committed_quantity'); d=day(c['committed_delivery_date'],'committed_delivery_date')
            if str(c['commitment_status']).lower() != 'cancelled': groups.setdefault((c['part_id'],c['plant']), []).append({'row':c,'left':qty,'date':d})
        for group in groups.values(): group.sort(key=lambda c:(c['date'], str(c['row']['commitment_id'])))
        priority={'critical':0,'high':1,'medium':2,'low':3}
        for r in req:
            consume()
            number(r['required_quantity'],'required_quantity'); day(r['required_date'],'required_date')
            if str(r['priority']).lower() not in priority: raise ValueError('priority must be critical, high, medium, or low')
        # Reject worst-case join expansion before beginning the nested allocation.
        # It is an upper bound, since allocation may stop early.
        consume(len(req))
        join_bound=sum(len(groups.get((r['part_id'],r['plant']), ())) for r in req)
        if join_bound>MAX_JOIN_ITERATIONS: raise ValueError('Join iteration limit exceeded')
        result=[]
        supplier_text=0
        for r in sorted(req,key=lambda r:(r['required_date'],priority[str(r['priority']).lower()],str(r['requirement_id']))):
            consume()
            need=number(r['required_quantity'],'required_quantity'); required=day(r['required_date'],'required_date'); remaining=need; ontime=late=0; names=set(); dates=[]
            for c in groups.get((r['part_id'],r['plant']),[]):
                consume()
                if time.monotonic()-start > 10: raise ValueError('Execution time limit exceeded')
                take=min(remaining,c['left'])
                if take > 0:
                    c['left']-=take; remaining-=take; dates.append(c['date'])
                    name=str(c['row']['supplier_name'])
                    if name not in names:
                        supplier_text+=len(name.encode('utf-8'))+2
                        if supplier_text>MAX_AGGREGATE_SUPPLIER_TEXT: raise ValueError('Supplier text expansion limit exceeded')
                        names.add(name)
                    if c['date'] <= required: ontime+=take
                    else: late+=take
                if remaining <= 0: break
            status='NO_COMMITMENT' if remaining > 0 and ontime+late == 0 else 'SHORTFALL' if remaining > 0 else 'LATE' if late > 0 else 'ON_TRACK'
            allocated=ontime+late
            result.append({**r,'eligible_quantity':ontime,'allocated_quantity':allocated,'on_time_quantity':ontime,'late_quantity':late,'uncommitted_quantity':remaining,'latest_delivery_date':max(dates).isoformat() if dates else '', 'delay_days':max(0,(max(dates)-required).days) if dates else 0,'status':status,'risk_label':program['rules']['risk_labels'][status],'suppliers':', '.join(sorted(names)),'action':program['rules']['actions'][status], 'recommended_action':program['rules']['actions'][status], 'reason':f'{ontime:g} units eligible by the required date; {late:g} late; {remaining:g} uncommitted.', 'explanation':f'{ontime:g} on time; {late:g} late; {remaining:g} uncommitted. Supply is allocated once and cannot be counted twice.'})
    if len(result)>10000 or len(json.dumps(result).encode())>5_000_000: raise ValueError('Output limit exceeded')
    if time.monotonic()-start>10: raise ValueError('Execution time limit exceeded')
    return {'rows':result, 'duration_ms':round((time.monotonic()-start)*1000,2)}
