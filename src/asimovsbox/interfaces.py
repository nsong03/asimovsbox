"""Core data types and interfaces shared by the sim, the policies, and (eventually)
the physical robots.

The most important object here is :class:`BodyServer`. Every body — the 2D sim
agent in this repo, a wheeled test rig, a Pupper-class quadruped, a hexapod —
implements the *same* protocol. Tactics and training only ever see this
interface, never the hardware, which is what makes bodies swappable.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol, runtime_checkable


class Team(str, Enum):
    RED = "red"    # escort: move the package to the goal, undetected
    BLUE = "blue"  # search: find (positively identify) the package


@dataclass(frozen=True)
class Vec2:
    x: float
    y: float

    def __add__(self, o: "Vec2") -> "Vec2":
        return Vec2(self.x + o.x, self.y + o.y)

    def __sub__(self, o: "Vec2") -> "Vec2":
        return Vec2(self.x - o.x, self.y - o.y)

    def __mul__(self, k: float) -> "Vec2":
        return Vec2(self.x * k, self.y * k)

    __rmul__ = __mul__

    def norm(self) -> float:
        return math.hypot(self.x, self.y)

    def normalized(self) -> "Vec2":
        n = self.norm()
        return Vec2(self.x / n, self.y / n) if n > 1e-9 else Vec2(0.0, 0.0)

    def dist(self, o: "Vec2") -> float:
        return math.hypot(self.x - o.x, self.y - o.y)

    def as_tuple(self) -> tuple[float, float]:
        return (self.x, self.y)


@dataclass(frozen=True)
class Capabilities:
    """The "capability card" for a body — what it can physically do.

    On real robots this is discovered by experiment (see the cross-embodiment
    notes in docs/architecture.md); in the sim it is declared up front.
    """

    max_speed: float          # m/s on flat ground
    turn_rate: float          # rad/s (unused by the point-mass sim; real bodies need it)
    climb_limit: float        # max terrain roughness the body can traverse
    detect_range: float       # m — how far the onboard camera can identify a target
    fov_half_angle: float     # rad — half-angle of the camera cone


@dataclass
class Command:
    """What a policy asks a body to do.

    The sim consumes ``cmd_vel``. Higher-level tactical policies may instead set a
    ``subgoal`` and let a local controller produce ``cmd_vel`` from it; both are
    supported so the same policy code runs in sim and on hardware.
    """

    cmd_vel: Vec2 | None = None       # desired velocity in world frame (m/s)
    subgoal: Vec2 | None = None       # a waypoint to head toward, if cmd_vel is None
    broadcast: dict | None = None     # message to post to the team blackboard (comms)


@dataclass
class EntityState:
    """Ground-truth state of one entity. Only the referee/tracker sees all of these."""

    eid: str
    team: Team
    pos: Vec2
    heading: float           # rad, world frame
    is_carrier: bool = False # the red agent physically carrying the package
    alive: bool = True


@dataclass
class Detection:
    """One agent's sighting of another entity (opponent or the package)."""

    target_eid: str
    rel_pos: Vec2            # target position relative to the observer, world frame
    range: float
    confidence: float = 1.0  # 1.0 for a clean sighting; lower near the range limit


@dataclass
class Observation:
    """What a single agent perceives — decentralized, partial, onboard-only.

    This is deliberately *not* the global state. It is what the robot could plausibly
    know from its own camera, its pose estimate, and messages from teammates.
    """

    eid: str
    team: Team
    pos: Vec2                          # own pose estimate
    heading: float
    battery: float                     # 0..1
    roughness_here: float              # terrain roughness sampled under the body
    visible: list[Detection] = field(default_factory=list)   # opponents / package in view
    teammates: dict[str, Vec2] = field(default_factory=dict)  # last-known, via comms
    shared: dict = field(default_factory=dict)                # team blackboard snapshot
    carrying_package: bool = False


@runtime_checkable
class BodyServer(Protocol):
    """The swappable-body seam. Sim agents and real robots both implement this."""

    def reset(self) -> Observation: ...

    def observe(self) -> Observation: ...

    def act(self, cmd: Command) -> None: ...

    @property
    def capabilities(self) -> Capabilities: ...


class Policy(Protocol):
    """A team controller. Given each agent's observation, returns each agent's command."""

    team: Team

    def act(self, observations: dict[str, Observation], t: int) -> dict[str, Command]: ...
