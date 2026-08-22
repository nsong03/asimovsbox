"""Sanity tests for the Phase-0 sim. Run either way:

    pytest                       # if pytest is installed
    python tests/test_referee.py # plain stdlib, no deps
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from asimovsbox.interfaces import Team, Vec2  # noqa: E402
from asimovsbox.terrain import HeightField  # noqa: E402
from asimovsbox.world import World, WorldConfig  # noqa: E402
from asimovsbox.referee import Outcome, Referee  # noqa: E402
from asimovsbox.engine import run_episode  # noqa: E402
from asimovsbox.policies import HeuristicBlue, HeuristicRed  # noqa: E402


def test_los_blocked_by_ridge():
    # a single tall bump squarely between the two points should block sight
    from asimovsbox.terrain import _Bump

    hf = HeightField(20, 20, n_bumps=0, seed=0)
    hf.bumps = [_Bump(cx=10, cy=10, amp=4.0, sigma=1.2)]
    assert hf.line_of_sight(Vec2(6, 10), Vec2(14, 10)) is False
    # a clear lane away from the bump is visible
    assert hf.line_of_sight(Vec2(2, 2), Vec2(2, 8)) is True


def test_detection_requires_range_los_and_fov():
    cfg = WorldConfig(n_bumps=0, seed=1)
    w = World(cfg)
    # put one blue right next to the package, facing it, on flat terrain
    w.entities["blue0"].pos = w.package_pos + Vec2(2.0, 0.0)
    w.entities["blue0"].heading = math.pi  # facing -x, toward the package
    assert len(w.blue_sightings_of_package()) >= 1
    # face away -> cone test fails
    w.entities["blue0"].heading = 0.0
    assert len(w.blue_sightings_of_package()) == 0
    # facing the package again, but now well beyond detect_range -> fails
    w.entities["blue0"].heading = math.pi
    w.entities["blue0"].pos = w.package_pos + Vec2(50.0, 0.0)
    assert len(w.blue_sightings_of_package()) == 0


def test_reaching_goal_is_red_win():
    cfg = WorldConfig(seed=2)
    w = World(cfg)
    ref = Referee(w, max_steps=400)
    w.carrier.pos = Vec2(cfg.goal.x, cfg.goal.y)  # teleport package onto the goal
    res = ref.update()
    assert res.outcome == Outcome.RED_WIN
    assert res.done is True


def test_corroboration_builds_confidence_faster():
    cfg = WorldConfig(n_bumps=0, seed=3)
    # one-blue world
    w1 = World(WorldConfig(n_bumps=0, seed=3, n_blues=1))
    w1.entities["blue0"].pos = w1.package_pos + Vec2(1.5, 0)
    w1.entities["blue0"].heading = math.pi
    r1 = Referee(w1, max_steps=400)
    for _ in range(3):
        r1.update()
    # two-blue world, both looking at the package
    w2 = World(WorldConfig(n_bumps=0, seed=3, n_blues=2))
    for b in w2.blues():
        b.pos = w2.package_pos + Vec2(1.5, 0)
        b.heading = math.pi
    r2 = Referee(w2, max_steps=400)
    for _ in range(3):
        r2.update()
    assert r2.confidence > r1.confidence


def test_comms_dropout_snapshot():
    cfg = WorldConfig(comms_dropout=1.0, seed=4)
    w = World(cfg)
    w.blackboard.post(Team.BLUE, "pkg", Vec2(1, 1))
    assert w.blackboard.snapshot(Team.BLUE) == {}  # total denial -> nothing gets through


def test_full_episode_terminates():
    cfg = WorldConfig(seed=5)
    res = run_episode(cfg, HeuristicRed(goal=cfg.goal), HeuristicBlue(), max_steps=400)
    assert res.summary.outcome in (Outcome.RED_WIN, Outcome.BLUE_WIN)
    assert len(res.frames) >= 2
    assert res.summary.steps <= 400


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL  {t.__name__}  {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  ERROR {t.__name__}  {type(e).__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
