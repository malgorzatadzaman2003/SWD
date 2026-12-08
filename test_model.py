import unittest
from datetime import date
from model import rank, OFFERS, scenario_matrix, decision_rules, rejection_reasons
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
if __name__=='__main__': unittest.main()
