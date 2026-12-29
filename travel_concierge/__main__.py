from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.request import urlopen
from urllib.parse import urlencode
import json
import os
import re
from fieldwork import calendar, save
from productivity import run, messages


def fetch(url):
    with urlopen(url, timeout=12) as response:
        return json.load(response)


def status(code, day, alerts, demo):
    key = None if demo else os.getenv('AVIATIONSTACK_KEY')
    if not key:
        return alerts.get(code + '/' + day)
    params = urlencode(dict(access_key=key, flight_iata=code, flight_date=day))
    results = fetch('https://api.aviationstack.com/v1/flights?' + params)['data']
    if len(results) == 1:
        flight = results[0]
        return dict(state=flight['flight_status'], delay=flight['departure'].get('delay'))


def forecast(place, day, config):
    lat, lon = config['coordinates'][place]
    query = urlencode(dict(latitude=lat, longitude=lon, timezone='auto', start_date=day,
                           end_date=day, daily='temperature_2m_min,precipitation_sum'))
    data = fetch('https://api.open-meteo.com/v1/forecast?' + query)['daily']
    return data['temperature_2m_min'][0], data['precipitation_sum'][0]


def plan(root, now, demo):
    config = json.loads((root / 'trip.json').read_text())
    bookings, issues = {}, []
    for msg, body in messages(root):
        subject = str(msg.get('Subject', ''))
        match = re.search(r'\b(flight|hotel|restaurant)\b', subject + ' ' + body, re.I)
        if not match:
            continue
        try:
            kind = match[1].lower()
            fields = {k.lower(): v.strip() for k, v in re.findall(r'(\w+):\s*([^;]+)', body)}
            ref = fields['booking']
            stamp = parsedate_to_datetime(msg['Date']).timestamp()
            if ref not in bookings or stamp > bookings[ref][0]:
                bookings[ref] = stamp, kind, fields, subject
        except (TypeError, ValueError, KeyError, AttributeError):
            issues.append(subject + ' — verify booking details')
    timeline, holds, pack = [], [], set()
    for ref, (_, kind, fields, subject) in bookings.items():
        if 'cancel' in subject.lower() or fields.get('status', '').lower() in ('cancelled', 'canceled'):
            issues.append(ref + ' — cancellation notice')
            continue
        try:
            start = datetime.fromisoformat(fields['start'])
            if start.tzinfo is None:
                raise ValueError()
            place, name = fields['city'], fields['name']
            minutes = int(fields.get('transit', config['transit'][kind]))
            if not 0 <= minutes <= 1440:
                raise ValueError()
        except (KeyError, ValueError):
            issues.append(ref + ' — check date, city or transit')
            continue
        day = start.date().isoformat()
        detail = ''
        if kind == 'flight':
            try:
                info = status(name, day, config.get('flights', {}), demo)
            except Exception:
                info = None
            if info and str(info['state']).lower() in ('cancelled', 'canceled'):
                issues.append(ref + ' — flight cancelled')
                continue
            detail = ' · status unavailable' if not info else ' · ' + info['state']
            if info and info.get('delay') is not None:
                detail += f' · departure delay {info["delay"]} min'
        try:
            cold, rain = (forecast(place, day, config) if not demo and os.getenv('LIVE_WEATHER') == '1'
                          else config['weather'][place + '/' + day])
            gear = ['warm layer' if cold < 12 else 'light layers']
            if rain > 0:
                gear.append('rain shell')
            pack.add(f'{place} · {day} · low {cold} °C · {rain} mm — ' + ', '.join(gear))
        except Exception:
            pack.add(f'{place} · {day} — forecast unavailable')
        timeline.append((start, f'{start.isoformat()} · {kind} · {name} · {place} · {ref}{detail}'))
        if minutes:
            holds.append((ref, 'Transit to ' + name, start - timedelta(minutes=minutes), start))
    from review_tools import time_conflicts
    intervals = [dict(id=key, start=a, end=b) for key, _, a, b in holds if isinstance(a, datetime)]
    for a,b in time_conflicts(intervals):
        issues.append(f'Transit overlap · {a} and {b}')
    lines = ['# Itinerary', *[v for _, v in sorted(timeline)], '## Packing', *sorted(pack), '## Check manually', *issues]
    from workflow_intelligence import travel_risk
    save(root, 'transit-risk.json', json.dumps(travel_risk(holds, issues), indent=2) + '\n')
    save(root, 'trip.md', '\n\n'.join(lines) + '\n')
    save(root, 'transit.ics', calendar(holds))


if __name__ == '__main__':
    run(plan)
