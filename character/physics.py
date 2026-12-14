"""A damped spring for secondary motion (antenna wobble, squash overshoot)."""
from __future__ import annotations

import math


class Spring:
    def __init__(self, stiffness: float, damping: float, limit: float = math.inf) -> None:
        self.k = stiffness
        self.c = damping
        self.limit = limit
        self.x = 0.0
        self.v = 0.0

    def kick(self, dv: float) -> None:
        self.v += dv

    def step(self, dt: float) -> None:
        # Semi-implicit Euler in substeps of at most 1/240 s stays stable
        # for every stiffness used here.
        n = max(1, math.ceil(dt * 240))
        h = dt / n
        for _ in range(n):
            self.v += (-self.k * self.x - self.c * self.v) * h
            self.x += self.v * h
            if abs(self.x) > self.limit:
                self.x = math.copysign(self.limit, self.x)
                self.v *= -0.3

    def settled(self, eps: float = 1e-3) -> bool:
        return abs(self.x) < eps and abs(self.v) < eps * 10
