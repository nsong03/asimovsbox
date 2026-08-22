"""Asimov's Box — a red/blue escort-and-search playground for multi-agent robots.

This package is the *Phase 0 sim twin*: a dependency-free 2D model of the game the
physical robots will eventually play. It exists so you can watch red vs. blue,
tune the reward function, and develop tactics before spending a dollar on hardware.

The abstractions here (``BodyServer``, ``Command``, ``Observation``) are the same
seam the real robots use, so a policy developed against the sim can later drive a
physical body that implements the same interface.

See ``docs/`` for the hardware BOM, architecture, reward spec, and roadmap.
"""

from asimovsbox.interfaces import (
    Team,
    Command,
    Capabilities,
    EntityState,
    Observation,
    Detection,
)

__all__ = [
    "Team",
    "Command",
    "Capabilities",
    "EntityState",
    "Observation",
    "Detection",
]

__version__ = "0.1.0"
