"""The "start with Windows" helper."""
from __future__ import annotations

import unittest


class Startup(unittest.TestCase):
    def test_command_points_at_main(self):
        from features import startup
        cmd = startup.command()
        self.assertIn("main.py", cmd)
        self.assertTrue(cmd.startswith('"'))


if __name__ == "__main__":
    unittest.main()
