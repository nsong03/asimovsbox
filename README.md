# Asimov's Box

**A red/blue escort-and-search playground for cheap, legged, multi-agent robots — starting in simulation.**

Two teams of sub-$1k spider-type robots play a game on rugged terrain, watched by an
overhead "eye-in-the-sky" that acts as referee:

- **🔴 Red — escort.** Move a package from the start to the goal without being positively identified.
- **🔵 Blue — search.** Patrol the ground and positively identify the package before it arrives.

The overhead camera is the whole trick: it gives objective ground truth to compute a
reward from and a global view to train against, while each robot acts only on its own
camera, IMU, and radio. That split is [centralized training, decentralized
execution](docs/architecture.md) — the paradigm behind the strongest multi-agent RL.

This repository is **Phase 0: a dependency-free simulation twin** of that game, so you
can watch red vs. blue, tune the reward, and develop tactics *before spending a dollar
on hardware*. The full hardware + software + learning plan is in [`docs/`](docs/) and in
the [companion plan (visual)](https://claude.ai/code/artifact/a7476570-d4ce-4adb-aa4e-5ee30c7549d2).

---

## Quickstart

No dependencies — just Python 3.10+.

```bash
git clone <this repo> && cd asimovsbox

# run one 2v2 episode; writes episode.svg you can open in a browser
PYTHONPATH=src python3 -m asimovsbox.run_demo --seed 3

# measure the balance across 50 seeds
PYTHONPATH=src python3 -m asimovsbox.run_demo --sweep 50

# see how comms denial changes the game
PYTHONPATH=src python3 -m asimovsbox.run_demo --sweep 50 --dropout 0.6

# run the tests (no pytest needed)
python3 tests/test_referee.py
```

Or install it: `pip install -e .` then `asimovsbox-demo --seed 3`.

## What Phase 0 already shows

The shipped heuristic baseline is deliberately tuned to a **fair fight** (~54% red / 46%
blue at perfect comms), and it already surfaces a real, measurable effect:

| comms dropout | red win rate | blue win rate |
|:--|:--:|:--:|
| 0.0 (perfect) | 0.54 | 0.46 |
| 0.3 | 0.44 | 0.56 |
| 0.6 | 0.34 | 0.66 |
| 0.9 (near-total denial) | 0.22 | 0.78 |

Counter-intuitively, **degrading blue's comms helps blue here** — a flanking escort slips
through a swarm that clusters on shared (and stale) tips, while an uncoordinated picket
stays spread out and catches it. Whether that holds for *learned* policies is exactly the
kind of question the platform exists to answer. The game is also sharply sensitive to
sensor coverage (a small change in blue's detect range swings the balance hard), which is
itself a finding worth carrying to hardware.

**This is the Phase-0 milestone: a scorable game whose balance you can tune.** Edit
`RewardWeights` in [`src/asimovsbox/referee.py`](src/asimovsbox/referee.py) and the
capabilities in [`WorldConfig`](src/asimovsbox/world.py) and watch the win rate move.

## How the sim maps to hardware

Everything here is built around one seam — the **body-server API**
([`interfaces.py`](src/asimovsbox/interfaces.py)). The sim agent, a future wheeled test
rig, and a future spider all implement the same `reset / observe / act / capabilities`
interface, so a policy developed against the sim later drives a real body unchanged.

| Sim (this repo) | Hardware (see [`docs/architecture.md`](docs/architecture.md)) |
|:--|:--|
| `World` ground truth | overhead camera + AprilTags + UWB, fused |
| `Referee` | ground-station node computing reward from that truth |
| `Observation` (per agent) | onboard camera + EKF pose + teammate radio |
| `Command.cmd_vel` | locomotion policy → 12 serial-bus servos |
| `Blackboard` (lossy) | WiFi/zenoh mesh + UWB, deliberately throttleable |
| heuristic policies | learned MAPPO tactics over a sim-to-real locomotion policy |

## Repo layout

```
src/asimovsbox/
  interfaces.py     # Vec2, Observation, Command, Capabilities, BodyServer — the swappable seam
  terrain.py        # deterministic height field: movement cost + line-of-sight
  world.py          # entities, comms blackboard, detection geometry, one sim step
  referee.py        # reward function + win conditions (the file you'll tune most)
  engine.py         # observe -> decide -> step -> score episode loop
  render.py         # pure-stdlib SVG of an episode (terrain heatmap + trajectories)
  run_demo.py       # CLI: single runs and multi-seed sweeps
  policies/         # HeuristicRed (escort) and HeuristicBlue (search) baselines
tests/              # runnable with pytest or plain python
docs/               # architecture, hardware BOM, reward spec, roadmap
```

## Roadmap

- **Phase 0 — sim twin** ✅ *(this repo)* — watch the game, tune the reward.
- **Phase 1 — one robot walks** — a Pupper-class quadruped; locomotion in sim → sim-to-real.
- **Phase 2 — fleet + referee** — 2v2 hardware, UWB localization, live overhead scoring.
- **Phase 3 — learn the tactics** — MAPPO self-play, deployed over the locomotion layer.
- **Phase 4 — adapt & scale** — domain randomization, the real hillside, hexapod bodies.

Full detail, budgets, and milestones in [`docs/roadmap.md`](docs/roadmap.md).

## Safety

The physical build's most important component is a **local, un-overridable safety kernel**
(tilt cutoff, geofence, torque/velocity caps, battery floor, e-stop). The learned policy
proposes; the kernel disposes — and the policy can never raise its own limits. Run on
private land, not public open space. See [`docs/roadmap.md`](docs/roadmap.md#safety).

## License

MIT.
