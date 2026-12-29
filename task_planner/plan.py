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
    from review_tools import effort_budget
    ranked = [dict(text=t, priority=classify(t)[0], minutes=classify(t)[2]) for t in tasks]
    budget = int(__import__('os').getenv('FOCUS_MINUTES', '240'))
    selected, deferred, remaining = effort_budget(ranked, budget)
    report.append(f'Daily focus budget: {budget} min · {remaining} min unallocated in selection')
    for row in deferred:
        report.append(f"- **Backlog** · daily budget · {row['minutes']} min — {row['text']}")
    for task in [r['text'] for r in selected]:
        priority, group, minutes = classify(task)
        length = timedelta(minutes=minutes)
        slot = 'Backlog'
        for i in range(7):
            day = now.date() + timedelta(days=i)
            if group == 'Someday' or day.weekday() >= 5 or minutes > 480:
                continue
            start = datetime.combine(day, time(9), zone)
            stop = start + timedelta(hours=8)
            while start + length <= stop:
                end = start + length
                if start >= now and all(end <= a or start >= b for a, b in busy):
                    busy.append((start, end))
                    slot = f'{start:%a %d %b %H:%M}–{end:%H:%M}'
                    event = Event()
                    event.add('summary', task)
                    event.add('uid', sha256(task.encode()).hexdigest() + '@focus.local')
                    event.add('dtstamp', now)
                    event.add('dtstart', start)
                    event.add('dtend', end)
                    cal.add_component(event)
                    break
                start += timedelta(minutes=15)
            if slot != 'Backlog':
                break
        report.append(f'- **{slot}** · {group} · {minutes} min — {task}')
    (folder / 'plan.md').write_text('\n'.join(report) + '\n')
    (folder / 'focus.ics').write_bytes(cal.to_ical())
