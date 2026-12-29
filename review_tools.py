"""Reusable evidence and planning checks for local agent outputs."""
from collections import Counter
from datetime import date
import re


def evidence_gaps(points, records):
    """Identify draft claims with no shared significant words in source material."""
    from fieldwork import related
    return [(point, [row[1] for row in related(point, records)[:2]]) for point in points]


def tag_quality(tags, notes):
    counts = Counter(tag.casefold() for group in notes for tag in set(group))
    return [(tag, counts[tag.casefold()]) for tag in tags]


def effort_budget(tasks, capacity):
    """Select highest priority work within a finite focus budget."""
    selected, deferred = [], []
    for task in sorted(tasks, key=lambda t: (t['priority'], t['minutes'])):
        if task['minutes'] <= capacity:
            selected.append(task)
            capacity -= task['minutes']
        else:
            deferred.append(task)
    return selected, deferred, capacity


def price_changes(rows):
    """Compare normalized subscription charges within each vendor and currency."""
    previous, alerts = {}, []
    for row in sorted(rows, key=lambda r:r['date']):
        key = row['vendor'].casefold(), row['currency']
        amount = row['amount']
        if key in previous and amount > previous[key]:
            alerts.append((key, previous[key], amount, amount - previous[key]))
        previous[key] = amount
    return alerts


def time_conflicts(events):
    ordered = sorted(events, key=lambda e:e['start'])
    return [(a['id'], b['id']) for i,a in enumerate(ordered)
            for b in ordered[i+1:] if b['start'] < a['end'] and a['start'] < b['end']]


def reading_coverage(documents, terms):
    return {term: [key for key, text in documents if re.search(r'\b'+re.escape(term)+r'\b', text, re.I)]
            for term in terms}


def meeting_questions(notes):
    return [line.strip() for note in notes for line in note.splitlines()
            if line.strip().endswith('?')][:3]
