"""Public opponent history. Never pass private cards, trade replies or dice RNG."""
from dataclasses import dataclass, field
from math import exp

BUILDS = ("BUILD_ROAD", "BUY_DEVELOPMENT_CARD", "BUILD_SETTLEMENT", "BUILD_CITY")
INTENTS = (*BUILDS, "NO_BUILD")
COSTS = ((1,1,0,0,0), (0,0,1,1,1), (1,1,1,1,0), (0,0,0,2,3))


@dataclass
class History:
    # Decay on this seat's turns, independent of the number of trade replies.
    builds: list = field(default_factory=lambda: [0.] * 4)
    demand: list = field(default_factory=lambda: [0.] * 5)
    trade_turns: int = 0
    converted: int = 0
    receipts: set = field(default_factory=set)
    cashed: bool = False

    @property
    def style(self):
        roads, devs = self.builds[:2]
        if roads + devs < 1.5:
            return "uncertain"
        if roads > 2 * devs:
            return "road"
        if devs > 2 * roads:
            return "development"
        return "hybrid"

    def features(self):
        # One observation per trading turn. Two successes in two attempts
        # should carry less weight than eight in eight.
        return [*self.builds, *self.demand, self.trade_turns, self.converted,
                (1 + self.converted) / (3 + self.trade_turns),
                int(self.cashed), len(self.receipts)]

    def observe(self, kind, terms=None):
        if kind == "END_TURN":
            if self.receipts:
                self.trade_turns += 1
                self.converted += self.cashed
            self.cashed = False
            self.receipts.clear()
            self.builds = [x * .8 for x in self.builds]
            self.demand = [x * .4 for x in self.demand]
        elif kind == "OFFER_TRADE":
            self.demand = [min(2., x + n) for x, n in zip(self.demand, terms[5:10])]
        elif kind == "CONFIRM_TRADE":
            for i, n in enumerate(terms[5:10]):
                if n:
                    self.receipts.add(i)
                    self.demand[i] = 0.
        elif kind in BUILDS:
            i = BUILDS.index(kind)
            self.builds[i] += 1
            # A matching resource type is evidence, not proof of causation.
            if i >= 2 and any(COSTS[i][j] for j in self.receipts):
                self.cashed = True
            self.demand = [max(0., x - n) for x, n in zip(self.demand, COSTS[i])]


def features(snapshot, seat, history, terms=()):
    """Snapshot rows are public v20_public.design output in turn order."""
    row = snapshot[seat]
    rivals = [r for i, r in enumerate(snapshot) if i != seat]
    base = [*row[:17], max(r[0] for r in rivals), max(r[8] for r in rivals),
            max(r[10] for r in rivals), max(r[14] for r in rivals)]
    # One more road or Knight only matters if it can change the award.
    road_gap = max(5, 1 + max(r[8] for r in rivals)) - row[8]
    army_gap = max(3, 1 + max(r[10] for r in rivals)) - row[10]
    close_road = int(not row[9] and road_gap <= 1)
    close_army = int(not row[11] and army_gap <= 1 and row[14] > 0)
    near = int(row[0] >= 8)
    base.extend([close_road, close_army, near, row[0] * row[14],
                 near * close_road, near * close_army, near * row[12],
                 int(row[16] == 0), int(row[0] + row[14] >= 9),
                 int(row[0] + row[14] >= 8 and (close_army or close_road))])
    if terms:
        pay, get = terms[:5], terms[5:10]
        base.extend(terms[:10])
        size = row[12] + row[13] + sum(get) - sum(pay)
        for cost in COSTS:
            base.extend([int(size >= sum(cost)),
                         sum(min(a,b) for a,b in zip(get, cost)),
                         sum(min(a,b) for a,b in zip(pay, cost))])
    return base, base + history.features()


def forecast(model, inputs):
    """Portable, standardized one-vs-rest scores for the browser engine."""
    x = [1.] + [(v-m)/s for v, m, s in zip(inputs, model['mean'], model['scale'], strict=True)]
    scores = [1 / (1 + exp(-max(-50., min(50., sum(a*b for a,b in zip(x,w,strict=True))))))
              for w in model['weights']]
    if len(scores) == 1:
        return scores[0]
    total = sum(scores)
    return dict(zip(INTENTS, (s / total for s in scores), strict=True))


def history_before_offer(records, color):
    """Reconstruct one public profile without counting setup or the current bid."""
    history = History()
    started = False
    pending = None
    for record in records:
        a = record.action
        started |= a.action_type.name == "ROLL"
        if not started or a.color != color:
            continue
        if pending is not None:
            history.observe("OFFER_TRADE", pending)
            pending = None
        kind = a.action_type.name
        if kind == "OFFER_TRADE":
            pending = a.value
        else:
            history.observe(kind, a.value if kind == "CONFIRM_TRADE" else None)
    return history


def assess(models, snapshot, seat, history, terms):
    """What they may buy after proposing and whether closing funds a point."""
    current, detailed = features(snapshot, seat, history, terms)
    return dict(style=history.style, trading_turns=history.trade_turns,
                conversions=history.converted,
                intent=forecast(models['intent_base'], current),
                if_closed=forecast(models['closed_history'], detailed),
                score=forecast(models['score_history'], detailed))


def threats(models, snapshot):
    return [forecast(models['win_base'], features(snapshot, i, History())[0])
            for i in range(len(snapshot))]
