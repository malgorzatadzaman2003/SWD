from datetime import date

def rank(offers, budget, deadline, weights):
    if budget <= 0 or len(weights)!=4 or min(weights)<0 or sum(weights)<=0:
        raise ValueError('Niepoprawne parametry')
    w=[x/sum(weights) for x in weights]
    valid=[o for o in offers if o['price']<=budget and date.fromisoformat(o['available'])<=deadline]
    def utility(o):
        return [1-min(o['price']/budget,1), 1-min(o['time']/60,1), min(o['area']/40,1), (o['condition']-1)/4]
    rows=[dict(o,u=utility(o)) for o in valid]
    for r in rows:
        r['pareto']=not any(all(a>=b for a,b in zip(s['u'],r['u'])) and any(a>b for a,b in zip(s['u'],r['u'])) for s in rows)
        r['parts']=[a*b for a,b in zip(w,r['u'])]
        r['score']=sum(r['parts'])
    return sorted(rows,key=lambda r:(-r['score'],not r['pareto'],r['id']))

OFFERS=[dict(id=i,price=p,time=t,area=a,condition=c,available=d) for i,p,t,a,c,d in [
('A',2200,45,25,3,'2027-01-01'),('B',2600,20,30,4,'2027-01-01'),('C',2900,10,35,5,'2027-01-01'),('D',2700,35,25,3,'2027-01-01'),('E',3200,15,40,5,'2027-01-01'),('F',2400,25,28,4,'2027-03-01')]]
if __name__=='__main__':
    for w in [[4,3,2,1],[7,1,1,1],[1,6,2,1]]:
        print(w,[(r['id'],round(r['score'],4),r['pareto']) for r in rank(OFFERS,3000,date(2027,2,1),w)])

SCENARIOS = {'Optymistyczny': (-50, -5), 'Bazowy': (0, 0), 'Pesymistyczny': (100, 15)}

def rejection_reasons(offer, budget, deadline):
    reasons = []
    if offer['price'] > budget:
        reasons.append('Budżet')
    if date.fromisoformat(offer['available']) > deadline:
        reasons.append('Termin')
    return reasons

def scenario_matrix(offers, budget, deadline, weights, scenarios=None):
    scenarios = SCENARIOS if scenarios is None else scenarios
    if not scenarios:
        raise ValueError('Wymagany co najmniej jeden scenariusz')
    # The same alternative must be feasible in every state.
    states = {}
    for name, (dp, dt) in scenarios.items():
        changed = [dict(o, price=max(0, o['price']+dp), time=max(0, o['time']+dt)) for o in offers]
        states[name] = {r['id']: r['score'] for r in rank(changed, budget, deadline, weights)}
    return {o['id']: {name: scores[o['id']] for name, scores in states.items()}
            for o in offers if all(o['id'] in scores for scores in states.values())}

def decision_rules(matrix, alpha=0.5):
    if not 0 <= alpha <= 1:
        raise ValueError('Alfa musi należeć do [0,1]')
    if not matrix:
        return []
    maxima = {s: max(row[s] for row in matrix.values()) for s in next(iter(matrix.values()))}
    return [dict(id=i, Wald=min(row.values()),
                 Hurwicz=alpha*max(row.values())+(1-alpha)*min(row.values()),
                 Savage=max(maxima[s]-v for s,v in row.items())) for i,row in matrix.items()]
