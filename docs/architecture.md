# Architecture

The design rests on three commitments. Each is also a reality check learned from
deployed field robots (see the companion review of mining AHS and Starship).

## 1. The overhead camera is the referee, not the driver

An eye-in-the-sky that sees everything makes the project *learnable and honest*:

- **Centralized (ground station + overhead view):** tracks true positions (AprilTags),
  computes line-of-sight and detection, calculates the per-team reward, logs everything,
  and runs all training. This is the **centralized critic** of CTDE.
- **Decentralized (each robot):** perceives through its own camera, estimates its own
  pose, runs its own policy, drives its own legs. At run time a robot never depends on the
  overhead view.

Cut the overhead link mid-run and the robots keep playing exactly the same. That is what
makes any result real rather than an artifact of a god's-eye controller. In the sim,
`World` is the ground truth, `Referee` is the centralized critic, and each `Observation`
is the decentralized, partial view a real robot could actually assemble.

## 2. Decouple walking from thinking — the body-server seam

Two hard problems live here: **legged locomotion** on rough ground, and **adversarial team
tactics**. Never solve them at once, and never train either from scratch on hardware.

- **Locomotion policy** — low-level, ~50–200 Hz, onboard, frozen at run time. Trained in
  simulation (Isaac Lab / MuJoCo) with heavy domain randomization, transferred sim-to-real.
- **Tactical policy** — high-level, ~2 Hz, issues `cmd_vel` or a subgoal waypoint. Trained
  by multi-agent self-play (MAPPO) in an abstract environment — the Phase-0 sim in this repo.

Between them sits the **body-server API** (`interfaces.BodyServer`):

```python
class BodyServer(Protocol):
    def reset(self) -> Observation: ...
    def observe(self) -> Observation: ...
    def act(self, cmd: Command) -> None: ...
    @property
    def capabilities(self) -> Capabilities: ...
```

Because tactics only ever sees this interface, **the body is swappable**: the 2D sim agent,
a wheeled test rig, a quadruped, a hexapod. The tactical policy that learned in sim runs
unchanged on the spider. (This is the cross-embodiment idea — a "capability card" per body
that on real robots is discovered by experiment rather than declared.)

## 3. Cost is fine; durability, endurance, and localization are the risks

A capable quadruped comes in around **$640** (see [hardware-bom.md](hardware-bom.md)) —
under budget. The plan is engineered around what actually hurts: legs breaking on rock,
20-minute batteries, and localization failing under tree cover. Hence **UWB + overhead
AprilTags** for position (not GPS), spares of every printed leg, and short episodes.

## Data flow (hardware)

```
 ROBOT (xN, decentralized)                COMMS              GROUND STATION (centralized, training only)
 ┌───────────────────────────┐      ┌───────────────┐       ┌─────────────────────────────────────┐
 │ camera → tags + detector  │      │ WiFi / zenoh  │       │ overhead cam → AprilTags → true state │
 │ EKF (IMU+odom+UWB+tags)   │◄────►│  + UWB range  │◄─ ─ ─►│ REFEREE: LOS + detection + reward     │
 │ tactical policy  ~2 Hz    │      │ (droppable)   │       │ MCAP logger (flight recorder)         │
 │ ── body-server API ──     │      └───────────────┘       │ live dashboard                        │
 │ locomotion policy 50-200Hz│                              │ SIM + TRAINER (PPO locomotion,        │
 │ 12 serial-bus servos      │                              │   MAPPO tactics, domain randomization)│
 │ SAFETY KERNEL (local)     │◄─ ─ ─ new policy weights ─ ─ │ new weights → flashed between runs     │
 └───────────────────────────┘                              └─────────────────────────────────────┘
     solid = live control loop (runs with or without the ground station)
     dashed = training only
```

## The safety kernel

A separate local process with hard authority over the actuators: tilt/rollover cutoff,
geofence, velocity and torque caps, a battery floor, a hardware e-stop, and a deadman on
the ground-station heartbeat during supervised runs. **The learned policy proposes; the
kernel disposes**, and the policy can never raise its own limits. Build it first; never
shortcut it. This is the "Asimov layer" the project is named for.
