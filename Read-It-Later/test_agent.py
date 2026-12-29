import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from agent import brief, fetch, extract, synthesize

PROFILE = {'Planning': {'question': 'What changed?', 'keywords': ['delay']}}


class ReadingTests(unittest.TestCase):
    def test_ranking_duplicates_and_unmatched(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ['one.txt', 'two.md']:
                (root / name).write_text('A delay affected the shipment from Boston.')
            (root / 'three.html').write_text('<script>delay</script><p>New plans cover the next two quarters.</p>')
            (root / 'four.eml').write_text('Subject: Plan\n\nA second delay affected the transit schedule.')
            report = brief(root, PROFILE)
            self.assertIn('Shared topic **delay**', report)
            self.assertEqual(report.count('Boston'), 1)
            self.assertIn('Outside current interests', report)
            self.assertIn('duplicate', report)

    def test_bad_pdf_and_link_do_not_hide_good_notes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'broken.pdf').write_bytes(b'%PDF-1.4\n%%EOF')
            (root / 'link.url').write_text('https://example.com')
            (root / 'note.txt').write_text('This delay was caused by a missed departure.')
            with patch('agent.fetch') as web:
                summary = brief(root, PROFILE)
                web.assert_not_called()
            self.assertIn('missed departure', summary)
            self.assertIn('broken.pdf', summary)
            self.assertIn('Enable --web', summary)

    def test_reject_local_urls(self):
        for url in ['https://127.0.0.1', 'http://example.com', 'https://[::1]']:
            with self.assertRaises(ValueError):
                fetch(url)

    def test_html_removes_navigation(self):
        self.assertEqual(extract(b'<nav>Subscribe</nav><main>Body</main>', '.html'), 'Body')

    def test_local_model_citations(self):
        from io import BytesIO
        with patch('agent.build_opener') as opener:
            opener.return_value.open.return_value = BytesIO(b'{"response":"Review delays [S9]"}')
            with self.assertRaises(ValueError):
                synthesize('example', PROFILE, {'S1': ['A delay']})
