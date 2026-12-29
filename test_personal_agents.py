import json
import unittest
from datetime import date
from pathlib import Path
from personal_agents import AGENTS


class AgentTests(unittest.TestCase):
    def test_examples(self):
        for name, action in AGENTS.items():
            with self.subTest(agent=name):
                data = json.loads((Path(name) / 'example.json').read_text())
                self.assertTrue(list(action(data, date(2027, 1, 1))))

    def test_return_boundary(self):
        data = {'orders':[{'item':'Lamp','delivered':'2027-01-01','window_days':10,'portal':'https://example.com'}]}
        self.assertFalse(list(AGENTS['returns'](data, date(2027, 1, 5))))
        self.assertIn('5 days left', list(AGENTS['returns'](data, date(2027, 1, 6)))[0])

    def test_dependency_risk(self):
        data = json.loads(Path('premortem/example.json').read_text())
        self.assertTrue(any('ends after start' in s for s in AGENTS['premortem'](data,date.today())))
