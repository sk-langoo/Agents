"""Offline personal workflows. Each accepts a JSON workspace and writes a review."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import re


def days(value, today):
    return (date.fromisoformat(value) - today).days


def relationships(data, today):
    ranked = []
    for person in data['people']:
        age = -days(person['last_contact'], today)
        events = [m for m in person.get('milestones', []) if 0 <= days(m['date'], today) <= 14]
        if age < 60 and not events:
            continue
        priority = age + 20 * len(events) + 10 * person.get('importance', 1)
        ranked.append((priority, person, age, events))
    for _, person, age, events in sorted(ranked, key=lambda x: -x[0]):
        context = ', '.join(m['label'] + ' on ' + m['date'] for m in events)
        yield f"{person['name']} · {age} days since contact · {context or 'Follow-up due'}. Draft: Hi {person['name']}, how did {person['topic']} turn out?"


def decisions(data, today):
    for item in data['decisions']:
        review = date.fromisoformat(item['date']) + timedelta(days=183)
        yield f"{item['choice']} — rationale: {item['reason']}. Expected: {item['prediction']}. Review on {review}."
        yield 'Challenge the assumption: ' + item['assumption'] + '. What evidence would disprove it?'
        for alternative in item.get('alternatives', []):
            yield 'Alternative to compare — ' + alternative
        for risk in item.get('risks', []):
            yield 'Pre-mortem risk — ' + risk
        if review <= today:
            yield 'Outcome comparison — ' + str(item.get('actual', 'Record actual outcome and compare with prediction.'))


def meals(data, today):
    pantry = dict(data['pantry'])
    shopping, previous = {}, None
    for offset in range(7):
        day = today + timedelta(days=offset)
        if day.isoformat() in data['away']:
            yield f'{day} · Away'
            continue
        def cost(recipe):
            missing = sum(max(0,n-pantry.get(k,0)) for k,n in recipe['ingredients'].items())
            return (missing + (3 if recipe['name'] == previous else 0), recipe['name'])
        recipe = min(data['recipes'], key=cost)
        previous = recipe['name']
        yield f"{day} · {previous} · pantry-aware selection"
        for key, amount in recipe['ingredients'].items():
            used = min(pantry.get(key,0), amount)
            pantry[key] = pantry.get(key,0)-used
            if amount > used:
                shopping[key] = shopping.get(key,0)+amount-used
    for key in sorted(shopping, key=lambda k:(data['aisles'].get(k,'Other'),k)):
        yield f"Buy · {data['aisles'].get(key,'Other')} · {key} × {shopping[key]}"


def focus(data, today):
    from datetime import datetime
    def instant(value):
        return datetime.fromisoformat(today.isoformat() + 'T' + value if len(value) == 5 else value)
    blocks = sorted((instant(b['start']), instant(b['end'])) for b in data['blocks'])
    for start, end in blocks:
        if end <= start:
            yield f'Invalid focus interval {start} — correct before activation.'
            continue
        yield f"Focus {start} to {end} — proposed status: Focus time. Reply draft: I return at {end}. Urgent requests can use {data['urgent_channel']}."
    for message in data['messages']:
        yield ('Review immediately' if message.get('urgent') else 'Queue for after focus') + ' · ' + message['text']
    for (_, end), (start, _) in zip(blocks, blocks[1:]):
        if start < end:
            yield 'Overlapping focus blocks — merge before enabling status.'


def sops(data, today):
    yield '# ' + data['task']
    for i, step in enumerate(data['steps'], 1):
        yield f"{i}. {step['action']} | Owner: {step.get('owner','Confirm')} | Check: {step.get('check','Confirm result')}"
        if step.get('failure'):
            yield f"Exception at step {i} — {step['failure']}"
    yield 'Escalate missing access or failed checks to the process owner.'


def gifts(data, today):
    for occasion in sorted(data['occasions'], key=lambda o:o['date']):
        if 0 <= days(occasion['date'], today) <= 21:
            yield f"{occasion['name']} · {occasion['date']}"
            eligible = [g for g in occasion['ideas'] if g['price'] <= occasion['budget'] and g.get('available', True)]
            for gift in sorted(eligible, key=lambda x:(-len(x.get('tags',[])), x['price']))[:3]:
                yield f"{gift['name']} · ${gift['price']} · {gift['url']} · fit: {', '.join(gift.get('tags',[])) or 'Confirm preference'}"
            if not eligible:
                yield 'No available ideas within budget — collect another hint.'


def cards(data, today):
    due = sorted((c for c in data['cards'] if days(c['due'],today) <= 0), key=lambda c:c['due'])
    for card in due[:data.get('daily_limit', 10)]:
        yield f"Q {card['id']} · {card['question']} | Answer: {card['answer']}"
    yield f'{len(due)} cards due. After review, update each due date and interval.'


def returns(data, today):
    for order in data['orders']:
        if not order.get('delivered'):
            yield f"{order['item']} · Await delivery confirmation"
            continue
        end = date.fromisoformat(order['delivered']) + timedelta(days=order['window_days'])
        left = (end-today).days
        if left <= 5:
            label = 'Expired' if left < 0 else 'Due today' if left == 0 else 'Action needed'
            yield f"{order['item']} · {label} · deadline {end} · {left} days left · {order['portal']} | Verify policy before returning"


def premortem(data, today):
    tasks = {t['id']: t for t in data['tasks']}
    def cycle(key, visiting, visited):
        if key in visiting:
            return True
        if key in visited or key not in tasks:
            return False
        visiting.add(key)
        found = any(cycle(d, visiting, visited) for d in tasks[key].get('depends', []))
        visiting.remove(key)
        visited.add(key)
        return found
    visited = set()
    if any(cycle(k,set(),visited) for k in tasks):
        yield 'High risk · Dependency cycle detected. Break the cycle before scheduling.'
    for key, task in tasks.items():
        if not task.get('owner'):
            yield f'{key} · Assign an owner before kickoff.'
        if not task.get('stakeholder'):
            yield f'{key} · Identify the accepting stakeholder.'
        for dep in task.get('depends', []):
            if dep not in tasks:
                yield f'{key} · Missing dependency {dep}.'
            elif tasks[dep]['end'] > task['start']:
                yield f'{key} · Dependency {dep} ends after start. Move the start or split delivery.'
        if task['end'] < task['start']:
            yield f'{key} · End precedes start. Correct timeline.'


def shutdown(data, today):
    yield 'Wins — ' + ', '.join(data['wins'])
    tomorrow = today + timedelta(days=1)
    remaining = sorted((t for t in data['tasks'] if not t['done']), key=lambda t:t.get('priority', 99))
    budget = data.get('tomorrow_minutes', 240)
    for task in remaining:
        minutes = task['minutes']
        if minutes <= budget:
            yield f"Proposed {tomorrow} · {task['title']} · {minutes} min"
            budget -= minutes
        else:
            yield f"Backlog · {task['title']} · exceeds remaining focus budget"
    yield 'Review open tabs before closing them. Save unfinished work.'
    yield 'Log one win from today before signing off.'


AGENTS = {f.__name__: f for f in [relationships, decisions, meals, focus, sops, gifts, cards, returns, premortem, shutdown]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('agent', choices=AGENTS)
    parser.add_argument('input', type=Path)
    parser.add_argument('--date', type=date.fromisoformat, default=date.today())
    parser.add_argument('--output', type=Path)
    parser.add_argument('--feedback', type=Path, help='JSON file of reviewed report lines to suppress')
    parser.add_argument('--legacy-summary', action='store_true', help='Include the original short summary')
    parser.add_argument('--insights-json', type=Path, help='Write structured decision support to this file')
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    from personal_planning import ANALYZERS, render
    findings = ANALYZERS[args.agent](data, args.date)
    reviewed = set(json.loads(args.feedback.read_text())) if args.feedback else set()
    findings = [item for item in findings if item['subject'] not in reviewed]
    report = '# ' + args.agent.replace('_',' ').title() + '\n\n' + render(findings)
    if args.legacy_summary:
        rows = [r for r in AGENTS[args.agent](data, args.date) if r not in reviewed]
        report += '\n## Original summary\n\n' + '\n'.join('- ' + r for r in rows) + '\n'
    if args.insights_json:
        args.insights_json.write_text(json.dumps(findings, indent=2, ensure_ascii=False) + '\n')
    if args.output:
        args.output.write_text(report)
    else:
        print(report)


if __name__ == '__main__':
    main()
