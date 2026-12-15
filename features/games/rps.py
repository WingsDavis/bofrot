"""v2 mini game: rock, paper, scissors.

He mostly picks at random, but he's a sneaky little robot: if you keep throwing the
same thing (3 in a row), he notices and plays what beats it.
"""
from __future__ import annotations

import random

MOVES = ("rock", "paper", "scissors")
BEATS = {"rock": "scissors", "paper": "rock", "scissors": "paper"}     # key beats value
COUNTER = {loser: winner for winner, loser in BEATS.items()}          # what beats a move


def result(you: str, him: str) -> str:
    """'win', 'lose' or 'draw' (from your side)."""
    if you == him:
        return "draw"
    return "win" if BEATS[you] == him else "lose"


class Rps:
    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.history: list[str] = []
        self.you = self.him = self.draws = 0

    def his_move(self) -> str:
        if len(self.history) >= 3 and len(set(self.history[-3:])) == 1 and self.rng.random() < 0.8:
            return COUNTER[self.history[-1]]                  # caught you repeating yourself
        return self.rng.choice(MOVES)

    def play(self, you: str) -> tuple[str, str]:
        """Your move -> (his move, 'win'/'lose'/'draw')."""
        if you not in MOVES:
            raise ValueError(you)
        him = self.his_move()
        self.history.append(you)
        r = result(you, him)
        if r == "win":
            self.you += 1
        elif r == "lose":
            self.him += 1
        else:
            self.draws += 1
        return him, r

    @property
    def score(self) -> str:
        return f"You {self.you} : {self.him} Bofrot"
