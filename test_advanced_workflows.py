"""Regression tests for planning algorithms, boundaries and integration outputs."""
from datetime import date, datetime, timedelta, timezone
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import personal_planning as p
import workflow_intelligence as w
from card_review import apply_grades
from focus_scheduler import allocate

TODAY = date(2027, 1, 4)
NOW = datetime(2027, 1, 4, 9, tzinfo=timezone.utc)


class PersonalPlanningTests(unittest.TestCase):
    def test_every_example_has_advisory_output_and_does_not_mutate(self):
        for name, analyze in p.ANALYZERS.items():
            with self.subTest(name=name):
                data = json.loads((Path(name)/'example.json').read_text())
                before = copy.deepcopy(data)
                result = analyze(data, TODAY)
                self.assertTrue(result)
                self.assertEqual(data, before)
                self.assertIn('Decision support', p.render(result))

    def test_no_contact_exclusion(self):
        result = p.relationships(dict(people=[dict(name='A', last_contact='2026-01-01', do_not_contact=True)]), TODAY)
        self.assertEqual(result, [])

    def test_decision_calibration(self):
        data = dict(decisions=[dict(choice='Pilot', date='2026-01-01', confidence=0.8, outcome=True)])
        self.assertEqual(p.decisions(data, TODAY)[0]['metrics']['brier_score'], 0.04)
        data['decisions'][0]['confidence'] = 2
        with self.assertRaises(ValueError):
            p.decisions(data, TODAY)

    def test_meal_exclusions_and_depletion(self):
        data = dict(pantry={'rice': 1}, recipes=[dict(name='Rice', ingredients={'rice': 1}),
                    dict(name='Peanuts', ingredients={'peanut': 1})], exclude_ingredients=['peanut'])
        metrics = p.meals(data, TODAY)[0]['metrics']
        self.assertEqual(len(metrics['days']), 7)
        self.assertEqual(metrics['shopping'][0]['quantity'], 6)
        data['exclude_ingredients'] = ['rice', 'peanut']
        self.assertEqual(p.meals(data, TODAY)[0]['signal'], 'No eligible recipes')

    def test_focus_merges_overlaps(self):
        result = p.focus(dict(blocks=[dict(start='09:00', end='10:00'),dict(start='09:30',end='11:00')],
                              messages=[dict(text='urgent',urgent=True)],urgent_channel='phone'), TODAY)
        self.assertEqual(result[0]['metrics']['windows'][0]['minutes'], 120)
        self.assertEqual(result[0]['metrics']['urgent'], ['urgent'])

    def test_sop_dependencies(self):
        data = dict(task='Publish', steps=[dict(id='b',action='Send',depends=['a']),dict(id='a',action='Check')])
        self.assertEqual([s['id'] for s in p.sops(data,TODAY)[0]['metrics']['ordered_steps']], ['a','b'])
        data['steps'][1]['depends'] = ['b']
        self.assertEqual(p.sops(data,TODAY)[0]['signal'], 'Dependency cycle')

    def test_gift_budget_and_urls(self):
        data = dict(occasions=[dict(name='Birthday',date='2027-01-05',budget=10,ideas=[
            dict(name='Too much',price=11,url='https://example.org'),
            dict(name='Unsafe',price=1,url='http://example.org'),
            dict(name='Book',price=8,url='https://example.org/book')])])
        self.assertEqual([g['name'] for g in p.gifts(data,TODAY)[0]['metrics']['options']], ['Book'])

    def test_card_review_is_copy_and_reschedules(self):
        data = dict(cards=[dict(id='a',due='2027-01-01',question='Q',answer='A',interval=4)])
        result = apply_grades(data, {'a': 1}, TODAY)
        self.assertEqual(result['cards'][0]['due'], '2027-01-05')
        self.assertEqual(data['cards'][0]['due'], '2027-01-01')
        with self.assertRaises(ValueError):
            apply_grades(data, {'missing': 4}, TODAY)

    def test_business_day_return(self):
        data = dict(orders=[dict(item='Item',delivered='2027-01-01',window_days=1,business_days=True)],
                    holidays=['2027-01-04'])
        self.assertEqual(p.returns(data,TODAY)[0]['metrics']['deadline'], '2027-01-05')

    def test_project_critical_path_and_delay(self):
        data = dict(tasks=[dict(id='a',start='2027-01-01',end='2027-01-05'),
                           dict(id='b',start='2027-01-03',end='2027-01-06',depends=['a'])])
        rows = {r['subject']:r for r in p.premortem(data,TODAY)}
        self.assertEqual(rows['b']['metrics']['delay_days'], 2)
        self.assertEqual(rows['a']['metrics']['float_days'], 0)

    def test_shutdown_knapsack(self):
        data = dict(tomorrow_minutes=60,tasks=[dict(title='A',minutes=60,value=5,done=False),
                   dict(title='B',minutes=30,value=4,done=False),dict(title='C',minutes=30,value=4,done=False)])
        self.assertEqual(p.shutdown(data,TODAY)[0]['metrics']['selected'], ['B','C'])


class SchedulerTests(unittest.TestCase):
    def test_dependencies_and_daily_budget(self):
        tasks = [dict(text=n,priority=0,group='Work',minutes=45) for n in ('a','b')]
        placed, rejected = allocate(tasks, [], NOW, 60, dict(dependencies={'b':['a']}))
        self.assertFalse(rejected)
        self.assertEqual(placed['b'][0].date(), TODAY + timedelta(days=1))
        self.assertGreaterEqual(placed['b'][0], placed['a'][1])

    def test_conflicts_and_cycle(self):
        tasks = [dict(text='a',priority=0,group='Work',minutes=30)]
        placed, _ = allocate(tasks, [(NOW,NOW+timedelta(hours=2))], NOW, 60)
        self.assertEqual(placed['a'][0].hour, 11)
        with self.assertRaises(ValueError):
            allocate(tasks, [], NOW, 60, dict(dependencies={'a':['a']}))

    def test_no_slot_propagates(self):
        tasks = [dict(text=n,priority=0,group='Work',minutes=60) for n in ('a','b')]
        placed, rejected = allocate(tasks, [], NOW, 30, dict(dependencies={'b':['a']}))
        self.assertFalse(placed)
        self.assertIn('Dependency', rejected['b'])


class WorkflowAnalysisTests(unittest.TestCase):
    def test_reading_boundaries_and_reuse(self):
        result = w.reading({'S1':('file',['Risk and delay'])},
            {'A':dict(keywords=['risk','ask']), 'B':dict(keywords=['delay'])})
        self.assertEqual(result['projects']['A']['uncovered'], ['ask'])
        self.assertEqual(result['cross_project_sources']['S1'], ['A','B'])

    def test_spending_baselines_are_currency_scoped(self):
        rows = [('1','Shop','Charge','Subscriptions','USD',10),
                ('2','Shop','Charge','Subscriptions','USD',15),
                ('3','Shop','Charge','Subscriptions','EUR',50)]
        result = w.spending(rows)
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0]['review'])

    def test_quarter_rollover(self):
        goals = {'A':dict(target=4,hours=2)}
        result = w.goals_review(goals, {'A':1}, [], date(2026,10,1), date(2026,12,31))
        self.assertEqual(result[0]['expected_to_date'], 4)

    def test_transit_overlap(self):
        holds = [('a','A',NOW,NOW+timedelta(hours=1)),
                 ('b','B',NOW+timedelta(minutes=30),NOW+timedelta(hours=2))]
        self.assertEqual(w.travel_risk(holds,[])['transit_conflicts'][0]['overlap_minutes'],30)

    def test_evidence_and_orphans(self):
        self.assertTrue(w.draft_review(['unrelated'], [('a','Supplier delays')])[0]['needs_evidence'])
        self.assertEqual(w.note_map([('a','Supplier delays')])['orphan_notes'], ['a'])

    def test_explicit_deadlines(self):
        result = w.task_risk(['Review 2027-01-01','invalid 2027-99-99','No date'], NOW, 60)
        self.assertEqual(len(result['overdue']), 1)
        self.assertFalse(result['upcoming'])


class OutputIntegrationTests(unittest.TestCase):
    def test_generated_review_files_and_cancelled_flight(self):
        import shutil
        from unittest.mock import patch
        from travel_concierge.__main__ import plan
        from weekly_review.__main__ import review
        from second_brain.__main__ import organize
        from first_draft.__main__ import draft
        from renewal_coach.__main__ import coach
        with TemporaryDirectory() as tmp:
            for name, action, output in [
                ('weekly_review', review, 'goal-trajectory.json'),
                ('second_brain', organize, 'link-audit.json'),
                ('first_draft', draft, 'evidence-map.json'),
                ('renewal_coach', coach, 'renewal-risk.json'),
                ('travel_concierge', plan, 'transit-risk.json'),
            ]:
                with self.subTest(name=name):
                    root = Path(tmp)/name/'example'
                    shutil.copytree(Path(name)/'example', root, ignore=shutil.ignore_patterns('generated'))
                    if name == 'travel_concierge':
                        with patch('travel_concierge.__main__.status', return_value=dict(state='cancelled')):
                            action(root, NOW, True)
                        self.assertIn('flight cancelled', (root/'generated/trip.md').read_text())
                        self.assertNotIn('XX123', (root/'generated/trip.md').read_text())
                    else:
                        action(root, NOW, True)
                    self.assertIsNotNone(json.loads((root/'generated'/output).read_text()))

    def test_scheduler_review_file(self):
        import shutil
        from task_planner.plan import schedule
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'example'
            shutil.copytree(Path('task_planner/example'), root)
            schedule(root, NOW, True)
            review = json.loads((root/'schedule-review.json').read_text())
            self.assertIn('proposed', review)
            self.assertIn('backlog', review)
