"""Check two-city arithmetic independently and scan old filtered stress prompts."""
from collections import Counter
from itertools import product

from bots.land_strategy import CITY
from .goal_v3reserve import two_cities
from .goal_v3stock import MAXIMUM, witness
from .hexbridge.position import bundle


def oracle(cards, bank, prices):
    """Enumerate the timing and type of each bank import around city payments."""
    # Restrict to the test grid, which contains no excess ore or wheat above
    # the combined price. Only other resources can be useful exports.
    wheat, ore = cards[3:]
    stock_w, stock_o = bank[3:]
    units = sum(n // p for n, p in zip(cards[:3], prices[:3]))
    for first_w in range(min(stock_w, units) + 1):
        for first_o in range(min(stock_o, units - first_w) + 1):
            left_w = wheat + first_w - CITY[3]
            left_o = ore + first_o - CITY[4]
            if min(left_w, left_o) < 0:
                continue
            w, o = max(0, CITY[3] - left_w), max(0, CITY[4] - left_o)
            if (w <= stock_w - first_w + CITY[3] and o <= stock_o - first_o + CITY[4]
                    and w + o <= units - first_o - first_w):
                return True
    return False


def check():
    checked = 0
    for wheat, ore, wood, sheep, sw, so, ratio in product(
            range(5), range(7), range(0, 13, 3), range(0, 13, 3), range(3), range(4), (2, 3, 4)):
        cards = (wood, 0, sheep, wheat, ore)
        bank = (19 - wood, 19, 19 - sheep, sw, so)
        prices = (3,) * 5 if ratio == 3 else (4, 4, ratio, 4, 4)
        if oracle(cards, bank, prices) != two_cities(cards, prices, bank):
            raise ValueError((cards, bank, prices))
        checked += 1
    return checked


def stress():
    from .r_convert_audit import eligible, status
    from .r_valuelearn import DATA
    from .v2stress import BASE, read_trace

    counts = Counter()
    for seed in range(BASE, BASE + 200):
        board, frames, _ = read_trace(DATA/f'v2stress/{seed}.jsonl.gz')
        history = []
        for frame in frames:
            history.extend(frame['delta'])
            view, hero = frame['state'], frame['hero']
            if (not view['dice'] or view['pendingAction'] or not eligible(view, hero)):
                continue
            counts['post-roll prompts'] += 1
            if all(n >= cap for n, cap in zip(bundle(view['bank']), MAXIMUM)):
                continue
            counts['low stock'] += 1
            if status(board, view, history, finder=witness) == "new":
                counts['staged'] += 1
    return counts


if __name__ == '__main__':
    print('two-city checks', check())
    print(stress())
