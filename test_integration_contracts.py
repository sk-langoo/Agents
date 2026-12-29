"""Offline adapter contract tests. No external accounts or network calls."""
from datetime import datetime, timezone
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
import json
import os

import productivity
from meeting_prep import brief
from travel_concierge import __main__ as travel


class IntegrationContracts(TestCase):
    def test_weather_request_and_response(self):
        payload = {'daily': {'temperature_2m_min': [8], 'precipitation_sum': [2]}}
        with patch.object(travel, 'urlopen', return_value=BytesIO(json.dumps(payload).encode())) as request:
            self.assertEqual(travel.forecast('London', '2027-01-04',
                             {'coordinates': {'London': [51.5, -0.12]}}), (8, 2))
        url = request.call_args.args[0]
        self.assertTrue(url.startswith('https://api.open-meteo.com/v1/forecast?'))
        self.assertIn('start_date=2027-01-04', url)

    def test_flight_status_contract(self):
        response = {'data': [{'flight_status': 'active', 'departure': {'delay': 15}}]}
        with patch.dict(os.environ, {'AVIATIONSTACK_KEY': 'test'}), patch.object(travel, 'fetch', return_value=response) as fetch:
            self.assertEqual(travel.status('XX123', '2027-01-04', {}, False),
                             {'state': 'active', 'delay': 15})
        self.assertIn('flight_iata=XX123', fetch.call_args.args[0])

    def test_imap_is_read_only_and_peek(self):
        raw = b'From: client@example.org\r\nSubject: Update\r\nContent-Type: text/plain\r\n\r\nHello'
        box = MagicMock()
        box.__enter__.return_value = box
        box.select.return_value = ('OK', [])
        box.search.return_value = ('OK', [b'1'])
        box.fetch.return_value = ('OK', [(b'1', raw)])
        env = dict(IMAP_HOST='mail.example.org', MAIL_USER='test', MAIL_PASSWORD='test')
        with TemporaryDirectory() as folder, patch.dict(os.environ, env, clear=True), patch('productivity.imaplib.IMAP4_SSL', return_value=box):
            rows = list(productivity.messages(Path(folder)))
        self.assertEqual(rows[0][1], 'Hello')
        box.select.assert_called_once_with('INBOX', readonly=True)
        box.fetch.assert_called_once_with(b'1', '(BODY.PEEK[])')

    def test_smtp_targets_self(self):
        smtp = MagicMock()
        smtp.__enter__.return_value = smtp
        with patch.dict(os.environ, dict(MAIL_USER='self@example.org', MAIL_PASSWORD='test', SMTP_HOST='smtp.example.org')), patch('meeting_prep.brief.smtplib.SMTP_SSL', return_value=smtp):
            brief.send('Meeting brief')
        args, kwargs = smtp.send_message.call_args
        self.assertEqual(args[0]['To'], 'self@example.org')
        self.assertEqual(kwargs['to_addrs'], ['self@example.org'])

    def test_ambiguous_weather_fails_loudly(self):
        with patch.object(travel, 'urlopen', return_value=BytesIO(b'{"error":true}')):
            with self.assertRaises(KeyError):
                travel.forecast('London', '2027-01-04', {'coordinates': {'London': [51.5, -0.12]}})
