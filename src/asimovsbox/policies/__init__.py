"""Baseline, hand-written team policies.

These are deliberately simple heuristics — a "fair fight" baseline you can watch,
tune the reward against, and later beat with a learned MAPPO policy (Phase 3). Any
object with a ``team`` attribute and an ``act(observations, t)`` method can drop in
here, including a learned network or an LLM-driven tactician.
"""

from asimovsbox.policies.heuristic_red import HeuristicRed
from asimovsbox.policies.heuristic_blue import HeuristicBlue

__all__ = ["HeuristicRed", "HeuristicBlue"]
