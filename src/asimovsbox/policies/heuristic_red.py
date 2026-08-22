"""Heuristic RED (escort) team.

Strategy, all from onboard observations + team comms:
  * The carrier heads for the goal, veering away from any blue it or a teammate
    can see (a repulsion field).
  * Escorts interpose between the carrier and the nearest known blue (screening);
    with no blue in sight they spread ahead of the carrier to scout the route.
  * Every red broadcasts the blues it sees, so the team shares one picture.

Terrain-aware routing and genuine formation control are intentionally left out —
this is the baseline a learned policy should beat.
"""

from __future__ import annotations

import math

from asimovsbox.interfaces import Command, Observation, Team, Vec2


class HeuristicRed:
    team = Team.RED

    def __init__(self, goal: Vec2, avoid_gain: float = 6.0):
        self.goal = goal
        self.avoid_gain = avoid_gain

    def _known_blues(self, obs: Observation) -> list[Vec2]:
        blues: list[Vec2] = []
        for det in obs.visible:                       # opponents I can see right now
            if det.target_eid.startswith("blue"):
                blues.append(obs.pos + det.rel_pos)
        for k, v in obs.shared.items():               # blues teammates reported
            if k.startswith("blue:"):
                blues.append(v)
        return blues

    def act(self, observations: dict[str, Observation], t: int) -> dict[str, Command]:
        cmds: dict[str, Command] = {}

        carrier = next((o for o in observations.values() if o.carrying_package), None)
        carrier_pos = carrier.pos if carrier else self.goal

        # collect the team's blue sightings once, to broadcast a shared picture
        team_blues: dict[str, Vec2] = {}
        for o in observations.values():
            for det in o.visible:
                if det.target_eid.startswith("blue"):
                    team_blues[det.target_eid] = o.pos + det.rel_pos

        escort_idx = 0
        for eid, obs in observations.items():
            broadcast = {f"blue:{bid}": p for bid, p in team_blues.items()}

            if obs.carrying_package:
                to_goal = (self.goal - obs.pos).normalized()
                steer = to_goal
                for bp in self._known_blues(obs):
                    away = obs.pos - bp
                    d = away.norm()
                    if d < 1e-6:
                        continue
                    # push directly away from the searcher...
                    steer = steer + away.normalized() * (self.avoid_gain / (d * d))
                    # ...and add a tangential component so we arc *around* it toward
                    # the goal rather than backing up (this is the flanking move).
                    tang = Vec2(-away.y, away.x).normalized()
                    if tang.x * to_goal.x + tang.y * to_goal.y < 0:
                        tang = tang * -1.0
                    steer = steer + tang * (self.avoid_gain * 0.6 / d)
                direction = steer.normalized()
                cmds[eid] = Command(cmd_vel=direction * 1.0, broadcast=broadcast)
            else:
                known = self._known_blues(obs)
                if known:
                    threat = min(known, key=lambda p: p.dist(carrier_pos))
                    target = (carrier_pos + threat) * 0.5     # screen: sit between them
                else:
                    # no threat seen: fan out ahead of the carrier toward the goal
                    lead = (self.goal - carrier_pos).normalized()
                    side = Vec2(-lead.y, lead.x) * (1.5 if escort_idx % 2 == 0 else -1.5)
                    target = carrier_pos + lead * 2.0 + side
                    escort_idx += 1
                cmds[eid] = Command(subgoal=target, broadcast=broadcast)

        return cmds
