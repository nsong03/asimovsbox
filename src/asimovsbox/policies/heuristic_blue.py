"""Heuristic BLUE (search) team.

Strategy, all from onboard observations + team comms:
  * If any blue sees the package (or a fresh sighting is on the blackboard), the
    whole team converges on its last-known position.
  * Otherwise each blue sweeps its own vertical sector, always heading toward the
    stalest (longest-unobserved) cell of the shared search map — emergent coverage
    without a scripted patrol route.

The shared search map stands in for the Bayesian package-location belief a learned
policy would maintain; reducing its staleness is the "information gain" the referee
rewards.
"""

from __future__ import annotations

from asimovsbox.interfaces import Command, Observation, Team, Vec2

_PURSUE_PERSISTENCE = 25  # steps to keep chasing a last-known sighting after losing it


class HeuristicBlue:
    team = Team.BLUE

    def _index_and_count(self, eid: str, obs: Observation) -> tuple[int, int]:
        idx = int("".join(c for c in eid if c.isdigit()) or "0")
        n = len(obs.teammates) + 1
        return idx, n

    def _stalest_cell_in_sector(self, obs: Observation, idx: int, n: int) -> Vec2 | None:
        grid = obs.shared.get("grid")
        smap = obs.shared.get("search_map")
        W = obs.shared.get("width")
        H = obs.shared.get("height")
        if not grid or smap is None or W is None:
            return None
        x_lo, x_hi = idx / n, (idx + 1) / n     # this blue's vertical stripe
        best_val, best_cell = -1.0, None
        for j in range(grid):
            for i in range(grid):
                fx = (i + 0.5) / grid
                if not (x_lo <= fx < x_hi):
                    continue
                val = smap[j][i]
                if val > best_val:
                    best_val = val
                    best_cell = Vec2((i + 0.5) * W / grid, (j + 0.5) * H / grid)
        return best_cell

    def act(self, observations: dict[str, Observation], t: int) -> dict[str, Command]:
        cmds: dict[str, Command] = {}

        # Each blue acts only on what IT sees plus the lossy team blackboard. A blue
        # that sees the package broadcasts it; teammates converge only if the message
        # gets through — so comms denial genuinely fragments the search.
        for eid, obs in observations.items():
            own_sighting: Vec2 | None = None
            for det in obs.visible:
                if det.target_eid == "package":
                    own_sighting = obs.pos + det.rel_pos

            broadcast = {"pkg": own_sighting, "pkg_t": t} if own_sighting else None

            pkg = own_sighting
            if pkg is None:
                shared = obs.shared.get("pkg")            # a teammate's tip (may be dropped)
                shared_t = obs.shared.get("pkg_t", -10_000)
                if shared is not None and t - shared_t < _PURSUE_PERSISTENCE:
                    pkg = shared

            if pkg is not None:
                cmds[eid] = Command(subgoal=pkg, broadcast=broadcast)
            else:
                idx, n = self._index_and_count(eid, obs)
                cell = self._stalest_cell_in_sector(obs, idx, n)
                if cell is None:
                    cell = Vec2(obs.pos.x, obs.pos.y)  # nothing to go on; hold
                cmds[eid] = Command(subgoal=cell, broadcast=broadcast)

        return cmds
