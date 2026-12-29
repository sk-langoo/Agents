"""Shared read-only inputs and polling for the three productivity agents."""
import argparse
import imaplib
import os
import time
from datetime import datetime, timedelta
from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo


def calendar_events(folder, start, end):
    from icalendar import Calendar
    import recurring_ical_events

    feed = os.getenv('CALENDAR_URL') if folder.name != 'example' else None
    if feed:
        if not feed.startswith('https://'):
            raise ValueError('Use HTTPS for the calendar feed')
        with urlopen(feed, timeout=20) as response:
            raw = response.read(5_000_001)
    else:
        raw = (folder / 'calendar.ics').read_bytes()
    if len(raw) > 5_000_000 or b'BEGIN:VCALENDAR' not in raw:
        raise ValueError('Invalid or oversized calendar')
    return recurring_ical_events.of(Calendar.from_ical(raw)).between(start, end)


def local(value, zone):
    if not isinstance(value, datetime):
        return datetime.combine(value, datetime.min.time(), zone)
    return value.astimezone(zone) if value.tzinfo else value.replace(tzinfo=zone)


def messages(folder):
    from bs4 import BeautifulSoup

    def parse(raw):
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        part = msg.get_body(('plain', 'html'))
        body = part.get_content() if part else ''
        if part and part.get_content_subtype() == 'html':
            body = BeautifulSoup(body, 'html.parser').get_text(' ', strip=True)
        return msg, ' '.join(body.split())

    for file in sorted((folder / 'mail').glob('*.eml')):
        yield parse(file.read_bytes())
    if folder.name == 'example' or not os.getenv('IMAP_HOST'):
        return
    with imaplib.IMAP4_SSL(os.environ['IMAP_HOST'], timeout=25) as box:
        box.login(os.environ['MAIL_USER'], os.environ['MAIL_PASSWORD'])
        if box.select(os.getenv('MAIL_FOLDER', 'INBOX'), readonly=True)[0] != 'OK':
            raise RuntimeError('Mailbox unavailable')
        status, ids = box.search(None, 'ALL')
        if status != 'OK':
            raise RuntimeError('Mailbox search failed')
        for number in ids[0].split()[-200:]:
            status, data = box.fetch(number, '(BODY.PEEK[])')
            if status != 'OK':
                raise RuntimeError('Message retrieval failed')
            yield parse(data[0][1])


def run(action):
    parser = argparse.ArgumentParser()
    parser.add_argument('workspace', type=Path)
    parser.add_argument('--watch', type=int, metavar='SECONDS')
    parser.add_argument('--at', help='ISO timestamp for offline examples')
    args = parser.parse_args()
    demo = args.workspace.name == 'example'
    if args.at and (not demo or args.watch):
        parser.error('--at requires a single example run')
    if not args.workspace.is_dir():
        parser.error('Workspace directory missing')
    zone = ZoneInfo('UTC' if demo else os.environ['AGENT_TZ'])
    while True:
        now = local(datetime.fromisoformat(args.at), zone) if args.at else datetime.now(zone)
        try:
            action(args.workspace, now, demo)
        except Exception as error:
            if not args.watch:
                raise
            print('Cycle failed:', type(error).__name__, flush=True)
        if not args.watch:
            return
        time.sleep(max(15, args.watch))
