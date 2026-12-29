from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch
from openpyxl import load_workbook
from icalendar import Calendar
from meeting_prep.brief import prepare
from task_planner.plan import schedule
from receipt_tracker.ledger import track, review

NOW = datetime(2027, 1, 4, 9, tzinfo=timezone.utc)


class Examples(unittest.TestCase):
    def copy(self, name):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / 'example'
        shutil.copytree(Path(name) / 'example', folder, ignore=shutil.ignore_patterns('briefs', '*.xlsx', '*.sqlite'))
        return folder

    def test_window_and_context(self):
        root = self.copy('meeting_prep')
        prepare(root, NOW.replace(hour=8), True)
        self.assertFalse(list((root / 'briefs').glob('*')))
        prepare(root, NOW, True)
        with patch('meeting_prep.brief.messages', side_effect=AssertionError):
            prepare(root, NOW, True)
        path, = (root / 'briefs').glob('*')
        text = path.read_text()
        self.assertEqual(text.count('\n- '), 5)
        for term in ('baseline', 'two-site', 'second lab'):
            self.assertIn(term, text)

    def test_internal_only(self):
        root = self.copy('meeting_prep')
        path = root / 'calendar.ics'
        path.write_text(path.read_text().replace('northwind.test', 'acme.test'))
        prepare(root, NOW, True)
        self.assertFalse(list((root / 'briefs').glob('*')))

    def test_conflict_and_backlog(self):
        root = self.copy('task_planner')
        schedule(root, NOW, True)
        events = Calendar.from_ical((root / 'focus.ics').read_bytes()).walk('VEVENT')
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0].start, NOW.replace(hour=10, minute=30))
        self.assertIn('Backlog', (root / 'plan.md').read_text())
        for a in events:
            for b in events:
                if a is not b:
                    self.assertTrue(a.end <= b.start or a.start >= b.end)

    def test_receipts(self):
        root = self.copy('receipt_tracker')
        track(root, NOW, True)
        track(root, NOW, True)
        book = load_workbook(root / 'ledger.xlsx')
        self.assertEqual(book['Ledger'].max_row, 4)
        self.assertEqual(book['Review'].max_row, 3)
        self.assertIn('Increase', book['Review']['G2'].value)
        self.assertIn('duplicate', book['Review']['G3'].value)

    def test_currency_and_type(self):
        rows = [('id', '2026-01-01', 'Shop', kind, 'Subscriptions', unit, amount, '')
                for kind, unit, amount in [('Charge','USD','2'), ('Invoice','USD','2'), ('Charge','EUR','3')]]
        self.assertFalse(any(row[6] for row in review(rows)))
