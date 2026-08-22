# Roadmap

Each phase produces a standalone, showable result and de-risks the next. You can stop
after any of them with something real in hand.

## Phase 0 — sim twin ✅ *(this repo)*
*weeks · $0*

A dependency-free 2D escort/search sim implementing the body-server API, the referee, and
the reward, with heuristic red/blue baselines you can watch and tune.

**Milestone:** watch a scored round and tune the reward for a fair fight. *(Done — the
shipped baseline is ~54/46 and shows a measurable comms effect.)*

## Phase 1 — one robot walks
*~1–2 months · ~$800*

Build a single quadruped. Train locomotion in Isaac Lab, transfer to hardware, teleop it
over a terrain board (ramps, gravel, rock). Stand up the overhead camera, AprilTag
tracking, and MCAP logging.

**Milestone:** robust walk + fall-recovery on rough ground, fully tracked from above.

## Phase 2 — fleet + referee + live game
*~2–3 months · ~$2.5k*

Four robots (2 red, 2 blue), UWB localization, the comms mesh, the live dashboard, and the
referee computing reward in real time. Run the game with scripted or LLM tactics.

**Milestone:** a complete escort/search round, auto-scored and replayable.

## Phase 3 — learn the tactics
*~3–4 months*

Train red/blue tactical policies by MAPPO self-play in the abstract sim; deploy them on
hardware over the locomotion layer. Watch for coordination nobody scripted.

**Milestone:** learned tactics beat the scripted baseline; first emergent behavior.

## Phase 4 — adapt & scale — take it to the hill
*ongoing*

Domain randomization + online adaptation (RMA/LocoFormer-style) for unseen terrain; the
real-world data flywheel; more robots; hexapod bodies via the same API; and finally the
rugged Boulder plot. Run ablations (comms denial, team size, sensor range).

**Milestone:** a policy trained on plot A performs on unseen terrain B.

---

## Safety

Non-negotiables, in build order:

1. **Local safety kernel** (build first): a separate process with hard authority over the
   actuators — tilt/rollover cutoff, geofence, velocity and torque caps, battery floor,
   hardware e-stop, and a deadman on the ground-station heartbeat during supervised runs.
   The learned policy proposes; the kernel disposes, and the policy can never raise its own
   limits.
2. **Private land, not public open space.** Permits, hikers, and wildlife make a public
   hill a poor first venue, and "red team vs. blue team robots" reads badly to a passing
   ranger regardless of intent.
3. **LiPo discipline** outdoors — fireproof bags, never charge unattended.
4. **Recovery plan** before a robot ends up in a ravine; a human with a kill switch in
   sight of the plot at all times.
5. **Frame and document the work as what it is** — multi-agent coordination and terrain
   adaptation research.

## Further reading

- Multi-agent emergence: [OpenAI hide-and-seek](https://arxiv.org/abs/1909.07528) ·
  [MAPPO](https://arxiv.org/abs/2103.01955) · [PettingZoo](https://pettingzoo.farama.org/)
- Locomotion & sim-to-real: [Stanford Pupper](https://arxiv.org/abs/2110.00736) ·
  [Isaac Lab](https://isaac-sim.github.io/IsaacLab/) ·
  [legged_gym](https://github.com/leggedrobotics/legged_gym) ·
  [RMA](https://arxiv.org/abs/2107.04034)
- Sensing & fleet: [AprilTag](https://april.eecs.umich.edu/software/apriltag) ·
  UWB DW3000 · [ROS 2](https://docs.ros.org/) · [zenoh](https://zenoh.io/) ·
  [MCAP](https://mcap.dev/)
