"""Shared output, retrieval and calendar helpers."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import math
import re
from icalendar import Calendar, Event, Alarm


def save(root, name, data):
    target = root / 'generated' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = data if isinstance(data, bytes) else data.encode()
    if target.exists() and target.read_bytes() == raw:
        return
    temp = target.with_suffix(target.suffix + '.part')
    temp.write_bytes(raw)
    temp.replace(target)
    print(target, flush=True)


def words(text):
    stop = set('this that with from have your into about their there will before after should would were what when where which been more these some they also then need'.split())
    return Counter(w for w in re.findall(r'[^\W\d_]{4,}', text.casefold()) if w not in stop)


def related(query, records):
    q = words(query)
    counts = Counter(w for _, text in records for w in words(text))
    ranked = []
    for key, text in records:
        v = words(text)
        common = q.keys() & v.keys()
        if common:
            score = sum(1 + math.log(len(records) / counts[w]) for w in sorted(common))
            ranked.append((score / math.sqrt(len(v)), key, text, sorted(common)))
    return sorted(ranked, key=lambda row: (-row[0], row[1]))


def calendar(rows):
    cal = Calendar()
    cal.add('prodid', '-//Personal Agents//EN')
    cal.add('version', '2.0')
    for key, title, start, end in rows:
        event = Event()
        event.add('uid', sha256(key.encode()).hexdigest() + '@agents.local')
        event.add('dtstamp', datetime.now(timezone.utc))
        event.add('summary', title)
        event.add('dtstart', start)
        event.add('dtend', end)
        if not isinstance(start, datetime):
            alarm = Alarm()
            alarm.add('action', 'DISPLAY')
            alarm.add('description', title)
            alarm.add('trigger', timedelta(hours=9))
            event.add_component(alarm)
        cal.add_component(event)
    return cal.to_ical()
