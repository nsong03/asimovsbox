# Reward & referee spec

This mirrors [`src/asimovsbox/referee.py`](../src/asimovsbox/referee.py). The outcome is
nearly zero-sum, softened by dense **potential-based shaping** so there is a gradient to
learn from before either team ever scores. The referee computes all of it from overhead
ground truth.

## Referee signals (ground truth)

- `pos, heading` for every robot and the package (the package rides with red's carrier).
- `LOS(a, b)` — line-of-sight, blocked when terrain between `a` and `b` rises above the
  sight line (ridges are cover).
- `detect(blue → package)` — true when the package is in a blue's FOV cone **and** within
  its detect range **and** LOS is clear.
- `progress` — how much the package closed on the goal this step.

## Positive identification (win condition for blue)

A single glimpse must not instantly win. Confidence accumulates by corroboration:

| blues seeing package this step | confidence change / step |
|:--:|:--|
| ≥ 2 | `+conf_gain_corrob × best_sighting` (fast — a confirmed ID) |
| 1 | `+conf_gain_lone × best_sighting` (slow, escapable) |
| 0 | `−conf_decay` (break line-of-sight and the ID fades) |

Blue wins when confidence reaches `1.0`. Red wins when the package enters the goal region
first. Timeout counts as blue containing the package (blue win).

Defaults: `conf_gain_corrob=0.20`, `conf_gain_lone=0.05`, `conf_decay=0.10`.

## Red reward (escort)

| term | weight | meaning |
|:--|:--:|:--|
| progress | `+1.0 × Δdist` | package closing on the goal (potential-based) |
| goal | `+50` | terminal: package reaches the goal |
| detected | `−2.0 / step` | package in any blue's view |
| screen | `+0.3 × score` | escorts interposing between package and nearest known blue |
| stumble | `−0.5` | package dragged across dangerously rough ground |
| time | `−0.05 / step` | urgency |
| lose | `−50` | terminal: blue positively identifies the package |

## Blue reward (search)

| term | weight | meaning |
|:--|:--:|:--|
| info gain | `+0.02 × cleared` | staleness cleared from the shared search map (coverage) |
| track | `+2.0 × conf / step` | while a blue sees the package |
| first | `+10` | one-time, on first detection |
| time | `−0.05 / step` | pushes toward fast detection |
| win | `+50` | terminal: positive ID |
| lose | `−50` | terminal: package reaches the goal |

The **information-gain term is the quiet star**: rewarding shrinking uncertainty over the
package's location can produce coordinated sweeping and flanking with none of it scripted —
the search-team analogue of OpenAI's hide-and-seek autocurriculum.

The **locomotion policy has its own, separate reward** during its sim training (velocity
tracking, stay upright, foot clearance, energy, no self-collision). Keep it out of the
tactical reward so you never double-count.

## Two failure modes to design against

- **Reward hacking.** If screening pays too well, red huddles and never advances; if coverage
  pays too well, blue paces its home sector forever. Keep terminal, outcome-linked terms
  dominant and shaping terms small and potential-based.
- **Sparse-signal stall.** If first detection is blue's only reward, learning never starts —
  which is exactly why the information-gain and coverage shaping exist.

Tune all of this in the Phase-0 sim (`--sweep`) before any hardware exists.
