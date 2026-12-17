"""Evaluate the sampled future against all three rivals."""
from .v20 import Expert
from .v20_value import leaf


class Expert26(Expert):
    LABEL = "Expert 20.6"
    evaluator = staticmethod(leaf)
    margin = .4  # Require two percentage points beyond one standard error.
