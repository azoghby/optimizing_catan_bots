# Does personalizing trade prices improve wins?

**Keep the fixed prior as the research comparator.** On 320 disjoint board seeds the fixed population policy won 135 and the version updating reply estimates within a game won 130. This does not establish superiority. Both policies rerank the same shortlist using estimated supplier feasibility. The difference is the use of earlier explicit replies by seat and price. Neither learns across games.

| Control → trial | Boards | Wins | Trial gains/losses | Change (pp) | Exact paired p |
|---|---:|---:|---:|---:|---:|
| learning128, prior → personal | 128 | 54 → 56 | 12/10 | +1.56 | .831812 |
| adapt192, prior → personal | 192 | 81 → 74 | 7/14 | −3.65 | .189247 |
| Combined, prior → personal | 320 | 135 → 130 | 19/24 | −1.56 | .542384 |
| adapt192, V2.2 → prior | 192 | 68 → 81 | 24/11 | +6.77 | .040960 |
| adapt192, V2.2 → personal | 192 | 68 → 74 | 22/16 | +3.13 | .417692 |

The last two comparisons reuse the same boards and control. Their different p-values do not test personalization. Pair the two challenger vectors directly. The screen-by-direction exact test gave p=.223143. The combined estimate weights each board equally and is descriptive across revisions.

| Lineup | learning128 +/− | adapt192 +/− | Combined prior → personal wins | Paired p |
|---|---:|---:|---:|---:|
| Normal | 4/1 | 2/3 | 36 → 38 | .753906 |
| Mixed | 3/1 | 3/3 | 29 → 31 | .753906 |
| Resistant | 2/0 | 1/1 | 32 → 34 | .625000 |
| Novel | 3/8 | 1/7 | 38 → 27 | .019211 |

Novel accounts for a net loss of 11 wins, versus six gained elsewhere. The exact four-lineup test gave p=.052734. Singling out Novel against the other three gave p=.012532 pooled and .173581 in adapt192 alone. This split was exploratory. All tests are unadjusted. Interaction tests condition on discordance counts and compare flip direction, so they do not measure differences in absolute win-rate effects. The compact records cannot identify which replies caused a loss. Avoid routing by lineup or claiming a live gain.

## Reproduce

Run from the repository root with Python 3.10+ and no site packages. This reads only the compact outcome archive, checks both grids, reconstructs control/trial assignments and independently verifies the scorecard's exact paired p-values. Each printed comparison gives boards, control wins, trial wins, gains, losses, percentage points and p. Interaction p-values sum fixed-margin tables at most as probable as the observed one.

```sh
python -B -S - <<'PY'
from itertools import product
from math import comb, prod
import json
from evaluations.v3_scorecard import DEFAULT, _unique, summarize, _paired

data = json.loads(DEFAULT.read_text(), object_pairs_hook=_unique)
names = ('learning128', 'adapt192')
panels = {k:data[k] for k in names}
assert summarize(panels)['boards'] == 320
fields = ['normal','mixed','resistant','novel']
groups = []
def show(name, a, b):
    r = _paired(a,b)
    g,l = r['gains'],r['losses']
    n = g+l
    p = sum(comb(n,i) for i in range(n+1) if abs(2*i-n)>=abs(g-l))/2**n
    assert p == r['p']
    print(name, len(a), a.count('1'), b.count('1'), g, l, round(r['delta_pp'],3), round(p,6))
    return g,l

def interaction(rows):
    sizes = [g+l for g,l in rows]
    wins = sum(g for g,l in rows)
    weight = prod(comb(g+l,g) for g,l in rows)
    tail = 0
    for gs in product(*(range(n+1) for n in sizes[:-1])):
        last = wins-sum(gs)
        if 0 <= last <= sizes[-1]:
            w = prod(comb(n,g) for n,g in zip(sizes,gs+(last,)))
            if w <= weight:
                tail += w
    return round(tail/comb(sum(sizes),wins),6)

for name in names:
    panel = data[name]
    assert panel['source']['fields'] == fields
    a,b = [panel['arms'][k]['outcomes'] for k in ('v3adaptpop','v3adapt')]
    groups.append((a,b))
    if name == 'adapt192':
        base = panel['arms']['auctionv22']['outcomes']
        show('base to prior',base,a)
        show('base to personal',base,b)
groups.append(tuple(map(''.join,zip(*groups))))
rows = []
for name,(a,b) in zip((*names,'combined'),groups):
    rows.append(show(name,a,b))
    def field(bits,i):
        return ''.join(x for j,x in enumerate(bits) if j//4%4==i)
    by_field = [show(f,field(a,i),field(b,i)) for i,f in enumerate(fields)]
    rest = tuple(map(sum,zip(*by_field[:3])))
    print('four fields',interaction(by_field),'novel vs rest',interaction([by_field[3],rest]))
print('screen interaction',interaction(rows[:2]))
PY
```
