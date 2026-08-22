"""The 2D world: terrain, entities, a lossy comms blackboard, and the physics of
one simulation step. Everything the *referee* needs (positions, line-of-sight,
who-can-see-the-package) is computed here from ground truth; the *rules* (reward,
who wins) live in :mod:`asimovsbox.referee`.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from asimovsbox.interfaces import (
    Capabilities,
    Command,
    Detection,
    EntityState,
    Observation,
    Team,
    Vec2,
)
from asimovsbox.terrain import HeightField


@dataclass
class WorldConfig:
    width: float = 26.0
    height: float = 26.0
    n_reds: int = 2
    n_blues: int = 2
    goal: Vec2 = field(default_factory=lambda: Vec2(24.0, 24.0))
    goal_radius: float = 1.5
    start: Vec2 = field(default_factory=lambda: Vec2(2.0, 2.0))
    dt: float = 0.2
    grid: int = 12                 # coverage grid resolution per axis
    comms_dropout: float = 0.0     # 0 = perfect comms, 1 = total denial
    n_bumps: int = 7               # ruggedness — more bumps = more cover/occlusion
    seed: int = 0
    red_caps: Capabilities = field(
        default_factory=lambda: Capabilities(
            max_speed=1.5, turn_rate=2.0, climb_limit=3.0,
            detect_range=5.0, fov_half_angle=math.radians(60),
        )
    )
    blue_caps: Capabilities = field(
        default_factory=lambda: Capabilities(
            max_speed=1.35, turn_rate=2.0, climb_limit=3.0,
            detect_range=4.7, fov_half_angle=math.radians(42),
        )
    )


class Blackboard:
    """A per-team shared store. Reads are lossy to model comms degradation/denial."""

    def __init__(self, rng: random.Random, dropout: float):
        self._data: dict[Team, dict] = {Team.RED: {}, Team.BLUE: {}}
        self._rng = rng
        self.dropout = dropout

    def post(self, team: Team, key: str, value) -> None:
        self._data[team][key] = value

    def snapshot(self, team: Team) -> dict:
        """Return a copy where each entry may be dropped (per-read) by ``dropout``."""
        out = {}
        for k, v in self._data[team].items():
            if self._rng.random() >= self.dropout:
                out[k] = v
        return out


class World:
    def __init__(self, config: WorldConfig | None = None):
        self.cfg = config or WorldConfig()
        self.rng = random.Random(self.cfg.seed)
        self.terrain = HeightField(
            self.cfg.width, self.cfg.height, n_bumps=self.cfg.n_bumps, seed=self.cfg.seed
        )
        self.blackboard = Blackboard(self.rng, self.cfg.comms_dropout)
        self.t = 0
        self.entities: dict[str, EntityState] = {}
        self._spawn()

        gx = self.cfg.grid
        # staleness[j][i] = sim steps since blue last observed cell (i, j)
        self.staleness: list[list[float]] = [[0.0 for _ in range(gx)] for _ in range(gx)]
        self.info_gain_last: float = 0.0

    # ------------------------------------------------------------------ spawn
    def _spawn(self) -> None:
        s = self.cfg.start
        for i in range(self.cfg.n_reds):
            eid = f"red{i}"
            off = Vec2(self.rng.uniform(-0.6, 0.6), self.rng.uniform(-0.6, 0.6))
            self.entities[eid] = EntityState(
                eid=eid, team=Team.RED, pos=s + off,
                heading=math.atan2(self.cfg.goal.y - s.y, self.cfg.goal.x - s.x),
                is_carrier=(i == 0),
            )
        # blue spawns spread along the far side, between start and goal
        for i in range(self.cfg.n_blues):
            eid = f"blue{i}"
            fx = (i + 1) / (self.cfg.n_blues + 1)
            pos = Vec2(self.cfg.width * fx, self.cfg.height * (0.55 + 0.15 * ((-1) ** i)))
            self.entities[eid] = EntityState(
                eid=eid, team=Team.BLUE, pos=pos, heading=-math.pi / 2,
            )

    # --------------------------------------------------------------- helpers
    @property
    def carrier(self) -> EntityState:
        return self.entities["red0"]

    @property
    def package_pos(self) -> Vec2:
        return self.carrier.pos

    def caps(self, team: Team) -> Capabilities:
        return self.cfg.red_caps if team == Team.RED else self.cfg.blue_caps

    def reds(self) -> list[EntityState]:
        return [e for e in self.entities.values() if e.team == Team.RED]

    def blues(self) -> list[EntityState]:
        return [e for e in self.entities.values() if e.team == Team.BLUE]

    def _can_see(self, obs: EntityState, target: Vec2, caps: Capabilities) -> Detection | None:
        rel = target - obs.pos
        rng = rel.norm()
        if rng > caps.detect_range or rng < 1e-6:
            return None
        bearing = math.atan2(rel.y, rel.x)
        dang = abs(math.atan2(math.sin(bearing - obs.heading), math.cos(bearing - obs.heading)))
        if dang > caps.fov_half_angle:
            return None
        if not self.terrain.line_of_sight(obs.pos, target):
            return None
        conf = max(0.0, 1.0 - rng / caps.detect_range)  # crisper up close
        return Detection(target_eid="?", rel_pos=rel, range=rng, confidence=conf)

    def blue_sightings_of_package(self) -> list[tuple[str, float]]:
        """(blue_eid, confidence) for every blue that currently sees the package."""
        out = []
        caps = self.cfg.blue_caps
        for b in self.blues():
            det = self._can_see(b, self.package_pos, caps)
            if det is not None:
                out.append((b.eid, det.confidence))
        return out

    # ---------------------------------------------------------- observations
    def observations(self) -> dict[str, Observation]:
        obs: dict[str, Observation] = {}
        battery = max(0.0, 1.0 - self.t * 0.001)
        search_map = [row[:] for row in self.staleness]  # blue's shared operating picture

        for e in self.entities.values():
            caps = self.caps(e.team)
            visible: list[Detection] = []
            opponents = self.blues() if e.team == Team.RED else self.reds()
            for opp in opponents:
                det = self._can_see(e, opp.pos, caps)
                if det is not None:
                    det.target_eid = opp.eid
                    visible.append(det)
            if e.team == Team.BLUE:
                det = self._can_see(e, self.package_pos, caps)
                if det is not None:
                    det.target_eid = "package"
                    visible.append(det)

            shared = self.blackboard.snapshot(e.team)
            teammates = {
                k[4:]: v
                for k, v in shared.items()
                if k.startswith("pos:") and k[4:] != e.eid
            }
            if e.team == Team.BLUE:
                shared = {
                    **shared,
                    "search_map": search_map,
                    "grid": self.cfg.grid,
                    "width": self.cfg.width,
                    "height": self.cfg.height,
                }

            obs[e.eid] = Observation(
                eid=e.eid, team=e.team, pos=e.pos, heading=e.heading,
                battery=battery, roughness_here=self.terrain.roughness(e.pos.x, e.pos.y),
                visible=visible, teammates=teammates, shared=shared,
                carrying_package=e.is_carrier,
            )
        return obs

    # ------------------------------------------------------------------ step
    def step(self, commands: dict[str, Command]) -> None:
        # 1. apply motion
        for eid, cmd in commands.items():
            e = self.entities.get(eid)
            if e is None or not e.alive:
                continue
            v = cmd.cmd_vel
            if v is None and cmd.subgoal is not None:
                v = (cmd.subgoal - e.pos)
            if v is None:
                v = Vec2(0.0, 0.0)
            speed = min(v.norm(), self.caps(e.team).max_speed)
            if speed > 1e-6:
                direction = v.normalized()
                scale = self.terrain.movement_scale(e.pos.x, e.pos.y)
                step_len = speed * scale * self.cfg.dt
                new = e.pos + direction * step_len
                m = 0.3
                e.pos = Vec2(
                    min(max(new.x, m), self.cfg.width - m),
                    min(max(new.y, m), self.cfg.height - m),
                )
                e.heading = math.atan2(direction.y, direction.x)

        # 2. comms: every agent posts its own position; broadcasts go to the team
        for e in self.entities.values():
            self.blackboard.post(e.team, f"pos:{e.eid}", e.pos)
        for eid, cmd in commands.items():
            if cmd.broadcast:
                e = self.entities[eid]
                for k, val in cmd.broadcast.items():
                    self.blackboard.post(e.team, k, val)

        # 3. coverage: age all cells, reset those a blue currently observes
        self._update_coverage()
        self.t += 1

    def _update_coverage(self) -> None:
        gx = self.cfg.grid
        cw = self.cfg.width / gx
        ch = self.cfg.height / gx
        caps = self.cfg.blue_caps
        gained = 0.0
        for j in range(gx):
            for i in range(gx):
                center = Vec2((i + 0.5) * cw, (j + 0.5) * ch)
                seen = False
                for b in self.blues():
                    if self._can_see(b, center, caps) is not None:
                        seen = True
                        break
                if seen:
                    gained += self.staleness[j][i]
                    self.staleness[j][i] = 0.0
                else:
                    self.staleness[j][i] += 1.0
        self.info_gain_last = gained
