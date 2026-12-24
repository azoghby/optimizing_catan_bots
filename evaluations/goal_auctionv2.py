"""Stable research alias for the exact Sites player validated in R26 and R27.

This intentionally excludes subsequent delivery, caching, and policy trials.
Importing this module does not register a player or enable network access.
"""
from .goal_v2sites import Candidate

__all__ = ["Candidate"]
