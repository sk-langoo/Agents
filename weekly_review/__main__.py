from datetime import timedelta, datetime, time
import csv
import json
from productivity import run, calendar_events, local
from fieldwork import save


def review(root, now, demo):
    goals = json.loads((root / 'goals.json').read_text())
    start = datetime.combine(now.date() - timedelta(days=6), time.min, now.tzinfo)
    totals = dict.fromkeys([*goals, 'Unassigned'], 0)
    blocks = []
    for event in calendar_events(root, start, now):
        if event.get('status') == 'CANCELLED' or event.get('transp') == 'TRANSPARENT':
            continue
        if not isinstance(event.start, datetime):
            continue
        a, b = max(start, local(event.start, now.tzinfo)), min(now, local(event.end, now.tzinfo))
        title = str(event.get('summary', '')).casefold()
        group = next((k for k, g in goals.items() if any(t.casefold() in title for t in g['keywords'])), 'Unassigned')
        if a < b:
            blocks.append((a, b, group))
    points = sorted({point for a, b, _ in blocks for point in (a, b)})
    for left, right in zip(points, points[1:]):
        active = {k for a, b, k in blocks if a <= left < b}
        for key in active:
            totals[key] += (right - left).total_seconds() / 3600 / len(active)
    with (root / 'completed.csv').open() as f:
        done = list(csv.DictReader(f))
    lines = [f'# Week in review · {start.date()} through {now.date()}',
             f'{sum(totals.values()):.1f} scheduled hours elapsed · {totals["Unassigned"]:.1f} unassigned']
    gaps = []
    quarter = now.date().replace(month=1 + 3 * ((now.month - 1) // 3), day=1)
    for name, goal in goals.items():
        tasks = [r for r in done if r['goal'] == name and quarter.isoformat() <= r['date'] <= str(now.date())]
        week = [r['task'] for r in done if r['goal'] == name and str(start.date()) <= r['date'] <= str(now.date())]
        lines.extend([f'## {name}', f'{len(tasks)} of {goal["target"]} quarterly milestones · {totals[name]:.1f} of {goal["hours"]} weekly hours',
                      'Completed this week — ' + (' / '.join(week) or 'None recorded')])
        if len(tasks) < goal['target']:
            gaps.append((goal['hours'] - totals[name], name, goal['next']))
    lines.append('## Capacity balance')
    for name, goal in goals.items():
        lines.append(f'{name} · {totals[name] - goal["hours"]:+.1f} hours versus plan')
    lines.append('## Journal')
    for file in sorted((root / 'journal').glob('*.md')):
        if str(start.date()) <= file.stem <= str(now.date()):
            lines.append(f'- {file.stem} · ' + ' '.join(file.read_text().split())[:250])
    ideas = [f'{name} — {action} ({max(0, gap):.1f} h below plan)' for gap, name, action in sorted(gaps, reverse=True)]
    if totals['Unassigned']:
        ideas.append('Review the largest unassigned calendar block and decide whether to keep it.')
    ideas += ['Choose one milestone to finish by Wednesday.', 'Reserve a distraction-free block for the next milestone.', 'Record one obstacle each evening.']
    lines += ['## Three changes for next week'] + [f'{i}. {v}' for i, v in enumerate(ideas[:3], 1)]
    from workflow_intelligence import goals_review
    from json import dumps
    analysis = goals_review(goals, totals, done, quarter, now.date())
    save(root, 'goal-trajectory.json', dumps(analysis, indent=2) + '\n')
    save(root, 'review.md', '\n\n'.join(lines) + '\n')


if __name__ == '__main__':
    import sys

    def friday(root, now, demo):
        if now.weekday() == 4 and now.hour >= 17:
            review(root, now, demo)

    run(friday if any(arg.split('=')[0] == '--watch' for arg in sys.argv) else review)
