"""Deterministic decision support for the ten personal workflows.

All findings are advisory. Inputs are never modified.
"""
from datetime import date, datetime, timedelta
from graphlib import TopologicalSorter, CycleError
from math import ceil
from urllib.parse import urlsplit


def finding(subject, signal, action, **metrics):
    return dict(subject=subject, signal=signal, action=action, metrics=metrics)


def delta(value, today):
    return (date.fromisoformat(value) - today).days


def relationships(data, today):
    result = []
    for p in data['people']:
        if p.get('do_not_contact'):
            continue
        age = -delta(p['last_contact'], today)
        cadence = max(1, int(p.get('cadence_days', 60)))
        milestones = [m for m in p.get('milestones', []) if 0 <= delta(m['date'], today) <= 21]
        if age < cadence and not milestones:
            continue
        score = min(100, round(40 * max(0, age) / cadence) + 10 * int(p.get('importance', 1))
                    + (20 if milestones else 0))
        result.append(finding(p['name'], 'Follow-up due' if age >= cadence else 'Milestone approaching',
            f"Review a check-in about {p.get('topic', 'your last conversation')}.",
            priority=score, days_since_contact=age, cadence_days=cadence,
            milestones=[m['label'] for m in milestones]))
    return sorted(result, key=lambda x: -x['metrics']['priority'])


def decisions(data, today):
    out = []
    for d in data['decisions']:
        review = date.fromisoformat(d['date']) + timedelta(days=183)
        confidence = d.get('confidence')
        if confidence is not None and not 0 <= confidence <= 1:
            raise ValueError('Confidence must be between 0 and 1')
        metrics = dict(review=review.isoformat(), days_to_review=(review-today).days,
                       alternatives=len(d.get('alternatives', [])))
        if confidence is not None and isinstance(d.get('outcome'), bool):
            metrics['brier_score'] = round((confidence-int(d['outcome']))**2, 4)
        missing = []
        if not d.get('alternatives'):
            missing.append('alternative')
        if not d.get('risks'):
            missing.append('failure scenario')
        if not d.get('evidence'):
            missing.append('evidence that would change the decision')
        out.append(finding(d['choice'], 'Review due' if review <= today else 'Decision recorded',
            'Record ' + ', '.join(missing) if missing else 'Compare actual outcomes against the prediction.', **metrics))
    return out


def meals(data, today):
    """Beam search across seven days, accounting for pantry depletion and dietary constraints."""
    pantry = dict(data['pantry'])
    forbidden = set(data.get('exclude_ingredients', []))
    recipes = [r for r in data['recipes'] if not forbidden.intersection(r['ingredients'])]
    if not recipes:
        return [finding('Meal plan', 'No eligible recipes', 'Add recipes that meet exclusions.')]
    if any(n < 0 for r in recipes for n in r['ingredients'].values()) or any(n < 0 for n in pantry.values()):
        raise ValueError('Ingredient quantities must be nonnegative')
    states = [(0, pantry, [], {})]
    for offset in range(7):
        day = today + timedelta(days=offset)
        if day.isoformat() in data.get('away', []):
            continue
        next_states = []
        for cost, stock, plan, shopping in states:
            for r in recipes:
                remaining, buy = dict(stock), dict(shopping)
                missing = 0
                for key, quantity in r['ingredients'].items():
                    used = min(remaining.get(key, 0), quantity)
                    remaining[key] = remaining.get(key, 0) - used
                    if quantity > used:
                        buy[key] = buy.get(key, 0) + quantity - used
                        missing += quantity-used
                repeats = sum(name == r['name'] for _, name in plan)
                next_states.append((cost + missing + 2*repeats, remaining,
                                    plan + [(day.isoformat(), r['name'])], buy))
        states = sorted(next_states, key=lambda x: (x[0], x[2]))[:64]
    cost, _, plan, shopping = states[0]
    return [finding('Weekly plan', 'Pantry and exclusions considered',
        'Review portions and dietary suitability before shopping.',
        days=plan, shopping=[dict(ingredient=k, quantity=n, aisle=data.get('aisles', {}).get(k, 'Other'))
                              for k,n in sorted(shopping.items(), key=lambda x:(data.get('aisles', {}).get(x[0], 'Other'), x[0]))],
        objective=cost, search_width=64)]


def focus(data, today):
    def instant(s):
        return datetime.fromisoformat(today.isoformat() + 'T' + s if len(s) == 5 else s)
    intervals = []
    for b in data['blocks']:
        a, z = instant(b['start']), instant(b['end'])
        if z <= a:
            raise ValueError('Focus block must end after it starts')
        intervals.append((a,z))
    merged = []
    for a,z in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(z, merged[-1][1]))
        else:
            merged.append((a,z))
    urgent = [m['text'] for m in data['messages'] if m.get('urgent')]
    return [finding('Focus windows', 'Proposed notification policy',
        'Review urgent exceptions and apply status changes manually.',
        windows=[dict(start=a.isoformat(), end=z.isoformat(), minutes=(z-a).total_seconds()/60) for a,z in merged],
        urgent=urgent, queued=[m['text'] for m in data['messages'] if not m.get('urgent')],
        urgent_channel=data['urgent_channel'])]


def sops(data, today):
    steps = data['steps']
    ids = [s.get('id', str(i+1)) for i,s in enumerate(steps)]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate SOP step ID')
    graph = {k: set(s.get('depends', [])) for k,s in zip(ids, steps)}
    unknown = set().union(*graph.values()) - set(ids) if graph else set()
    if unknown:
        return [finding(data['task'], 'Missing dependencies', 'Add the referenced steps.', missing=sorted(unknown))]
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError as e:
        return [finding(data['task'], 'Dependency cycle', 'Resolve the cycle before delegation.', cycle=e.args[1])]
    by_id = dict(zip(ids, steps))
    gaps = [k for k in order if not by_id[k].get('owner') or not by_id[k].get('check')]
    return [finding(data['task'], 'Delegation readiness', 'Assign owners and acceptance checks for flagged steps.',
        ordered_steps=[dict(id=k, action=by_id[k]['action']) for k in order], missing_owner_or_check=gaps,
        total_minutes=sum(int(s.get('minutes', 0)) for s in steps))]


def gifts(data, today):
    out = []
    for occasion in data['occasions']:
        left = delta(occasion['date'], today)
        if not 0 <= left <= 21:
            continue
        budget = occasion['budget']
        choices = []
        for gift in occasion['ideas']:
            url = urlsplit(gift['url'])
            if gift['price'] < 0 or gift['price'] > budget or not gift.get('available', True) or url.scheme != 'https' or not url.hostname:
                continue
            overlap = sorted(set(gift.get('tags', [])) & set(occasion.get('interests', [])))
            choices.append(dict(name=gift['name'], price=gift['price'], headroom=budget-gift['price'],
                                url=gift['url'], matched_interests=overlap))
        choices.sort(key=lambda g: (-len(g['matched_interests']), g['price'], g['name']))
        out.append(finding(occasion['name'], 'Occasion approaching', 'Verify price and delivery before buying.',
                           days_left=left, options=choices[:3]))
    return out


def cards(data, today):
    due = sorted((c for c in data['cards'] if delta(c['due'], today) <= 0), key=lambda c:c['due'])
    out = []
    for c in due[:max(0, data.get('daily_limit', 10))]:
        grade = c.get('grade')
        interval = max(1, int(c.get('interval', 1)))
        ease = max(1.3, float(c.get('ease', 2.5)))
        if grade is not None:
            if grade not in range(6):
                raise ValueError('Card grade must be 0–5')
            ease = max(1.3, ease + 0.1 - (5-grade)*(0.08+(5-grade)*0.02))
            interval = 1 if grade < 3 else max(1, ceil(interval*ease))
        out.append(finding(c['id'], 'Review card', 'Record a grade from 0 to 5 after recall.',
            question=c['question'], proposed_due=(today+timedelta(days=interval)).isoformat() if grade is not None else None,
            proposed_interval=interval, proposed_ease=round(ease, 2)))
    return out


def returns(data, today):
    out = []
    for order in data['orders']:
        if not order.get('delivered'):
            out.append(finding(order['item'], 'Delivery unconfirmed', 'Confirm delivery before calculating a deadline.'))
            continue
        delivered = date.fromisoformat(order['delivered'])
        days = int(order['window_days'])
        if days < 0:
            raise ValueError('Return window cannot be negative')
        deadline = delivered
        if order.get('business_days'):
            while days:
                deadline += timedelta(days=1)
                if deadline.weekday() < 5 and deadline.isoformat() not in data.get('holidays', []):
                    days -= 1
        else:
            deadline += timedelta(days=days)
        left = (deadline-today).days
        lead = int(order.get('shipping_lead_days', 0))
        out.append(finding(order['item'], 'Expired' if left < 0 else 'At risk' if left <= 5+lead else 'Open',
            'Verify retailer terms and initiate return before the handoff date.',
            deadline=deadline.isoformat(), latest_handoff=(deadline-timedelta(days=lead)).isoformat(),
            days_left=left, portal=order.get('portal')))
    return sorted(out, key=lambda r:r['metrics'].get('days_left', 10**6))


def premortem(data, today):
    tasks = {t['id']: t for t in data['tasks']}
    if len(tasks) != len(data['tasks']):
        raise ValueError('Duplicate task IDs')
    graph = {k:set(t.get('depends', [])) for k,t in tasks.items()}
    unknown = set().union(*graph.values()) - tasks.keys() if graph else set()
    if unknown:
        return [finding('Project', 'Missing dependency', 'Add missing tasks.', missing=sorted(unknown))]
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError as e:
        return [finding('Project', 'Dependency cycle', 'Resolve the cycle before scheduling.', cycle=e.args[1])]
    finish, start, duration = {}, {}, {}
    for k in order:
        t = tasks[k]
        a, z = date.fromisoformat(t['start']), date.fromisoformat(t['end'])
        duration[k] = (z-a).days
        if duration[k] < 0:
            raise ValueError('Task end precedes start: ' + k)
        start[k] = max([a.toordinal(), *[finish[d] for d in graph[k]]])
        finish[k] = start[k] + duration[k]
    end = max(finish.values(), default=today.toordinal())
    latest = {}
    for k in reversed(order):
        successors = [s for s in order if k in graph[s]]
        latest[k] = min([latest[s] for s in successors] or [end]) - duration[k]
    out = []
    for k in order:
        t = tasks[k]
        delay = finish[k] - date.fromisoformat(t['end']).toordinal()
        slack = latest[k] - start[k]
        out.append(finding(k, 'Critical path' if slack == 0 else 'Schedule risk' if delay > 0 else 'Has float',
            'Confirm owner and acceptance criteria; adjust dependent dates if delayed.',
            earliest_finish=date.fromordinal(finish[k]).isoformat(), delay_days=delay,
            float_days=slack, owner=t.get('owner'), stakeholder=t.get('stakeholder')))
    return sorted(out, key=lambda r:(-r['metrics']['delay_days'], r['metrics']['float_days'], r['subject']))


def shutdown(data, today):
    """Choose a feasible next-day set with a bounded 0/1 knapsack."""
    tasks = [t for t in data['tasks'] if not t['done']]
    capacity = int(data.get('tomorrow_minutes', 240))
    if not 0 <= capacity <= 1440:
        raise ValueError('Tomorrow capacity must be 0–1440 minutes')
    states = {0: (0, ())}
    for i,t in enumerate(tasks):
        minutes = int(t['minutes'])
        if minutes <= 0:
            raise ValueError('Task duration must be positive')
        value = int(t.get('value', max(1, 5-int(t.get('priority', 3)))))
        for used,(score, ids) in list(states.items()):
            total = used+minutes
            candidate = score+value, ids+(i,)
            if total <= capacity and (total not in states or candidate[0] > states[total][0]):
                states[total] = candidate
    used,(score,ids) = max(states.items(), key=lambda x:(x[1][0], -x[0]))
    return [finding('Tomorrow', 'Capacity-constrained plan', 'Review carryovers before placing calendar holds.',
        selected=[tasks[i]['title'] for i in ids], deferred=[t['title'] for i,t in enumerate(tasks) if i not in ids],
        minutes=used, available_minutes=capacity, value=score)]


ANALYZERS = {f.__name__:f for f in (relationships, decisions, meals, focus, sops, gifts, cards, returns, premortem, shutdown)}


def render(findings):
    def label(key):
        return key.replace('_', ' ').capitalize()

    def lines_for(key, value, indent=0):
        prefix = ' ' * indent + '- '
        if isinstance(value, dict):
            yield prefix + label(key)
            for k,v in value.items():
                yield from lines_for(k, v, indent+2)
        elif isinstance(value, (list, tuple)):
            yield prefix + label(key) + ( ' — none' if not value else '')
            for i, v in enumerate(value):
                if isinstance(v, (dict, list, tuple)):
                    yield from lines_for(str(i+1), v, indent+2)
                else:
                    yield ' '*(indent+2) + '- ' + str(v)
        else:
            yield prefix + label(key) + ' — ' + ('unknown' if value is None else str(value))

    lines = ['## Decision support', 'Advisory findings from the supplied workspace.']
    for item in findings:
        lines.extend(['### ' + item['subject'], '**' + item['signal'] + '**', item['action'],
                      '\n'.join(line for key, value in item['metrics'].items() for line in lines_for(key, value))])
    return '\n\n'.join(lines) + '\n'
