import unittest
from review_tools import effort_budget, price_changes, time_conflicts, reading_coverage
from personal_agents import premortem, shutdown, focus
from datetime import date


class ReviewTests(unittest.TestCase):
    def test_budget_preserves_priority(self):
        tasks = [dict(priority=2,minutes=30),dict(priority=0,minutes=45)]
        selected, deferred, left = effort_budget(tasks, 60)
        self.assertEqual(selected, [tasks[1]])
        self.assertEqual((deferred,left), ([tasks[0]],15))

    def test_prices_separate_currencies(self):
        rows = [dict(date=str(i), vendor='Shop',currency=c,amount=n)
                for i,c,n in [(1,'USD',10),(2,'EUR',30),(3,'USD',12)]]
        self.assertEqual(price_changes(rows), [(('shop','USD'),10,12,2)])

    def test_touching_intervals(self):
        self.assertEqual(time_conflicts([dict(id='a',start=1,end=2),dict(id='b',start=2,end=3)]), [])

    def test_cycle_and_rollover(self):
        tasks = [dict(id='a',start='1',end='2',depends=['b']),dict(id='b',start='1',end='2',depends=['a'])]
        self.assertTrue(any('cycle' in r for r in premortem(dict(tasks=tasks),date.today())))
        rows = list(shutdown(dict(wins=[],tomorrow_minutes=15,tasks=[dict(title='Review',minutes=30,done=False)]),date.today()))
        self.assertTrue(any('Backlog' in r for r in rows))

    def test_coverage(self):
        self.assertEqual(reading_coverage([('S1','risk review')],['risk','cost']), {'risk':['S1'],'cost':[]})
