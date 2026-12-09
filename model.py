"""Model decyzyjny Lokum.

Ograniczenia twarde (budżet, termin) odfiltrowują oferty, a pozostałe są
porządkowane metodą SAW (suma ważonych użyteczności) albo TOPSIS (bliskość
do rozwiązania idealnego). Wagi kryteriów można wyznaczyć metodą AHP.
"""
import csv
from datetime import date
from pathlib import Path

import numpy as np

# Kryteria w kolejności używanej w całym modelu: (klucz oferty, nazwa, kierunek).
CRITERIA = [('price', 'Cena', 'min'), ('time', 'Dojazd', 'min'),
            ('area', 'Metraż', 'max'), ('condition', 'Stan', 'max')]
CRITERION_NAMES = [c[1] for c in CRITERIA]

DATA = Path(__file__).parent / 'data' / 'oferty.csv'


def load_offers(path=DATA):
    with open(path, newline='', encoding='utf-8') as f:
        return [dict(id=r['id'], price=int(r['price']), time=int(r['time']),
                     area=int(r['area']), condition=int(r['condition']),
                     available=r['available']) for r in csv.DictReader(f)]


OFFERS = load_offers()


# ------------------------------------------------------------
# Wspólne elementy
# ------------------------------------------------------------

def normalize_weights(weights):
    if len(weights) != 4 or min(weights) < 0 or sum(weights) <= 0:
        raise ValueError('Niepoprawne parametry')
    return [x / sum(weights) for x in weights]


def feasible(offers, budget, deadline):
    """Oferty spełniające ograniczenia twarde."""
    return [o for o in offers
            if o['price'] <= budget and date.fromisoformat(o['available']) <= deadline]


def utility(o, budget):
    """Użyteczności cząstkowe SAW w skali 0-1."""
    return [1 - min(o['price'] / budget, 1), 1 - min(o['time'] / 60, 1),
            min(o['area'] / 40, 1), (o['condition'] - 1) / 4]


def mark_pareto(rows):
    """Oferta jest niezdominowana, gdy żadna inna nie jest od niej
    co najmniej tak dobra we wszystkich kryteriach i lepsza w jednym."""
    for r in rows:
        r['pareto'] = not any(all(a >= b for a, b in zip(s['u'], r['u'])) and
                              any(a > b for a, b in zip(s['u'], r['u'])) for s in rows)


# ------------------------------------------------------------
# SAW
# ------------------------------------------------------------

def rank(offers, budget, deadline, weights):
    if budget <= 0:
        raise ValueError('Niepoprawne parametry')
    w = normalize_weights(weights)
    rows = [dict(o, u=utility(o, budget)) for o in feasible(offers, budget, deadline)]
    mark_pareto(rows)
    for r in rows:
        r['parts'] = [a * b for a, b in zip(w, r['u'])]
        r['score'] = sum(r['parts'])
    return sorted(rows, key=lambda r: (-r['score'], not r['pareto'], r['id']))


# ------------------------------------------------------------
# TOPSIS
# ------------------------------------------------------------

def topsis(offers, budget, deadline, weights):
    """Ranking TOPSIS: normalizacja wektorowa, odległości euklidesowe od
    rozwiązania idealnego (d+) i antyidealnego (d-), wynik C = d- / (d+ + d-)."""
    if budget <= 0:
        raise ValueError('Niepoprawne parametry')
    w = np.array(normalize_weights(weights))
    rows = [dict(o, u=utility(o, budget)) for o in feasible(offers, budget, deadline)]
    if not rows:
        return []
    mark_pareto(rows)
    x = np.array([[r[k] for k, _, _ in CRITERIA] for r in rows], dtype=float)
    norm = np.linalg.norm(x, axis=0)
    v = np.divide(x, norm, out=np.zeros_like(x), where=norm > 0) * w
    is_max = np.array([d == 'max' for _, _, d in CRITERIA])
    ideal = np.where(is_max, v.max(axis=0), v.min(axis=0))
    anti = np.where(is_max, v.min(axis=0), v.max(axis=0))
    d_plus = np.linalg.norm(v - ideal, axis=1)
    d_minus = np.linalg.norm(v - anti, axis=1)
    for i, r in enumerate(rows):
        total = d_plus[i] + d_minus[i]
        r['score'] = float(d_minus[i] / total) if total > 0 else 1.0
        r['d_plus'], r['d_minus'] = float(d_plus[i]), float(d_minus[i])
        r['v'] = v[i].tolist()
        r['ideal'], r['anti'] = ideal.tolist(), anti.tolist()
        # Kwadrat odległości od ideału w każdym kryterium (do wyjaśnienia wyniku).
        r['parts'] = ((v[i] - ideal) ** 2).tolist()
    return sorted(rows, key=lambda r: (-r['score'], not r['pareto'], r['id']))


METHODS = {'TOPSIS': topsis, 'SAW': rank}


def ranker(method):
    return METHODS[method.upper()]


# ------------------------------------------------------------
# AHP
# ------------------------------------------------------------

# Pary kryteriów porównywane w AHP: (i, j) oznacza "i względem j".
AHP_PAIRS = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
RANDOM_INDEX = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32}


def ahp_matrix(judgements, n=4):
    """Odwrotnie symetryczna macierz porównań z ocen dla kolejnych par (i<j).
    Ocena 3 znaczy: pierwsze kryterium umiarkowanie ważniejsze od drugiego."""
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    if len(judgements) != len(pairs) or min(judgements) <= 0:
        raise ValueError('Niepoprawne porównania AHP')
    a = np.ones((n, n))
    for (i, j), value in zip(pairs, judgements):
        a[i, j], a[j, i] = value, 1 / value
    return a


def ahp_weights(matrix):
    """Wagi z wektora własnego dla największej wartości własnej oraz
    współczynnik spójności CR = CI / RI, gdzie CI = (lambda_max - n) / (n - 1)."""
    a = np.asarray(matrix, dtype=float)
    n = a.shape[0]
    values, vectors = np.linalg.eig(a)
    k = int(np.argmax(values.real))
    lam = float(values[k].real)
    w = np.abs(vectors[:, k].real)
    w = w / w.sum()
    ci = (lam - n) / (n - 1) if n > 1 else 0.0
    ri = RANDOM_INDEX[n]
    cr = ci / ri if ri > 0 else 0.0
    return dict(weights=w.tolist(), lambda_max=lam, ci=ci, cr=max(cr, 0.0))


# ------------------------------------------------------------
# Analiza wrażliwości wag
# ------------------------------------------------------------

def sweep_weights(weights, criterion, t):
    """Waga kryterium = t, pozostałe przeskalowane proporcjonalnie do sumy 1 - t."""
    w = normalize_weights(weights)
    rest = 1 - w[criterion]
    return [t if j == criterion else
            (x * (1 - t) / rest if rest > 0 else (1 - t) / (len(w) - 1))
            for j, x in enumerate(w)]


def weight_sensitivity(offers, budget, deadline, weights, criterion,
                       method='TOPSIS', steps=21):
    """Wyniki ofert przy zmianie wagi jednego kryterium od 0 do 1.
    Zwraca siatkę wag, wyniki, zwycięzców i punkty zmiany zwycięzcy."""
    fn = ranker(method)
    grid = [i / (steps - 1) for i in range(steps)]
    scores, winners = {}, []
    for t in grid:
        rows = fn(offers, budget, deadline, sweep_weights(weights, criterion, t))
        for r in rows:
            scores.setdefault(r['id'], []).append(r['score'])
        winners.append(rows[0]['id'] if rows else None)
    switches = [(grid[i], winners[i - 1], winners[i])
                for i in range(1, len(grid)) if winners[i] != winners[i - 1]]
    return dict(grid=grid, scores=scores, winners=winners, switches=switches,
                current=normalize_weights(weights)[criterion])


def stable_interval(sensitivity, winner):
    """Przedział wagi (na siatce), w którym dana oferta pozostaje zwycięzcą,
    liczony wokół obecnej wagi. Zwraca None, gdy oferta nigdzie nie wygrywa."""
    grid, winners = sensitivity['grid'], sensitivity['winners']
    hits = [i for i, x in enumerate(winners) if x == winner]
    if not hits:
        return None
    k = min(hits, key=lambda i: abs(grid[i] - sensitivity['current']))
    lo = hi = k
    while lo > 0 and winners[lo - 1] == winner:
        lo -= 1
    while hi < len(grid) - 1 and winners[hi + 1] == winner:
        hi += 1
    # Obecna waga może leżeć tuż poza punktem siatki; wtedy to ona jest granicą.
    step, cur = grid[1] - grid[0], sensitivity['current']
    low = cur if grid[lo] - step < cur < grid[lo] else grid[lo]
    high = cur if grid[hi] < cur < grid[hi] + step else grid[hi]
    return low, high


# ------------------------------------------------------------
# Decyzje w warunkach niepewności
# ------------------------------------------------------------

SCENARIOS = {'Optymistyczny': (-50, -5), 'Bazowy': (0, 0), 'Pesymistyczny': (100, 15)}


def rejection_reasons(offer, budget, deadline):
    reasons = []
    if offer['price'] > budget:
        reasons.append('Budżet')
    if date.fromisoformat(offer['available']) > deadline:
        reasons.append('Termin')
    return reasons


def scenario_matrix(offers, budget, deadline, weights, scenarios=None, method='SAW'):
    scenarios = SCENARIOS if scenarios is None else scenarios
    if not scenarios:
        raise ValueError('Wymagany co najmniej jeden scenariusz')
    fn = ranker(method)
    # The same alternative must be feasible in every state.
    states = {}
    for name, (dp, dt) in scenarios.items():
        changed = [dict(o, price=max(0, o['price'] + dp), time=max(0, o['time'] + dt)) for o in offers]
        states[name] = {r['id']: r['score'] for r in fn(changed, budget, deadline, weights)}
    return {o['id']: {name: scores[o['id']] for name, scores in states.items()}
            for o in offers if all(o['id'] in scores for scores in states.values())}


def decision_rules(matrix, alpha=0.5):
    if not 0 <= alpha <= 1:
        raise ValueError('Alfa musi należeć do [0,1]')
    if not matrix:
        return []
    maxima = {s: max(row[s] for row in matrix.values()) for s in next(iter(matrix.values()))}
    return [dict(id=i, Wald=min(row.values()),
                 Hurwicz=alpha * max(row.values()) + (1 - alpha) * min(row.values()),
                 Savage=max(maxima[s] - v for s, v in row.items())) for i, row in matrix.items()]


if __name__ == '__main__':
    for w in [[4, 3, 2, 1], [7, 1, 1, 1], [1, 6, 2, 1]]:
        for name, fn in METHODS.items():
            print(name, w, [(r['id'], round(r['score'], 4), r['pareto'])
                            for r in fn(OFFERS, 3000, date(2027, 2, 1), w)])
