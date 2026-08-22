"""The referee: the "eye in the sky" turned into rules.

It reads ground truth from the :class:`~asimovsbox.world.World` and produces, each
step, a scalar reward per team plus a breakdown for tuning, and it decides when and
how the episode ends. This is the file you will spend the most time tuning — get a
fair, learnable game here in sim before any hardware exists.

The reward mirrors ``docs/reward-spec.md`` and the plan artifact: a nearly zero-sum
outcome, softened by dense, potential-based shaping so there is a gradient to learn
from early.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from asimovsbox.interfaces import Team, Vec2
from asimovsbox.world import World


class Outcome(str, Enum):
    RUNNING = "running"
    RED_WIN = "red_win"      # package reached the goal, not positively identified
    BLUE_WIN = "blue_win"    # package positively identified, or time ran out


@dataclass
class RewardWeights:
    # red (escort)
    w_progress: float = 1.0     # per meter the package closes on the goal
    w_goal: float = 50.0        # terminal, reaching the goal
    w_detected: float = 2.0     # per step the package is in a blue's view
    w_screen: float = 0.3       # escorts interposing between package and known blue
    w_stumble: float = 0.5      # package dragged across dangerously rough ground
    w_time_red: float = 0.05    # per-step urgency
    w_lose_red: float = 50.0    # terminal, blue identifies the package

    # blue (search)
    w_info: float = 0.02        # per unit of coverage staleness cleared (info gain)
    w_track: float = 2.0        # per step while a blue sees the package
    w_first: float = 10.0       # one-time bonus on first detection
    w_time_blue: float = 0.05
    w_win: float = 50.0         # terminal, identifying the package
    w_lose_blue: float = 50.0   # terminal, package reaches the goal

    # dynamics — positive ID needs corroboration, not a lucky glance
    conf_gain_corrob: float = 0.20  # per step when >=2 blues see the package at once
    conf_gain_lone: float = 0.05    # per step when only one blue sees it (slow, escapable)
    conf_decay: float = 0.10        # per step while unseen — break LOS and the ID fades
    stumble_roughness: float = 2.0


@dataclass
class StepResult:
    t: int
    rewards: dict[Team, float]
    breakdown: dict[str, float]
    confidence: float
    detected: bool
    outcome: Outcome
    done: bool


@dataclass
class EpisodeSummary:
    outcome: Outcome
    steps: int
    cumulative: dict[Team, float]
    first_detection_step: int | None
    max_confidence: float
    final_package_pos: tuple[float, float]
    distance_to_goal: float


class Referee:
    def __init__(self, world: World, weights: RewardWeights | None = None, max_steps: int = 400):
        self.world = world
        self.w = weights or RewardWeights()
        self.max_steps = max_steps
        self.confidence = 0.0
        self.max_confidence = 0.0
        self.first_detection_step: int | None = None
        self.cumulative = {Team.RED: 0.0, Team.BLUE: 0.0}
        self._prev_goal_dist = world.package_pos.dist(world.cfg.goal)

    # --------------------------------------------------------------- helpers
    def _known_blue_positions(self) -> list[Vec2]:
        """Blue positions any red can currently see (red's shared operating picture)."""
        known = []
        caps = self.world.cfg.red_caps
        for r in self.world.reds():
            for b in self.world.blues():
                if self.world._can_see(r, b.pos, caps) is not None:
                    known.append(b.pos)
        return known

    def _screen_score(self, known_blue: list[Vec2]) -> float:
        if not known_blue:
            return 0.0
        carrier = self.world.carrier.pos
        target_blue = min(known_blue, key=lambda p: p.dist(carrier))
        mid = (carrier + target_blue) * 0.5
        R = self.world.cfg.red_caps.detect_range
        score = 0.0
        for r in self.world.reds():
            if r.is_carrier:
                continue
            score += max(0.0, 1.0 - r.pos.dist(mid) / R)
        return score

    # ------------------------------------------------------------------ tick
    def update(self) -> StepResult:
        w = self.w
        world = self.world
        t = world.t

        # detection + confidence: two blues confirming builds an ID fast; a lone
        # contact builds slowly and fades the moment line-of-sight breaks.
        sightings = world.blue_sightings_of_package()
        n_see = len(sightings)
        detected = n_see > 0
        best = max((c for _, c in sightings), default=0.0)
        if n_see >= 2:
            self.confidence = min(1.0, self.confidence + w.conf_gain_corrob * best)
        elif n_see == 1:
            self.confidence = min(1.0, self.confidence + w.conf_gain_lone * best)
        else:
            self.confidence = max(0.0, self.confidence - w.conf_decay)
        if detected and self.first_detection_step is None:
            self.first_detection_step = t
        self.max_confidence = max(self.max_confidence, self.confidence)

        # outcome
        goal_dist = world.package_pos.dist(world.cfg.goal)
        outcome = Outcome.RUNNING
        if goal_dist <= world.cfg.goal_radius:
            outcome = Outcome.RED_WIN
        elif self.confidence >= 1.0:
            outcome = Outcome.BLUE_WIN
        elif t >= self.max_steps:
            outcome = Outcome.BLUE_WIN  # blue contained the package until time ran out
        done = outcome != Outcome.RUNNING

        # --- red reward ---
        progress = self._prev_goal_dist - goal_dist
        known_blue = self._known_blue_positions()
        screen = self._screen_score(known_blue)
        carrier_rough = world.terrain.roughness(world.package_pos.x, world.package_pos.y)
        stumble = 1.0 if carrier_rough > w.stumble_roughness else 0.0

        r_red = (
            w.w_progress * progress
            + w.w_screen * screen
            - w.w_detected * (1.0 if detected else 0.0)
            - w.w_stumble * stumble
            - w.w_time_red
        )
        # --- blue reward ---
        best_conf = max((c for _, c in sightings), default=0.0)
        first_bonus = w.w_first if (detected and self.first_detection_step == t) else 0.0
        r_blue = (
            w.w_info * world.info_gain_last
            + w.w_track * best_conf
            + first_bonus
            - w.w_time_blue
        )
        # --- terminal ---
        if outcome == Outcome.RED_WIN:
            r_red += w.w_goal
            r_blue -= w.w_lose_blue
        elif outcome == Outcome.BLUE_WIN:
            r_red -= w.w_lose_red
            r_blue += w.w_win

        self.cumulative[Team.RED] += r_red
        self.cumulative[Team.BLUE] += r_blue
        self._prev_goal_dist = goal_dist

        breakdown = {
            "red_progress": w.w_progress * progress,
            "red_screen": w.w_screen * screen,
            "red_detected_pen": -w.w_detected * (1.0 if detected else 0.0),
            "red_stumble_pen": -w.w_stumble * stumble,
            "blue_info": w.w_info * world.info_gain_last,
            "blue_track": w.w_track * best_conf,
            "blue_first": first_bonus,
            "goal_dist": goal_dist,
        }
        return StepResult(
            t=t, rewards={Team.RED: r_red, Team.BLUE: r_blue}, breakdown=breakdown,
            confidence=self.confidence, detected=detected, outcome=outcome, done=done,
        )

    def summary(self, outcome: Outcome, steps: int) -> EpisodeSummary:
        return EpisodeSummary(
            outcome=outcome,
            steps=steps,
            cumulative=dict(self.cumulative),
            first_detection_step=self.first_detection_step,
            max_confidence=self.max_confidence,
            final_package_pos=self.world.package_pos.as_tuple(),
            distance_to_goal=self.world.package_pos.dist(self.world.cfg.goal),
        )
