"""A cheap, deterministic 2D terrain model.

Terrain does two jobs in this game, mirroring the real hillside:

1. **Slows movement** — rugged (steep) ground caps how fast a body can move,
   which is why legged robots and route choice matter.
2. **Blocks line-of-sight** — ridges occlude vision, giving red cover and blue
   blind spots. This is the same mechanic that drives OpenAI's hide-and-seek.

The height field is a sum of Gaussian bumps, so it is smooth, seed-reproducible,
and needs no dependencies.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from asimovsbox.interfaces import Vec2


@dataclass
class _Bump:
    cx: float
    cy: float
    amp: float      # height (m)
    sigma: float    # spread (m)


class HeightField:
    """Smooth 2D terrain: height, roughness (slope magnitude), and line-of-sight."""

    def __init__(self, width: float, height: float, n_bumps: int = 5, seed: int = 0):
        self.width = width
        self.height = height
        rng = random.Random(seed)
        self.bumps: list[_Bump] = []
        for _ in range(n_bumps):
            self.bumps.append(
                _Bump(
                    cx=rng.uniform(0.15, 0.85) * width,
                    cy=rng.uniform(0.15, 0.85) * height,
                    amp=rng.uniform(0.6, 2.2),
                    sigma=rng.uniform(0.10, 0.22) * min(width, height),
                )
            )

    def h(self, x: float, y: float) -> float:
        """Terrain height at (x, y) in meters."""
        total = 0.0
        for b in self.bumps:
            dx = x - b.cx
            dy = y - b.cy
            total += b.amp * math.exp(-(dx * dx + dy * dy) / (2.0 * b.sigma * b.sigma))
        return total

    def roughness(self, x: float, y: float, eps: float = 0.25) -> float:
        """Slope magnitude at (x, y), via central differences. 0 = flat."""
        hx = (self.h(x + eps, y) - self.h(x - eps, y)) / (2 * eps)
        hy = (self.h(x, y + eps) - self.h(x, y - eps)) / (2 * eps)
        return math.hypot(hx, hy)

    def line_of_sight(
        self, a: Vec2, b: Vec2, eye: float = 0.35, samples: int = 24, margin: float = 0.05
    ) -> bool:
        """True if a can see b: no terrain rises above the sight line between their eyes.

        Each endpoint's eye is at terrain height + ``eye`` (camera height on a low
        walker). The sight line interpolates linearly between the two eye heights; if
        the terrain along the way pokes above it (plus ``margin``), the view is blocked.
        """
        ha = self.h(a.x, a.y) + eye
        hb = self.h(b.x, b.y) + eye
        for i in range(1, samples):
            t = i / samples
            px = a.x + (b.x - a.x) * t
            py = a.y + (b.y - a.y) * t
            line_h = ha + (hb - ha) * t
            if self.h(px, py) > line_h + margin:
                return False
        return True

    def movement_scale(self, x: float, y: float, k: float = 0.6) -> float:
        """Speed multiplier in [~0.3, 1.0]: rugged ground is slower."""
        return 1.0 / (1.0 + k * self.roughness(x, y))
