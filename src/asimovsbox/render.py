"""Pure-stdlib SVG renderer for an episode — no matplotlib, no dependencies.

Produces a single static SVG summarizing a run: terrain as a height heatmap, the
start and goal zones, and every robot's trajectory (the package rides with the red
carrier). Good enough to eyeball whether the game is fair before you touch hardware.
"""

from __future__ import annotations

from asimovsbox.engine import EpisodeResult
from asimovsbox.referee import Outcome

_PX = 34.0  # pixels per world meter


def _c(team_eid: str) -> str:
    return "#c1382a" if team_eid.startswith("red") else "#2b69a8"


def render_svg(result: EpisodeResult, cell: int = 40) -> str:
    world = result.world
    W, H = world.cfg.width, world.cfg.height
    pw, ph = W * _PX, H * _PX

    def sx(x: float) -> float:
        return x * _PX

    def sy(y: float) -> float:
        return ph - y * _PX  # flip: world y-up -> svg y-down

    # terrain heatmap
    hmax = 1e-6
    grid = []
    for j in range(cell):
        row = []
        for i in range(cell):
            hx = (i + 0.5) * W / cell
            hy = (j + 0.5) * H / cell
            h = world.terrain.h(hx, hy)
            hmax = max(hmax, h)
            row.append((hx, hy, h))
        grid.append(row)

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {pw:.0f} {ph:.0f}" '
        f'font-family="monospace">'
    )
    parts.append(f'<rect x="0" y="0" width="{pw:.0f}" height="{ph:.0f}" fill="#eef1f4"/>')

    cwpx = W / cell * _PX
    chpx = H / cell * _PX
    for row in grid:
        for (hx, hy, h) in row:
            op = 0.06 + 0.5 * (h / hmax)
            parts.append(
                f'<rect x="{sx(hx) - cwpx/2:.1f}" y="{sy(hy) - chpx/2:.1f}" '
                f'width="{cwpx:.1f}" height="{chpx:.1f}" fill="#6b5a3e" '
                f'opacity="{op:.3f}"/>'
            )

    # start + goal
    st = world.cfg.start
    parts.append(
        f'<circle cx="{sx(st.x):.1f}" cy="{sy(st.y):.1f}" r="{world.cfg.goal_radius*_PX:.1f}" '
        f'fill="none" stroke="#c1382a" stroke-dasharray="5 4" stroke-width="2"/>'
    )
    parts.append(
        f'<text x="{sx(st.x):.1f}" y="{sy(st.y)+4:.1f}" fill="#c1382a" font-size="12" '
        f'text-anchor="middle">START</text>'
    )
    g = world.cfg.goal
    parts.append(
        f'<circle cx="{sx(g.x):.1f}" cy="{sy(g.y):.1f}" r="{world.cfg.goal_radius*_PX:.1f}" '
        f'fill="#9e6d18" opacity="0.18" stroke="#9e6d18" stroke-width="2"/>'
    )
    parts.append(
        f'<text x="{sx(g.x):.1f}" y="{sy(g.y)+4:.1f}" fill="#9e6d18" font-size="12" '
        f'text-anchor="middle">GOAL</text>'
    )

    # trajectories
    eids = list(result.frames[0].pos.keys())
    for eid in eids:
        pts = " ".join(f"{sx(f.pos[eid][0]):.1f},{sy(f.pos[eid][1]):.1f}" for f in result.frames)
        carrier = eid == "red0"
        parts.append(
            f'<polyline points="{pts}" fill="none" stroke="{_c(eid)}" '
            f'stroke-width="{3 if carrier else 1.6}" opacity="{0.95 if carrier else 0.6}"/>'
        )
        fx, fy, _ = result.frames[-1].pos[eid]
        parts.append(
            f'<circle cx="{sx(fx):.1f}" cy="{sy(fy):.1f}" r="{6 if carrier else 4.5}" '
            f'fill="{_c(eid)}"/>'
        )

    # package marker (final)
    px, py = result.frames[-1].package
    parts.append(
        f'<circle cx="{sx(px):.1f}" cy="{sy(py):.1f}" r="9" fill="none" '
        f'stroke="#c1382a" stroke-width="2.5"/>'
    )
    parts.append(
        f'<text x="{sx(px):.1f}" y="{sy(py)+3:.1f}" fill="#c1382a" font-size="10" '
        f'text-anchor="middle" font-weight="bold">P</text>'
    )

    # title bar
    s = result.summary
    won = "RED" if s.outcome == Outcome.RED_WIN else "BLUE"
    color = "#c1382a" if s.outcome == Outcome.RED_WIN else "#2b69a8"
    parts.append(f'<rect x="0" y="0" width="{pw:.0f}" height="26" fill="#191d23"/>')
    parts.append(
        f'<text x="8" y="18" fill="{color}" font-size="14" font-weight="bold">'
        f'{won} WIN</text>'
    )
    parts.append(
        f'<text x="{pw-8:.0f}" y="18" fill="#a0abb8" font-size="12" text-anchor="end">'
        f'{s.steps} steps  |  max conf {s.max_confidence:.2f}  |  '
        f'dist-to-goal {s.distance_to_goal:.1f} m</text>'
    )

    parts.append("</svg>")
    return "".join(parts)
