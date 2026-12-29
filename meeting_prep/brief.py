from datetime import timedelta
from email.message import EmailMessage
from email.utils import getaddresses, parsedate_to_datetime
from hashlib import sha256
import os
import smtplib
from urllib.request import urlopen
import xml.etree.ElementTree as ET

from productivity import calendar_events, local, messages


def headlines(folder, domains, now, demo):
    feed = None if demo else os.getenv('NEWS_RSS')
    if feed:
        if not feed.startswith('https://'):
            raise ValueError('Expected HTTPS news feed')
        with urlopen(feed, timeout=15) as response:
            raw = response.read(2_000_000)
    elif (folder / 'news.xml').exists():
        raw = (folder / 'news.xml').read_bytes()
    else:
        return 'No news feed configured'
    items = []
    for item in ET.fromstring(raw).iter('item'):
        title = item.findtext('title') or ''
        if not any(name in title.lower() for name in domains):
            continue
        date = parsedate_to_datetime(item.findtext('pubDate'))
        if timedelta() <= now - date <= timedelta(days=30):
            items.append((date, title, item.findtext('link') or ''))
    if not items:
        return 'No matching headline in the last 30 days'
    date, title, link = max(items)
    return f'{date.date()} · {title} {link}'


def send(body):
    user = os.environ['MAIL_USER']
    mail = EmailMessage()
    mail['From'] = mail['To'] = user
    mail['Subject'] = 'Meeting prep | ' + body.splitlines()[0][:100]
    mail.set_content(body)
    with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], 465, timeout=20) as smtp:
        smtp.login(user, os.environ['MAIL_PASSWORD'])
        smtp.send_message(mail, to_addrs=[user])


def prepare(folder, now, demo):
    internal = 'acme.test' if demo else os.environ['MY_DOMAIN'].lower()
    out = folder / 'briefs'
    out.mkdir(exist_ok=True)
    for event in calendar_events(folder, now, now + timedelta(minutes=31)):
        start = event.decoded('dtstart')
        if not hasattr(start, 'hour') or event.get('status') == 'CANCELLED':
            continue
        start = local(start, now.tzinfo)
        if not now < start <= now + timedelta(minutes=30):
            continue
        guests = event.get('attendee', [])
        guests = guests if isinstance(guests, list) else [guests]
        guests = guests + [event.get('organizer', '')]
        external = sorted({str(g).lower().removeprefix('mailto:') for g in guests
                           if '@' in str(g) and str(g).lower().split('@')[-1] != internal
                           and getattr(g, 'params', {}).get('PARTSTAT') != 'DECLINED'})
        if not external:
            continue
        uid = str(event['uid']) + start.isoformat()
        path = out / (sha256(uid.encode()).hexdigest()[:20] + '.md')
        if path.exists():
            continue
        history = []
        for msg, body in messages(folder):
            people = getaddresses([str(v) for k in ('From', 'To', 'Cc') for v in msg.get_all(k, [])])
            if any(addr.lower() in external for _, addr in people):
                try:
                    date = parsedate_to_datetime(msg['Date']) if msg['Date'] else None
                except (ValueError, TypeError):
                    continue
                if date and local(date, now.tzinfo) <= now:
                    history.append((local(date, now.tzinfo), str(msg['Subject']), body[:210]))
        notes = [f'{p.name} · {line[:180]}' for p in sorted((folder / 'notes').glob('*'))
                 if p.suffix in ('.md', '.txt') for line in p.read_text().splitlines()
                 if any(addr in line.lower() for addr in external)]
        brands = {addr.split('@')[1].split('.')[0] for addr in external}
        try:
            news = headlines(folder, brands, now, demo)
        except Exception:
            news = 'Feed unavailable. Verify updates manually.'
        previous = 'No matching correspondence'
        if history:
            date, subject, excerpt = max(history)
            previous = f'{date.date()} · {subject} — {excerpt}'
        rows = [f'Attendees — {", ".join(external)}', 'Latest email — ' + previous,
                'Notes — ' + (' / '.join(notes[:2]) or 'No matching notes'),
                'Recent headline — ' + news,
                'Ask — ' + str(event.get('description') or 'What decision and next step should we agree on?')[:220]]
        from review_tools import meeting_questions
        questions = meeting_questions(notes + [body for _, _, body in history])
        if questions:
            rows[-1] = 'Ask — ' + ' / '.join(questions)
        body = '# ' + ' '.join(str(event.get('summary', 'Meeting')).split()) + f' · {start:%H:%M %Z}\n\n'
        body += ''.join('- ' + ' '.join(row.split()) + '\n' for row in rows)
        from workflow_intelligence import meeting
        analysis = meeting(history, notes, external)
        import json
        body += '\n## Evidence coverage\n\n```json\n' + json.dumps(analysis, indent=2) + '\n```\n'
        if not demo and os.getenv('SMTP_HOST'):
            send(body)
        path.write_text(body)
        print(path)
