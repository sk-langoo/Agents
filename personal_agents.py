"""Offline personal workflows. Each accepts a JSON workspace and writes a review."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import re


def days(value, today):
    return (date.fromisoformat(value) - today).days


def relationships(data, today):
    for person in data['people']:
        age = -days(person['last_contact'], today)
        if age >= 60:
            yield f"{person['name']} · {age} days since contact. Draft: Hi {person['name']}, how did {person['topic']} turn out?"
        for milestone in person.get('milestones', []):
            if 0 <= days(milestone['date'], today) <= 14:
                yield f"{person['name']} · {milestone['label']} on {milestone['date']}. Consider a personal note."


def decisions(data, today):
    for item in data['decisions']:
        review = date.fromisoformat(item['date']) + timedelta(days=183)
        yield f"{item['choice']} — rationale: {item['reason']}. Expected: {item['prediction']}. Review on {review}."
        yield 'Challenge the assumption: ' + item['assumption'] + '. What evidence would disprove it?'
        if review <= today:
            yield 'Review due — record the actual outcome and compare it with the prediction.'


def meals(data, today):
    pantry = dict(data['pantry'])
    shopping = {}
    for offset in range(7):
        day = today + timedelta(days=offset)
        if day.isoformat() in data['away']:
            yield f'{day} · Away'
            continue
        recipe = min(data['recipes'], key=lambda r: sum(max(0, n-pantry.get(k,0)) for k,n in r['ingredients'].items()))
        yield f"{day} · {recipe['name']}"
        for key, amount in recipe['ingredients'].items():
            used = min(pantry.get(key, 0), amount)
            pantry[key] = pantry.get(key, 0)-used
            if amount > used:
                shopping[key] = shopping.get(key,0)+amount-used
    for key in sorted(shopping, key=lambda k:(data['aisles'].get(k,'Other'),k)):
        yield f"Buy · {data['aisles'].get(key,'Other')} · {key} × {shopping[key]}"


def focus(data, today):
    for block in data['blocks']:
        yield f"Focus {block['start']} to {block['end']} — proposed status: Focus time. Reply draft: I return at {block['end']}. Urgent requests can use {data['urgent_channel']}."
    for message in data['messages']:
        yield ('Review immediately' if message.get('urgent') else 'Queue for after focus') + ' · ' + message['text']


def sops(data, today):
    yield '# ' + data['task']
    for i, step in enumerate(data['steps'], 1):
        yield f"{i}. {step['action']} | Owner: {step.get('owner','Confirm')} | Check: {step.get('check','Confirm result')}"
    yield 'Escalate missing access or failed checks to the process owner.'


def gifts(data, today):
    for occasion in data['occasions']:
        if 0 <= days(occasion['date'], today) <= 21:
            yield f"{occasion['name']} · {occasion['date']}"
            for gift in sorted(occasion['ideas'], key=lambda x:x['price']):
                if gift['price'] <= occasion['budget']:
                    yield f"{gift['name']} · ${gift['price']} · {gift['url']}"
                    if sorted(occasion['ideas'], key=lambda x:x['price']).index(gift) >= 2:
                        break


def cards(data, today):
    for card in data['cards']:
        if days(card['due'], today) <= 0:
            yield f"Q {card['id']} · {card['question']} | Answer: {card['answer']}"
    yield 'After review, update the card due date and interval in the source.'


def returns(data, today):
    for order in data['orders']:
        if not order.get('delivered'):
            yield f"{order['item']} · Await delivery confirmation"
            continue
        end = date.fromisoformat(order['delivered']) + timedelta(days=order['window_days'])
        left = (end-today).days
        if left <= 5:
            yield f"{order['item']} · deadline {end} · {left} days left · {order['portal']} | Verify policy before returning"


def premortem(data, today):
    tasks = {t['id']: t for t in data['tasks']}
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
    for task in data['tasks']:
        if not task['done']:
            yield f"Proposed {tomorrow} · {task['title']} · {task['minutes']} min"
    yield 'Review open tabs before closing them. Save unfinished work.'
    yield 'Log one win from today before signing off.'


AGENTS = {f.__name__: f for f in [relationships, decisions, meals, focus, sops, gifts, cards, returns, premortem, shutdown]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('agent', choices=AGENTS)
    parser.add_argument('input', type=Path)
    parser.add_argument('--date', type=date.fromisoformat, default=date.today())
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    rows = list(AGENTS[args.agent](json.loads(args.input.read_text()), args.date))
    report = '# ' + args.agent.replace('_',' ').title() + '\n\n' + '\n'.join('- '+r for r in rows) + '\n'
    if args.output:
        args.output.write_text(report)
    else:
        print(report)


if __name__ == '__main__':
    main()
