"""Props and effects that belong to an expression leave with it."""
from __future__ import annotations

import unittest

from character.effects import EffectLayer
from character.expressions import EXPRESSIONS


class Props(unittest.TestCase):
    def test_nothing_outlives_its_expression(self):
        for name, expression in EXPRESSIONS.items():
            layer = EffectLayer(lambda: (0.0, 0.0))
            layer.set(expression.effects, 0.0)
            layer.set((), 5.0)                                   # on to another expression
            for t in range(6, 60):
                layer.update(float(t))
            self.assertFalse(layer, f"{name} left something behind")

    def test_props_added_on_their_own_stay(self):
        layer = EffectLayer(lambda: (0.0, 0.0))
        layer.add("keyboard", 0.0)
        layer.set((), 1.0)
        layer.update(10.0)
        self.assertTrue(layer.has("keyboard"))


if __name__ == "__main__":
    unittest.main()
