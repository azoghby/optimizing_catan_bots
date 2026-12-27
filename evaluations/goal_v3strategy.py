"""First-only save vs draw model trained on 122 independent board groups."""
from pathlib import Path
from .v3_decision import Strategy, load


class Candidate(Strategy):
    LABEL = 'V3 first project decision'
    model = load(Path(__file__).parent / 'deal_data' / 'v3_strategy.json',
                 'fb5adca734172c83cb387627513f48edc98a656e4e276df46785e295a151cc9c')
