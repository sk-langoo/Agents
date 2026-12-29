from datetime import datetime, time, timedelta
import re
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
from icalendar import Calendar, Event
from productivity import calendar_events, local

GROUPS = {
    'Someday': r'someday|maybe|eventually',
    'Errands': r'buy|pick up|pharmacy|groceries|return',
    'Work': r'client|launch|budget|report|proposal|team|review|project|work',
}


def capture(folder):
    for file in sorted((folder / 'inbox').iterdir()):
        if file.suffix.lower() in ('.wav', '.m4a', '.mp3'):
            transcript = file.with_suffix(file.suffix + '.txt')
            if not transcript.exists() or file.stat().st_mtime > transcript.stat().st_mtime:
                with TemporaryDirectory() as temp:
                    subprocess.run(['whisper', str(file), '--model', 'base',
                                         '--output_format', 'txt', '--output_dir', temp],
                                        check=True, timeout=600)
                    transcript.write_text((Path(temp) / (file.stem + '.txt')).read_text())
    for file in sorted((folder / 'inbox').glob('*.txt')):
        yield from re.split(r'[\n;]+|(?<=[.!?])\s+|,\s+(?:and |then )?', file.read_text())


def classify(text):
    lower = text.lower()
    group = next((g for g, pattern in GROUPS.items() if re.search(r'\b(' + pattern + r')\b', lower)), 'Personal')
    match = re.search(r'\b(\d+)\s*(min(?:utes?)?|m|hours?|h)\b', lower)
    minutes = int(match[1]) * (60 if match[2].startswith('h') else 1) if match else (
        60 if re.search('draft|write|analyze|prepare', lower) else 15 if re.search('call|email|buy', lower) else 30)
    priority = 0 if re.search(r'\b(urgent|asap|today|critical)\b', lower) else 1 if 'tomorrow' in lower else 2
    return priority, group, max(minutes, 5)


def schedule(folder, now, demo):
    zone = now.tzinfo
    horizon = now + timedelta(days=8)
    busy = []
    for event in calendar_events(folder, now, horizon):
        if event.get('status') == 'CANCELLED' or event.get('transp') == 'TRANSPARENT':
            continue
        busy.append((local(event.start, zone), local(event.end, zone)))
    cal = Calendar()
    cal.add('prodid', '-//Personal Task Planner//EN')
    cal.add('version', '2.0')
    report = ['# Focus plan', '', 'Times in ' + str(zone), '']
    tasks = dict.fromkeys(t.strip() for t in capture(folder) if t.strip())
    import json
    import os
    from focus_scheduler import allocate
    ranked = []
    for task in tasks:
        priority, group, minutes = classify(task)
        ranked.append(dict(text=task, priority=priority, group=group, minutes=minutes))
    budget = int(os.getenv('FOCUS_MINUTES', '240'))
    settings = folder / 'planning.json'
    config = json.loads(settings.read_text()) if settings.exists() else {}
    placed, rejected = allocate(ranked, busy, now, budget, config)
    report.append(f'Daily focus budget: {budget} min')
    for row in sorted(ranked, key=lambda r:(r['priority'], r['text'])):
        task, group, minutes = row['text'], row['group'], row['minutes']
        if task in placed:
            start, end = placed[task]
            slot = f'{start:%a %d %b %H:%M}–{end:%H:%M}'
            event = Event()
            event.add('summary', task)
            event.add('uid', sha256(task.encode()).hexdigest() + '@focus.local')
            event.add('dtstamp', now)
            event.add('dtstart', start)
            event.add('dtend', end)
            cal.add_component(event)
        else:
            slot = 'Backlog · ' + rejected[task]
        report.append(f'- **{slot}** · {group} · {minutes} min — {task}')
    from datetime import date
    late = {}
    for task, (_, end) in placed.items():
        match = re.search(r'\b20\d\d-\d\d-\d\d\b', task)
        if match:
            try:
                if end.date() > date.fromisoformat(match[0]):
                    late[task] = match[0]
            except ValueError:
                pass
    review = json.dumps(dict(proposed={k: [a.isoformat(), b.isoformat()] for k,(a,b) in placed.items()},
                             backlog=rejected, scheduled_after_due_date=late), indent=2) + '\n'
    (folder / 'schedule-review.json').write_text(review)
    from workflow_intelligence import task_risk, section
    report.extend(section('Deadline review', task_risk(tasks, now, budget)))
    (folder / 'plan.md').write_text('\n'.join(report) + '\n')
    (folder / 'focus.ics').write_bytes(cal.to_ical())
