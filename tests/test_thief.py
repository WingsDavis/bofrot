"""v2: pretending to steal desktop icons, and the grand tour."""
from __future__ import annotations

import unittest
from pathlib import Path

from brain.commands import CommandHandler
from character import thief as T
from data.memory import Memory
from features import desktop_icons as D


class Thief(unittest.TestCase):
    def test_names(self):
        self.assertEqual(T.label("Word - Shortcut.lnk"), "Word")
        self.assertEqual(T.label("essay v1.2 final.docx"), "essay v1.2 final")
        self.assertNotIn("{", T.label("a{0}b.txt"))
        self.assertLessEqual(len(T.label("x" * 90)), T.MAX_NAME)

    def test_never_touches_files(self):
        for module in (T, D):
            source = Path(module.__file__).read_text(encoding="utf-8")
            for risky in ("unlink", "shutil", "os.remove", "os.rename", "startfile", "write_", "SHFileOperation"):
                self.assertNotIn(risky, source)

    def test_finds_the_icon_you_mean(self):
        icons = [D.Icon(n, n, 0, 0) for n in ("Essay drafts", "Essay", "My Chrome", "Games")]
        self.assertEqual(D.find(icons, "essay").name, "Essay")
        self.assertEqual(D.find(icons, "chrome").name, "My Chrome")
        self.assertEqual(D.find(icons, "essay dr").name, "Essay drafts")
        self.assertIsNone(D.find(icons, "am"))
        self.assertIsNone(D.find(icons, "?"))

    def test_free_cells(self):
        icons = [D.Icon("a", "a", 0, 5), D.Icon("b", "b", 100, 5)]
        self.assertEqual(D.free_cell(icons, (100, 100), (300, 310), (0, 0)), (0, 105))
        self.assertEqual(D.free_cell(icons, (100, 100), (300, 310), (1, 0)), (200, 5))
        self.assertIsNone(D.free_cell(icons, (100, 100), (200, 110), (0, 0)))
        self.assertEqual((T.place("top right"), T.place("bottom"), T.place("middle")), ((1, 0), (.5, 1), (.5, .5)))

    def test_holds_it_where_nothing_can_be_pushed(self):
        class Desk:
            def __init__(self, *spots): self.spots = spots
            def icons(self): return [D.Icon(str(i), str(i), *s) for i, s in enumerate(self.spots)]
            def spacing(self): return 100, 100
        hold = lambda *spots: T.Thief._out_of_sight(Desk(*spots), 1000, 500)
        self.assertEqual(hold((0, 0)), (1000 + T.AWAY, 400))
        self.assertEqual(hold((0, 0), (900, 400)), (1000 + T.AWAY, 300))             # that corner is taken: the row above
        self.assertEqual(hold((0, 0), (950, 400)), (1000 + T.AWAY, 300))
        self.assertIsNone(hold(*((900, y) for y in range(0, 500, 100))))             # nowhere safe: he doesn't

    def test_icon_commands(self):
        h = CommandHandler(Memory(autosave=False), lambda: "chill")
        for said, action in (("where's my Essay folder?", "icon:find:Essay"), ("where is Games on my desktop", "icon:find:Games"),
                             ("move the Chrome icon to the top right", "icon:move:top right:Chrome"),
                             ("put my essay in the bottom-left corner", "icon:move:bottom-left:essay"),
                             ("put my icons back", "icon:back"), ("put it back", "icon:back"),
                             ("hide behind my folders", "chaos:hide"), ("put my files back", "tidy:undo")):
            self.assertEqual(h.handle(said).action, action, said)

    def test_commands(self):
        h = CommandHandler(Memory(autosave=False), lambda: "chill")
        for said, action in (("steal something", "chaos:steal"), ("Steal my icons!", "chaos:steal"),
                             ("walk over the screen", "walk:tour"), ("walk across the screen", "walk:tour"),
                             ("steal my cursor", "chaos:grab_cursor"), ("go for a walk", "walk:go")):
            self.assertEqual(h.handle(said).action, action, said)


if __name__ == "__main__":
    unittest.main()
