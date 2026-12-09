import unittest
from datetime import date
from model import (rank, OFFERS, scenario_matrix, decision_rules, rejection_reasons,
                   topsis, ahp_matrix, ahp_weights, sweep_weights, weight_sensitivity, load_offers,
                   stable_interval)
class TestModel(unittest.TestCase):
    def test_base(self):
        r=rank(OFFERS,3000,date(2027,2,1),[4,3,2,1]); self.assertEqual([x['id'] for x in r],['C','B','A','D']); self.assertFalse(r[-1]['pareto']); self.assertAlmostEqual(r[0]['score'],0.5383333333)
    def test_empty(self): self.assertEqual(rank(OFFERS,1000,date(2027,2,1),[1]*4),[])
    def test_weights(self):
        with self.assertRaises(ValueError): rank(OFFERS,3000,date(2027,2,1),[0]*4)
    def test_scale(self): self.assertEqual(rank(OFFERS,3000,date(2027,2,1),[4,3,2,1]),rank(OFFERS,3000,date(2027,2,1),[8,6,4,2]))
    def test_boundary(self): self.assertIn('A',[x['id'] for x in rank(OFFERS,2200,date(2027,1,1),[1]*4)])
    def test_scenario_matrix(self):
        m = scenario_matrix(OFFERS,3000,date(2027,2,1),[4,3,2,1])
        self.assertEqual(set(m),set('ABCD'))
        self.assertAlmostEqual(m['C']['Pesymistyczny'],.45)
        self.assertAlmostEqual(m['C']['Optymistyczny'],.57)
    def test_robust_budget(self):
        self.assertNotIn('C',scenario_matrix(OFFERS,2950,date(2027,2,1),[4,3,2,1]))
    def test_rules(self):
        r = decision_rules({'A':{'x':.2,'y':.8},'B':{'x':.5,'y':.5}},.75)
        self.assertAlmostEqual(r[0]['Hurwicz'],.65)
        self.assertAlmostEqual(r[0]['Savage'],.3)
        self.assertAlmostEqual(r[1]['Wald'],.5)
        self.assertEqual(decision_rules({}),[])
    def test_reasons(self):
        self.assertEqual(rejection_reasons(OFFERS[-1],2000,date(2027,2,1)),['Budżet','Termin'])
    def test_changed_price(self):
        offers = [dict(o,price=o['price']+200) if o['id']=='C' else o for o in OFFERS]
        self.assertEqual(rank(offers,3000,date(2027,2,1),[4,3,2,1])[0]['id'],'B')
    def test_changed_time(self):
        offers = [dict(o,time=o['time']+15) if o['id']=='C' else o for o in OFFERS]
        r = rank(offers,3000,date(2027,2,1),[4,3,2,1])
        self.assertAlmostEqual(next(x['score'] for x in r if x['id']=='C'),.5383333333-.075)
    def test_changed_deadline(self):
        self.assertIn('F',[x['id'] for x in rank(OFFERS,3000,date(2027,3,1),[4,3,2,1])])

def offer(i, price, time, area=30, condition=3, available='2027-01-01'):
    return dict(id=i, price=price, time=time, area=area, condition=condition, available=available)


class TestTopsis(unittest.TestCase):
    D = date(2027, 2, 1)

    def test_single_criterion_by_hand(self):
        # Tylko cena (waga 1): v_i = p_i / ||p||, ideal = min, anti = max,
        # więc C_i = (3000 - p_i) / (3000 - 1000) -> 1, 0.5, 0.
        offers = [offer('A', 1000, 20), offer('B', 2000, 20), offer('C', 3000, 20)]
        r = {x['id']: x['score'] for x in topsis(offers, 3000, self.D, [1, 0, 0, 0])}
        self.assertAlmostEqual(r['A'], 1.0)
        self.assertAlmostEqual(r['B'], 0.5)
        self.assertAlmostEqual(r['C'], 0.0)

    def test_symmetric_tradeoff(self):
        # A tańsza, B bliżej, przy równych wagach odległości są lustrzane: C = 0.5.
        offers = [offer('A', 1000, 30), offer('B', 3000, 10)]
        r = topsis(offers, 3000, self.D, [1, 1, 0, 0])
        for x in r:
            self.assertAlmostEqual(x['score'], 0.5)
            self.assertAlmostEqual(x['d_plus'], x['d_minus'])

    def test_dominating_offer(self):
        offers = [offer('A', 1000, 10, 40, 5), offer('B', 2000, 30, 20, 2)]
        r = topsis(offers, 3000, self.D, [1, 1, 1, 1])
        self.assertEqual([x['id'] for x in r], ['A', 'B'])
        self.assertAlmostEqual(r[0]['score'], 1.0)
        self.assertAlmostEqual(r[1]['score'], 0.0)
        self.assertFalse(r[1]['pareto'])

    def test_demo_ranking(self):
        r = topsis(OFFERS, 3000, self.D, [4, 3, 2, 1])
        self.assertEqual([x['id'] for x in r], ['C', 'B', 'D', 'A'])
        self.assertTrue(all(0 <= x['score'] <= 1 for x in r))

    def test_scale_and_empty(self):
        self.assertEqual(topsis(OFFERS, 3000, self.D, [4, 3, 2, 1]), topsis(OFFERS, 3000, self.D, [8, 6, 4, 2]))
        self.assertEqual(topsis(OFFERS, 1000, self.D, [1] * 4), [])
        with self.assertRaises(ValueError):
            topsis(OFFERS, 3000, self.D, [0] * 4)

    def test_constraints_same_as_saw(self):
        ids = lambda rows: sorted(x['id'] for x in rows)
        self.assertEqual(ids(topsis(OFFERS, 2700, self.D, [1] * 4)), ids(rank(OFFERS, 2700, self.D, [1] * 4)))

    def test_scenarios_topsis(self):
        m = scenario_matrix(OFFERS, 3000, self.D, [4, 3, 2, 1], method='topsis')
        self.assertEqual(set(m), set('ABCD'))
        self.assertEqual(set(m['C']), {'Optymistyczny', 'Bazowy', 'Pesymistyczny'})


class TestAhp(unittest.TestCase):
    def test_consistent_matrix(self):
        # Wagi 4:2:1:1 -> porównania a_ij = w_i / w_j są w pełni spójne.
        a = ahp_matrix([2, 4, 4, 2, 2, 1])
        r = ahp_weights(a)
        for got, exp in zip(r['weights'], [0.5, 0.25, 0.125, 0.125]):
            self.assertAlmostEqual(got, exp)
        self.assertAlmostEqual(r['lambda_max'], 4)
        self.assertAlmostEqual(r['cr'], 0, places=9)

    def test_reciprocal(self):
        a = ahp_matrix([3, 5, 7, 2, 3, 2])
        self.assertAlmostEqual(a[1, 0], 1 / 3)
        self.assertAlmostEqual(a[3, 2], 0.5)
        self.assertAlmostEqual(sum(ahp_weights(a)['weights']), 1)

    def test_inconsistent(self):
        # Cena >> dojazd, dojazd >> metraż, ale metraż >> cena: sprzeczne.
        a = ahp_matrix([9, 1 / 9, 1, 9, 1, 1])
        self.assertGreater(ahp_weights(a)['cr'], 0.1)
        self.assertLess(ahp_weights(ahp_matrix([3, 5, 7, 2, 3, 2]))['cr'], 0.1)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            ahp_matrix([1, 2, 3])
        with self.assertRaises(ValueError):
            ahp_matrix([1, 1, 1, 1, 1, 0])


class TestSensitivity(unittest.TestCase):
    D = date(2027, 2, 1)

    def test_sweep_keeps_proportions(self):
        w = sweep_weights([4, 3, 2, 1], 0, 0.7)
        self.assertAlmostEqual(sum(w), 1)
        self.assertAlmostEqual(w[0], 0.7)
        self.assertAlmostEqual(w[1] / w[2], 1.5)

    def test_switch_point(self):
        # A tańsza, B bliżej; przy samej cenie i dojeździe wygrywa A, gdy waga ceny > 0.5.
        offers = [offer('A', 1000, 30), offer('B', 3000, 10)]
        for method in ['TOPSIS', 'SAW']:
            s = weight_sensitivity(offers, 3000, self.D, [1, 1, 0, 0], 0, method)
            self.assertEqual(s['winners'][0], 'B')
            self.assertEqual(s['winners'][-1], 'A')
            self.assertEqual(len(s['switches']), 1)
            self.assertAlmostEqual(s['current'], 0.5)

    def test_demo_switches(self):
        s = weight_sensitivity(OFFERS, 3000, self.D, [4, 3, 2, 1], 0)
        self.assertEqual([(a, b) for _, a, b in s['switches']], [('C', 'B'), ('B', 'A')])

    def test_stable_interval(self):
        s = dict(grid=[0, .25, .5, .75, 1], winners=['C', 'C', 'B', 'B', 'A'], current=.6)
        self.assertEqual(stable_interval(s, 'B'), (.5, .75))
        self.assertEqual(stable_interval(dict(s, current=.45), 'B'), (.45, .75))
        self.assertEqual(stable_interval(s, 'C'), (0, .25))
        self.assertIsNone(stable_interval(s, 'D'))

    def test_csv(self):
        self.assertEqual(len(load_offers()), 6)
        self.assertEqual(OFFERS[0], dict(id='A', price=2200, time=45, area=25, condition=3, available='2027-01-01'))


if __name__ == '__main__':
    unittest.main()
