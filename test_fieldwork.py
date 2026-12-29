from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch
from icalendar import Calendar
from weekly_review.__main__ import review
from second_brain.__main__ import organize
from first_draft.__main__ import draft
from travel_concierge.__main__ import plan
from renewal_coach.__main__ import coach

NOW = datetime(2027, 1, 8, 17, tzinfo=timezone.utc)


class WorkflowTests(unittest.TestCase):
    def sample(self, project):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return shutil.copytree(Path(project) / 'example', Path(tmp.name) / 'example',
                               ignore=shutil.ignore_patterns('generated'))

    def test_overlapping_events_and_dates(self):
        root = self.sample('weekly_review')
        file = root / 'calendar.ics'
        body = file.read_text()
        extra = body[body.index('BEGIN:VEVENT'):body.index('END:VCALENDAR')]
        file.write_text(body.replace('END:VCALENDAR', extra.replace('pilot@', 'second@').replace('Northwind pilot', 'Interview') + 'END:VCALENDAR'))
        (root / 'journal/2027-01-09.md').write_text('future')
        review(root, NOW, True)
        text = (root / 'generated/review.md').read_text()
        self.assertIn('1.0 scheduled hours', text)
        self.assertIn('0.5 of 4', text)
        self.assertNotIn('future', text)
        self.assertIn('3. Choose', text)

    def test_organizer_preserves_sources_and_code(self):
        root = self.sample('second_brain')
        source = root / 'Inbox/Planning.md'
        raw = source.read_text() + '~~~\n* literal\n~~~'
        source.write_text(raw)
        organize(root, NOW, True)
        output = (root / 'generated/Inbox/Planning.md').read_text()
        self.assertIn('[[Library/Resilience]]', output)
        self.assertNotIn('Discovery', output)
        self.assertIn('* literal', output)
        self.assertEqual(raw, source.read_text())
        organize(root, NOW, True)
        self.assertEqual(output, (root / 'generated/Inbox/Planning.md').read_text())

    def test_draft_provenance(self):
        root = self.sample('first_draft')
        draft(root, NOW, True)
        text = (root / 'generated/memo.md').read_text()
        self.assertIn('observations.md §2', text)
        self.assertIn('[Evidence needed]', text)
        self.assertEqual((root / 'generated/slides.md').read_text().count('Presenter notes'), 4)

    def test_travel(self):
        root = self.sample('travel_concierge')
        plan(root, NOW, True)
        text = (root / 'generated/trip.md').read_text()
        self.assertLess(text.index('XX123'), text.index('Harbor'))
        self.assertIn('rain shell', text)
        self.assertIn('35 min', text)
        holds = Calendar.from_ical((root / 'generated/transit.ics').read_bytes()).walk('VEVENT')
        self.assertEqual(len(holds), 3)
        self.assertIn(9000, [(e.end-e.start).total_seconds() for e in holds])

    def test_later_cancellation(self):
        root = self.sample('travel_concierge')
        (root / 'mail/update.eml').write_text('Date: Mon, 04 Jan 2027 12:00:00 +0000\nSubject: Flight cancelled\n\nBooking: F1;')
        plan(root, NOW, True)
        text = (root / 'generated/trip.md').read_text()
        self.assertNotIn('XX123', text)
        self.assertIn('cancellation notice', text)

    def test_provider_failure(self):
        root = self.sample('travel_concierge')
        with patch('travel_concierge.__main__.status', side_effect=TimeoutError):
            plan(root, NOW, True)
        self.assertIn('status unavailable', (root / 'generated/trip.md').read_text())

    def test_trial_and_unknown_dates(self):
        root = self.sample('renewal_coach')
        (root / 'mail/missing.eml').write_text('Date: Mon, 04 Jan 2027 12:00:00 +0000\nFrom: Shop\nSubject: Lease\n\nReference: X9;')
        coach(root, NOW, True)
        report = (root / 'generated/review.md').read_text()
        self.assertIn('trial · 2027-01-22', report)
        self.assertIn('Shop · X9', report)
        cal = Calendar.from_ical((root / 'generated/reminders.ics').read_bytes())
        self.assertEqual(len(cal.walk('VALARM')), 3)
        self.assertEqual(str(next(e.start for e in cal.walk('VEVENT') if 'Paper Studio' in e['summary'])), '2027-01-08')
