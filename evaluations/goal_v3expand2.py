"""Second-draw-only ablation. No first-draw override."""
from .goal_v3expand import Candidate as First


class Candidate(First):
    LABEL = "Auction V3 second-draw expansion"
    PURCHASE = 2
