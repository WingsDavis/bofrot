"""Tests for who he is: personality, memory, the AI's tools, his own lines and improvised moves."""
from __future__ import annotations

import json
import random
import re
import unittest
from datetime import datetime

from brain import ai as A
from brain import fresh as F
from brain import lines as L
from brain.commands import CommandHandler
from brain.mind import MAX_FACTS, TRAITS, Mind
from character import improv as I
from data.memory import Memory


class MindTest(unittest.TestCase):
    def setUp(self):
        self.memory = Memory(autosave=False)
        self.mind = Mind(self.memory, random.Random(1))

    def test_every_bofrot_starts_different_and_stays_himself(self):
        other = Mind(Memory(autosave=False), random.Random(2))
        self.assertNotEqual(self.mind.traits, other.traits)
        again = Mind(self.memory, random.Random(9))
        for t in TRAITS:
            self.assertAlmostEqual(again[t], self.mind[t], places=3)

    def test_treatment_shapes_him_within_limits(self):
        before = self.mind["warmth"]
        self.mind.event("compliment")
        self.assertGreater(self.mind["warmth"], before)
        for _ in range(2000):
            self.mind.event("insult")
        self.assertTrue(all(0 < v < 1 for v in self.mind.traits.values()))

    def test_learns_updates_and_forgets(self):
        m = self.mind
        self.assertTrue(m.learn("Studies computer science"))
        self.assertFalse(m.learn("computer science studies"))             # knew that
        self.assertTrue(m.learn("Studies computer science in Leeds"))     # more detail replaces it
        self.assertEqual(m.facts, ["Studies computer science in Leeds"])
        m.learn("Has a sister called Ama")
        self.assertEqual(m.forget("my sister"), 1)
        self.assertEqual(m.forget("the"), 0)                              # nothing to go on: keep everything
        self.assertEqual(len(m.facts), 1)
        for i in range(MAX_FACTS + 10):
            m.learn(f"fact number{i}")
        self.assertEqual(len(m.facts), MAX_FACTS)

    def test_never_keeps_secrets(self):
        for s in ("password is hunter2", "api key gsk_abc", "card number 4242", "phone 5551234567890"):
            self.assertFalse(self.mind.learn(s), s)

    def test_persona(self):
        self.mind.become("a grumpy pirate who loves maps")
        self.assertIn("grumpy pirate", self.mind.context())
        self.assertEqual(Mind(self.memory).persona, "a grumpy pirate who loves maps")
        self.mind.become("yourself")
        self.assertEqual(self.mind.persona, "")

    def test_damaged_memory(self):
        for bad in ("x", 3, {"traits": "no", "facts": [1, None], "persona": 5}, {"traits": {"energy": True}}):
            self.memory.set("mind", bad)
            m = Mind(self.memory)
            self.assertEqual((m.persona, m.facts), ("", []))
            self.assertEqual(set(m.traits), set(TRAITS))


class Tools(unittest.TestCase):
    def test_tags_are_taken_out(self):
        a = A.parse_answer("[smug] On it. [do: remind me in 20 minutes to eat] [act: nod, look left]"
                           "[remember: Forgets lunch] [persona: a chef]")
        self.assertEqual((a.text, a.mood), ("On it.", "smug"))
        self.assertEqual(a.do, ["remind me in 20 minutes to eat"])
        self.assertEqual(a.act, "nod, look left")
        self.assertEqual((a.learn, a.persona), (["Forgets lunch"], "a chef"))

    def test_mood_after_a_tool_tag_and_cut_off_tag(self):
        a = A.parse_answer("[act: jump] [excited] Yes! [do: open you")
        self.assertEqual((a.text, a.mood, a.do), ("Yes!", "excited", []))

    def test_limit(self):
        self.assertEqual(len(A.parse_answer("[do: dance]" * 9).do), A.MAX_DO)

    def test_only_deletes_when_asked(self):
        yes = [("clear all reminders", "clear my reminders"), ("cancel reminder 1", "cancel that"), ("dance", "hi"),
               ("done 1", "I finished the essay"), ("delete note 2", "get rid of the second one")]
        no = [("clear all reminders", "wipe the floor with my problems"), ("delete note 1", "what a day"),
              ("tidy my desktop", "I should clean my room"), ("bye", "tell me a story")]
        for command, said in yes:
            self.assertTrue(A.asked_for(command, said), (command, said))
        for command, said in no:
            self.assertFalse(A.asked_for(command, said), (command, said))

    def test_prompt_is_filled_in(self):
        p = A.system_prompt("chill", "Ama", datetime(2026, 12, 16, 9), "You are a pirate.")
        for s in ("remind me in 20 minutes", "double take", "pirate", "Ama"):
            self.assertIn(s, p)
        self.assertNotIn("{commands}", p)

    def handler(self, ready=True):
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1),
                           lambda: datetime(2026, 12, 16, 9))
        h.ai_ready = lambda: ready
        return h

    def test_run_is_for_real_commands_only(self):
        h = self.handler()
        self.assertTrue(h.run("remind me in 20 minutes to eat").reminders_changed)
        self.assertEqual(len(h.features.reminders), 1)
        self.assertIn("540", h.run("what's 45 times 12").text)
        self.assertIsNone(h.run("how are you"))
        self.assertIsNone(h.run("make me a sandwich"))
        self.assertIsNone(h.run(""))

    def test_every_command_he_is_told_about_exists(self):
        h = self.handler()
        fill = {"TEXT": "stretch", "THING": "exam", "CITY": "Leeds", "APP OR SITE OR FOLDER": "youtube",
                "APP OR SITE": "youtube", "LANGUAGE": "French"}
        for line in A.COMMANDS.splitlines():
            for command in re.sub(r" \(.*\)$", "", line).split(" | "):
                for k, v in fill.items():
                    command = command.replace(k, v)
                self.assertIsNotNone(h.run(command), command)

    def test_long_messages_with_a_stray_word_go_to_the_ai(self):
        said = "I have a date tonight and I'm nervous"
        self.assertEqual(self.handler().handle(said).ai_query, said)
        self.assertIsNone(self.handler().handle("what's the date").ai_query)
        self.assertIsNone(self.handler(False).handle("so what is the date today then").ai_query)

    def test_what_do_you_know_about_me(self):
        h = self.handler()
        self.assertIsNone(h.handle("what do you know about me?").card)
        h.mind.learn("Loves jollof")
        self.assertEqual(h.handle("What do you know about me?").card.items, [("Loves jollof", False)])
        h.handle("forget everything about me")
        self.assertEqual(h.mind.facts, [])
        h.mind.become("a pirate")
        self.assertEqual(h.handle("be yourself").action, "persona:changed")
        self.assertEqual(h.mind.persona, "")


class Fresh(unittest.TestCase):
    def make(self, stored=None):
        self.saved = []
        return F.FreshLines(stored, self.saved.append)

    def test_writes_files_and_uses_lines_once(self):
        f = self.make()
        self.assertIsNone(f.take("click", "chill"))                     # asks for some
        slots, _how, text = f.request("Your natural temperament: nosy.")
        self.assertEqual(slots, [("click", "chill")])
        self.assertIn("click", json.loads(text))
        self.assertEqual(f.add(slots, 'Sure: {"click": ["That tickles in binary.", "Hm {oops}", 5, ""]}'), 1)
        self.assertEqual(f.take("click", "chill"), "That tickles in binary.")
        self.assertIsNone(f.take("click", "chill"))

    def test_facts_must_survive(self):
        self.assertTrue(F.valid("time", "chill", "Clock says {time}."))
        self.assertFalse(F.valid("time", "chill", "It's late."))
        self.assertFalse(F.valid("time", "chill", "It's {time.__class__}."))
        self.assertFalse(F.valid("time", "chill", "It's {time."))

    def test_exact_wording_is_left_alone(self):
        for key in ("tidy_offer", "ai_auth", "help", "voice_privacy", "unknown_ai_hint", "mind_forgot"):
            self.assertFalse(F.can_rewrite(key), key)
        self.assertTrue(all(F.can_rewrite(k) for k in F.STARTERS))

    def test_new_persona_drops_old_lines(self):
        f = self.make()
        f.set_who("a pirate")
        f.add([("click", "chill")], '{"click": ["Arr, hands off me hull."]}')
        self.assertEqual(self.make(self.saved[-1]).take("click", "chill"), "Arr, hands off me hull.")
        f.set_who("")
        self.assertIsNone(f.take("click", "chill"))

    def test_garbage(self):
        f = self.make({"lines": {"click|chill": ["{bad", 3], "nope|chill": ["x"]}})
        self.assertEqual(f.stock, {})
        for raw in ("", "no json", "[1]", '{"click": "x"}'):
            self.assertEqual(f.add([("click", "chill")], raw), 0)

    def test_pick_uses_them_and_falls_back(self):
        try:
            L.fresh = lambda key, mode: "Tick tock, {time}."
            self.assertEqual(L.pick("time", "chill", time="9 AM"), "Tick tock, 9 AM.")
            L.fresh = lambda key, mode: "Broken {nothing}"
            self.assertIn("9 AM", L.pick("time", "chill", time="9 AM"))
        finally:
            L.fresh = None


class FakeAnimator:
    antic_serial = 0

    def __init__(self):
        self.calls = []

    def play(self, tl): self.tl = tl
    def squish(self, s=1.0): self.calls.append("squish")
    def set_facing(self, f): self.calls.append(f)
    def express(self, name, hold=None): self.calls.append(name)


class Improv(unittest.TestCase):
    def test_hardly_ever_repeats(self):
        rng = random.Random(4)
        seen = [" ".join(s.label() for s in I.improvise({"energy": .6}, "good", rng)) for _ in range(300)]
        self.assertGreater(len(set(seen)), 280)

    def test_every_move_ends_where_it_began(self):
        for name in I.MOVES:
            for side in (-1, 1):
                a = FakeAnimator()
                tl, took = I.build(a, [I.Step(name, 1.5, .6, side)])
                self.assertGreater(took, 0)
                last = {}
                for tr in tl.tracks:
                    if tr.channel not in last or tr.start >= last[tr.channel].start:
                        last[tr.channel] = tr
                for ch, tr in last.items():
                    self.assertAlmostEqual(tr.value(99), 0, places=6, msg=f"{name} {ch}")
                for _t, fn in sorted(tl.events, key=lambda e: e[0]):
                    fn()
                facings = [c for c in a.calls if c in (1, -1)]
                self.assertEqual(facings[-1:] or [1], [1], name)          # ends facing you

    def test_reads_what_the_ai_wrote(self):
        steps = I.parse("crouch low, look left then jump really high; smug and moonwalk")
        self.assertEqual([s.move for s in steps], ["crouch", "look", "jump", "face"])
        self.assertEqual(steps[1].side, -1)
        self.assertGreater(steps[2].size, 1)
        self.assertEqual(I.parse("nothing useful here"), [])
        self.assertLessEqual(len(I.parse("jump," * 50)), I.MAX_STEPS)

    def test_grumpy_is_not_playful(self):
        w = I.style_weights({}, "grumpy")
        self.assertLess(w["playful"], w["restless"])

    def test_an_interruption_stops_his_faces(self):
        a = FakeAnimator()
        I.perform(a, [I.Step("face", face="smug")])
        a.antic_serial = 1
        a.tl.events[0][1]()
        self.assertNotIn("smug", a.calls)


if __name__ == "__main__":
    unittest.main()
