"""Stage 8 commands: his voice and his ears.

These only decide what was asked; the app carries it out through the reply's
action, because the voices live on the speech thread:
  voice:on, voice:off, voice:stop, voice:faster, voice:slower, voice:next,
  voice:use:<name>, voice:list, wake:on, wake:off, wake:learn, robot:on, robot:off,
  walk:go, walk:stay, walk:free (stage 13: walking about)
  chaos:on, chaos:off, chaos:go, chaos:hide, chaos:dance (v2: chaos mode)
  feed:give (v2: feed him a bofrot); "are you hungry" is answered here
  perch:go, perch:down (v2: perching on windows)
  diary:show (v2: nightly diary)
  trick:any, streak:show (v2: streaks and levels)
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from brain.reply import Reply

if TYPE_CHECKING:
    from brain.commands import CommandHandler

_THING = r"(?:your |the )?(?:voice|speech|talking|text to speech)"
_OFF = re.compile(rf"^(?:mute(?: yourself)?|be quiet|go quiet|stop talking(?: out loud)?|don'?t talk(?: out loud)?"
                  rf"|(?:turn |switch )?off {_THING}|(?:turn |switch )?{_THING} off|disable {_THING}"
                  rf"|stop speaking|no voice|text only|quiet mode)$")
_ON = re.compile(rf"^(?:unmute(?: yourself)?|talk out loud|speak out loud|speak up|say it out loud|use your voice"
                 rf"|(?:turn |switch )?on {_THING}|(?:turn |switch )?{_THING} on|enable {_THING})$")
_STOP = re.compile(r"^(?:stop|shh+|hush|quiet|enough|okay stop|ok stop)$")
_FASTER = re.compile(r"^(?:talk|speak|go|say it)?\s*(?:a (?:bit|little) )?(?:faster|quicker)(?: please)?$"
                     r"|^speed up$")
_SLOWER = re.compile(r"^(?:talk|speak|go|say it)?\s*(?:a (?:bit|little) )?(?:slower|more slowly|slowly)(?: please)?$"
                     r"|^slow down$")
_NEXT = re.compile(r"^(?:change|switch|swap) (?:your |the )?voice$|^(?:try |use )?(?:a |another |a different )"
                   r"(?:voice)$|^next voice$|^different voice$")
_USE = re.compile(r"^(?:use|switch to|change to|try|talk (?:like|as)|sound like)\s+(?:the\s+)?(?P<name>[a-z]+)"
                  r"(?:'s)?(?:\s+voice)?$")
_LIST = re.compile(r"^(?:what|which) voices (?:do you have|are there|can you do|can you use)\??$"
                   r"|^(?:list|show)(?: me)? (?:your |the )?voices$|^voices$")
_LEARN = re.compile(r"^(?:please )?(?:learn (?:my voice|how i (?:say|call) (?:your name|you|it|hey bofrot))"
                    r"|(?:let me )?teach you (?:my voice|your name)|you (?:don'?t|never) hear me(?: when i call(?: you)?)?)$")
_WAKE_ON = re.compile(r"^(?:listen for (?:hey )?bofrot|(?:turn |switch )?on (?:the )?wake word|wake word on"
                      r"|start listening(?: for me)?|always listen|listen to me all the time|hands free(?: mode)?(?: on)?)$")
_ROBOT_ON = re.compile(r"^(?:(?:turn |switch )?on (?:the |your )?robot (?:voice|effect)|robot (?:voice|effect) on"
                       r"|(?:use|go back to|switch to|talk (?:in|with)) (?:a |the |your )?robot (?:voice|effect)"
                       r"|sound (?:like a |more )?robot(?:ic)?|talk like a robot)$")
_ROBOT_OFF = re.compile(r"^(?:(?:turn |switch )?off (?:the |your )?robot (?:voice|effect)|robot (?:voice|effect) off"
                        r"|(?:use|go back to|switch to|talk (?:in|with)) (?:a |the |your )?(?:normal|plain|human|regular) voice"
                        r"|(?:stop|don'?t) (?:sounding|talking) like a robot|no robot (?:voice|effect))$")
_WALK_GO = re.compile(r"^(?:(?:go |let'?s go )?(?:for a |take a |on a )?walk(?: around| about)?|go (?:and )?play"
                      r"|play around|go explore|explore|stretch your legs|go for a stroll|zoomies|do (?:the )?zoomies"
                      r"|go (?:on|have) an adventure|walk around a bit)(?: please)?$")
_WALK_STAY = re.compile(r"^(?:stay|stay put|stay there|stay here|sit still|stand still|don'?t move|stop walking"
                        r"|stop wandering|stop walking around|no walking|stop moving around|quit walking)(?: please)?$")
_WALK_FREE = re.compile(r"^(?:you can (?:walk|move|wander) (?:around|about)(?: again)?|(?:walk|wander) (?:around|about) "
                        r"(?:whenever you (?:want|like)|freely)|turn on walking|walking on|free roam)$")
_CHAOS_ON = re.compile(r"^(?:(?:turn |switch )?on chaos(?: mode)?|chaos(?: mode)? on|enable chaos(?: mode)?"
                       r"|be chaotic|go chaos mode|chaos mode)$")
_CHAOS_OFF = re.compile(r"^(?:(?:turn |switch )?off chaos(?: mode)?|chaos(?: mode)? off|disable chaos(?: mode)?"
                        r"|no more chaos|stop the chaos|calm the chaos)$")
_CHAOS_GO = re.compile(r"^(?:do something (?:chaotic|silly|random|funny)|surprise me|cause (?:some )?chaos"
                       r"|be silly|do something weird)(?: please)?$")
_HIDE = re.compile(r"^(?:(?:let'?s |wanna |want to |do you want to )?play hide and (?:go )?seek|hide and (?:go )?seek"
                   r"|go hide|hide from me|hide behind (?:my |an? |one of my |the )?(?:icons?|folders?|files?|shortcuts?))"
                   r"(?: please)?[?!.]*$")
_DANCE = re.compile(r"^(?:dance|do a (?:little )?dance|dance for me|show me your moves|bust a move|can you dance)"
                    r"(?: please)?[?!.]*$")
_FEED = re.compile(r"^(?:feed (?:you|bofrot|him)|(?:here'?s|have|want) (?:a |some )?(?:bofrot|snack|treat|food)"
                   r"|eat (?:a |some |this )?(?:bofrot|snack|something)?|(?:let me |can i )?feed you|snack time"
                   r"|have a snack|dinner time|food time)(?: please)?[?!.]*$")
_HUNGRY_ASK = re.compile(r"^(?:are you hungry|how hungry are you|you hungry|hunger|are you full|did you eat"
                         r"|have you eaten|hungry\??)[?!.]*$")
_PERCH = re.compile(r"^(?:perch|(?:go |get |climb |jump |hop )?(?:up )?(?:on|onto) (?:the |my |this )?window"
                    r"|sit on (?:the |my |this )?window|climb up|go sit up there)(?: please)?[?!.]*$")
_PERCH_DOWN = re.compile(r"^(?:get down|come down|hop down|jump down|get off (?:the |my )?window)(?: please)?[?!.]*$")
_DIARY = re.compile(r"^(?:(?:can i |let me |could i )?(?:read|see|show(?: me)?|open) (?:your |the |my |his )?diary"
                    r"|diary|what did you write(?: in your diary)?|dear diary)(?: please)?[?!.]*$")
_DREAM = re.compile(r"^(?:what (?:were|are|did) you dream(?:ing)?(?: about| of)?|what did you dream(?: about)?"
                    r"|any (?:good )?dreams|did you (?:have a |have any )?dream(?:s)?|sweet dreams\?)[?!.]*$")
_RPS = re.compile(r"^(?:(?:let'?s |can we |wanna |want to |do you want to )?play )?(?:a game of )?"
                  r"rock,? paper,? scissors?(?: with me)?[?!.]*$|^(?:let'?s )?play rps[?!.]*$", re.I)
_CATCH = re.compile(r"^(?:(?:let'?s |can we |wanna |want to )?play )?(?:catch(?: me)?(?: bofrot| the robot)?|"
                    r"catch bofrot|tag|chase(?: me)?)(?: with me)?[?!.]*$", re.I)
_TYPING = re.compile(r"^(?:(?:let'?s |can we |wanna |want to )?(?:play |have |do )?(?:a )?)?(?:typing race|typing game|"
                     r"race me at typing|type race|typing test)(?: with me)?[?!.]*$", re.I)
_FRIEND = re.compile(r"^(?:(?:can you |please |go )?(?:call|invite|get|bring|text|summon) (?:your friend|pip)(?: over)?"
                     r"|where(?:'s| is) (?:your friend|pip)|(?:i want to )?(?:see|meet) (?:your friend|pip)"
                     r"|do you have (?:any )?friends)[?!.]*$", re.I)
_SONG = r"(?:music|song|songs|track|tune|tunes|playlist|spotify)"
_MUSIC = (
    (re.compile(rf"^(?:play|resume|unpause|start|put on)(?: the| my| some)? {_SONG}(?: again| please)?$"), "play"),
    (re.compile(rf"^(?:pause|stop)(?: the| my| this)? {_SONG}(?: please)?$"), "pause"),
    (re.compile(rf"^(?:skip|next)(?: this| the)? (?:song|track|tune)$|^(?:play )?(?:the )?next (?:song|track|tune)$"
                rf"|^skip (?:it|this)$|^change the song$"), "next"),
    (re.compile(rf"^(?:play )?(?:the )?(?:previous|last) (?:song|track|tune)(?: again)?$|^go back a (?:song|track)$"), "prev"),
    (re.compile(rf"^(?:what(?:'s| is) (?:this|the|that) (?:song|track|tune|music)(?: called)?|what(?:'s| is) playing"
                rf"|what song is (?:this|playing)|who(?:'s| is) (?:this|singing|playing)|name (?:this|that) (?:song|tune))$"), "what"),
)
_TIDY = re.compile(r"^(?:(?:tidy|clean|sort|organi[sz]e)(?: up)? (?:my |the )?desktop(?: up)?|desktop clean(?:er|up))"
                   r"(?: please)?[?!.]*$")
_TIDY_UNDO = re.compile(r"^(?:undo (?:the )?(?:tidy|tidying|clean ?up|desktop)|put (?:my |the )?(?:files|desktop) back)"
                        r"(?: please)?[?!.]*$")
_CLIMB = re.compile(r"^(?:climb|climb (?:the |a )?(?:wall|walls|screen|edge)|go climbing|(?:go )?climb up the (?:wall|side))"
                    r"(?: please)?[?!.]*$")
_HANG = re.compile(r"^(?:hang (?:from|off|on) (?:the )?(?:top|ceiling|screen)|go hang(?:ing)?|hang)(?: please)?[?!.]*$")
_PEEK = re.compile(r"^(?:peekaboo|peek-?a-?boo|play peekaboo|hide behind (?:the |my |this )?window|peek(?: out)?)"
                   r"(?: please)?[?!.]*$")
_GRAB = re.compile(r"^(?:grab|steal|take|catch) (?:my |the )?(?:cursor|pointer|mouse)(?: please)?[?!.]*$")
_STEAL = re.compile(r"^(?:(?:can you |go |go and )?steal (?:something|stuff|things|an icon|my icons?|icons?|a file|my files?"
                    r"|from (?:me|my desktop)|something (?:from|off) (?:me|my desktop))|be a thief|rob me)(?: please)?[?!.]*$")
_ICON_KIND = r"(?:desktop )?(?:icon|folder|file|shortcut)"
_ICON_FIND = re.compile(rf"^(?:where(?:'s| is)|find|point (?:to|at)|show me) (?:my |the )?(?P<name>.+?) {_ICON_KIND}"
                        r"(?: on (?:my |the )?desktop)?(?: please)?[?!.]*$|^where(?:'s| is) (?:my |the )?(?P<name2>.+?) "
                        r"on (?:my |the )?desktop[?!.]*$", re.I)
_ICON_MOVE = re.compile(rf"^(?:can you )?(?:move|put|drag|carry|take) (?:my |the )?(?P<name>.+?)(?: {_ICON_KIND})? "
                        r"(?:to|in|into|on|at) the (?P<where>(?:top|bottom|middle|centre|center|left|right)"
                        r"(?:[ -](?:left|right|middle|centre|center))?)(?: corner| side| edge)?"
                        r"(?: of (?:my |the )?(?:screen|desktop))?(?: please)?[?!.]*$", re.I)
_ICON_STEAL = re.compile(rf"^(?:go |go and )?(?:steal|nick|snatch|grab) (?:my |the )?(?P<name>.+?) {_ICON_KIND}"
                         r"(?: (?:from|off) (?:my |the )?desktop)?(?: please)?[?!.]*$", re.I)
_ICON_BACK = re.compile(r"^(?:put|give|move) (?:me )?(?:my |the |that |it|them|everything)?(?:icons?|folders?|shortcuts?)?"
                        r" ?back(?: where (?:it|they) (?:was|were|belongs?|goes?|go))?(?: please)?[?!.]*$", re.I)
_TOUR = re.compile(r"^(?:go |can you )?(?:walk|run|go) (?:across|over|all over|all the way across|around) (?:the |my )?"
                   r"(?:whole |entire )?screen(?: please)?[?!.]*$|^(?:do |go on )?(?:a |the )?(?:grand )?tour$")
_TRICK = re.compile(r"^(?:(?:can you |could you |will you )?(?:do|show me|perform) (?:a |another |some |your )?tricks?"
                    r"|tricks?|another (?:one|trick))(?: please)?[?!.]*$")
_STREAK = re.compile(r"^(?:what(?:'s| is) (?:my|your) (?:streak|level|xp)|(?:my |your )?(?:streak|level|xp)"
                     r"|what level are you|how many xp|show (?:me )?(?:my |your )?(?:streak|level))[?!.]*$")
_CONVO_ON = re.compile(r"^(?:(?:turn |switch )?on conversation mode|conversation mode on|keep listening"
                       r"|(?:enable|start) conversation mode)$")
_CONVO_OFF = re.compile(r"^(?:(?:turn |switch )?off conversation mode|conversation mode off"
                        r"|(?:disable|stop) conversation mode|don'?t keep listening)$")
_WAKE_OFF = re.compile(r"^(?:stop listening(?: for me)?|(?:turn |switch )?off (?:the )?wake word|wake word off"
                       r"|don'?t listen(?: to me)?|stop listening for (?:hey )?bofrot|hands free(?: mode)? off)$")


class VoiceCommands:
    def __init__(self, h: "CommandHandler") -> None:
        self.h = h

    def commands(self) -> list:
        return [
            (lambda t: _OFF.match(t) is not None, lambda t, raw: self._act("voice_off", "voice:off")),
            (lambda t: _ON.match(t) is not None, lambda t, raw: self._act("voice_on", "voice:on", "happy")),
            (lambda t: _STOP.match(t) is not None, lambda t, raw: self._act("voice_stop", "voice:stop")),
            (lambda t: _FASTER.match(t) is not None, lambda t, raw: self._act("voice_faster", "voice:faster")),
            (lambda t: _SLOWER.match(t) is not None, lambda t, raw: self._act("voice_slower", "voice:slower")),
            (lambda t: _NEXT.match(t) is not None, lambda t, raw: self._act("voice_changed", "voice:next", "happy")),
            (lambda t: _LIST.match(t) is not None, lambda t, raw: self._act("voices_show", "voice:list", "happy")),
            (lambda t: _LEARN.match(t) is not None, lambda t, raw: self._act("wake_learn", "wake:learn", "listening")),
            (lambda t: _WAKE_ON.match(t) is not None, lambda t, raw: self._act("wake_on", "wake:on", "listening")),
            (lambda t: _WAKE_OFF.match(t) is not None, lambda t, raw: self._act("wake_off", "wake:off")),
            (lambda t: _ROBOT_ON.match(t) is not None, lambda t, raw: self._act("robot_on", "robot:on", "happy")),
            (lambda t: _ROBOT_OFF.match(t) is not None, lambda t, raw: self._act("robot_off", "robot:off")),
            (lambda t: _WALK_GO.match(t) is not None, lambda t, raw: self._walk("walk_go", "walk:go", "excited")),
            (lambda t: _WALK_STAY.match(t) is not None, lambda t, raw: self._walk("walk_stay", "walk:stay", "content")),
            (lambda t: _WALK_FREE.match(t) is not None, lambda t, raw: self._walk("walk_free", "walk:free", "happy")),
            (lambda t: _CHAOS_ON.match(t) is not None, lambda t, raw: self._walk("chaos_on", "chaos:on", "smug")),
            (lambda t: _CHAOS_OFF.match(t) is not None, lambda t, raw: self._walk("chaos_off", "chaos:off", "content")),
            (lambda t: _CHAOS_GO.match(t) is not None, lambda t, raw: self._walk("chaos_go", "chaos:go", "smug")),
            (lambda t: _HIDE.match(t) is not None, lambda t, raw: self._walk("chaos_hide_ask", "chaos:hide", "excited")),
            (lambda t: _DANCE.match(t) is not None, lambda t, raw: self._walk("chaos_dance_ask", "chaos:dance", "excited")),
            (lambda t: _FEED.match(t) is not None, lambda t, raw: self._walk("feed_ask", "feed:give", "excited")),
            (lambda t: _HUNGRY_ASK.match(t) is not None, self._hunger),
            (lambda t: _DREAM.match(t) is not None, self._dream),
            (lambda t: _CATCH.match(t) is not None, lambda t, raw: self._walk("rps_start", "game:catch", "smug")),
            (lambda t: self._music_cmd(t) is not None,
             lambda t, raw: self._walk(f"music_{self._music_cmd(t)}", f"music:{self._music_cmd(t)}",
                                       "listening" if self._music_cmd(t) == "what" else "happy")),
            (lambda t: _FRIEND.match(t) is not None, lambda t, raw: self._walk("friend_call", "friend:call", "happy")),
            (lambda t: _TYPING.match(t) is not None, lambda t, raw: self._walk("typing_start", "game:typing", "smug")),
            (lambda t: _RPS.match(t) is not None, lambda t, raw: self._walk("rps_start", "game:rps", "happy")),
            (lambda t: _TIDY.match(t) is not None, lambda t, raw: self._walk("tidy_ask", "tidy:offer", "thinking")),
            (lambda t: _TIDY_UNDO.match(t) is not None, lambda t, raw: self._walk("tidy_ask", "tidy:undo", "thinking")),
            (lambda t: _CLIMB.match(t) is not None, lambda t, raw: self._walk("climb_ask", "climb:go", "excited")),
            (lambda t: _HANG.match(t) is not None, lambda t, raw: self._walk("climb_ask", "climb:top", "excited")),
            (lambda t: _PEEK.match(t) is not None, lambda t, raw: self._walk("peek_ask", "peek:go", "smug")),
            (lambda t: _GRAB.match(t) is not None, lambda t, raw: self._walk("chaos_grab_ask", "chaos:grab_cursor", "smug")),
            (lambda t: _STEAL.match(t) is not None, lambda t, raw: self._walk("steal_ask", "chaos:steal", "smug")),
            (lambda t: _ICON_BACK.match(t) is not None, lambda t, raw: self._walk("icon_ok", "icon:back", "content")),
            (lambda t: _ICON_STEAL.match(t) is not None and not _STEAL.match(t), self._icon_steal),
            (lambda t: _ICON_MOVE.match(t) is not None, self._icon_move),
            (lambda t: _ICON_FIND.match(t) is not None, self._icon_find),
            (lambda t: _TOUR.match(t) is not None, lambda t, raw: self._walk("walk_tour", "walk:tour", "excited")),
            (lambda t: _TRICK.match(t) is not None, lambda t, raw: self._walk("trick_ask", "trick:any", "excited")),
            (lambda t: _STREAK.match(t) is not None, lambda t, raw: self._walk("streak_ask", "streak:show", "happy")),
            (lambda t: _DIARY.match(t) is not None, lambda t, raw: self._walk("diary_show", "diary:show", "content")),
            (lambda t: _PERCH.match(t) is not None, lambda t, raw: self._walk("perch_go_ask", "perch:go", "excited")),
            (lambda t: _PERCH_DOWN.match(t) is not None, lambda t, raw: self._walk("perch_down", "perch:down", "content")),
            (lambda t: _CONVO_ON.match(t) is not None, lambda t, raw: self._act("convo_on", "convo:on", "happy")),
            (lambda t: _CONVO_OFF.match(t) is not None, lambda t, raw: self._act("convo_off", "convo:off")),
            (self._is_voice_name, self._use),
        ]

    def _act(self, key: str, action: str, expression: str | None = None) -> Reply:
        # No text yet: the app does the action, then picks the line (it knows the voice's name).
        return Reply("", expression, action, line=key)

    def _icon_find(self, t: str, raw: str) -> Reply:
        m = _ICON_FIND.match(raw)
        return self._walk("icon_ok", f"icon:find:{m.group('name') or m.group('name2')}", "thinking")

    def _icon_steal(self, t: str, raw: str) -> Reply:
        return self._walk("icon_ok", f"icon:steal:{_ICON_STEAL.match(raw).group('name')}", "smug")

    def _icon_move(self, t: str, raw: str) -> Reply:
        m = _ICON_MOVE.match(raw)
        return self._walk("icon_ok", f"icon:move:{m.group('where').lower()}:{m.group('name')}", "excited")

    def _dream(self, t: str, raw: str) -> Reply:
        from character.effects import Dream
        what = Dream.last
        if what is None:
            return self.h._reply("dream_none", "thinking")
        return self.h._reply(f"dream_{what}", "love")

    def _hunger(self, t: str, raw: str) -> Reply:
        level, pct = self.h.hunger_level()
        return self.h._reply(f"hunger_ask_{level}", "glum" if level == "hungry" else "content", percent=str(pct))

    @staticmethod
    def _music_cmd(t: str) -> str | None:
        t = t.strip(" ?!.").lower()
        for rx, cmd in _MUSIC:
            if rx.match(t):
                return cmd
        return None

    def _walk(self, key: str, action: str, expression: str) -> Reply:
        reply = self.h._reply(key, expression)
        reply.action = action
        return reply

    def _is_voice_name(self, t: str) -> bool:
        m = _USE.match(t)
        if not m:
            return False
        names = [n.lower() for n in self.h.voice_names()]
        return any(n.split()[0] == m.group("name") for n in names)

    def _use(self, t: str, raw: str) -> Reply:
        name = _USE.match(t).group("name")
        return self._act("voice_changed", f"voice:use:{name}", "happy")
