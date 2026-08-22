"""Run one escort-and-search episode and report the result.

    python -m asimovsbox.run_demo                 # default 2v2, writes episode.svg
    python -m asimovsbox.run_demo --reds 3 --blues 3 --dropout 0.3 --seed 7
    python -m asimovsbox.run_demo --sweep 20      # win-rate over 20 seeds, no SVG

The point of Phase 0 is to make the reward function legible and the game fair
*before* any hardware exists. Tune the weights in referee.RewardWeights and watch
the win rate move.
"""

from __future__ import annotations

import argparse

from asimovsbox.engine import run_episode
from asimovsbox.interfaces import Team, Vec2
from asimovsbox.policies import HeuristicBlue, HeuristicRed
from asimovsbox.referee import Outcome, RewardWeights
from asimovsbox.render import render_svg
from asimovsbox.world import WorldConfig


def _config(args) -> WorldConfig:
    return WorldConfig(
        n_reds=args.reds,
        n_blues=args.blues,
        comms_dropout=args.dropout,
        n_bumps=args.bumps,
        seed=args.seed,
    )


def _run_once(cfg: WorldConfig, max_steps: int):
    red = HeuristicRed(goal=cfg.goal)
    blue = HeuristicBlue()
    return run_episode(cfg, red, blue, RewardWeights(), max_steps=max_steps)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="Asimov's Box — Phase 0 escort/search demo")
    p.add_argument("--reds", type=int, default=2)
    p.add_argument("--blues", type=int, default=2)
    p.add_argument("--dropout", type=float, default=0.0, help="comms drop prob [0,1]")
    p.add_argument("--bumps", type=int, default=5, help="terrain ruggedness (# hills)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--steps", type=int, default=400, help="max steps per episode")
    p.add_argument("--out", default="episode.svg", help="SVG output path ('' to skip)")
    p.add_argument("--sweep", type=int, default=0, help="run N seeds, print win rate, no SVG")
    args = p.parse_args(argv)

    if args.sweep > 0:
        red_wins = 0
        det_steps = []
        for s in range(args.sweep):
            cfg = _config(args)
            cfg.seed = s
            res = _run_once(cfg, args.steps)
            if res.summary.outcome == Outcome.RED_WIN:
                red_wins += 1
            if res.summary.first_detection_step is not None:
                det_steps.append(res.summary.first_detection_step)
        n = args.sweep
        print(f"seeds={n}  red_win_rate={red_wins/n:.2f}  blue_win_rate={(n-red_wins)/n:.2f}")
        if det_steps:
            print(f"first-detection step: mean={sum(det_steps)/len(det_steps):.0f} "
                  f"(over {len(det_steps)} detected episodes)")
        return

    cfg = _config(args)
    res = _run_once(cfg, args.steps)
    s = res.summary
    won = "RED" if s.outcome == Outcome.RED_WIN else "BLUE"

    print(f"\n  ASIMOV'S BOX — escort & search  ({args.reds}v{args.blues}, seed {args.seed}, "
          f"comms dropout {args.dropout:.0%})")
    print("  " + "-" * 58)
    print(f"  outcome              {won} WIN")
    print(f"  steps                {s.steps}")
    print(f"  package -> goal      {s.distance_to_goal:.2f} m remaining")
    fd = s.first_detection_step
    print(f"  first detection      {'step ' + str(fd) if fd is not None else 'never'}")
    print(f"  max confidence       {s.max_confidence:.2f}")
    print(f"  cumulative reward    RED {s.cumulative[Team.RED]:+8.1f}   "
          f"BLUE {s.cumulative[Team.BLUE]:+8.1f}")
    print("  " + "-" * 58)

    if args.out:
        with open(args.out, "w") as f:
            f.write(render_svg(res))
        print(f"  wrote {args.out}\n")


if __name__ == "__main__":
    main()
