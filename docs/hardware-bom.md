# Hardware & bill of materials

Reference body: a [Stanford Pupper](https://arxiv.org/abs/2110.00736)-class quadruped —
12 DOF, 3D-printed frame, Raspberry Pi brain. Open-source, documented, and proven, so
you're customizing a known-good design rather than inventing legs.

## Per-robot BOM (target < $1,000)

| Subsystem | Part | Qty | Unit | Cost |
|:--|:--|:--:|--:|--:|
| Actuators | Feetech STS3215 serial-bus servo (30 kg·cm, 12-bit encoder + feedback) | 12 | $18 | $216 |
| Compute | Raspberry Pi 5 (8 GB) | 1 | $80 | $80 |
| AI accel | Hailo-8L AI HAT (13 TOPS; YOLO-tiny @ 35+ FPS) | 1 | $70 | $70 |
| Vision | RPi Camera Module 3 Wide | 1 | $35 | $35 |
| IMU | BNO085 9-DOF | 1 | $25 | $25 |
| Localization | UWB DW3000 module (ESP32-S3), 10 cm ranging | 1 | $25 | $25 |
| Bus / driver | FE-URT-1 TTL bus board + harness | 1 | $20 | $20 |
| Power | 3S LiPo 5200 mAh + 6V/5V BECs + distribution | 1 | $55 | $55 |
| Structure | printed legs/body + carbon plate + rubber feet + fasteners | 1 | $60 | $60 |
| Misc | connectors, bearings, horns, cabling, tag/flag mount | 1 | $40 | $40 |
| **Total** | fully autonomous, comms-capable, ~20–30 min endurance | | | **≈ $626** |

That leaves ~$370 under the $1k ceiling for **spares** (budget a full set of printed legs
and 2–3 spare servos per robot — *N + spares beats one expensive unit*) or an upgrade
(e.g. a VL53L5CX ToF for close-range obstacle sensing).

## Shared infrastructure (budgeted once)

| Item | ~Cost | Notes |
|:--|--:|:--|
| Eye-in-the-sky | $150 | Pi HQ cam or 4K action cam on a mast, 4–6 m up; add a second angle if terrain occludes; a tethered/hovering drone for a real hillside |
| Ground station | $0–600 | any laptop for live ops; a used NVIDIA GPU box (or hourly cloud) for Isaac Lab training |
| UWB anchors | $100 | 4× DW3000 around the plot for absolute position; per-robot tags also range robot-to-robot |
| The package | $30 | foam block + AprilTag + UWB tag |

## Reality checks

- **Quadruped vs. "spider."** A true hexapod (6 legs, 18 servos) is *more* terrain-robust
  — statically stable, tolerant of a lost leg — but adds ~$110 in servos plus power and
  control complexity. **Start quadruped** (the Pupper reference de-risks everything); the
  body-server API lets you graduate to a hexapod once the game and learning loop work.
- **No torque control at this price.** $640 buys position-controlled servos, not
  back-drivable quasi-direct-drive actuators ($150+ each). That makes truly dynamic terrain
  locomotion harder, so lean on legs' static stability and slow, deliberate gaits first.
- **Localization: UWB + AprilTags, not GPS.** RTK-GPS is centimeter-accurate but >$1,000
  per robot — a budget killer. Plain GPS is 1–3 m and worse under canopy. UWB (~10 cm, dust-
  and shade-robust) plus overhead tags is the backbone; accept a bounded plot at first.
- **Durability, not cost, is the constraint.** Expect broken legs on real rock. Stage terrain
  difficulty (board → gravel → hill) and keep a robust wheeled/tracked base as a fallback
  body for early multi-agent work if legs block progress.
