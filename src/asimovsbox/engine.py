"""Episode driver: wire a world, two team policies, and the referee into one loop.

The loop is the honest control cycle from the plan:
    observe (decentralized) -> policies decide -> world steps -> referee scores.
The god's-eye referee only reads state; it never moves anything.
"""

from __future__ import annotations

from dataclasses import dataclass

from asimovsbox.interfaces import Team
from asimovsbox.referee import EpisodeSummary, Outcome, Referee, RewardWeights
from asimovsbox.world import World, WorldConfig


@dataclass
class Frame:
    t: int
    pos: dict[str, tuple[float, float, float]]  # eid -> (x, y, heading)
    package: tuple[float, float]
    detected: bool
    confidence: float


@dataclass
class EpisodeResult:
    summary: EpisodeSummary
    frames: list[Frame]
    world: World


def _snapshot(world: World, detected: bool, confidence: float) -> Frame:
    return Frame(
        t=world.t,
        pos={e.eid: (e.pos.x, e.pos.y, e.heading) for e in world.entities.values()},
        package=world.package_pos.as_tuple(),
        detected=detected,
        confidence=confidence,
    )


def run_episode(
    config: WorldConfig,
    red_policy,
    blue_policy,
    weights: RewardWeights | None = None,
    max_steps: int = 400,
) -> EpisodeResult:
    world = World(config)
    referee = Referee(world, weights, max_steps=max_steps)
    frames = [_snapshot(world, detected=False, confidence=0.0)]

    outcome = Outcome.RUNNING
    while True:
        obs = world.observations()
        red_obs = {k: o for k, o in obs.items() if o.team == Team.RED}
        blue_obs = {k: o for k, o in obs.items() if o.team == Team.BLUE}

        cmds = {}
        cmds.update(red_policy.act(red_obs, world.t))
        cmds.update(blue_policy.act(blue_obs, world.t))

        world.step(cmds)
        res = referee.update()
        frames.append(_snapshot(world, res.detected, res.confidence))
        if res.done:
            outcome = res.outcome
            break

    summary = referee.summary(outcome, world.t)
    return EpisodeResult(summary=summary, frames=frames, world=world)
