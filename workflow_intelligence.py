"""Traceable, deterministic analysis for the connected productivity workflows."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import re
from statistics import median
import json


def section(title, rows):
    return ['## ' + title, '```json\n' + json.dumps(rows, indent=2, ensure_ascii=False, default=str) + '\n```']


def reading(documents, projects):
    coverage = {}
    for title, project in projects.items():
        terms = {t.casefold() for t in project['keywords']}
        hits = {}
        for key, (_, lines) in documents.items():
            text = ' '.join(lines).casefold()
            found = sorted(t for t in terms if re.search(r'(?<!\w)' + re.escape(t) + r'(?!\w)', text))
            if found:
                hits[key] = found
        coverage[title] = dict(sources=hits, uncovered=sorted(terms - {t for v in hits.values() for t in v}))
    reuse = defaultdict(list)
    for title, item in coverage.items():
        for key in item['sources']:
            reuse[key].append(title)
    return dict(projects=coverage, cross_project_sources={k:v for k,v in reuse.items() if len(v)>1},
                note='Keyword coverage is a research lead. Check excerpts for relevance.')


def meeting(history, notes, external):
    from fieldwork import related
    records = [(str(i), text) for i,text in enumerate(notes)]
    questions = []
    query = ' '.join(external) + ' ' + ' '.join(subject + ' ' + body for _, subject, body in history)
    for _, key, text, terms in related(query, records):
        questions.append(dict(source=notes[int(key)][:160], shared_terms=terms[:5]))
    return dict(correspondence_count=len(history), relevant_notes=questions[:3],
                evidence_gaps=['No recent correspondence'] if not history else [],
                next_step='Confirm the decision owner and desired outcome before the call.')


def task_risk(tasks, now, budget):
    overdue, deadlines = [], []
    for task in tasks:
        match = re.search(r'\b(20\d\d-\d\d-\d\d)\b', task)
        if match:
            try:
                due = date.fromisoformat(match[1])
            except ValueError:
                continue
            days = (due-now.date()).days
            (overdue if days < 0 else deadlines).append(dict(task=task, due=due, days=days))
    return dict(overdue=sorted(overdue, key=lambda r:r['days']),
                upcoming=sorted(deadlines, key=lambda r:r['days']), focus_budget=budget,
                note='Dates are extracted from explicit ISO dates only.')


def spending(rows):
    groups = defaultdict(list)
    for r in rows:
        day, vendor, kind, category, currency, amount = r[:6]
        if kind == 'Charge' and category == 'Subscriptions' and amount is not None and currency:
            groups[vendor.casefold(), currency].append((day, Decimal(str(amount))))
    out = []
    for (vendor,currency), charges in sorted(groups.items()):
        charges = sorted(set(charges))  # Ignore repeated copies of the same charge.
        if len(charges) < 2:
            continue
        values = [amount for _,amount in charges[:-1]]
        baseline = median(values)
        deviation = median(abs(v-baseline) for v in values)
        day, latest = charges[-1]
        difference = latest-baseline
        try:
            dates = [date.fromisoformat(d) for d, _ in charges]
            gaps = [(b-a).days for a,b in zip(dates, dates[1:])]
            cadence = round(median(gaps), 1) if gaps else None
        except ValueError:
            cadence = None
        out.append(dict(vendor=vendor, currency=currency, date=day, median_gap_days=cadence, baseline=str(baseline),
                        latest=str(latest), delta=str(difference),
                        review=difference > max(Decimal('1'), baseline*Decimal('0.05'), 3*deviation)))
    return out


def goals_review(goals, totals, completed, quarter, today):
    elapsed = (today-quarter).days + 1
    # Compute the actual quarter boundary, including year rollover.
    month = quarter.month + 3
    next_quarter = date(quarter.year + (month-1)//12, (month-1)%12+1, 1)
    fraction = min(1, elapsed/(next_quarter-quarter).days)
    rows = []
    for name, goal in goals.items():
        count = sum(r['goal']==name and str(quarter)<=r['date']<=str(today) for r in completed)
        target = goal['target']
        rows.append(dict(goal=name, completed=count, target=target, expected_to_date=round(target*fraction, 2),
                         schedule_gap=round(count-target*fraction, 2),
                         scheduled_hours=round(totals.get(name, 0), 2), weekly_target_hours=goal['hours']))
    return sorted(rows, key=lambda r:r['schedule_gap'])


def note_map(records):
    from fieldwork import related
    links = {}
    for key, text in records:
        links[key] = [dict(note=path, score=round(score, 3), terms=terms[:5])
                      for score,path,_,terms in related(text, [(k,v) for k,v in records if k != key])[:5]]
    incoming = defaultdict(int)
    for items in links.values():
        for item in items:
            incoming[item['note']] += 1
    return dict(links=links, orphan_notes=[k for k in links if not incoming[k]],
                note='Links are vocabulary matches. Review before merging notes.')


def draft_review(points, records):
    from fieldwork import related
    result = []
    for point in points:
        hits = related(point, records)[:3]
        result.append(dict(claim=point, sources=[dict(source=k, score=round(score, 3), terms=terms[:5])
                          for score,k,_,terms in hits], needs_evidence=not hits))
    return result


def travel_risk(holds, issues):
    ordered = sorted(holds, key=lambda h:h[2])
    conflicts = []
    for i, (key, _, a, b) in enumerate(ordered):
        for other, _, c, d in ordered[i+1:]:
            if c >= b:
                break
            conflicts.append(dict(first=key, second=other, overlap_minutes=(min(b,d)-c).total_seconds()/60))
    return dict(transit_conflicts=conflicts, unresolved=issues,
                note='Transit estimates come from supplied booking data.')


def renewal_risk(reminders, today):
    result = []
    for key, title, due, notify in reminders:
        days = (due-today).days
        result.append(dict(reference=key, title=title, days_until_notice=days,
                           action='Review now' if days <= 14 else 'Monitor', reminder=str(notify)))
    return sorted(result, key=lambda r:r['days_until_notice'])
