#!/usr/bin/env python3
"""
settingsaiphone: the iPhone's AI settings, screens 56 to 62 (docs/lanes/iphone-plan.json todo ux-settings-ai; test rows IP-settingsai-1 to 3 of
docs/TEST-PLAN.md), driven through the control socket of the hidden test phone.

    WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/settingsaiphone-check.py
    ... -- python3 checks/settingsaiphone-check.py --relaunch    IP-settingsai-2: the search model's line when its download was started elsewhere
    python3 checks/settingsaiphone-check.py --selftest           the stand-in (no app): the clean model, then each MUTANT of it; exit 0 only when every one reads red

Prints one line per case and last `N checks, F failed, U not judged` (exit 1 when F or U is above 0).

Expected values come from the accepted design (docs/design/boards/iphone-screens-s1/g4.mjs, frames 56 to 62), docs/IPHONE-DESIGN.md 3.1, the plan's
acceptance of ux-settings-ai and the Mac's mark files, never from a built screen. The model in this file is the mutation rig only. No mail account is
connected and nothing leaves this machine: the only transport is the local control socket (and the stand-in's own).

The screens' ids (`iphone-settings-ai.<region>[.<element>...]`), read from Sources/Features/SettingsAIPhone:
  rows   .nav | .decisions.engine | .decisions.route | .decisions.pages | .decision | .decision.entries | .agents.providers | .agents.list
         .missing | .replies | .prompt | .versions | .sources | .search            clicks  .decisions.engine.<id> | .decision.entry.<n>.enabled ...
  the frame's way out: iphone-settings-ai.key.way-out. The welcome is left first (journeys/lib/phonestart.py); with it up every driven case says
  NOT JUDGED and names the remedy.

MUTANTS (each is a broken copy of the app's behaviour; the stand-in makes it, the case named on the same line must turn red; on the app the lead makes
the same break in the named file and runs the line):
| mutant | broken copy (file in Sources/Features/SettingsAIPhone) | the case that turns red |
"""
# MUTANTS: mutant | the case it turns red | the broken copy of the app (stand-in: --selftest makes it; app: a copy of the tree with this break, built by the lead)
# MUT marks-missing              | IP-settingsai-src.marks                      | the Mac's Marks/openai.svg removed (or SAIProviderRow draws a letter)
# MUT surface-wrong             | IP-settingsai-1.door-surface-word            | the surface word after a door is any word but iphone-settings-ai and iphone-settings
# MUT words-member-missing      | IP-settingsai-src.words-read-outside         | SettingsAIPhoneWords.swift: hubTitle, hubValue or hubAttention removed (the Settings home rows read them)
# MUT screen-blank              | IP-settingsai-1.doors-drawn                  | the screen opens in the state but draws nothing: its title is not on screen (a push lost under another transition)
# MUT route-claims-mac           | IP-settingsai-4.unpaired-route               | SettingsAIPhoneWords.swift: route(_:paired:) returns the waits-for-your-Mac sentence whether or not a Mac is paired
# MUT route-silent-paired        | IP-settingsai-4.paired-route                 | SettingsAIPhoneWords.swift: route(_:paired:) returns the no-Mac sentence even when a Mac is paired
# MUT page-route-claims-mac      | IP-settingsai-4.unpaired-page                | SettingsAIPhoneEntryRow.swift: the model entry's route line is the waits-for-your-Mac sentence whether or not a Mac is paired
# MUT page-route-silent-paired   | IP-settingsai-4.paired-page                  | SettingsAIPhoneEntryRow.swift: the model entry's route line is the no-Mac sentence even when a Mac is paired
# MUT amber-missing-unpaired     | IP-settingsai-4.unpaired-amber               | SettingsAIPhoneMissing.swift: line(.decision) returns nil for the Mac engine when no Mac is paired
# MUT amber-when-paired          | IP-settingsai-4.paired-amber                 | SettingsAIPhoneMissing.swift: line(.decision) returns the no-Mac line for the Mac engine even when a Mac is paired
# MUT field-inert                | IP-settingsai-1.foot-field                   | SettingsAIPhoneState.swift: openFinder() does nothing (or the registration omits the field key)
# MUT sentence-not-in-catalogue | IP-settingsai-src.catalogue                | any file of the folder passes a sentence to t( or Words.text( that is not a catalogue key with 14 languages
# MUT make-rule-inert            | IP-settingsai-1.corrections-make-rule        | SettingsAIPhoneCorrections.swift: makeRule() does nothing (no rule added, no page opened)
# MUT refit-inert                | IP-settingsai-1.corrections-refit            | SettingsAIPhoneCorrections.swift: refit() does nothing (no answer under the link)
# MUT goon-inert                 | IP-settingsai-5.go-on-in-background          | PhoneIndexTasks.swift: press() records nothing (the key stays on its offer, no submit asked)
# MUT goon-no-device             | IP-settingsai-5.go-on-names-the-device       | PhoneIndexTasks.swift: the press is recorded without the device word (goon_asked stays none)
# MUT refit-mac-word             | IP-settingsai-1.corrections-refit-phone-words | SettingsAIPhoneCorrections.swift: phoneNote returns the Mac's sentence 'on this Mac'
# MUT reset-keeps-state          | IP-settingsai-5.test-reset                   | SettingsAIPhoneState.swift: fixtureReset() does nothing (or the registration does not observe the reset)
# MUT amber-words               | IP-settingsai-src.no-amber-words             | any Text( in the folder takes foregroundStyle(WhooshPalette.warning)
# MUT own-top-links              | IP-settingsai-src.top-line                   | SettingsAIPhoneKit.swift: SAIPage draws its own top links, or the registration drops PhoneTitles.add
# MUT engine-line-claims-sync    | IP-settingsai-4.unpaired-engine-line         | SettingsAIPhoneEngine.swift: the My Mac line says the sync state with no paired Mac
# MUT engine-line-silent-paired  | IP-settingsai-4.paired-engine-line           | SettingsAIPhoneEngine.swift: the My Mac line says no Mac is paired even when one is
# MUT corrections-top            | IP-settingsai-1.corrections-on-first-screen  | SettingsAIPhoneDecisions.swift: SAICorrectionsBlock() back at the top, under ENGINE (drawing 56 puts it last)
# MUT names-semibold             | IP-settingsai-src.regular-names              | SettingsAIPhoneAgents.swift or SettingsAIPhoneEntryRow.swift: a name Text takes emphasized: true again
# MUT own-row-height             | IP-settingsai-src.group-rows                 | a row takes .frame(minHeight: SettingsPhoneMetrics.row) again
# MUT own-chevron                | IP-settingsai-src.group-signs                | SettingsAIPhoneKit.swift: SAIRow draws its own chevron.right or value Text again
# MUT door-line-old-row          | IP-settingsai-src.door-line                  | SettingsAIPhoneRegistration.swift: the door line goes back through `iphone-settings.row.ai`
# MUT inner-stack                | IP-settingsai-src.one-stack                  | any file of the part opens a NavigationStack(
# MUT literal-text               | IP-settingsai-src.no-literal-text            | any view types a user-facing word in a Text("...")
# MUT back-inert                 | IP-settingsai-1.back-returns                 | SettingsAIPhoneRegistration.swift: the way-out key's action is empty
# MUT door-decisions-inert    | IP-settingsai-1.door-decisions                    | SettingsPhoneClicks.swift (settings part) or SettingsAIPhoneDoors.open: the click of `iphone-settings.row.decisions` returns false and opens nothing
# MUT door-agents-inert       | IP-settingsai-1.door-agents                       | SettingsPhoneClicks.swift (settings part) or SettingsAIPhoneDoors.open: the click of `iphone-settings.row.agents` returns false and opens nothing
# MUT door-replies-inert      | IP-settingsai-1.door-replies                      | SettingsPhoneClicks.swift (settings part) or SettingsAIPhoneDoors.open: the click of `iphone-settings.row.replies` returns false and opens nothing
# MUT door-search-inert       | IP-settingsai-1.door-search                       | SettingsPhoneClicks.swift (settings part) or SettingsAIPhoneDoors.open: the click of `iphone-settings.row.search` returns false and opens nothing
# MUT engine-three               | IP-settingsai-1.engine-four-choices          | SettingsAIPhoneEngine.swift: SAIEngine.allCases drops .thisPhone
# MUT engine-not-saved           | IP-settingsai-1.engine-saved-and-read-back   | SettingsAIPhoneActs.swift: choose() skips store.chooseEngine
# MUT coming-soon-selectable     | IP-settingsai-1.this-iphone-says-why         | SettingsAIPhoneEngine.swift: SAIEngine.thisPhone.saved returns .local
# MUT route-same                 | IP-settingsai-1.route-follows-the-engine     | SettingsAIPhoneWords.swift: route(_:) returns one sentence for every engine
# MUT decision-page-missing      | IP-settingsai-1.decision-pages               | SettingsAIPhoneDecisions.swift: ForEach(store.pages) skips the Labels page
# MUT entry-toggle-inert         | IP-settingsai-1.decision-entries             | SettingsAIPhoneActs.swift: toggle() does nothing
# MUT reorder-inert              | IP-settingsai-1.decision-reorder             | SettingsAIPhoneActs.swift: move() does nothing
# MUT model-menu-not-saved       | IP-settingsai-1.agents-marks-and-menu        | SettingsAIPhoneActs.swift: setModel() skips store.setModel
# MUT replies-use-inert          | IP-settingsai-1.replies-rows                 | SettingsAIPhoneActs.swift: setUse() does nothing
# MUT pills-missing              | IP-settingsai-1.prompt-pills                 | SettingsAIPhonePrompt.swift: SAIPills draws every word as plain text (no .variable piece)
# MUT save-no-version            | IP-settingsai-1.save-keeps-a-version         | SettingsAIPhoneActs.swift: savePrompt() runs replies.run(.setRetrievalSetting) instead of replies.save (no saveReplyPromptVersion)
# MUT restore-inert              | IP-settingsai-1.versions-restore             | SettingsAIPhoneClicks.swift and SettingsAIPhonePrompt.swift: the version row skips store.restore
# MUT sources-names-mac          | IP-settingsai-1.sources-where                | SettingsAIPhoneSources.swift: SAISourceWhere.notSynced words return 'from my Mac'
# MUT false-device-line          | IP-settingsai-src.no-false-device-line       | a Words or view file gets a line naming the Mac as a folder's place or as the writer of drafts
# MUT search-no-count            | IP-settingsai-1.search-count                 | SettingsAIPhoneSearch.swift: indexLine always says indexWaits
# MUT line-stuck-downloading     | IP-settingsai-2.own-click                    | SettingsAIPhoneSearch.swift: the line reads the store once and ignores the changes it announces
# MUT line-own-click-only        | IP-settingsai-2.started-elsewhere            | SettingsAIPhoneSearch.swift: the line keeps the state its own Download click set and never reads MeaningLineModel.state
# MUT no-mark                    | IP-settingsai-3.amber-dot-and-line           | SettingsAIPhoneMissing.swift: line() returns nil
# MUT mac-word                   | IP-settingsai-3.no-mac-word                  | SettingsAIPhoneMissing.swift: words() returns x.words (the Mac's 'not on this Mac' sentence) for meaning-missing
# MUT entry-switch-on-line       | IP-settingsai-src.entry-one-line             | SettingsAIPhoneEntryRow.swift: SAIEntryRow draws the switch (SAISwitch) or the question field on the line again, or the decision page says the route
# MUT entry-block                | IP-settingsai-6.entry-lines                  | SettingsAIPhoneEntryRow.swift: an entry is the old block (about 95 high, no grip, no kind capsule at the right, no Off word when off)
# MUT provider-pill              | IP-settingsai-src.agents-lines               | SettingsAIPhoneAgents.swift: SAIProviderRow draws the grey capsule button (SAIPill) or a bare mark again, or the list draws the model menu or the Allowed sentence
# MUT provider-capsule           | IP-settingsai-7.provider-agent-lines         | SettingsAIPhoneAgents.swift: "Add a key" is a capsule button on a taller line, or an agent's line wraps its model's name (two lines)
# MUT engine-inline-src          | IP-settingsai-src.engine-one-line            | SettingsAIPhoneDecisions.swift: screen 56 draws the four engine choices again (SAIEngineCard) instead of the one line that opens them
# MUT engine-inline              | IP-settingsai-8.engine-line                  | SettingsAIPhoneEngine.swift: ENGINE is the four choices on screen 56 (no 57 point line; the choices drawn there)
# MUT prompt-old-form            | IP-settingsai-src.prompt-as-drawn            | SettingsAIPhonePrompt.swift: the title is the large one, the editor a white card of a fixed least height, the chips grey, or "@ variable" not in the keyboard's bar
# MUT prompt-large               | IP-settingsai-9.prompt-title                 | SettingsAIPhonePrompt.swift: the prompt page's title is the 34 point large title again, or the card's measured box is its text's (no 14 round it)
# MUT search-pill-src            | IP-settingsai-src.search-as-drawn            | SettingsAIPhoneSearch.swift: the search model's act is a capsule button (SAIPill) again, or INDEX is not the drawn card with its title inside
# MUT search-pill                | IP-settingsai-10.search-line                 | SettingsAIPhoneSearch.swift: the search model's act is a capsule button beside the words (the line is not the control), or the index line is not drawn
# MUT sources-switch-src         | IP-settingsai-src.sources-lines              | SettingsAIPhoneSources.swift: every folder draws a switch again (no state words at the right), or the lines keep the old dividers
# MUT sources-switch-empty       | IP-settingsai-11.sources-lines               | SettingsAIPhoneSources.swift: a folder that is not synced and off draws an empty switch, or a folder's line is not 57 high
# MUT old-group-pieces           | IP-settingsai-src.drawn-group-pieces         | any file of the part draws the Settings part's section title, note or divider again (SettingsPhoneSection, SettingsPhoneNote, SettingsPhoneDivider)
# MUT corrections-lines-src     | IP-settingsai-src.corrections-one-line       | SettingsAIPhoneCorrections.swift: the Corrections card stacks its count and its links on lines of their own again (no FlowLayout)
# MUT corrections-lines          | IP-settingsai-1.corrections-one-sentence     | SettingsAIPhoneCorrections.swift: "Make a rule from these" stands on its own line under the count, not in the count's sentence
# MUT rule-door-unset           | IP-settingsai-src.rule-door                  | SettingsAIPhoneRegistration.swift or SettingsAIPhoneActs.swift: the inbox's door InboxPhoneRuleDoor.open is not set, or its act adds no rule from the sender
# MUT rule-no-draft              | IP-settingsai-13.rule-from-message           | SettingsAIPhoneActs.swift: ruleFromSender opens the Which tab page with no new rule from the sender (or not on the rule's page)
# MUT groups-low                 | IP-settingsai-12.group-title-place           | SettingsAIPhoneKit.swift: SAIPage spaces its parts again (VStack spacing 8) or the small title takes its old 12 above: the first card stands about 12 lower
# MUT lm-line-missing            | IP-settingsai-20.lm-line                     | SettingsAIPhoneAgents.swift: the provider card draws no SAIPhoneModelLine (or not first)
# MUT lm-line-inert              | IP-settingsai-20.lm-open                     | SAIPhoneModelClicks.swift: open() does not push the page `lm`
# MUT lm-download-inert          | IP-settingsai-20.lm-download                 | PhoneLanguageModel.swift: download() returns false and starts nothing
# MUT lm-pause-inert             | IP-settingsai-20.lm-pause                    | PhoneLanguageModel.swift: pause() does nothing
# MUT lm-resume-from-zero        | IP-settingsai-20.lm-resume                   | ModelInstaller.swift or PhoneLanguageModel.swift: Resume deletes the parts and starts over at 0 bytes
# MUT lm-cancel-inert            | IP-settingsai-20.lm-cancel                   | PhoneLanguageModel.swift: cancel() does nothing
# MUT lm-never-ready             | IP-settingsai-20.lm-ready                    | PhoneLanguageModel.swift: the state stops at downloading (onChange not followed)
# MUT lm-remove-inert            | IP-settingsai-20.lm-remove                   | PhoneLanguageModel.swift: remove() does nothing (the files stay)
# MUT lm-retry-inert             | IP-settingsai-20.lm-retry                    | PhoneLanguageModel.swift: retry() does nothing after a failure
# MUT lm-more-pressable          | IP-settingsai-20.lm-more-models              | SettingsAIPhoneModelPage.swift: "Inkling 2 Mini" is a control (a click is taken)
# MUT lm-apple-card-missing      | IP-settingsai-21.lm-apple-card               | SettingsAIPhoneModelPage.swift: the Apple Intelligence card is not drawn above the model's card, or its line says nothing
# MUT lm-ready-model-only        | IP-settingsai-21.lm-ready-either             | SAIPhoneModelWords.swift: the line says Ready only when the downloaded model is ready (Apple Intelligence ready reads Download)

import json
import os
import socket
import socketserver
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

P = "iphone-settings-ai."
WELCOME = "iphone-welcome-accounts"
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"
ROOTS = ["decisions", "agents", "replies", "search"]
ENGINES = ["my-mac", "this-iphone", "jev", "off"]              # the design's four choices (frame 56), in its order
STORE_STATES = ["notDownloaded", "downloading", "ready", "failed"]
WHERE_OK = {"this-iphone": "on this iPhone"}                     # frame 61: the one line the sync state carries; any other state says its own catalogue word, never a device
MARKS_DIR = os.path.join(ROOT, "Sources", "Features", "SettingsWindow", "Marks")
WAIT_S = 20.0                                                  # a step waits for its word up to this ceiling, never for two equal reads
DL_WAIT_S = 120.0                                              # a download is followed up to this ceiling (the stand-in shortens both)


class NotJudged(Exception):
    """A step the case needs cannot be done here: the case says NOT JUDGED and why."""


class NotDrawn(Exception):
    """The socket's state says a screen is open but the view is not on screen (a push lost under another transition): a FAIL, never a NOT JUDGED."""


CASES = []   # (case id, mutant key, mutant words, mode, fn)


def case(cid, mutant, words, mode="main"):
    def deco(fn):
        CASES.append((cid, mutant, words, mode, fn))
        return fn
    return deco


# ---- helpers ------------------------------------------------------------------------------------------------------------------------

def wait(pred, secs=None, step=0.1):
    """The word a step wants, waited for up to a ceiling (a tap's word follows it by 0.1 s or more under load)."""
    end = time.time() + (WAIT_S if secs is None else secs)
    last = None
    while True:
        last = pred()
        if last:
            return last
        if time.time() > end:
            return last
        time.sleep(step)


def drawn(c, ax):
    """What `measure` says of a view carrying `ax`: (True, frame) when it is on screen, (False, the socket's own words) when it is not, (None, why) when the verb cannot say."""
    try:
        r = c.measure(ax)
    except Unreadable as e:
        return (False, str(e)) if "nothing on screen carries" in str(e) else (None, str(e))
    f = r.get("frame") or {}
    return (bool(f) and f.get("w", 1) > 0), str(r)


def frame(c, ax):
    """The frame `measure` gives for `ax`, or None when nothing on screen carries it."""
    try:
        return c.measure(ax).get("frame")
    except Unreadable:
        return None


def wait_drawn(c, ax):
    """Waits (up to the ceiling, never a fixed time) for the view. Returns (state, last measure reply): state None when `measure` cannot answer."""
    last = [(None, "not asked")]
    def look():
        last[0] = drawn(c, ax)
        return last[0][0] is not False
    ok = wait(look)
    return (None if last[0][0] is None else bool(ok)), last[0][1]


def nav(c):
    return c.rows(P + "nav")[0]


LINE_TWO = 57.0          # WhooshConstants.PHONE_TWO_LINE_ROW_PT: a group line with a title and a second line (the board renders it at 57)
LINE_TOL = 2.0           # the lead's tolerance on a measured line
PhoneRowMin = 46.0       # PhoneMetrics.groupRowMin: kit.css `.gr{min-height:46px}`, a line with no second line
TILE_LINE = 29.0 + 2 * 10.0   # a one-line line with a tile: `.gi{height:29px}` and `.gr{padding:10px ...}` above and below (drawing 58: agents 49 apart)


def line_h(c, ax):
    """The height `measure` gives for the view carrying `ax`, or None when nothing on screen carries it."""
    f = frame(c, ax)
    return None if not f else float(f.get("h", 0))


def open_entry(c, page, n):
    """A decision page's entry line, tapped: its own page opens (the switch and the question are there)."""
    c.click(P + "decisions.page." + page)
    wait(lambda: nav(c)["page"] == "decision." + page)
    c.click(P + "decision.entry.%d" % n)
    if not wait(lambda: nav(c)["page"].startswith("entry.")):
        raise NotDrawn("the line decision.entry.%d was tapped and its page did not open (nav %s)" % (n, nav(c)))


def leave_settings_ai(c):
    for _ in range(10):
        if not nav(c).get("open"):
            return
        c.click(P + "key.way-out")
    raise NotJudged("the way-out key does not leave the screen (iphone-settings-ai.key.way-out)")


def reach(c, root):
    """The first page `root` of the screen, from wherever the app is: out of this screen, onto the Settings home, through its row `iphone-settings.row.<root>`."""
    leave_settings_ai(c)
    if c.uistate().get("surface") != "iphone-settings":
        try:
            c.click("iphone-mailboxes.settings")
        except Unreadable:
            c.click("iphone-inbox.back")
            c.click("iphone-mailboxes.settings")
    for _ in range(8):
        if c.rows("iphone-settings.nav")[0].get("depth", 0) == 0:
            break
        c.click("iphone-settings.back")
    c.click("iphone-settings.row." + root)
    got = wait(lambda: nav(c).get("root") == root)
    if not got:
        raise NotDrawn("the row iphone-settings.row.%s was clicked and the screen did not appear (nav %s; title measure: %s)" % (root, nav(c), drawn(c, P + root + ".title")[1]))
    ok, said = wait_drawn(c, P + root + ".title")
    if ok is False:
        raise NotDrawn("the state says %s is open but its title %s%s.title is not on screen (blank page; measure said: %s)" % (root, P, root, said))


def to_engine(c):
    """Screen 56's ENGINE line, tapped: the engine's page with the four choices (drawing 56 draws one line; the choices are a page away)."""
    reach(c, "decisions")
    c.click(P + "decisions.engine.open")
    if not wait(lambda: nav(c)["page"] == "engine"):
        raise NotDrawn("the ENGINE line was tapped and the engine's page did not open (nav %s)" % nav(c))


def eq(got, want, what=""):
    return got == want, "%s: wanted %r, got %r" % (what, want, got) if got != want else what or "ok"


def ensure_provider(c):
    """A connected provider (an agent's model menu needs at least two models): the key is typed in the page's own field, as an owner does."""
    reach(c, "agents")
    prov = c.rows(P + "agents.providers")
    if any(p["connected"] for p in prov):
        return
    target = next((p["id"] for p in prov if not p["connected"]), None)
    if target is None:
        raise NotJudged("no provider row on screen")
    c.click(P + "agents.provider.%s.add-key" % target)
    c.click(P + "agents.provider.%s.key" % target)
    c.type("sk-fixture-key")
    c.click(P + "agents.provider.%s.connect" % target)
    if not wait(lambda: any(p["connected"] for p in c.rows(P + "agents.providers")), 8):
        raise NotJudged("the test engine did not take a key for %s: connect one provider by hand and run again" % target)


# ---- source cases (no app) ----------------------------------------------------------------------------------------------------------

@case("IP-settingsai-src.marks", "marks-missing", "a provider's mark file is not in the Mac's Marks folder (the page would draw a letter or nothing)", "src")
def _(c):
    ids = ["anthropic", "openai", "gemini", "openrouter"]    # AISettingsStore.shownProviders: the four rows the page draws
    assets = {"anthropic": "anthropic", "openai": "openai", "gemini": "gemini", "openrouter": "openrouter"}   # ProviderMark.asset
    folder = getattr(c, "marks_dir", MARKS_DIR)
    miss = [a for i, a in assets.items() if not os.path.exists(os.path.join(folder, a + ".svg"))]
    return not miss, ("every provider's mark is the Mac's file in %s" % folder) if not miss else "missing mark files: %s" % miss


@case("IP-settingsai-src.one-stack", "inner-stack", "a screen of this part opens a NavigationStack of its own", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    texts = {f: open(os.path.join(d, f), encoding="utf-8").read() for f in os.listdir(d) if f.endswith(".swift")}
    if getattr(c, "inject_stack", False):
        texts["Injected.swift"] = "NavigationStack(path: x) {"
    bad = [f for f, t in texts.items() if "NavigationStack(" in t]
    return not bad, "no NavigationStack( in this part" if not bad else "NavigationStack( in %s" % bad


def _call_arities(text, name):
    """The number of top-level arguments of each `SettingsAIPhoneWords.<name>(...)` call in a Swift text (a member read without a call: None)."""
    import re
    out = []
    for m in re.finditer(r"\bSettingsAIPhoneWords\.%s\b(\()?" % re.escape(name), text):
        if not m.group(1):
            out.append(None)
            continue
        depth, n, i, seen = 1, 0, m.end(), False
        while i < len(text) and depth:
            ch = text[i]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif ch == "," and depth == 1:
                n += 1
            elif not ch.isspace() and depth == 1:
                seen = True
            i += 1
        out.append(n + 1 if seen else 0)
    return out


def _def_arities(text, name):
    import re
    out = set()
    for m in re.finditer(r"\bstatic\s+(?:@\w+\s+)*func\s+%s\s*\(" % re.escape(name), text):
        depth, n, i, seen = 1, 0, m.end(), False
        while i < len(text) and depth:
            ch = text[i]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif ch == "," and depth == 1:
                n += 1
            elif not ch.isspace() and depth == 1:
                seen = True
            i += 1
        out.add(n + 1 if seen else 0)
    return out


@case("IP-settingsai-src.words-read-outside", "words-member-missing", "a member of SettingsAIPhoneWords that a file outside this folder reads is not in this part's Words file, or is not there with the number of arguments the caller gives (the merged build stops on it)", "src")
def _(c):
    import re
    mine = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    words = open(os.path.join(mine, "SettingsAIPhoneWords.swift"), encoding="utf-8").read()
    have = set(re.findall(r"\bstatic\s+(?:@\w+\s+)*(?:func|var|let)\s+(\w+)", words))
    texts = {}
    for dp, _dn, fns in os.walk(os.path.join(ROOT, "Sources")):
        if os.path.abspath(dp).startswith(os.path.abspath(mine)):
            continue
        for f in fns:
            if f.endswith(".swift"):
                texts[os.path.join(dp, f)] = open(os.path.join(dp, f), encoding="utf-8").read()
    if getattr(c, "inject_wordread", False):
        texts["Injected.swift"] = "SettingsAIPhoneWords.removedByMistake SettingsAIPhoneWords.route(.a, .b, .c)"
    miss = []
    names = {}
    for f, t in texts.items():
        for n in set(re.findall(r"\bSettingsAIPhoneWords\.(\w+)", t)):
            names.setdefault(n, []).append(f)
    for n, fs in sorted(names.items()):
        if n not in have:
            miss.append("%s (read in %s)" % (n, os.path.basename(fs[0])))
            continue
        defs = _def_arities(words, n)
        for f in fs:
            for k in _call_arities(texts[f], n):
                if k is not None and defs and k not in defs:
                    miss.append("%s called with %d argument(s) in %s; this file defines it with %s" % (n, k, os.path.basename(f), sorted(defs)))
    return not miss, ("every SettingsAIPhoneWords member read outside the folder exists, with its argument count (%d names)" % len(names)) if not miss else "missing: %s" % miss


def _literals():
    import re
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    out = {}
    for f in sorted(os.listdir(d)):
        if f.endswith(".swift"):
            for m in re.finditer(r'(?:\bt|Words\.text)\(\s*"((?:[^"\\]|\\.)*)"', open(os.path.join(d, f), encoding="utf-8").read()):
                out.setdefault(m.group(1).replace('\\"', '"'), f)
    return out


CATALOGUE_LANGS = ["en", "fr", "es", "pt", "de", "it", "nl", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]
CATALOGUE_OUTSIDE = {"Search by meaning is off: the search model is not on this iPhone."}      # the search part delivers this sentence


@case("IP-settingsai-src.catalogue", "sentence-not-in-catalogue", "a sentence these pages draw (through t( or Words.text( in any file of the folder) is not a key of the string catalogue with its 14 languages: it stays English on a French phone (owner: don't mix languages)", "src")
def _(c):
    import json
    lits = _literals()
    if getattr(c, "inject_nokey", False):
        lits["A sentence nobody put in the catalogue"] = "Injected.swift"
    cat = getattr(c, "catalogue", None)
    if cat is None:
        cat = json.load(open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8")).get("strings", {})
    bad = []
    for k, f in sorted(lits.items()):
        if k in CATALOGUE_OUTSIDE:
            continue
        have = (cat.get(k) or {}).get("localizations", {})
        got = [l for l in CATALOGUE_LANGS if (have.get(l) or {}).get("stringUnit", {}).get("value")]
        if len(got) < len(CATALOGUE_LANGS):
            bad.append("%r (%s): %d of 14 languages" % (k, f, len(got)))
    return not bad, ("every one of the %d sentences is a catalogue key with 14 languages" % len(lits)) if not bad else "%d not in the catalogue: %s" % (len(bad), bad[:3])


@case("IP-settingsai-src.no-amber-words", "amber-words", "a sentence on these screens is drawn in the warning colour (a warning is an amber dot, then the words in the ink)", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    bad = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".swift"):
            for n, line in enumerate(open(os.path.join(d, f), encoding="utf-8").read().splitlines(), 1):
                if "Text(" in line and "foregroundStyle(" in line and "WhooshPalette.warning" in line:
                    bad.append("%s:%d" % (f, n))
    if getattr(c, "inject_amber", False):
        bad.append("Injected.swift:1")
    return not bad, "no sentence is drawn in the warning colour (the dot is)" if not bad else "amber words: %s" % bad[:4]


@case("IP-settingsai-src.top-line", "own-top-links", "the pages draw their top-right links themselves instead of the frame's PhoneTopLine, or the screen registers no title", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    kit = open(os.path.join(d, "SettingsAIPhoneKit.swift"), encoding="utf-8").read()
    reg = open(os.path.join(d, "SettingsAIPhoneRegistration.swift"), encoding="utf-8").read()
    if getattr(c, "inject_owntop", False):
        kit = kit.replace("PhoneTopLine(", "Own(")
    ok = "PhoneTopLine(surface:" in kit and "PhoneTitles.add(surface:" in reg
    return ok, "pages use PhoneTopLine and the screen registers its title" if ok else "PhoneTopLine or PhoneTitles.add is missing"


@case("IP-settingsai-src.regular-names", "names-semibold", "a row's name (an agent's name, a proposed label's path) is set in the semibold where the drawing sets it regular (kit.css `.gr` has no weight)", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    bad = []
    for f, key in (("SettingsAIPhoneAgents.swift", "agent.name"), ("SettingsAIPhoneEntryRow.swift", "Text(path)")):
        for n, line in enumerate(open(os.path.join(d, f), encoding="utf-8").read().splitlines(), 1):
            if key in line and "emphasized: true" in line:
                bad.append("%s:%d" % (f, n))
    if getattr(c, "inject_semibold", False):
        bad.append("Injected.swift:1")
    return not bad, "names are in the regular weight" if not bad else "semibold names: %s" % bad


@case("IP-settingsai-src.group-rows", "own-row-height", "a row of a group is sized by its own number or by SettingsPhoneMetrics.row instead of the frame's phoneGroupRow()", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    bad = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".swift"):
            for n, line in enumerate(open(os.path.join(d, f), encoding="utf-8").read().splitlines(), 1):
                if "SettingsPhoneMetrics.row" in line:
                    bad.append("%s:%d" % (f, n))
    if getattr(c, "inject_ownrow", False):
        bad.append("Injected.swift:1")
    return not bad, "no row of this part is sized outside phoneGroupRow()" if not bad else "own row size: %s" % bad


@case("IP-settingsai-src.group-signs", "own-chevron", "a group line draws its own chevron or value style instead of the frame's PhoneGroupChevron and PhoneGroupCount", "src")
def _(c):
    import re
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    kit = open(os.path.join(d, "SettingsAIPhoneKit.swift"), encoding="utf-8").read()
    if getattr(c, "inject_ownchev", False):
        kit += ' Image(systemName: "chevron.right")'
    bad = []
    if 'systemName: "chevron.right"' in kit:
        bad.append("SettingsAIPhoneKit.swift: own chevron.right")
    for f in sorted(os.listdir(d)):
        if f.endswith(".swift") and re.search(r'systemName: "chevron\.right"', open(os.path.join(d, f), encoding="utf-8").read()) and f != "SettingsAIPhoneKit.swift":
            bad.append(f + ": own chevron.right")
    ok = "PhoneGroupChevron()" in kit and "PhoneGroupCount(words:" in kit and not bad
    return ok, "the row draws PhoneGroupChevron and PhoneGroupCount" if ok else "own chevron or value style: %s" % (bad or "frame parts missing")


@case("IP-settingsai-src.door-line", "door-line-old-row", "the screen's door line still runs through the removed home row iphone-settings.row.ai", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    texts = "".join(open(os.path.join(d, f), encoding="utf-8").read() for f in os.listdir(d) if f.endswith(".swift"))
    if getattr(c, "inject_oldrow", False):
        texts += ' "iphone-settings.row.ai"'
    ok = "iphone-settings.row.ai" not in texts and '"iphone-settings.row.decisions"]' in texts
    return ok, "the door line ends at iphone-settings.row.decisions" if ok else "the removed row is named, or the door line does not end at iphone-settings.row.decisions"


@case("IP-settingsai-src.no-literal-text", "literal-text", "a user-facing word typed in a view instead of the catalogue", "src")
def _(c):
    import re
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    bad = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".swift") or f == "SettingsAIPhoneWords.swift":
            continue
        for n, line in enumerate(open(os.path.join(d, f), encoding="utf-8").read().splitlines(), 1):
            for m in re.finditer(r'\bText\("([^"\\]*[A-Za-z]{3,}[^"\\]*)"\)', line):
                bad.append("%s:%d %r" % (f, n, m.group(1)))
    if getattr(c, "inject_literal", False):
        bad.append("Injected.swift:1 'Hello'")
    return not bad, "every Text( takes a word from the catalogue" if not bad else "typed words: %s" % bad[:4]


@case("IP-settingsai-src.no-false-device-line", "false-device-line", "a sentence on these pages says a folder is 'from my Mac' or that your Mac writes the drafts (the data carries neither)", "src")
def _(c):
    import re
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    text = "\n".join(open(os.path.join(d, f), encoding="utf-8").read() for f in os.listdir(d) if f.endswith(".swift"))
    if getattr(c, "inject_device", False):
        text += '\nt("Drafts are written by your Mac while it is awake.")'
    bad = re.findall(r'"[^"\n]*(?:from my Mac|On my Mac|written by your Mac|Mac writes)[^"\n]*"', text)
    return not bad, "no sentence names the Mac as a folder's place or as the writer of drafts" if not bad else "false lines: %s" % bad[:3]


def _struct(text, name):
    """The text of `struct <name>` up to the next top-level declaration."""
    import re
    m = re.search(r"\nstruct %s\b" % re.escape(name), "\n" + text)
    if not m:
        return ""
    rest = ("\n" + text)[m.end():]
    n = re.search(r"\n(?:struct|enum|extension|final class|class) ", rest)
    return rest[:n.start()] if n else rest


@case("IP-settingsai-src.entry-one-line", "entry-switch-on-line", "an entry of a decision page is not ONE line (drawing 57): its line draws the switch or the question field, misses the number disc, the kind capsule or the grip, or the page says the route sentence the entry's own page says", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    row = _struct(open(os.path.join(d, "SettingsAIPhoneEntryRow.swift"), encoding="utf-8").read(), "SAIEntryRow")
    page = _struct(open(os.path.join(d, "SettingsAIPhoneDecisions.swift"), encoding="utf-8").read(), "SettingsAIPhoneDecisionPage")
    if getattr(c, "inject_entryswitch", False):
        row += "\n SAISwitch(on: entry.enabled)"
    bad = [w for w, ok in (("no SAIEntryRow", bool(row)), ("a switch on the line", "SAISwitch(" not in row), ("a question field on the line", "TextField(" not in row),
                            ("no number disc", "SAIMetrics.disc" in row), ("no kind capsule", "SAIKind(" in row), ("no grip", '"line.3.horizontal"' in row),
                            ("the decision page says the route", "SettingsAIPhoneWords.route(" not in page and bool(page))) if not ok]
    return not bad, "the entry is one line: disc, title, second line, kind, grip; the switch and the question are on its page" if not bad else "entry line: %s" % bad


@case("IP-settingsai-src.agents-lines", "provider-pill", "drawing 58: a provider's line draws a capsule button or a bare mark instead of the white tile and accent words, or the agents' list draws the model menu or the Allowed sentence its own page holds", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    text = open(os.path.join(d, "SettingsAIPhoneAgents.swift"), encoding="utf-8").read()
    row, page = _struct(text, "SAIProviderRow"), _struct(text, "SettingsAIPhoneAgents")
    if getattr(c, "inject_pill", False):
        row += "\n SAIPill(title: SettingsAIPhoneWords.addKey"
    bad = [w for w, ok in (("no SAIProviderRow", bool(row)), ("a capsule button on the provider line", "SAIPill(" not in row),
                            ("no white mark tile", "SAIMarkTile(" in row and "struct SAIMarkTile" in text), ("no accent act", ".act(SettingsAIPhoneWords.addKey)" in row),
                            ("the list draws a menu", "Menu {" not in page), ("the list says Allowed", "AIWords.allowed" not in page)) if not ok]
    return not bad, "providers: white tile, accent Add a key; agents: one line each, the menu and Allowed on the agent's page" if not bad else "agents page: %s" % bad


@case("IP-settingsai-src.engine-one-line", "engine-inline-src", "drawing 56: screen 56 draws the four engine choices instead of ONE engine line that opens them", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    page = _struct(open(os.path.join(d, "SettingsAIPhoneDecisions.swift"), encoding="utf-8").read(), "SettingsAIPhoneDecisions")
    eng = open(os.path.join(d, "SettingsAIPhoneEngine.swift"), encoding="utf-8").read()
    if getattr(c, "inject_enginecard", False):
        page += "\n SAIEngineCard(m: m)"
    line = _struct(eng, "SAIEngineLine")
    bad = [w for w, ok in (("screen 56 draws the choices", "SAIEngineCard(" not in page and "SAIEngine.allCases" not in page), ("no engine line on 56", "SAIEngineLine(" in page),
                            ("the line does not open the engine's page", "state.open(.engine)" in line and '"iphone-settings-ai.decisions.engine.open"' in line),
                            ("no engine page", "struct SettingsAIPhoneEnginePage" in eng)) if not ok]
    return not bad, "56 draws one engine line; the four choices are on the engine's page" if not bad else "engine: %s" % bad


@case("IP-settingsai-src.prompt-as-drawn", "prompt-old-form", "drawing 60: the prompt page keeps the large title, a white card of a fixed least height, grey chips at 17, or '@ variable' loose between the cards instead of in the keyboard's bar", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    text = open(os.path.join(d, "SettingsAIPhonePrompt.swift"), encoding="utf-8").read()
    page, pills = _struct(text, "SettingsAIPhonePrompt"), _struct(text, "SAIPills")
    if getattr(c, "inject_promptold", False):
        page += "\n .frame(minHeight: SAIMetrics.editorMin)"
    bad = [w for w, ok in (("the title is not the small one", "small: true" in page), ("no keyboard bar", "ToolbarItemGroup(placement: .keyboard)" in page),
                            ("the card is not the tint ground", "SAIPedCard()" in page and "WhooshPalette.fill, in: RoundedRectangle(cornerRadius: SAIMetrics.pedRadius" in _struct(text, "SAIPedCard")),
                            ("the card has a fixed least height", "editorMin" not in page and "minHeight: 2" not in page),
                            ("the chips are not the accent tint", "WhooshPalette.mine" in pills and "SAIType.variable" in pills)) if not ok]
    return not bad, "24 point title, tint card hugging its text, accent chips, @ variable in the keyboard's bar" if not bad else "prompt page: %s" % bad


@case("IP-settingsai-src.search-as-drawn", "search-pill-src", "drawing 62: the search model's act is a capsule button, the line has no magnifier tile, or INDEX is not one card with its small title inside", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    text = open(os.path.join(d, "SettingsAIPhoneSearch.swift"), encoding="utf-8").read()
    if getattr(c, "inject_searchpill", False):
        text += "\n SAIPill(title: s.button ?? AIWords.layaDownload"
    bad = [w for w, ok in (("a capsule button", "SAIPill(" not in text), ("no magnifier tile", 'SAITile(symbol: "magnifyingglass")' in text),
                            ("INDEX is not the card with its title inside", "SAIMeanCard(title: SettingsAIPhoneWords.index)" in text),
                            ("the act is not words at the line's end", ".act(" in text)) if not ok]
    return not bad, "the search model is one line with its act as words; INDEX is the drawn card" if not bad else "search page: %s" % bad


@case("IP-settingsai-src.sources-lines", "sources-switch-src", "drawing 61: a folder the phone does not sync and that is off draws an empty switch instead of its state words at the right in the second ink", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    text = open(os.path.join(d, "SettingsAIPhoneSources.swift"), encoding="utf-8").read()
    page = _struct(text, "SettingsAIPhoneSources")
    if getattr(c, "inject_sourceswitch", False):
        page = page.replace("SAISourceWhere.switchable(f)", "true")
    bad = [w for w, ok in (("every folder draws a switch", "SAISourceWhere.switchable(f)" in page), ("no state words at the right", ".value(w.words)" in page),
                            ("the old dividers", "SettingsPhoneDivider(" not in page)) if not ok]
    return not bad, "a folder off and not synced says its state at the right, no switch" if not bad else "sources: %s" % bad


@case("IP-settingsai-src.drawn-group-pieces", "old-group-pieces", "a page of the part draws the Settings part's own section title (12 above, the third ink), note or divider (a 0.5 point row between lines) instead of the drawn group pieces (`.sh`, `.note`, the hairline over a line)", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    texts = {f: open(os.path.join(d, f), encoding="utf-8").read() for f in sorted(os.listdir(d)) if f.endswith(".swift")}
    if getattr(c, "inject_oldgroup", False):
        texts["Injected.swift"] = "SettingsPhoneSection(title: x)"
    bad = ["%s: %s" % (f, w) for f, t in texts.items() for w in ("SettingsPhoneSection(", "SettingsPhoneNote(", "SettingsPhoneDivider(") if w in t]
    kit = texts.get("SettingsAIPhoneKit.swift", "")
    if "VStack(alignment: .leading, spacing: 0)" not in _struct(kit, "SAIPage"):
        bad.append("SAIPage spaces its parts")
    return not bad, "every page draws the board's small titles, notes and hairlines (SAISection, SAINote, saiHair)" if not bad else "old pieces: %s" % bad[:5]


@case("IP-settingsai-src.rule-door", "rule-door-unset", "the inbox's 'Create a rule from this message' has no door: this part's registration does not set InboxPhoneRuleDoor.open, or the act adds no rule whose condition is the sender (the Mac's RuleFromMessage.run)", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    reg = open(os.path.join(d, "SettingsAIPhoneRegistration.swift"), encoding="utf-8").read()
    acts = open(os.path.join(d, "SettingsAIPhoneActs.swift"), encoding="utf-8").read()
    if getattr(c, "inject_nodoor", False):
        reg = reg.replace("InboxPhoneRuleDoor.open =", "// door")
    bad = [w for w, ok in (("the door is not set", "InboxPhoneRuleDoor.open = { SettingsAIPhoneActs.ruleFromSender($0) }" in reg),
                            ("no new rule first", "store.addRule(page: page)" in acts and "RuleFromMessage.page" in acts),
                            ("the condition is not the sender", '$0.text = "from " + a' in acts),
                            ("the rule's page is not opened", "state.path = [.decision(d.page), .entry(d.page, d.entry)]" in acts)) if not ok]
    return not bad, "the registration sets the inbox's door; it adds the sender's rule first on Which tab and opens it" if not bad else "rule door: %s" % bad


@case("IP-settingsai-src.corrections-one-line", "corrections-lines-src", "drawing 56: the Corrections card is not ONE sentence (the count, then the links as accent words joined by a dot); it stacks them on lines of their own", "src")
def _(c):
    d = os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone")
    blk = _struct(open(os.path.join(d, "SettingsAIPhoneCorrections.swift"), encoding="utf-8").read(), "SAICorrectionsBlock")
    if getattr(c, "inject_corrlines", False):
        blk = blk.replace("FlowLayout(", "VStack(")
    ok = "FlowLayout(" in blk and 'Text("·")' in blk and "SAIInlineAct(" in blk
    return ok, "the count and its links flow as one sentence" if ok else "the Corrections card stacks its parts"


# ---- IP-settingsai-1: the seven screens ----------------------------------------------------------------------------------------------

@case("IP-settingsai-1.back-returns", "back-inert", "the frame's way-out key stays on the page")
def _(c):
    reach(c, "replies")
    c.click(P + "replies.sources")
    wait(lambda: nav(c)["depth"] == 1)
    c.click(P + "key.way-out")
    one = wait(lambda: nav(c)["depth"] == 0)
    c.click(P + "key.way-out")
    two = wait(lambda: not nav(c)["open"])
    return bool(one) and bool(two), "one page back: %s; then off the screen: %s" % (bool(one), bool(two))


def _door_case(root):
    @case("IP-settingsai-1.door-" + root, "door-%s-inert" % root, "the Settings home row iphone-settings.row.%s opens nothing" % root)
    def _(c):
        try:
            reach(c, root)
            got = nav(c)["root"]
        except NotJudged:
            got = "closed"
        return eq(got, root, "row iphone-settings.row.%s -> screen" % root)
    return _


for _r in ROOTS:
    _door_case(_r)


@case("IP-settingsai-1.doors-drawn", "screen-blank", "a door sets the state but the screen is blank: its title is not on screen")
def _(c):
    got = []
    for r in ROOTS:
        try:
            reach(c, r)
            got.append((r, "drawn"))
        except NotDrawn as e:
            got.append((r, "blank: %s" % e))
    return eq(got, [(r, "drawn") for r in ROOTS], "door -> title on screen")


@case("IP-settingsai-1.door-surface-word", "surface-wrong", "after a door the screen's surface word is not iphone-settings-ai")
def _(c):
    got = []
    for r in ROOTS:
        reach(c, r)
        word = wait(lambda: c.uistate().get("surface") == "iphone-settings-ai")    # a ceiling, never a fixed time
        now = c.uistate().get("surface")
        if not word and now == "iphone-settings":
            raise NotJudged("the surface word stays iphone-settings after door %s: the Settings home must write its word only while it is the top screen (settings part fix); not in this build" % r)
        got.append((r, now))
    ok, why = eq(got, [(r, "iphone-settings-ai") for r in ROOTS], "door -> surface word")
    return ok, "after each door the surface word read: %s" % ", ".join("%s -> %s" % g for g in got) if ok else why


@case("IP-settingsai-1.engine-four-choices", "engine-three", "56 lists three choices: 'This iPhone decides' is missing")
def _(c):
    reach(c, "decisions")
    rows = c.rows(P + "decisions.engine")
    got = [(r["id"], r["offered"], r["state"]) for r in rows]
    want = [("my-mac", True, ""), ("this-iphone", False, "Coming soon"), ("jev", True, ""), ("off", True, "")]
    return eq(got, want, "engine choices (id, offered, state)")


@case("IP-settingsai-1.engine-saved-and-read-back", "engine-not-saved", "a choice of the engine is not saved: the check mark stays on My Mac decides")
def _(c):
    to_engine(c)
    got = []
    try:
        for e in ["jev", "off", "my-mac"]:
            c.click(P + "decisions.engine." + e)
            got.append((e, [r["id"] for r in wait(lambda: [x for x in c.rows(P + "decisions.engine") if x["on"]] and c.rows(P + "decisions.engine") or None) if r["on"]]))
    finally:
        c.click(P + "decisions.engine.my-mac")
    return eq(got, [("jev", ["jev"]), ("off", ["off"]), ("my-mac", ["my-mac"])], "the choice in force after each click")


@case("IP-settingsai-1.this-iphone-says-why", "coming-soon-selectable", "'This iPhone decides' is selectable before its test passes")
def _(c):
    to_engine(c)
    c.click(P + "decisions.engine.my-mac")
    c.click(P + "decisions.engine.this-iphone")
    rows = c.rows(P + "decisions.engine")
    on = [r["id"] for r in rows if r["on"]]
    note = rows[0].get("notice", "")
    return on == ["my-mac"] and len(note) > 0, "after a click on 'This iPhone decides': in force %s, line %r" % (on, note)


@case("IP-settingsai-1.route-follows-the-engine", "route-same", "57's route sentence is the same whichever engine is in force")
def _(c):
    to_engine(c)
    seen = {}
    try:
        for e in ["my-mac", "jev", "off"]:
            c.click(P + "decisions.engine." + e)
            seen[e] = wait(lambda: c.rows(P + "decisions.route")[0]["text"] if c.rows(P + "decisions.route")[0]["engine"] == {"my-mac": "local", "jev": "jev", "off": "off"}[e] else "")
    finally:
        c.click(P + "decisions.engine.my-mac")
    ok = all(seen.values()) and len(set(seen.values())) == 3 and "iPhone" in seen["my-mac"]
    return ok, "route sentences %s" % seen


ROUTE_PAIRED = "Rules run on this iPhone at once. A question to the model waits for the answer of your Mac."
ROUTE_UNPAIRED = "Rules run on this iPhone at once. No Mac is paired: a question to the model has no one to answer it."
AMBER_UNPAIRED = "No Mac is paired: a question to the model has no one to answer it."     # SPEC A127 and owner rule A205: [words not kept]


def sync_is(c, paired):
    """The test engine's pairing (`fixture sync none|paired`), waited for on the Settings part's own row; the old state comes back with `sync_restore`."""
    before = bool(c.rows("iphone-settings.sync")[0].get("paired"))
    try:
        c.send("fixture", "sync", "paired" if paired else "none")
    except Unreadable as e:
        raise NotJudged("the test engine refuses `fixture sync %s` (lane/root b4379124a or later is needed): %s" % ("paired" if paired else "none", e))
    if not wait(lambda: bool(c.rows("iphone-settings.sync")[0].get("paired")) == paired):
        raise NotJudged("`fixture sync` did not change the pairing row")
    return before


def sync_restore(c, before):
    try:
        c.send("fixture", "sync", "paired" if before else "none")
    except Unreadable:
        pass


def mac_words(c, paired, what):
    """Reads one sentence of these pages that names a Mac, with the engine paired or not: 'route' (the line under 'My Mac decides'), 'page' (the Which tab page), 'amber' (the missing-model line)."""
    before = sync_is(c, paired)
    try:
        to_engine(c)
        c.click(P + "decisions.engine.my-mac")
        wait(lambda: c.rows(P + "decisions.route")[0]["engine"] == "local")
        if what == "route":
            return wait(lambda: c.rows(P + "decisions.route")[0]["text"])
        c.click(P + "key.way-out")
        wait(lambda: nav(c)["depth"] == 0)
        if what == "page":
            c.click(P + "decisions.page.which-tab")
            wait(lambda: nav(c)["page"] == "decision.which-tab")
            model = [e["n"] for e in c.rows(P + "decision.entries") if e["kind"] == "model"]
            if not model:
                raise NotJudged("the Which tab page holds no model entry: its route sentence is on that entry's page")
            c.click(P + "decision.entry.%d" % model[0])
            if not wait(lambda: (c.rows(P + "decision") or [{}])[0].get("entry") == model[0]):
                raise NotDrawn("the model entry's line opened no page (nav %s)" % nav(c))
            if wait_drawn(c, P + "decision.route")[0] is False:
                raise NotDrawn("the model entry's page is open but its route sentence is not on screen")
            return wait(lambda: (c.rows(P + "decision") or [{}])[0].get("route"))
        lines = wait(lambda: True) and [m for m in c.rows(P + "missing") if m["need"] == "decision"]
        return lines[0]["words"] if lines else ""
    finally:
        sync_restore(c, before)


def _mac_case(kind, paired, mutant, what, want, words):
    word = "paired" if paired else "unpaired"
    @case("IP-settingsai-4.%s-%s" % (word, kind), mutant, words)
    def _(c):
        got = mac_words(c, paired, what)
        return eq(got, want, "%s, %s phone" % (kind, word))
    return _


_mac_case("route", False, "route-claims-mac", "route", ROUTE_UNPAIRED, "'My Mac decides' says a question waits for the Mac on a phone with no paired Mac")
_mac_case("route", True, "route-silent-paired", "route", ROUTE_PAIRED, "'My Mac decides' does not say a question waits for the Mac on a phone with a paired Mac")
_mac_case("page", False, "page-route-claims-mac", "page", ROUTE_UNPAIRED, "the Which tab sentence says a question waits for the Mac on a phone with no paired Mac")
_mac_case("page", True, "page-route-silent-paired", "page", ROUTE_PAIRED, "the Which tab sentence does not name the Mac on a phone with a paired Mac")
_mac_case("amber", False, "amber-missing-unpaired", "amber", AMBER_UNPAIRED, "no amber line 'No Mac is paired' on a phone with no paired Mac")
_mac_case("amber", True, "amber-when-paired", "amber", "", "the amber line 'No Mac is paired' shows on a phone with a paired Mac")


@case("IP-settingsai-1.foot-field", "field-inert", "the foot's field 'Find a setting' does nothing on these pages (Settings home draws the key and the field; one foot)")
def _(c):
    reach(c, "agents")
    c.click(P + "key.field")
    got = wait(lambda: (not nav(c)["open"]) and c.rows("iphone-settings.find")[0].get("open"))
    return bool(got), "the field leaves the screen and opens the Settings finder: %s" % bool(got)


@case("IP-settingsai-4.unpaired-engine-line", "engine-line-claims-sync", "'My Mac decides' says it is in sync with a Mac on a phone with no paired Mac")
def _(c):
    before = sync_is(c, False)
    try:
        reach(c, "decisions")
        row = wait(lambda: [e for e in c.rows(P + "decisions.engine") if e["id"] == "my-mac"])
        sub = row[0].get("sub", "") if row else ""
        return "sync" not in sub.lower() and "Mac" in sub, "unpaired: the line under My Mac decides is %r (it must say no Mac is paired)" % sub
    finally:
        sync_restore(c, before)


@case("IP-settingsai-4.paired-engine-line", "engine-line-silent-paired", "'My Mac decides' does not say the sync state when a Mac is paired")
def _(c):
    before = sync_is(c, True)
    try:
        reach(c, "decisions")
        row = wait(lambda: [e for e in c.rows(P + "decisions.engine") if e["id"] == "my-mac"])
        sub = row[0].get("sub", "") if row else ""
        return "sync" in sub.lower(), "paired: the line under My Mac decides is %r" % sub
    finally:
        sync_restore(c, before)


@case("IP-settingsai-1.corrections-on-first-screen", "corrections-top", "drawing 56: the Corrections card does not stand at the page's end after WHAT IT FILES, or on the phone it is not in view without a scroll (above the foot's bar)")
def _(c):
    corrections_set(c, "which-tab", 3, "laura@example.com", 0)
    try:
        reach(c, "decisions")
        wait(lambda: c.rows(P + "decisions.teaching")[0]["make_rule"])
        pages = c.rows(P + "decisions.pages")
        a, b = frame(c, P + "decisions.make-rule"), frame(c, P + "decisions.page." + pages[-1]["id"])
        if not a or not b:
            raise NotJudged("the link or the last page line is not on screen: %s %s" % (a, b))
        st = c.rows("iphone-frame.state")[0]
        bottom = a["y"] + a["h"]
        limit = st.get("foot_y") if st.get("mode") == "foot" and st.get("foot_y") else st.get("screen_h")
        after = a["y"] > b["y"]
        seen = limit is not None and bottom <= float(limit)
        if after and not seen and st.get("mode") == "column":
            return True, "closed Duo (mode column): the card stands after the pages (link y %s, last page y %s); its bottom %s needs a scroll past %s there, which this case does not hold against it" % (a["y"], b["y"], bottom, limit)
        return after and seen, "the Make a rule link (y %s, bottom %s) after the last page line (y %s): %s; in view without a scroll (limit %s, mode %s): %s" % (a["y"], bottom, b["y"], after, limit, st.get("mode"), seen)
    finally:
        corrections_clear(c)


@case("IP-settingsai-1.decision-pages", "decision-page-missing", "56 lists five decision pages: Labels is missing")
def _(c):
    reach(c, "decisions")
    rows = c.rows(P + "decisions.pages")
    got = [r["id"] for r in rows]
    want = ["which-tab", "needs-reply", "sign-in-codes", "vips", "notify-me", "labels"]
    ok, why = eq(got, want, "decision pages")
    opened = []
    for r in rows:
        c.click(P + "decisions.page." + r["id"])
        d = wait(lambda: c.rows(P + "decision"))
        opened.append((r["id"], d[0]["page"] if d else None, d[0]["entries"] if d else None, r["entries"]))
        c.click(P + "key.way-out")
        wait(lambda: nav(c)["depth"] == 0)
    bad = [o for o in opened if o[1] != o[0] or o[2] != o[3]]
    return ok and not bad, why if not ok else ("pages that did not open with their entries: %s" % bad if bad else "six pages, each opens with its entries")


@case("IP-settingsai-1.decision-entries", "entry-toggle-inert", "the switch of an entry does nothing")
def _(c):
    reach(c, "decisions")
    c.click(P + "decisions.page.which-tab")
    wait(lambda: c.rows(P + "decision"))
    if wait_drawn(c, P + "decision.title")[0] is False:     # the page is drawn (its title, a whooshAx view) before its controls are clicked
        raise NotDrawn("the decision page is open in the state but its first entry switch is not on screen")
    before = c.rows(P + "decision.entries")
    kinds = [e["kind"] for e in before]
    c.click(P + "decision.entry.1")                     # the switch is on the entry's own page (drawing 57: the list's lines carry none)
    wait(lambda: nav(c)["page"].startswith("entry."))
    c.click(P + "decision.entry.1.enabled")
    after = wait(lambda: [e for e in c.rows(P + "decision.entries") if e["n"] == 1][0]["enabled"] != before[0]["enabled"] and c.rows(P + "decision.entries"))
    c.click(P + "decision.entry.1.enabled")
    c.click(P + "key.way-out")
    wait(lambda: nav(c)["page"] == "decision.which-tab")
    c.click(P + "decision.add-rule")
    more = wait(lambda: len(c.rows(P + "decision.entries")) == len(before) + 1 and c.rows(P + "decision.entries"))
    ok = bool(after) and bool(more) and kinds[-1] == "default" and (more[-1]["kind"] == "default")
    return ok, "entry 1 flipped: %s; a rule added: %s; the default stays last: %s" % (bool(after), bool(more), kinds[-1:] + [e["kind"] for e in (more or [])][-1:])


@case("IP-settingsai-6.entry-lines", "entry-block", "drawing 57: an entry is not ONE 57 point line with its kind capsule and grip, or an entry turned off does not say Off in place of its kind")
def _(c):
    reach(c, "decisions")
    c.click(P + "decisions.page.which-tab")
    wait(lambda: nav(c)["page"] == "decision.which-tab")
    if wait_drawn(c, P + "decision.title")[0] is False:
        raise NotDrawn("the decision page is open in the state but its title is not on screen")
    rows = c.rows(P + "decision.entries")
    bad = []
    for e in rows:
        n = e["n"]
        h = line_h(c, P + "decision.entry.%d" % n)
        if h is None or abs(h - LINE_TWO) > LINE_TOL:
            bad.append("entry %d is %s high (wanted %s, tolerance %s)" % (n, h, LINE_TWO, LINE_TOL))
        if drawn(c, P + "decision.entry.%d.grip" % n)[0] is not True:
            bad.append("entry %d has no grip" % n)
        if e["kind"] != "default" and drawn(c, P + "decision.entry.%d.kind" % n)[0] is not True:
            bad.append("entry %d has no kind capsule" % n)
    first = rows[0]
    c.click(P + "decision.entry.1")
    if not wait(lambda: nav(c)["page"].startswith("entry.")):
        return False, "the line decision.entry.1 opens no page: %s" % nav(c)
    c.click(P + "decision.entry.1.enabled")
    off = wait(lambda: not c.rows(P + "decision.entries")[0]["enabled"])
    c.click(P + "key.way-out")
    wait(lambda: nav(c)["page"] == "decision.which-tab")
    badge = c.rows(P + "decision.entries")[0].get("badge")
    shown = drawn(c, P + "decision.entry.1.kind")[0]
    c.click(P + "decision.entry.1")
    wait(lambda: nav(c)["page"].startswith("entry."))
    c.click(P + "decision.entry.1.enabled")
    wait(lambda: c.rows(P + "decision.entries")[0]["enabled"] == first["enabled"])
    c.click(P + "key.way-out")
    if not off or badge != "Off" or shown is not True:
        bad.append("entry 1 turned off on its page: off %s, its capsule says %r (wanted 'Off'), drawn %s" % (bool(off), badge, shown))
    return not bad, "every entry is one %s point line with its kind and grip; an entry off says Off" % LINE_TWO if not bad else "; ".join(bad)


@case("IP-settingsai-7.provider-agent-lines", "provider-capsule", "drawing 58: Add a key is a capsule button (the line is not the control, or not 57 high), or an agent's line is not one line (its model's name wraps)")
def _(c):
    reach(c, "agents")
    bad = []
    for p in c.rows(P + "agents.providers"):
        if p["connected"]:
            continue
        f = frame(c, P + "agents.provider.%s.add-key" % p["id"])
        if not f:
            bad.append("%s: no Add a key on screen" % p["id"])
        elif f["w"] < 300 or abs(f["h"] - LINE_TWO) > LINE_TOL:
            bad.append("%s: the Add a key control is %sx%s (wanted the whole line, %s high)" % (p["id"], f["w"], f["h"], LINE_TWO))
    for a in c.rows(P + "agents.list"):
        h = line_h(c, P + "agents.agent.%d" % a["index"])
        if h is None or abs(h - TILE_LINE) > LINE_TOL:
            bad.append("agent %d (%s): its line is %s high (wanted one line with its tile, %s)" % (a["index"], a["model"], h, TILE_LINE))
    return not bad, "each provider line is the control, %s high; each agent is one %s point line" % (LINE_TWO, TILE_LINE) if not bad else "; ".join(bad)


@case("IP-settingsai-8.engine-line", "engine-inline", "drawing 56: ENGINE is not ONE 57 point line on screen 56, or the four choices stand there instead of on the page the line opens")
def _(c):
    reach(c, "decisions")
    h = line_h(c, P + "decisions.engine.open")
    inline = [e for e in ENGINES if drawn(c, P + "decisions.engine." + e)[0] is True]
    to_engine(c)
    there = [e for e in ENGINES if wait_drawn(c, P + "decisions.engine." + e)[0] is True]
    ok = h is not None and abs(h - LINE_TWO) <= LINE_TOL and not inline and there == ENGINES
    return ok, "the ENGINE line is %s high (wanted %s); choices on 56: %s; on the engine's page: %s" % (h, LINE_TWO, inline, there)


PROMPT_TITLE_MAX = 34.0     # PhoneType.largeTitle's size: the drawn 24 point title's line (24 x 1.15) stands under it, the large one (34 x 1.15) over it
PED_PADS = 2 * 14.0          # `.ped{padding:14px}`: the drawn card is its text plus 14 above and 14 below (it hugs the text)
PED_TOL = 4.0


@case("IP-settingsai-9.prompt-title", "prompt-large", "drawing 60: the prompt page's title is the 34 point large title, or its text's card keeps a fixed tall height instead of hugging the text")
def _(c):
    got = []
    for row in ("search-prompt", "prompt"):
        reach(c, "replies")
        c.click(P + "replies." + row)
        if not wait(lambda: c.rows(P + "prompt")):
            return False, "the prompt page of %s did not open" % row
        if wait_drawn(c, P + "prompt.title")[0] is False:
            raise NotDrawn("the prompt page is open but its title is not on screen")
        got.append((row, line_h(c, P + "prompt.title"), line_h(c, P + "prompt.edit"), line_h(c, P + "prompt.text")))
    bad = [g for g in got if g[1] is None or g[1] >= PROMPT_TITLE_MAX or g[2] is None or g[3] is None or abs(g[2] - g[3] - PED_PADS) > PED_TOL]
    return not bad, "(page, title, card, text) %s; wanted the title under %s and the card its text plus %s (tolerance %s)" % (got, PROMPT_TITLE_MAX, PED_PADS, PED_TOL)


@case("IP-settingsai-10.search-line", "search-pill", "drawing 62: the search model's act is a capsule button beside the words instead of words at the end of the line the act's control is, or the index line is missing")
def _(c):
    reach(c, "search")
    s = wait(lambda: c.rows(P + "search"))[0]
    ax = {"notDownloaded": "search.download", "failed": "search.download", "downloading": "search.cancel"}.get(s["state"])
    f = frame(c, P + ax) if ax else frame(c, P + "search.model")
    idx = drawn(c, P + "search.index")[0]
    ok = bool(f) and f["w"] >= 300 and f["h"] >= PhoneRowMin and idx is True
    return ok, "state %s: the control %s is %s (wanted the whole line, at least 300 wide and %s high); index line drawn: %s" % (s["state"], ax or "search.model", f, PhoneRowMin, idx)


@case("IP-settingsai-11.sources-lines", "sources-switch-empty", "drawing 61: a folder's line is not 57 high, or a folder that is not synced and off draws a switch (an empty white pill) instead of its state words")
def _(c):
    reach(c, "replies")
    c.click(P + "replies.sources")
    rows = wait(lambda: [r for r in c.rows(P + "sources") if r["kind"] == "folder"])
    if not rows:
        raise NotJudged("the test engine holds no account folder")
    bad = []
    for r in rows:
        h = line_h(c, r["ax"])
        quiet = r["where"] != "this-iphone" and not r["enabled"]
        want = PhoneRowMin if quiet else LINE_TWO
        if h is None or abs(h - want) > LINE_TOL:
            bad.append("%s is %s high (wanted %s)" % (r["name"], h, want))
        if quiet and r.get("switch") is not False:
            bad.append("%s (%s, off) draws a switch: %r" % (r["name"], r["words"], r.get("switch")))
    return not bad, "%d folders: synced ones are %s point lines with a switch; one off and not synced says its state" % (len(rows), LINE_TWO) if not bad else "; ".join(bad)


# kit.css: `.ttl{height:52px;padding:2px 18px 0}` with `.ttl h3{font:700 34px/1.15}`, then `.sh{font-size:12.5px;padding:6px 30px 7px}` on the 1.3 line,
# then the card: from the title's words to the first card, 52 - 2 - 34 x 1.15 + 6 + 12.5 x 1.3 + 7 points.
TITLE_TO_CARD = 52 - 2 - 34 * 1.15 + 6 + 12.5 * 1.3 + 7
TITLE_TOL = 3.0      # the system's own line of a 34 point bold title (about 40.6) against the board's 1.15 line (39.1)


@case("IP-settingsai-12.group-title-place", "groups-low", "A1: the small grey group title and its card stand lower under the page title than drawn (Replies, drawing 59)")
def _(c):
    reach(c, "replies")
    # Both boxes are read together, again up to the ceiling while the page settles after its push; the last pair read is judged and printed whole,
    # so a wrong box names itself (build 035125877 read a gap of 537.7 once; its log kept no box, so which id was off is not known).
    seen = {}
    def settled():
        t, r = frame(c, P + "replies.title"), frame(c, P + "replies.sources")
        seen.update(t=t, r=r)
        return bool(t and r) and abs(r["y"] - (t["y"] + t["h"]) - TITLE_TO_CARD) <= TITLE_TOL
    wait(settled)
    t, r = seen.get("t"), seen.get("r")
    if not t or not r:
        raise NotDrawn("the Replies title or its first line is not on screen: %s %s" % (t, r))
    gap = r["y"] - (t["y"] + t["h"])
    return abs(gap - TITLE_TO_CARD) <= TITLE_TOL, "from the title's words to the first card: %.1f (drawn %.1f, tolerance %s); title box %s, first line box %s" % (gap, TITLE_TO_CARD, TITLE_TOL, t, r)


def corrections_set(c, page, n, who, examples):
    try:
        c.send("fixture", "corrections", page, str(n), who)
        c.send("fixture", "examples", str(examples))
    except Unreadable as e:
        raise NotJudged("the test engine refuses `fixture corrections` or `fixture examples`: %s" % e)


def corrections_clear(c):
    try:
        c.send("fixture", "corrections", "which-tab", "0", "mixed")
        c.send("fixture", "examples", "0")
    except Unreadable:
        pass


@case("IP-settingsai-1.corrections-one-sentence", "corrections-lines", "drawing 56: 'Make a rule from these' is not in the count's sentence: it stands on a line of its own under '3 corrections'")
def _(c):
    corrections_set(c, "which-tab", 3, "laura@example.com", 0)
    try:
        reach(c, "decisions")
        wait(lambda: c.rows(P + "decisions.teaching")[0]["make_rule"])
        a, b = frame(c, P + "decisions.corrections"), frame(c, P + "decisions.make-rule")
        if not a or not b:
            raise NotJudged("the count or the link is not on screen: %s %s" % (a, b))
        return abs(a["y"] - b["y"]) <= LINE_TOL, "the count's top %s, the link's top %s (wanted the same line, tolerance %s)" % (a["y"], b["y"], LINE_TOL)
    finally:
        corrections_clear(c)


@case("IP-settingsai-1.corrections-make-rule", "make-rule-inert", "56's link 'Make a rule from these' does nothing: no rule is added and no page opens")
def _(c):
    corrections_set(c, "which-tab", 3, "laura@example.com", 0)
    try:
        reach(c, "decisions")
        t = wait(lambda: c.rows(P + "decisions.teaching")[0] if c.rows(P + "decisions.teaching")[0]["make_rule"] else None)
        if not t:
            return False, "3 corrections sharing a sender: the link is not offered: %s" % c.rows(P + "decisions.teaching")
        c.click(P + "decisions.make-rule")
        page = wait(lambda: nav(c)["page"] == "decision.which-tab")
        first = wait(lambda: c.rows(P + "decision.entries") and c.rows(P + "decision.entries")[0]["kind"] == "rule" and "laura@example.com" in c.rows(P + "decision.entries")[0]["text"])
        return bool(page) and bool(first), "the page opened: %s; its first entry is the new rule from the sender: %s (count line: %s)" % (bool(page), bool(first), t["corrections"])
    finally:
        corrections_clear(c)


def refit_note(c):
    corrections_set(c, "which-tab", 3, "mixed", 35)
    try:
        to_engine(c)
        c.click(P + "decisions.engine.my-mac")
        c.click(P + "key.way-out")
        wait(lambda: nav(c)["depth"] == 0)
        t = wait(lambda: c.rows(P + "decisions.teaching")[0] if c.rows(P + "decisions.teaching")[0]["refit"] else None)
        if not t:
            return None, "35 examples on the Mac engine: the link is not offered: %s" % c.rows(P + "decisions.teaching")
        c.click(P + "decisions.refit")
        return wait(lambda: c.rows(P + "decisions.teaching")[0]["note"]), ""
    finally:
        corrections_clear(c)


@case("IP-settingsai-1.corrections-refit", "refit-inert", "56's link 'Refit the model' does nothing: the engine's answer is not shown")
def _(c):
    note, why = refit_note(c)
    return bool(note), "the engine's answer under the link: %r %s" % (note, why)


@case("IP-settingsai-1.corrections-refit-phone-words", "refit-mac-word", "the answer under 'Refit the model' says 'on this Mac' (a Mac word on the phone, owner rule A205)")
def _(c):
    note, why = refit_note(c)
    return bool(note) and "Mac" not in note, "the answer names no Mac: %r %s" % (note, why)


@case("IP-settingsai-5.test-reset", "reset-keeps-state", "`fixture reset` leaves the screen's state as a check left it (a decision page open in reorder mode)")
def _(c):
    reach(c, "decisions")
    c.click(P + "decisions.page.which-tab")
    wait(lambda: nav(c)["depth"] == 1)
    c.click(P + "decision.edit")
    before = wait(lambda: nav(c).get("reordering"))
    if not before:
        raise NotJudged("the reorder mode did not start: nothing to clear")
    try:
        c.send("fixture", "reset")
    except Unreadable as e:
        raise NotJudged("the test engine refuses `fixture reset`: %s" % e)
    clean = wait(lambda: not nav(c).get("reordering") and nav(c).get("depth") == 0 and not nav(c).get("root"))
    n = nav(c)
    reach(c, "decisions")
    c.click(P + "decisions.page.which-tab")
    wait(lambda: nav(c)["depth"] == 1)
    c.click(P + "decision.edit")
    again = wait(lambda: nav(c).get("reordering"))
    return bool(clean) and bool(again), "after the reset: root %r, depth %s, reordering %s; a key answers again (reorder mode on): %s" % (n.get("root"), n.get("depth"), n.get("reordering"), bool(again))


@case("IP-settingsai-1.decision-reorder", "reorder-inert", "the order key does not move an entry")
def _(c):
    reach(c, "decisions")
    c.click(P + "decisions.page.which-tab")
    wait(lambda: c.rows(P + "decision"))
    before = [e["text"] for e in c.rows(P + "decision.entries")]
    c.click(P + "decision.edit")
    c.click(P + "decision.entry.2.up")
    after = wait(lambda: [e["text"] for e in c.rows(P + "decision.entries")] != before and [e["text"] for e in c.rows(P + "decision.entries")])
    want = [before[1], before[0]] + before[2:]
    return after == want, "after the up key on entry 2: wanted %s, got %s" % (want, after)


@case("IP-settingsai-1.agents-marks-and-menu", "model-menu-not-saved", "an agent's model chosen from the menu is not saved: the old model is read back")
def _(c):
    ensure_provider(c)
    agents = c.rows(P + "agents.list")
    if not agents or len(agents[0]["choices"]) < 2:
        raise NotJudged("the test engine offers fewer than two models to choose from: connect a provider with two models")
    a = agents[0]
    other = [x for x in a["choices"] if (x["provider"], x["model"]) != (a["provider"], a["model"])][0]
    c.click(P + "agents.agent.0")                       # the model menu is on the agent's own page (drawing 58: the list shows the model as a value)
    if not wait(lambda: nav(c)["page"].startswith("agent.")):
        return False, "the agent's line opened no page: %s" % nav(c)
    c.click(P + "agents.agent.0.model.%d" % other["j"])
    got = wait(lambda: (lambda r: (r["provider"], r["model"]) == (other["provider"], other["model"]))(c.rows(P + "agents.list")[0]))
    back = [x for x in a["choices"] if (x["provider"], x["model"]) == (a["provider"], a["model"])]
    if back:
        c.click(P + "agents.agent.0.model.%d" % back[0]["j"])
    c.click(P + "key.way-out")
    prov = c.rows(P + "agents.providers")
    marks = [p["id"] for p in prov if not p["mark_present"]]
    return bool(got) and not marks, "model read back after the menu: %s; providers with no mark file: %s" % (bool(got), marks)


@case("IP-settingsai-1.replies-rows", "replies-use-inert", "the Auto draft switch does nothing")
def _(c):
    reach(c, "replies")
    rows = c.rows(P + "replies")
    ids = [r["id"] for r in rows]
    want = ["sources", "search-prompt", "excerpts", "filter", "voice", "prompt", "use.auto", "use.on-demand"]
    ok, why = eq(ids, want, "Replies rows")
    use = [r for r in rows if r["id"] == "use.auto"][0]["on"]
    c.click(P + "replies.use.auto")
    flipped = wait(lambda: [r for r in c.rows(P + "replies") if r["id"] == "use.auto"][0]["on"] != use)
    c.click(P + "replies.use.auto")
    return ok and bool(flipped), why if not ok else "Auto draft switch read back after a tap: %s" % bool(flipped)


@case("IP-settingsai-1.prompt-pills", "pills-missing", "the variables of the prompt are plain text, not pills")
def _(c):
    reach(c, "replies")
    c.click(P + "replies.search-prompt")
    p = wait(lambda: c.rows(P + "prompt"))[0]
    toks = len(p["variables"])
    c.click(P + "prompt.edit")
    c.click(P + "prompt.variable.%s" % p["variables"][0])
    q = wait(lambda: (lambda r: len(r["pills"]) == len(p["pills"]) + 1 and r)(c.rows(P + "prompt")[0]))
    c.click(P + "prompt.revert")
    return bool(q) and toks > 0 and len(p["pills"]) > 0, "pills in the saved text: %s; after placing one: %s; variables offered: %d" % (p["pills"], (q or {}).get("pills"), toks)


@case("IP-settingsai-1.save-keeps-a-version", "save-no-version", "Save on 60 keeps no version")
def _(c):
    reach(c, "replies")
    c.click(P + "replies.prompt")
    p = wait(lambda: c.rows(P + "prompt"))[0]
    if not p["versionable"]:
        raise NotJudged("the reply prompt page is not versionable")
    c.click(P + "prompt.edit")
    c.type(" [check]")
    typed = wait(lambda: c.rows(P + "prompt")[0]["dirty"])
    c.click(P + "prompt.save")
    q = wait(lambda: (lambda r: r["versions"] == p["versions"] + 1 and not r["dirty"] and r)(c.rows(P + "prompt")[0]))
    return bool(typed) and bool(q), "typed text counted as a change: %s; versions before %d, after Save %s" % (bool(typed), p["versions"], (q or c.rows(P + "prompt")[0])["versions"])


@case("IP-settingsai-1.versions-restore", "restore-inert", "a version restored from the list changes nothing")
def _(c):
    reach(c, "replies")
    c.click(P + "replies.prompt")
    wait(lambda: c.rows(P + "prompt"))
    c.click(P + "prompt.versions")
    vs = wait(lambda: c.rows(P + "versions"))
    old = [v for v in vs if not v["current"]]
    if not old:
        raise NotJudged("the prompt has one version only: save once first")
    c.click(P + "versions.%d" % old[0]["version"])
    now = wait(lambda: (lambda r: len(r) == len(vs) + 1 and r)(c.rows(P + "versions")))
    cur = [v for v in (now or []) if v["current"]]
    return bool(now) and bool(cur) and cur[0]["text"] == old[0]["text"], "versions before %d, after the restore %d; the current text is the restored one: %s" % (len(vs), len(now or []), bool(cur) and cur[0]["text"] == old[0]["text"])


@case("IP-settingsai-1.sources-where", "sources-names-mac", "a folder's line says 'from my Mac' while the engine has no field for where a folder is read from")
def _(c):
    reach(c, "replies")
    c.click(P + "replies.sources")
    rows = wait(lambda: [r for r in c.rows(P + "sources") if r["kind"] == "folder"])
    if not rows:
        raise NotJudged("the test engine holds no account folder")
    bad = [r["name"] for r in rows if not r.get("words") or ("Mac" in r["words"]) or (r.get("where") in WHERE_OK and r["words"] != WHERE_OK[r["where"]])]
    first = rows[0]
    c.click(first["ax"])
    flipped = wait(lambda: [r for r in c.rows(P + "sources") if r["ax"] == first["ax"]][0]["enabled"] != first["enabled"])
    c.click(first["ax"])
    return not bad and bool(flipped), "folders whose line is empty, names a Mac or is not the sync state's word: %s; a folder's switch read back: %s" % (bad, bool(flipped))


@case("IP-settingsai-1.search-count", "search-no-count", "62 does not say 'N of M mails ready'")
def _(c):
    reach(c, "search")
    s = wait(lambda: c.rows(P + "search"))[0]
    if s["ready"] and s["total"] > 0:
        want = "%s of %s mails ready" % (format(s["indexed"], ","), format(s["total"], ","))
        return s["index_line"] == want, "index line %r, wanted %r" % (s["index_line"], want)
    return bool(s["index_line"]), "the model is not ready: the line says %r" % s["index_line"]


# Last of the driven cases that touch a decision list: its new rule stays first on Which tab (no act removes an entry), so it runs after them.
@case("IP-settingsai-13.rule-from-message", "rule-no-draft", "the inbox's 'Create a rule from this message' does not show the Which tab page with a new rule first whose condition is the row's sender, open on its own page")
def _(c):
    leave_settings_ai(c)
    if c.uistate().get("surface") != "iphone-inbox":
        try:
            c.send("fixture", "reset")
        except Unreadable as e:
            raise NotJudged("the inbox is not up and `fixture reset` is refused: %s" % e)
        if not wait(lambda: c.uistate().get("surface") == "iphone-inbox"):
            raise NotJudged("the inbox is not the screen after `fixture reset` (surface %s)" % c.uistate().get("surface"))
    c.click("iphone-inbox.list.row.0.press")
    try:
        c.click("iphone-inbox.list.row.0.menu.rule")
    except Unreadable as e:
        raise NotJudged("the long-press menu has no rule line (the inbox's half, lane/inbox a68bf0b4e, is not in this build): %s" % e)
    opened = wait(lambda: nav(c).get("open") and nav(c)["page"].startswith("entry."))
    d = (c.rows(P + "decision") or [{}])[0]
    es = c.rows(P + "decision.entries")
    first = es[0] if es else {}
    ok = bool(opened) and d.get("page") == "which-tab" and d.get("entry") == 1 and first.get("kind") == "rule" and str(first.get("text", "")).startswith("from ") and "@" in first.get("text", "")
    return ok, "page %r, open entry %r, first entry %r %r (wanted which-tab, entry 1, a rule 'from <sender>')" % (d.get("page"), d.get("entry"), first.get("kind"), first.get("text"))


# ---- IP-settingsai-2: the model line shows the store's true state --------------------------------------------------------------------

def store_row(c):
    return c.rows("mac-settings-ai.meaning")[0]          # the store door's socket region (MeaningModelDoor.region); `.state` is the row's own ax, not a region


def follow_download(c, started_here):
    """Judges 62's line while a download runs: never 'not downloaded', bytes rising, ends ready."""
    s0 = store_row(c)
    if s0["state"] == "ready":
        raise NotJudged("the search model is on disk already: remove it before the run (the rig starts from a fresh container)")
    if started_here:
        c.click(P + "search.download")
    else:
        reach(c, "decisions")                                   # leave 62
        c.click("mac-settings-ai.meaning.download")             # a download THIS line did not start (the store's own door)
        reach(c, "search")                                      # the page opens while it runs, as after a relaunch
    first = wait(lambda: c.rows(P + "search")[0]["state"] in ("downloading", "failed", "ready") and c.rows(P + "search")[0])
    if not first:
        return False, "the line says %r after the download began" % c.rows(P + "search")[0]["state"]
    if first["state"] == "failed":
        raise NotJudged("the test copy refused the download (no loopback model server): %s" % first["words"])
    seen, bad = [], []
    end = time.time() + DL_WAIT_S
    while time.time() < end:
        s = c.rows(P + "search")[0]
        seen.append((s["state"], s.get("received", 0)))
        if s["state"] == "notDownloaded":
            bad.append("notDownloaded")
            break
        if s["state"] in ("ready", "failed"):
            break
        time.sleep(0.5)
    rising = [r for st, r in seen if st == "downloading"]
    ok = not bad and seen[-1][0] == "ready" and (len(rising) < 2 or rising[-1] >= rising[0])
    return ok, "line states %s; 'not downloaded' seen: %s; ends %s" % (sorted({st for st, _ in seen}), bool(bad), seen[-1][0])


@case("IP-settingsai-2.own-click", "line-stuck-downloading", "the line reads the store once and stays on 'downloading' after the model is ready", "main")
def _(c):
    reach(c, "search")
    return follow_download(c, True)


@case("IP-settingsai-2.started-elsewhere", "line-own-click-only", "the line reads its own click only: a download another surface started shows 'not downloaded'", "relaunch")
def _(c):
    return follow_download(c, False)


@case("IP-settingsai-5.go-on-names-the-device", "goon-no-device", "the press is recorded without the device word: goon_asked stays none")
@case("IP-settingsai-5.go-on-in-background", "goon-inert", "the Index card's key does nothing: no submit recorded, the card stays on its offer")
def _(c):
    """Unit IX1b (the lead's ruling of 29 Nov 13:25): one press of "Go on in the background" while N < M. A test copy cannot submit a background
    task: the press records the submit, served on the Search row (`goon` running, `goon_asked` gpu or cpu), and the card then draws "Indexing in
    the background." (the sentence per state is FL486's, framelook)."""
    reach(c, "search")
    s = wait(lambda: (lambda r: r and r[0].get("read") and r[0])(c.rows(P + "search")))
    if not s:
        raise NotJudged("the Search row did not read the index's figures within %.0f s" % WAIT_S)
    if "goon" not in s:
        raise NotJudged("the Search row serves no `goon` (the served row's fields are not in this build)")
    if not s.get("total") or s.get("indexed", 0) >= s.get("total", 0):
        raise NotJudged("the index is done on this engine (%s of %s): the key is drawn only while N < M" % (s.get("indexed"), s.get("total")))
    before = s.get("goon")
    c.click(P + "search.index.goon")
    after = wait(lambda: (lambda r: r and r[0].get("goon") == "running" and r[0])(c.rows(P + "search")))
    got = after or c.rows(P + "search")[0]
    ok = bool(after) and got.get("goon_asked") in ("gpu", "cpu")      # the outcome of a press; `before` is said (a second case may find it running)
    return ok, "before the press %s; after it %s, asked %s" % (before, got.get("goon"), got.get("goon_asked"))


# ---- IP-settingsai-3: the amber dot, one line ---------------------------------------------------------------------------------------

def missing_words(c, need):
    return [m for m in c.rows(P + "missing") if m["need"] == need]


@case("IP-settingsai-3.amber-dot-and-line", "no-mark", "a control with no model shows no amber dot and no line")
def _(c):
    reach(c, "agents")
    try:
        c.click("ai-setup.preview.writing.missing")
    except Unreadable:
        raise NotJudged("the test engine refuses `click ai-setup.preview.writing.missing`")
    try:
        got = wait(lambda: missing_words(c, "writing"))
        c.click("ai-setup.preview.writing.ready")
        gone = wait(lambda: not missing_words(c, "writing"))
    finally:
        try:
            c.click("ai-setup.preview.writing.clear")
        except Unreadable:
            pass
    return bool(got) and got[0]["dot"] and len(got[0]["words"]) > 0 and bool(gone), "missing writing model: %s; after Ready the line goes: %s" % (got, bool(gone))


@case("IP-settingsai-3.no-mac-word", "mac-word", "an amber line on the phone says 'on this Mac'")
def _(c):
    reach(c, "search")
    try:
        c.click("ai-setup.preview.meaning.missing")
    except Unreadable:
        raise NotJudged("the test engine refuses `click ai-setup.preview.meaning.missing`")
    try:
        lines = wait(lambda: c.rows(P + "missing"))
        words = [m["words"] for m in lines]
    finally:
        try:
            c.click("ai-setup.preview.meaning.clear")
        except Unreadable:
            pass
    bad = [w for w in words if "this Mac" in w or "on this Mac" in w]
    return bool(words) and not bad, "amber lines %s; with a Mac word: %s" % (words, bad)


# ---- the run ------------------------------------------------------------------------------------------------------------------------------

# ---- IP-settingsai-20 (unit LM1 S1): the iPhone's language model, its line and its page; every control clicked once, each with a visible outcome --

LM_WORDS = ("Ready", "Download", "Paused", "Failed")
LM_RATE = 400_000          # bytes per second from the loopback fixture: its 6 MB weights take about 16 s, room to pause and to cancel
LM_FX = {}                 # the one loopback fixture server of a run (fixtures/ondeviceai: the Mac check's files and server), stopped at exit by its pid


def lm_arm(c, variant):
    """Points the phone's language model at the loopback fixture (only a rig copy reads $WHOOSH_SOCKET_DIR/ondeviceai-fixture.json), in a fresh
    folder; `tampered` serves weights whose checksum is not the spec's. Nothing leaves this machine. Returns the model's folder (None on the stand-in)."""
    if isinstance(c, Stand):
        c.send("fixture", "lm", variant)
        return None
    import atexit, subprocess
    if "dir" not in LM_FX:
        d = tempfile.mkdtemp(prefix="lmfx")
        made = subprocess.run([sys.executable, os.path.join(ROOT, "fixtures", "ondeviceai", "make_fixture.py"), d], capture_output=True, text=True)
        if made.returncode != 0:
            raise NotJudged("the fixture files could not be made: %s" % (made.stdout + made.stderr))
        proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "fixtures", "ondeviceai", "serve.py"), d, "--rate", str(LM_RATE)], stdout=subprocess.PIPE, text=True)
        LM_FX.update(dir=d, proc=proc, port=int(proc.stdout.readline().split()[1]))
        atexit.register(lambda: (proc.terminate(), proc.wait(10)))
    LM_FX["n"] = LM_FX.get("n", 0) + 1
    files = json.load(open(os.path.join(LM_FX["dir"], "spec-good.json")))
    target = os.path.join(c.dir, "models", "lm-%d-%s" % (LM_FX["n"], variant))
    with open(os.path.join(c.dir, "ondeviceai-fixture.json"), "w") as f:
        json.dump({"name": "Fixture model (lm %s)" % variant, "base": "http://127.0.0.1:%d/%s/" % (LM_FX["port"], "tampered" if variant == "tampered" else "good"),
                   "dir": target, "files": files}, f)
    LM_FX["target"] = target
    return target


def lm_row(c):
    rows = c.rows(P + "lm")
    if not rows:
        raise NotJudged("no row iphone-settings-ai.lm: a build without unit LM1")
    return rows[0]


def lm_wait(c, states, secs=None):
    """The row once its state is one of `states`, waited for up to the ceiling; None when it never came."""
    return wait(lambda: (lambda r: r if r["state"] in states else None)(lm_row(c)), secs)


def lm_page(c):
    """The page "Language model", by the provider card's first line, as an owner opens it."""
    reach(c, "agents")
    c.click(P + "agents.lm")
    if not wait(lambda: nav(c)["page"] == "lm"):
        raise NotDrawn("the line agents.lm was tapped and the page did not open (nav %s)" % nav(c))
    ok, said = wait_drawn(c, P + "lm.title")
    if ok is False:
        raise NotDrawn("the page lm is open but its title is not on screen (%s)" % said)


def lm_fresh(c, variant="good"):
    """The page open, the model not installed, pointed at the fixture: a run starts from whatever the last case left."""
    lm_page(c)
    r = lm_row(c)
    if r["state"] in ("downloading", "paused", "verifying"):
        c.click(P + "lm.cancel")
    elif r["state"] in ("ready", "failed", "corrupt"):
        c.click(P + "lm.remove")
    if not lm_wait(c, ("notInstalled",)):
        raise NotJudged("the model could not be brought back to not installed: %s" % lm_row(c))
    return lm_arm(c, variant)


def lm_downloading(c):
    """A download running from the fixture (started here when none runs)."""
    if lm_row(c)["state"] != "downloading":
        lm_fresh(c)
        c.click(P + "lm.download")
    r = lm_wait(c, ("downloading",))
    if not r:
        raise NotJudged("no download could be started: %s" % lm_row(c))
    return r


@case("IP-settingsai-20.lm-line", "lm-line-missing", "the provider card's first line is not the phone's own model, or its value is not the state in two words")
def _(c):
    reach(c, "agents")
    ok, said = wait_drawn(c, P + "agents.lm")
    v = lm_row(c)["value"]
    mine = frame(c, P + "agents.lm")
    other = next((f for f in (frame(c, P + "agents.provider.%s.%s" % (pid, k)) for pid in ("anthropic", "openai", "gemini", "openrouter") for k in ("add-key", "state")) if f), None)
    first = bool(mine) and (other is None or mine["y"] < other["y"])
    short = v in LM_WORDS or (v.endswith("%") and v[:-1].strip().isdigit())
    return bool(ok) and first and short, "line drawn %s (%s), first %s (line %s, next provider %s), value %r" % (ok, said[:80], first, mine, other, v)


@case("IP-settingsai-20.lm-open", "lm-line-inert", "a tap on 'On this iPhone' does not open the page 'Language model'")
def _(c):
    lm_page(c)
    return True, "the page lm opened, its title on screen"


@case("IP-settingsai-20.lm-download", "lm-download-inert", "Download starts nothing: no bar, no 'Downloading' words")
def _(c):
    lm_fresh(c)
    c.click(P + "lm.download")
    r = lm_wait(c, ("downloading", "verifying", "ready"))
    if not r:
        return False, "the state after Download: %r" % lm_row(c)["state"]
    words_ok = r["state"] != "downloading" or r["words"].startswith("Downloading ")
    shown = drawn(c, P + "lm.words")[0]
    return words_ok and shown is True, "state %s, words %r drawn %s" % (r["state"], r["words"], shown)


@case("IP-settingsai-20.lm-pause", "lm-pause-inert", "Pause does not pause: no 'Paused at' words")
def _(c):
    lm_downloading(c)
    c.click(P + "lm.pause")
    r = lm_wait(c, ("paused",))
    if not r:
        return False, "the state after Pause: %r" % lm_row(c)["state"]
    return r["words"].startswith("Paused at ") and r["owner_paused"] is True and drawn(c, P + "lm.words")[0] is True, "words %r, owner_paused %s" % (r["words"], r["owner_paused"])


@case("IP-settingsai-20.lm-resume", "lm-resume-from-zero", "Resume starts the file over at 0 bytes instead of from the part on disk")
def _(c):
    r0 = lm_row(c)
    if r0["state"] != "paused":
        lm_downloading(c)
        c.click(P + "lm.pause")
        r0 = lm_wait(c, ("paused",))
        if not r0:
            raise NotJudged("no paused download to resume: %s" % lm_row(c))
    c.click(P + "lm.resume")
    r = lm_wait(c, ("downloading", "verifying", "ready"))
    if not r:
        return False, "the state after Resume: %r" % lm_row(c)["state"]
    kept = r["state"] != "downloading" or r["received"] >= r0["received"]
    return kept and r["owner_paused"] is False, "paused at %s bytes, then %s at %s bytes, owner_paused %s" % (r0["received"], r["state"], r["received"], r["owner_paused"])


@case("IP-settingsai-20.lm-cancel", "lm-cancel-inert", "Cancel leaves the download: the line does not say 'Download' again")
def _(c):
    if lm_row(c)["state"] not in ("downloading", "paused"):
        lm_downloading(c)
    c.click(P + "lm.cancel")
    r = lm_wait(c, ("notInstalled",))
    return bool(r) and r["value"] == "Download", "after Cancel: %r" % (r or lm_row(c))


@case("IP-settingsai-20.lm-ready", "lm-never-ready", "a whole download does not end 'Ready on this iPhone'")
def _(c):
    lm_fresh(c)
    c.click(P + "lm.download")
    r = lm_wait(c, ("ready", "failed", "corrupt"), DL_WAIT_S)
    if not r:
        return False, "no end within %s s: %r" % (DL_WAIT_S, lm_row(c))
    return r["state"] == "ready" and r["words"].startswith("Ready on this iPhone (") and r["value"] == "Ready", "end %s, words %r, value %r" % (r["state"], r["words"], r["value"])


@case("IP-settingsai-20.lm-remove", "lm-remove-inert", "'Remove from this iPhone' leaves the model: the line does not say 'Download' again")
def _(c):
    if lm_row(c)["state"] != "ready":
        raise NotJudged("no ready model to remove (the case lm-ready ran before it): %s" % lm_row(c))
    target = LM_FX.get("target")
    c.click(P + "lm.remove")
    r = lm_wait(c, ("notInstalled",))
    gone = target is None or wait(lambda: not os.path.exists(target))
    return bool(r) and r["value"] == "Download" and bool(gone), "after Remove: %r; the model's folder gone: %s" % (r or lm_row(c), gone)


@case("IP-settingsai-20.lm-retry", "lm-retry-inert", "after a failed download 'Try again' does nothing")
def _(c):
    lm_fresh(c, "tampered")
    c.click(P + "lm.download")
    f = lm_wait(c, ("failed",), DL_WAIT_S)
    if not f:
        return False, "the tampered download did not fail: %r" % lm_row(c)
    reason = bool(f["words"]) and drawn(c, P + "lm.words")[0] is True
    lm_arm(c, "good")
    c.click(P + "lm.retry")
    r = lm_wait(c, ("downloading", "verifying", "ready"))
    if r and r["state"] == "downloading":
        c.click(P + "lm.cancel")
    return reason and bool(r), "failed with %r (drawn %s), then after Try again: %s" % (f["words"], reason, r and r["state"])


@case("IP-settingsai-20.lm-more-models", "lm-more-pressable", "'More models' is not one line 'Inkling 2 Mini' with 'Coming soon', or it takes a click")
def _(c):
    lm_page(c)
    m = (lm_row(c).get("more") or [{}])[0]
    shown = drawn(c, P + "lm.more.0")[0]
    try:
        c.click(P + "lm.more.0")
        refused = False
    except Unreadable:
        refused = True
    return m.get("name") == "Inkling 2 Mini" and m.get("value") == "Coming soon" and shown is True and refused, "line %r drawn %s, a click refused %s" % (m, shown, refused)


# ---- IP-settingsai-21 (unit LM1 S2a): Apple Intelligence on the phone, first ------------------------------------------------------------

@case("IP-settingsai-21.lm-apple-card", "lm-apple-card-missing", "the page has no Apple Intelligence card with one line saying whether it writes on this iPhone or why not")
def _(c):
    lm_page(c)
    r = lm_row(c)
    card, said = wait_drawn(c, P + "lm.apple")
    words = drawn(c, P + "lm.apple.words")[0]
    f_card, f_facts = frame(c, P + "lm.apple"), frame(c, P + "lm.facts.model")
    above = bool(f_card) and (f_facts is None or f_card["y"] < f_facts["y"])
    return bool(card) and words is True and bool(r.get("apple_words")) and above, "card drawn %s (%s), its line %r drawn %s, above the facts %s" % (card, said[:60], r.get("apple_words"), words, above)


@case("IP-settingsai-21.lm-ready-either", "lm-ready-model-only", "the line says 'Ready' when neither can answer, or not 'Ready' when one of the two can")
def _(c):
    reach(c, "agents")
    if isinstance(c, Stand):
        c.send("fixture", "lm-reset")            # the stand-in's model not installed: the case reads Apple Intelligence alone
        c.send("fixture", "lm-apple", "ready")   # the stand-in's Apple Intelligence on; the app reads its own (the rig's armed one, at launch)
    r = lm_row(c)
    if isinstance(c, Stand):
        c.send("fixture", "lm-apple", "off")
    want_ready = bool(r.get("apple_ready")) or r["state"] == "ready"
    return (r["value"] == "Ready") == want_ready and r.get("can_answer") == want_ready, "apple_ready %s, state %s, can_answer %s, value %r" % (r.get("apple_ready"), r["state"], r.get("can_answer"), r["value"])


def run_cases(c, modes, welcome_left=None):
    out = []
    welcome = None
    if any(m != "src" for _, _, _, m, _ in CASES if m in modes):
        try:
            welcome = welcome_left(c) if welcome_left else c.uistate().get("surface")
        except Exception as e:  # a socket that does not answer: every driven case is not judged
            welcome = "unreadable: %s" % e
    for cid, _mut, _words, mode, fn in CASES:
        if mode not in modes:
            continue
        if mode != "src" and welcome == WELCOME:
            out.append((cid, "NOT JUDGED", REMEDY_WELCOME))
            continue
        if mode != "src" and welcome is not None and str(welcome).startswith("unreadable"):
            out.append((cid, "NOT JUDGED", welcome))
            continue
        try:
            ok, detail = fn(c)
            out.append((cid, "PASS" if ok else "FAIL", detail))
        except NotDrawn as e:
            out.append((cid, "FAIL", str(e)))
        except NotJudged as e:
            out.append((cid, "NOT JUDGED", str(e)))
        except Unreadable as e:
            out.append((cid, "NOT JUDGED", "a read or an act failed: %s" % e))
        except (KeyError, IndexError, TypeError, ValueError) as e:
            out.append((cid, "FAIL", "reply shape: %s %s" % (type(e).__name__, e)))
    return out


def report(res):
    for cid, v, d in res:
        print("%-46s %-10s %s" % (cid, v, d))
    f = sum(1 for r in res if r[1] == "FAIL")
    u = sum(1 for r in res if r[1] == "NOT JUDGED")
    line = "%d checks, %d failed, %d not judged" % (len(res), f, u)
    print(line)
    return 1 if (f or u or not res) else 0


# ---- the mutation rig: a model of the design as the socket sees it, and each way the app can be wrong ----------------------------------------

class Model:
    """What the screens must do, as the socket answers. `mut` is the set of mutations in force (empty = the design)."""

    PAGES = [("which-tab", ["from a VIP", "has a list header", "Which tab?", "Primary"], ["rule", "rule", "model", "default"]),
             ("needs-reply", ["from me", "has a list header", "Does this email ask me?", "no"], ["rule", "rule", "model", "default"]),
             ("sign-in-codes", ["subject contains code", "Does this email carry a code?", "no"], ["rule", "model", "default"]),
             ("vips", ["on your VIP list", "no"], ["rule", "default"]),
             ("notify-me", ["from a VIP", "Needs my reply is yes", "has a list header", "silent"], ["rule", "rule", "rule", "default"]),
             ("labels", ["no label"], ["default"])]

    def __init__(self, mut):
        self.mut = set(mut)
        self.goon, self.goon_asked = "offer", "none"      # IX1b: the Index card's key (a test copy records the submit)
        self.surface, self.route, self.path, self.settings_depth = "iphone-inbox", None, [], 0
        self.engine, self.notice = "local", ""
        self.entries = {p: [{"text": t, "kind": k, "enabled": True} for t, k in zip(ts, ks)] for p, ts, ks in self.PAGES}
        self.connected = False
        self.model = ("anthropic", "sonnet")
        self.use_auto = False
        self.draft = None
        self.saved = "Find passages for {{message}} on {{thread}}"
        self.versions = [{"version": 1, "text": self.saved, "current": True}]
        self.folders = [{"on": True, "state": "upToDate"}, {"on": True, "state": "upToDate"}, {"on": False, "state": "notStarted"}]
        self.store = "notDownloaded"
        self.received = 0
        self.need = {"writing": "ready", "decision": "ready", "meaning": "ready"}
        self.typed_into = None
        self.editing = False
        self.reads = 0
        self.own_started = False
        self.finder = False
        self.corr = None
        self.examples = 0
        self.note = ""
        self.paired = False
        self.lm, self.lm_got, self.lm_variant, self.lm_paused = "notInstalled", 0, "good", False   # unit LM1 S1: the phone's language model
        self.lm_apple = False   # unit LM1 S2a: Apple Intelligence on the stand-in's phone (its line's Ready case reads it)

    def has(self, k):
        return k in self.mut

    # -- verbs
    def handle(self, verb, args):
        if verb == "uistate":
            return {"ok": True, "state": {"surface": self.surface if not self.route else ("iphone-inbox" if "surface-wrong" in self.mut else "iphone-settings-ai")}}
        if verb == "rows":
            r = self.rows(args[0])
            return {"ok": True, "rows": r} if r is not None else {"ok": False, "error": "no region %s" % args[0]}
        if verb == "measure":
            return self.measure(args[0])
        if verb == "fixture":
            if args[:2] in (["sync", "paired"], ["sync", "none"]):
                self.paired = args[1] == "paired"
            if args[:1] == ["reset"]:
                if "reset-keeps-state" not in self.mut:
                    self.route, self.path, self.editing, self.surface = None, [], False, "iphone-inbox"
                else:
                    self.surface = "iphone-inbox"
            if args[:1] == ["corrections"]:
                self.corr = {"page": args[1], "n": int(args[2]), "who": args[3]}
                self.note = ""
            if args[:1] == ["lm"]:
                self.lm_variant = args[1]
            if args[:1] == ["lm-apple"]:
                self.lm_apple = args[1] == "ready"
            if args[:1] == ["lm-reset"]:
                self.lm, self.lm_got, self.lm_paused = "notInstalled", 0, False
            if args[:1] == ["examples"]:
                self.examples = int(args[1])
            return {"ok": True}
        if verb == "click":
            return self.click(args[0])
        if verb == "type":
            return self.type_text(args[0])
        return {"ok": False, "error": "unknown verb %s" % verb}

    def measure(self, ax):
        on = False
        if ax.startswith("iphone-settings.row."):
            on = self.surface == "iphone-settings" and self.route is None
        elif ax == P + "decisions.corrections" and "screen-blank" not in self.mut:
            if self.route == "decisions" and not self.path and self.corr and self.corr["n"] > 0:
                return {"ok": True, "frame": {"x": 30, "y": 530 if "corrections-lines" in self.mut else (300 if "corrections-top" in self.mut else 560), "w": 120, "h": 22}}
        elif (ax == P + "decisions.make-rule" or ax.startswith(P + "decisions.page.")) and "screen-blank" not in self.mut:
            on = self.route == "decisions" and not self.path
            if on:
                y = (300 if "corrections-top" in self.mut else 560) if ax.endswith("make-rule") else 500
                return {"ok": True, "frame": {"x": 0, "y": y, "w": 100, "h": 40}}
        elif ax.startswith(P + "agents.provider.") and ax.endswith(".add-key") and "screen-blank" not in self.mut:
            pid = ax[len(P + "agents.provider."):-len(".add-key")]
            if self.route == "agents" and not self.path and not (self.connected and pid == "anthropic"):
                cap = "provider-capsule" in self.mut
                return {"ok": True, "frame": {"x": 270 if cap else 16, "y": 200, "w": 120 if cap else 370, "h": 44 if cap else 57}}
        elif ax in (P + "prompt.title", P + "prompt.edit", P + "prompt.text") and "screen-blank" not in self.mut:
            if (self.page() or "").startswith("prompt."):
                big = "prompt-large" in self.mut
                # the mutant: the large title, and the card's id on its text's own box (no padding round it), as build 678b98069 read
                h = {"title": 40.6 if big else 28.6, "edit": 82.0 if big else 110.0, "text": 82.0}[ax.rsplit(".", 1)[1]]
                return {"ok": True, "frame": {"x": 22, "y": 90, "w": 340, "h": h}}
        elif ax in (P + "search.download", P + "search.model", P + "search.index") and "screen-blank" not in self.mut:
            if self.route == "search" and not self.path:
                st = self.store
                if ax.endswith("index"):
                    if "search-pill" not in self.mut:
                        return {"ok": True, "frame": {"x": 30, "y": 330, "w": 330, "h": 22}}
                elif ax.endswith("download") and st == "notDownloaded":
                    pill = "search-pill" in self.mut
                    return {"ok": True, "frame": {"x": 30 if pill else 16, "y": 260, "w": 190 if pill else 370, "h": 44 if pill else 73}}
                elif ax.endswith("model") and st == "ready":
                    return {"ok": True, "frame": {"x": 16, "y": 200, "w": 370, "h": 57}}
        elif ax.startswith(P + "sources.account.a1.folder.") and "screen-blank" not in self.mut:
            if self.page() == "sources":
                f = self.folders[int(ax.rsplit(".", 1)[1])]
                quiet = f["state"] != "upToDate" and not f["on"]
                h = 64.5 if "sources-switch-empty" in self.mut else (46.0 if quiet else 57.0)
                return {"ok": True, "frame": {"x": 16, "y": 200, "w": 370, "h": h}}
        elif ax in (P + "replies.title", P + "replies.sources") and "screen-blank" not in self.mut:
            if self.route == "replies" and not self.path:
                if ax.endswith("title"):
                    return {"ok": True, "frame": {"x": 18, "y": 92, "w": 200, "h": 40.6}}
                return {"ok": True, "frame": {"x": 16, "y": 92 + 40.6 + (52.4 if "groups-low" in self.mut else 38.65), "w": 370, "h": 46}}
        elif ax.startswith(P + "decisions.engine.") and "screen-blank" not in self.mut:
            inline = "engine-inline" in self.mut
            if ax == P + "decisions.engine.open":
                if self.route == "decisions" and not self.path:
                    return {"ok": True, "frame": {"x": 16, "y": 200, "w": 370, "h": 4 * 65.0 if inline else 57.0}}
            elif (self.page() == "engine") or (inline and self.route == "decisions" and not self.path):
                return {"ok": True, "frame": {"x": 16, "y": 200, "w": 370, "h": 65}}
        elif ax == P + "agents.agent.0" and "screen-blank" not in self.mut:
            if self.route == "agents" and not self.path:
                return {"ok": True, "frame": {"x": 16, "y": 500, "w": 370, "h": 81 if "provider-capsule" in self.mut else 49}}
        elif ax.startswith(P + "agents.provider.") and ax.endswith(".state") and "screen-blank" not in self.mut:
            # unit LM1 S1: a connected provider's line, under the phone's model line (the provider card, drawing 58)
            pid = ax[len(P + "agents.provider."):-len(".state")]
            if self.route == "agents" and not self.path and self.connected and pid == "anthropic":
                return {"ok": True, "frame": {"x": 16, "y": 200, "w": 370, "h": 57}}
            return {"ok": False, "error": "no measurement at %s: nothing on screen carries that id (0 accessibility elements walked)" % ax}
        elif (ax == P + "agents.lm" or ax.startswith(P + "lm.")) and "screen-blank" not in self.mut:
            return self.measure_lm(ax)
        elif ax.startswith(P) and "screen-blank" not in self.mut:
            if ax == P + "decision.title":
                on = bool(self.path) and self.path[-1].startswith("decision.")
            elif ax.endswith(".title"):
                on = self.route is not None and ax[len(P):-len(".title")] == self.route and not self.path
            elif ".entry." in ax or ax == P + "decision.route":
                return self.measure_entry(ax)
            else:
                on = self.route is not None
        if on:
            return {"ok": True, "frame": {"x": 0, "y": 0, "w": 100, "h": 40}}
        return {"ok": False, "error": "no measurement at %s: nothing on screen carries that id (0 accessibility elements walked)" % ax}

    def measure_entry(self, ax):
        """A decision page's entry lines (on the list) and the model entry's route sentence (on that entry's page), with the drawn heights."""
        miss = {"ok": False, "error": "no measurement at %s: nothing on screen carries that id (0 accessibility elements walked)" % ax}
        top = self.page() or ""
        if ax == P + "decision.route":
            if top.startswith("entry.") and self.entries[self.dpage()][int(top.rsplit(".", 1)[1]) - 1]["kind"] == "model":
                return {"ok": True, "frame": {"x": 30, "y": 300, "w": 340, "h": 36}}
            return miss
        if not top.startswith("decision."):
            return miss
        parts = ax[len(P):].split(".")
        n, what = int(parts[2]), (parts[3] if len(parts) > 3 else "")
        es = self.entries[self.dpage()]
        if n > len(es):
            return miss
        block = "entry-block" in self.mut
        if what == "":
            return {"ok": True, "frame": {"x": 16, "y": 200 + 57 * n, "w": 370, "h": 95.0 if block else 57.0}}
        if what == "grip" and not block:
            return {"ok": True, "frame": {"x": 350, "y": 218 + 57 * n, "w": 20, "h": 20}}
        if what == "kind" and not block and (es[n - 1]["kind"] != "default" or not es[n - 1]["enabled"]):
            return {"ok": True, "frame": {"x": 300, "y": 217 + 57 * n, "w": 44, "h": 22}}
        return miss

    def dpage(self):
        """The decision page that is open, or the page of the open entry."""
        top = self.page() or ""
        if top.startswith("decision."):
            return top.split(".", 1)[1]
        if top.startswith("entry."):
            return top.split(".")[1]
        return None

    def type_text(self, t):
        if self.typed_into == "key":
            return {"ok": True}
        if self.editing and self.route == "replies" and self.path[-1:] and self.path[-1].startswith("prompt"):
            self.draft = (self.draft if self.draft is not None else self.cur_text()) + t
        return {"ok": True}

    def cur_text(self):
        return [v for v in self.versions if v["current"]][0]["text"]

    def page(self):
        return self.path[-1] if self.path else None

    def click(self, ax):
        m = self
        if ax == "iphone-mailboxes.settings":
            self.surface, self.route, self.settings_depth = "iphone-settings", None, 0
            return {"ok": True}
        if ax == P + "key.field":
            if "field-inert" not in self.mut:
                self.route, self.path, self.surface, self.settings_depth, self.finder = None, [], "iphone-settings", 0, True
            return {"ok": True}
        if ax == "iphone-inbox.list.row.0.press":
            self.peek = self.surface == "iphone-inbox" and self.route is None
            return {"ok": True} if self.peek else {"ok": False, "error": "no such control %s" % ax}
        if ax == "iphone-inbox.list.row.0.menu.rule":
            if not getattr(self, "peek", False):
                return {"ok": False, "error": "no such control %s" % ax}
            self.peek = False
            self.route, self.path = "decisions", ["decision.which-tab"]
            if "rule-no-draft" not in self.mut:
                self.entries["which-tab"].insert(0, {"text": "from dana@example.com", "kind": "rule", "enabled": True})
                self.path.append("entry.which-tab.1")
            return {"ok": True}
        if ax == "iphone-inbox.back":
            self.surface = "iphone-mailboxes"
            return {"ok": True}
        if ax == "iphone-settings.back":
            self.settings_depth = max(0, self.settings_depth - 1)
            return {"ok": True}
        if ax.startswith("iphone-settings.row."):
            r = ax.rsplit(".", 1)[1]
            if r not in ROOTS or self.surface != "iphone-settings" or self.settings_depth != 0:
                return {"ok": False, "error": "no such control %s" % ax}
            if "door-%s-inert" % r in self.mut:
                return {"ok": True}
            self.route, self.path = r, []
            return {"ok": True}
        if ax.startswith("ai-setup.preview."):
            _, _, need, st = ax.split(".")
            self.need[need] = {"missing": "missing", "ready": "ready", "clear": "ready"}[st]
            return {"ok": True}
        if ax == "mac-settings-ai.meaning.download":
            if self.store == "notDownloaded":
                self.store, self.received = "downloading", 1
            return {"ok": True}
        if not ax.startswith(P):
            return {"ok": False, "error": "no such control %s" % ax}
        p = ax[len(P):]
        if p == "agents.lm" or p.startswith("lm."):
            return self.click_lm(p, ax)
        if p == "key.way-out":
            if "back-inert" in self.mut:
                return {"ok": True}
            if self.path:
                self.path.pop()
                self.editing = False
            else:
                self.route = None
            return {"ok": True}
        if p == "decisions.engine.open":
            if self.route == "decisions" and not self.path:
                self.path = ["engine"]
                return {"ok": True}
            return {"ok": False, "error": "no such control %s" % ax}
        if p.startswith("decisions.engine."):
            if self.page() != "engine" and "engine-inline" not in self.mut:
                return {"ok": False, "error": "no such control %s: the choices are on the engine's page" % ax}
            e = p.rsplit(".", 1)[1]
            if e == "this-iphone":
                self.notice = "Not offered yet: Apple's model must first pass the test."
                if "coming-soon-selectable" in self.mut:
                    self.engine = "iphone"
            elif "engine-not-saved" not in self.mut:
                self.engine = {"my-mac": "local", "jev": "jev", "off": "off"}[e]
                self.notice = ""
            return {"ok": True}
        if p.startswith("decisions.page."):
            self.path = ["decision." + p.rsplit(".", 1)[1]]
            return {"ok": True}
        if p in ("decisions.make-rule", "decisions.refit"):
            n = self.corr["n"] if self.corr else 0
            if p.endswith("make-rule"):
                if not (n > 0 and self.corr["who"] != "mixed"):
                    return {"ok": False, "error": "no such control %s" % ax}
                if "make-rule-inert" not in self.mut:
                    pg = self.corr["page"]
                    self.entries[pg.replace("-", "-")].insert(0, {"text": "from " + self.corr["who"], "kind": "rule", "enabled": True})
                    self.path = ["decision." + pg]
            else:
                if not (self.engine == "local" and self.examples >= 35):
                    return {"ok": False, "error": "no such control %s" % ax}
                if "refit-inert" not in self.mut:
                    self.note = "Whoosh cannot refit the model on this Mac yet: your corrections are kept for when it can." if "refit-mac-word" in self.mut else "Whoosh cannot refit the model yet: your corrections are kept for when it can."
            return {"ok": True}
        if p == "decision.edit":
            self.editing = not self.editing
            return {"ok": True}
        if p == "decision.add-rule":
            self.entries[self.page_id()].insert(0, {"text": "subject contains …", "kind": "rule", "enabled": True})
            return {"ok": True}
        if p.startswith("decision.entry."):
            parts = p.split(".")
            n, what = int(parts[2]), (parts[3] if len(parts) > 3 else "")
            top = self.page() or ""
            es = self.entries[self.dpage()] if self.dpage() else []
            if what == "" and top.startswith("decision.") and not self.editing and n <= len(es) and es[n - 1]["kind"] != "default":
                self.path.append("entry.%s.%d" % (self.dpage(), n))
                return {"ok": True}
            if what == "enabled" and top == "entry.%s.%d" % (self.dpage(), n) and n < len(es):
                if "entry-toggle-inert" not in self.mut:
                    es[n - 1]["enabled"] = not es[n - 1]["enabled"]
                return {"ok": True}
            if what == "up" and top.startswith("decision.") and self.editing:
                if "reorder-inert" not in self.mut and n > 1:
                    es[n - 1], es[n - 2] = es[n - 2], es[n - 1]
                return {"ok": True}
            return {"ok": False, "error": "no such control %s" % ax}
        if p.startswith("agents.provider."):
            parts = p.split(".")
            if parts[-1] == "key":
                self.typed_into = "key"
            if parts[-1] == "connect":
                self.connected, self.typed_into = True, None
            return {"ok": True}
        if p == "agents.agent.0":
            self.path.append("agent.a1")
            return {"ok": True}
        if p.startswith("agents.agent.0.model."):
            if self.page() != "agent.a1":
                return {"ok": False, "error": "no such control %s" % ax}
            j = int(p.rsplit(".", 1)[1])
            if "model-menu-not-saved" not in self.mut:
                self.model = [("anthropic", "sonnet"), ("anthropic", "haiku")][j]
            return {"ok": True}
        if p == "replies.use.auto":
            if "replies-use-inert" not in self.mut:
                self.use_auto = not self.use_auto
            return {"ok": True}
        if p in ("replies.search-prompt", "replies.prompt"):
            self.path, self.draft, self.editing = ["prompt." + ("retrievalPrompt" if p.endswith("search-prompt") else "prompt")], None, False
            return {"ok": True}
        if p == "replies.sources":
            self.path = ["sources"]
            return {"ok": True}
        if p == "prompt.edit":
            self.editing = True
            return {"ok": True}
        if p == "prompt.versions":
            self.path.append("versions")
            return {"ok": True}
        if p.startswith("prompt.variable."):
            if "variable-inert" not in self.mut:
                self.draft = (self.draft if self.draft is not None else self.cur_text()) + " {{instruction}}"
            return {"ok": True}
        if p == "prompt.revert":
            self.draft = None
            return {"ok": True}
        if p == "prompt.save":
            if self.draft is not None and self.draft != self.cur_text():
                if "save-no-version" not in self.mut:
                    for v in self.versions:
                        v["current"] = False
                    self.versions.append({"version": len(self.versions) + 1, "text": self.draft, "current": True})
                self.draft = None
            return {"ok": True}
        if p.startswith("versions."):
            v = [x for x in self.versions if x["version"] == int(p.split(".")[1])][0]
            if "restore-inert" not in self.mut and not v["current"]:
                for x in self.versions:
                    x["current"] = False
                self.versions.append({"version": len(self.versions) + 1, "text": v["text"], "current": True})
            return {"ok": True}
        if p.startswith("sources.account."):
            i = int(p.rsplit(".", 1)[1])
            self.folders[i]["on"] = not self.folders[i]["on"]
            return {"ok": True}
        if p == "search.index.goon":
            if "goon-inert" not in self.mut and self.goon != "running":
                self.goon, self.goon_asked = "running", "none" if "goon-no-device" in self.mut else "cpu"      # the stand-in's iPhone offers no GPU to a background task
            return {"ok": True}
        if p == "search.download":
            if self.store == "notDownloaded":
                self.store, self.received, self.own_started = "downloading", 1, True
            return {"ok": True}
        return {"ok": False, "error": "no such control %s" % ax}

    def page_id(self):
        return self.page().split(".", 1)[1]

    # -- rows
    def rows(self, ax):
        if not ax.startswith(P):
            if ax == "iphone-settings.nav":
                return [{"page": "home", "depth": self.settings_depth, "open": True}]
            if ax == "iphone-settings.sync":
                return [{"paired": self.paired}]
            if ax == "iphone-frame.state":
                return [{"mode": "foot", "foot_y": 790.0, "screen_h": 874.0}]
            if ax == "iphone-settings.find":
                return [{"open": self.finder}]
            if ax == "mac-settings-ai.meaning":
                return [self.store_row(raw=True)]
            return None
        r = ax[len(P):]
        return getattr(self, "rows_" + r.replace(".", "_"), lambda: None)()

    def rows_nav(self):
        return [{"ax": P + "nav", "root": self.route or "", "page": self.page() or "", "depth": len(self.path), "open": self.route is not None,
                 "editing": self.editing, "reordering": self.editing}]

    def rows_decisions_engine(self):
        ids = ENGINES if "engine-three" not in self.mut else [e for e in ENGINES if e != "this-iphone"]
        cur = {"local": "my-mac", "jev": "jev", "off": "off", "iphone": "this-iphone"}[self.engine]
        subs = {"my-mac": ("In sync with Mac" if self.paired or "engine-line-claims-sync" in self.mut else "No Mac is paired yet") if "engine-line-silent-paired" not in self.mut or not self.paired else "No Mac is paired yet"}
        return [{"id": e, "on": e == cur, "offered": e != "this-iphone", "state": "Coming soon" if e == "this-iphone" else "", "notice": self.notice, "sub": subs.get(e, "")} for e in ids]

    def route_text(self, where):
        paired_text = "Rules run on this iPhone at once. A question to the model waits for the answer of your Mac."
        unpaired_text = "Rules run on this iPhone at once. No Mac is paired: a question to the model has no one to answer it."
        claims = "route-claims-mac" if where == "route" else "page-route-claims-mac"
        silent = "route-silent-paired" if where == "route" else "page-route-silent-paired"
        if claims in self.mut:
            return paired_text
        if silent in self.mut:
            return unpaired_text
        return paired_text if self.paired else unpaired_text

    def rows_decisions_route(self):
        text = {"local": self.route_text("route"), "jev": "Rules run on this iPhone at once. Questions go to Jev.",
                "off": "Rules run on this iPhone at once. Questions are skipped.", "iphone": ""}[self.engine]
        if "route-same" in self.mut:
            text = "Rules run on this iPhone at once."
        return [{"ax": P + "decisions.route", "text": text, "engine": self.engine}]

    def rows_decisions_teaching(self):
        n = self.corr["n"] if self.corr else 0
        return [{"corrections": n, "make_rule": n > 0 and self.corr["who"] != "mixed", "refit": self.engine == "local" and self.examples >= 35, "note": self.note}]

    def rows_decisions_pages(self):
        pages = [x for x in self.PAGES if not (x[0] == "labels" and "decision-page-missing" in self.mut)]
        return [{"id": p, "entries": len(self.entries[p])} for p, _t, _k in pages]

    def rows_decision(self):
        if not self.dpage():
            return []
        top = self.page()
        return [{"page": self.dpage(), "entries": len(self.entries[self.dpage()]), "route": self.route_text("page"),
                 "entry": int(top.rsplit(".", 1)[1]) if top.startswith("entry.") else 0}]

    def rows_decision_entries(self):
        if not self.dpage():
            return []
        words = {"rule": "Rule", "model": "Model", "default": "Default"}
        return [dict(e, n=i + 1, badge=words[e["kind"]] if (e["enabled"] or "entry-block" in self.mut) else "Off") for i, e in enumerate(self.entries[self.dpage()])]

    def rows_agents_providers(self):
        return [{"id": i, "connected": self.connected and i == "anthropic", "mark_present": "marks-missing" not in self.mut or i != "openai"}
                for i in ["anthropic", "openai", "gemini", "openrouter"]]

    def rows_agents_list(self):
        return [{"id": "a1", "index": 0, "name": "Writer", "provider": self.model[0], "model": self.model[1],
                 "choices": [{"j": 0, "provider": "anthropic", "model": "sonnet"}, {"j": 1, "provider": "anthropic", "model": "haiku"}] if self.connected else []}]

    def rows_missing(self):
        out = []
        for need, st in self.need.items():
            if st != "ready" and "no-mark" not in self.mut:
                words = "The meaning model is not on this Mac." if (need == "meaning" and "mac-word" in self.mut) else "The %s model is not on this iPhone." % need
                out.append({"need": need, "reason": "x", "words": words, "working": False, "dot": True})
        if self.engine == "local" and (not self.paired or "amber-when-paired" in self.mut) and "amber-missing-unpaired" not in self.mut:
            out.append({"need": "decision", "reason": "mac-unpaired", "words": AMBER_UNPAIRED, "working": False, "dot": True})
        return out

    def rows_replies(self):
        ids = ["sources", "search-prompt", "excerpts", "filter", "voice", "prompt", "use.auto", "use.on-demand"]
        return [dict({"id": i}, **({"on": self.use_auto if i == "use.auto" else False} if i.startswith("use.") else {})) for i in ids]

    def rows_prompt(self):
        if not (self.page() or "").startswith("prompt."):
            return []
        text = self.draft if self.draft is not None else self.cur_text()
        pills = [] if "pills-missing" in self.mut else [t.split("}}")[0] for t in text.split("{{")[1:]]
        return [{"key": self.page().split(".", 1)[1], "text": text, "dirty": self.draft is not None and self.draft != self.cur_text(), "pills": pills,
                 "variables": ["message", "thread", "instruction"], "versions": len(self.versions), "versionable": self.page() == "prompt.prompt", "editing": self.editing}]

    def rows_versions(self):
        return [{"version": v["version"], "current": v["current"], "text": v["text"]} for v in self.versions]

    def rows_sources(self):
        out = []
        for i, f in enumerate(self.folders):
            where = "this-iphone" if f["state"] == "upToDate" else "not-synced"
            words = "on this iPhone" if where == "this-iphone" else "Not synced yet"
            if "sources-names-mac" in self.mut and where == "not-synced":
                words = "from my Mac"
            out.append({"ax": P + "sources.account.a1.folder.%d" % i, "kind": "folder", "name": "F%d" % i, "enabled": f["on"], "where": where, "words": words,
                        "switch": True if "sources-switch-empty" in self.mut else (where == "this-iphone" or f["on"])})
        return out

    def store_row(self, raw=False):
        if self.store == "downloading":
            self.reads += 1
            self.received += 5
            if self.received >= 20:
                self.store = "ready"
        return {"state": self.store, "received": self.received}

    def rows_search(self):
        s = self.store_row()
        state = s["state"]
        if "line-own-click-only" in self.mut and not self.own_started and state != "notDownloaded":
            state = "notDownloaded"      # the line follows its own click only: a download another door started reads as not downloaded
        if "line-stuck-downloading" in self.mut and state == "ready":
            state = "downloading"
        row = {"ax": P + "search", "state": state, "ready": state == "ready", "indexed": 1240, "total": 3000, "words": "", "read": True,
               "goon": self.goon, "goon_asked": self.goon_asked}
        row["index_line"] = "" if "search-no-count" in self.mut else ("1,240 of 3,000 mails ready" if state == "ready" else "The index starts when the search model is ready.")
        if state == "downloading":
            row["received"] = s["received"]
        return [row]


    # -- unit LM1 S1: the iPhone's language model as the page and the row `lm` say it (20 bytes; each read of the row while it downloads adds 4)
    LM_TOTAL = 20

    def lm_controls(self):
        return {"notInstalled": ["download"], "downloading": ["pause", "cancel"], "paused": ["resume", "cancel"], "ready": ["remove"], "failed": ["retry"]}[self.lm]

    def lm_words(self):
        mb = lambda n: "%d MB" % n
        return {"notInstalled": "", "downloading": "Downloading %s of %s" % (mb(self.lm_got), mb(self.LM_TOTAL)), "paused": "Paused at %s of %s" % (mb(self.lm_got), mb(self.LM_TOTAL)),
                "ready": "Ready on this iPhone (%s). Nothing leaves it." % mb(self.LM_TOTAL),
                "failed": "The checksum of model.safetensors does not match (expected 0979f33d1bc5, got 1a2b3c4d5e6f). The file was deleted. Tap Try again."}[self.lm]

    def rows_lm(self):
        if self.lm == "downloading":
            self.lm_got = min(self.LM_TOTAL - (1 if "lm-never-ready" in self.mut else 0), self.lm_got + 4)
            if self.lm_got >= self.LM_TOTAL:
                self.lm = "failed" if self.lm_variant == "tampered" else "ready"
        value = {"notInstalled": "Download", "downloading": "%d %%" % (100 * self.lm_got // self.LM_TOTAL), "paused": "Paused", "ready": "Ready", "failed": "Failed"}[self.lm]
        if self.lm_apple and "lm-ready-model-only" not in self.mut:
            value = "Ready"
        apple_words = "Apple Intelligence writes reply drafts on this iPhone." if self.lm_apple else "This iPhone does not support Apple Intelligence, so the on-device model is not available here."
        return [{"ax": P + "lm", "state": self.lm, "value": value, "words": self.lm_words(), "controls": [P + "lm." + x for x in self.lm_controls()],
                 "owner_paused": self.lm_paused, "apple_ready": self.lm_apple, "apple_words": apple_words, "can_answer": self.lm_apple or self.lm == "ready", "received": self.lm_got if self.lm in ("downloading", "paused") else 0, "total": self.LM_TOTAL,
                 "more": [{"name": "Inkling 2 Mini", "value": "Coming soon", "control": False}]}]

    def measure_lm(self, ax):
        miss = {"ok": False, "error": "no measurement at %s: nothing on screen carries that id (0 accessibility elements walked)" % ax}
        at = {"ok": True, "frame": {"x": 16, "y": 150, "w": 370, "h": 49}}
        if ax == P + "agents.lm":
            return at if self.route == "agents" and not self.path and "lm-line-missing" not in self.mut else miss
        if self.page() != "lm":
            return miss
        name = ax[len(P + "lm."):]
        if name in ("title", "more.0") or (name == "words" and self.lm_words()) or name in self.lm_controls():
            return at
        if name in ("apple", "apple.words") and "lm-apple-card-missing" not in self.mut:
            return {"ok": True, "frame": {"x": 16, "y": 140, "w": 370, "h": 49}}
        if name == "facts.model":
            return {"ok": True, "frame": {"x": 16, "y": 260, "w": 370, "h": 46}}
        return miss

    def click_lm(self, p, ax):
        no = {"ok": False, "error": "no such control %s" % ax}
        if p == "agents.lm":
            if self.route != "agents" or self.path:
                return no
            if "lm-line-inert" not in self.mut:
                self.path.append("lm")
            return {"ok": True}
        if self.page() != "lm":
            return no
        act = p[len("lm."):]
        if act == "more.0":
            return {"ok": True} if "lm-more-pressable" in self.mut else no
        if act not in self.lm_controls():
            return no
        if "lm-%s-inert" % act in self.mut:
            return {"ok": True}
        if act in ("download", "retry"):
            self.lm, self.lm_paused = "downloading", False
            if act == "download":
                self.lm_got = 0
        elif act == "resume":
            self.lm, self.lm_paused = "downloading", False
            if "lm-resume-from-zero" in self.mut:
                self.lm_got = 0
        elif act == "pause":
            self.lm, self.lm_paused = "paused", True
        elif act in ("cancel", "remove"):
            self.lm, self.lm_got, self.lm_paused = "notInstalled", 0, False
        return {"ok": True}


class _H(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            try:
                req = json.loads(line.decode())
                rep = self.server.model.handle(req["verb"], req.get("args", []))
            except Exception as e:  # a model bug must show as a refused request
                rep = {"ok": False, "error": "model: %s" % e}
            self.wfile.write((json.dumps(rep) + "\n").encode())


class _S(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


class Stand(Ctl):
    """The control client with the folder checks the source cases may be told to break."""
    marks_dir = MARKS_DIR
    inject_stack = False
    inject_literal = False
    inject_device = False
    inject_oldrow = False
    inject_wordread = False
    inject_nokey = False
    inject_amber = False
    inject_owntop = False
    inject_semibold = False
    inject_ownrow = False
    inject_ownchev = False
    inject_entryswitch = False
    inject_pill = False
    inject_enginecard = False
    inject_promptold = False
    inject_searchpill = False
    inject_sourceswitch = False
    inject_oldgroup = False
    inject_nodoor = False
    inject_corrlines = False
    catalogue = None


def with_fake(model, fn, **flags):
    d = tempfile.mkdtemp(prefix="saifake")
    srv = _S(os.path.join(d, "whoosh.sock"), _H)
    srv.model = model
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    c = Stand(d)
    try:
        c.connect()
        for k, v in flags.items():
            setattr(c, k, v)
        return fn(c)
    finally:
        c.close()   # on every path: an open connection keeps its handler thread, and server_close() joins it for ever
        srv.shutdown()
        srv.server_close()
        for n in os.listdir(d):
            os.unlink(os.path.join(d, n))
        os.rmdir(d)


def stand_left(c):
    """The stand-in starts on the inbox: the welcome is not up."""
    return "iphone-inbox"


MUTANT_FLAGS = {"marks-missing": {"marks_dir": "/nonexistent-marks"}, "inner-stack": {"inject_stack": True}, "literal-text": {"inject_literal": True}, "false-device-line": {"inject_device": True}, "door-line-old-row": {"inject_oldrow": True}, "words-member-missing": {"inject_wordread": True}, "sentence-not-in-catalogue": {"inject_nokey": True}, "amber-words": {"inject_amber": True}, "own-top-links": {"inject_owntop": True}, "names-semibold": {"inject_semibold": True}, "own-row-height": {"inject_ownrow": True}, "own-chevron": {"inject_ownchev": True}, "entry-switch-on-line": {"inject_entryswitch": True}, "provider-pill": {"inject_pill": True}, "engine-inline-src": {"inject_enginecard": True}, "prompt-old-form": {"inject_promptold": True}, "search-pill-src": {"inject_searchpill": True}, "sources-switch-src": {"inject_sourceswitch": True}, "old-group-pieces": {"inject_oldgroup": True}, "rule-door-unset": {"inject_nodoor": True}, "corrections-lines-src": {"inject_corrlines": True}}
MUTANT_FILES = {   # the broken copy on the app, by mutant: the file of Sources/Features/SettingsAIPhone to break and how
    "door-decisions-inert": "the click of `iphone-settings.row.decisions` (SettingsAIPhoneDoors.open) returns false and opens nothing",
    "door-agents-inert": "the click of `iphone-settings.row.agents` (SettingsAIPhoneDoors.open) returns false and opens nothing",
    "door-replies-inert": "the click of `iphone-settings.row.replies` (SettingsAIPhoneDoors.open) returns false and opens nothing",
    "door-search-inert": "the click of `iphone-settings.row.search` (SettingsAIPhoneDoors.open) returns false and opens nothing",
    "engine-three": "SettingsAIPhoneEngine.swift: SAIEngine.allCases drops .thisPhone",
    "engine-not-saved": "SettingsAIPhoneActs.swift: choose() skips store.chooseEngine",
    "coming-soon-selectable": "SettingsAIPhoneEngine.swift: SAIEngine.thisPhone.saved returns .local",
    "route-same": "SettingsAIPhoneWords.swift: route(_:) returns one sentence for every engine",
    "decision-page-missing": "SettingsAIPhoneDecisions.swift: ForEach(store.pages) skips the Labels page",
    "entry-toggle-inert": "SettingsAIPhoneActs.swift: toggle() does nothing",
    "reorder-inert": "SettingsAIPhoneActs.swift: move() does nothing",
    "model-menu-not-saved": "SettingsAIPhoneActs.swift: setModel() skips store.setModel",
    "replies-use-inert": "SettingsAIPhoneActs.swift: setUse() does nothing",
    "pills-missing": "SettingsAIPhonePrompt.swift: SAIPills draws every word as plain text (no .variable piece)",
    "variable-inert": "SettingsAIPhoneActs.swift: place() does not set the draft",
    "save-no-version": "SettingsAIPhoneActs.swift: savePrompt() runs replies.run(.setRetrievalSetting) instead of replies.save (no saveReplyPromptVersion)",
    "restore-inert": "SettingsAIPhoneClicks.swift and SettingsAIPhonePrompt.swift: the version row skips store.restore",
    "sources-names-mac": "SettingsAIPhoneSources.swift: SAISourceWhere.notSynced words return 'from my Mac'",
    "false-device-line": "any Words or view file gets a line naming the Mac as a folder's place or as the writer of drafts",
    "search-no-count": "SettingsAIPhoneSearch.swift: indexLine always says indexWaits",
    "back-inert": "SettingsAIPhoneRegistration.swift: the way-out key's action is empty",
    "line-own-click-only": "SettingsAIPhoneSearch.swift: the line keeps the state its own Download click set and never reads MeaningLineModel.state",
    "line-stuck-downloading": "SettingsAIPhoneSearch.swift: the line reads the store once and ignores the changes it announces",
    "no-mark": "SettingsAIPhoneMissing.swift: line() returns nil",
    "mac-word": "SettingsAIPhoneMissing.swift: words() returns x.words (the Mac's 'not on this Mac' sentence) for meaning-missing",
    "surface-wrong": "the screen's surface word is not iphone-settings-ai after a door (any word but iphone-settings)",
    "words-member-missing": "SettingsAIPhoneWords.swift: hubTitle, hubValue or hubAttention removed (the Settings home rows read them)",
    "screen-blank": "the screen opens in the state but draws nothing: its title SettingsAIPhone* `.title` is not on screen (a push lost under another transition)",
    "route-claims-mac": "SettingsAIPhoneWords.swift: route(_:paired:) returns the waits-for-your-Mac sentence on the Decisions page whether or not a Mac is paired",
    "route-silent-paired": "SettingsAIPhoneWords.swift: route(_:paired:) returns the no-Mac sentence even when a Mac is paired (the Decisions page)",
    "page-route-claims-mac": "SettingsAIPhoneEntryRow.swift: the model entry's route line is the waits-for-your-Mac sentence whether or not a Mac is paired",
    "page-route-silent-paired": "SettingsAIPhoneEntryRow.swift: the model entry's route line is the no-Mac sentence even when a Mac is paired",
    "entry-switch-on-line": "SettingsAIPhoneEntryRow.swift: SAIEntryRow draws the switch (SAISwitch) or the question field on the line again, or the decision page says the route",
    "entry-block": "SettingsAIPhoneEntryRow.swift: an entry is the old block (about 95 high, no grip, no kind capsule at the right, no Off word when off)",
    "provider-pill": "SettingsAIPhoneAgents.swift: SAIProviderRow draws the grey capsule button (SAIPill) or a bare mark again, or the list draws the model menu or the Allowed sentence",
    "provider-capsule": "SettingsAIPhoneAgents.swift: Add a key is a capsule button on a taller line, or an agent's line wraps its model's name (two lines)",
    "engine-inline-src": "SettingsAIPhoneDecisions.swift: screen 56 draws the four engine choices again (SAIEngineCard) instead of the one line that opens them",
    "engine-inline": "SettingsAIPhoneEngine.swift: ENGINE is the four choices on screen 56 (no 57 point line; the choices drawn there)",
    "prompt-old-form": "SettingsAIPhonePrompt.swift: the title is the large one, the editor a white card of a fixed least height, the chips grey, or @ variable not in the keyboard's bar",
    "prompt-large": "SettingsAIPhonePrompt.swift: the prompt page's title is the 34 point large title again, or the card's measured box is its text's (no 14 round it)",
    "search-pill-src": "SettingsAIPhoneSearch.swift: the search model's act is a capsule button (SAIPill) again, or INDEX is not the drawn card with its title inside",
    "search-pill": "SettingsAIPhoneSearch.swift: the search model's act is a capsule button beside the words (the line is not the control), or the index line is not drawn",
    "sources-switch-src": "SettingsAIPhoneSources.swift: every folder draws a switch again (no state words at the right), or the lines keep the old dividers",
    "sources-switch-empty": "SettingsAIPhoneSources.swift: a folder that is not synced and off draws an empty switch, or a folder's line is not 57 high",
    "old-group-pieces": "any file of the part draws the Settings part's section title, note or divider again (SettingsPhoneSection, SettingsPhoneNote, SettingsPhoneDivider)",
    "corrections-lines-src": "SettingsAIPhoneCorrections.swift: the Corrections card stacks its count and its links on lines of their own again (no FlowLayout)",
    "corrections-lines": "SettingsAIPhoneCorrections.swift: Make a rule from these stands on its own line under the count, not in the count's sentence",
    "rule-door-unset": "SettingsAIPhoneRegistration.swift or SettingsAIPhoneActs.swift: the inbox's door InboxPhoneRuleDoor.open is not set, or its act adds no rule from the sender",
    "rule-no-draft": "SettingsAIPhoneActs.swift: ruleFromSender opens the Which tab page with no new rule from the sender (or not on the rule's page)",
    "groups-low": "SettingsAIPhoneKit.swift: SAIPage spaces its parts again (VStack spacing 8) or the small title takes its old 12 above: the first card stands about 12 lower",
    "amber-missing-unpaired": "SettingsAIPhoneMissing.swift: line(.decision) returns nil for the Mac engine when no Mac is paired",
    "amber-when-paired": "SettingsAIPhoneMissing.swift: line(.decision) returns the no-Mac line for the Mac engine even when a Mac is paired",
    "field-inert": "SettingsAIPhoneState.swift: openFinder() does nothing (or the registration omits the field key)",
    "sentence-not-in-catalogue": "any file of the folder passes a sentence to t( or Words.text( that is not a catalogue key with 14 languages",
    "make-rule-inert": "SettingsAIPhoneCorrections.swift: makeRule() does nothing (no rule added, no page opened)",
    "refit-inert": "SettingsAIPhoneCorrections.swift: refit() does nothing (no answer under the link)",
    "refit-mac-word": "SettingsAIPhoneCorrections.swift: phoneNote returns the Mac's sentence 'on this Mac'",
    "reset-keeps-state": "SettingsAIPhoneState.swift: fixtureReset() does nothing (or the registration does not observe the reset)",
    "amber-words": "any Text( in the folder takes foregroundStyle(WhooshPalette.warning)",
    "own-top-links": "SettingsAIPhoneKit.swift: SAIPage draws its own top links, or the registration drops PhoneTitles.add",
    "engine-line-claims-sync": "SettingsAIPhoneEngine.swift: the My Mac line says the sync state with no paired Mac",
    "engine-line-silent-paired": "SettingsAIPhoneEngine.swift: the My Mac line says no Mac is paired even when one is",
    "corrections-top": "SettingsAIPhoneDecisions.swift: SAICorrectionsBlock() back at the top, under ENGINE (drawing 56 puts it last)",
    "names-semibold": "SettingsAIPhoneAgents.swift or SettingsAIPhoneEntryRow.swift: a name Text takes emphasized: true again",
    "own-row-height": "a row takes .frame(minHeight: SettingsPhoneMetrics.row) again",
    "own-chevron": "SettingsAIPhoneKit.swift: SAIRow draws its own chevron.right or value Text again",
    "door-line-old-row": "SettingsAIPhoneRegistration.swift: the door line goes back through `iphone-settings.row.ai`",
    "marks-missing": "the Mac's Marks/openai.svg removed (or SAIProviderRow draws a letter)",
    "inner-stack": "any file of the part opens a NavigationStack(",
    "literal-text": "any view types a user-facing word in a Text(\"...\")",
    "lm-line-missing": "SettingsAIPhoneAgents.swift: the provider card draws no SAIPhoneModelLine (or not first)",
    "lm-line-inert": "SAIPhoneModelClicks.swift: open() does not push the page `lm`",
    "lm-download-inert": "PhoneLanguageModel.swift: download() returns false and starts nothing",
    "lm-pause-inert": "PhoneLanguageModel.swift: pause() does nothing",
    "lm-resume-from-zero": "ModelInstaller.swift or PhoneLanguageModel.swift: Resume deletes the parts and starts over at 0 bytes",
    "lm-cancel-inert": "PhoneLanguageModel.swift: cancel() does nothing",
    "lm-never-ready": "PhoneLanguageModel.swift: the state stops at downloading (onChange not followed)",
    "lm-remove-inert": "PhoneLanguageModel.swift: remove() does nothing (the files stay)",
    "lm-retry-inert": "PhoneLanguageModel.swift: retry() does nothing after a failure",
    "lm-more-pressable": "SettingsAIPhoneModelPage.swift: 'Inkling 2 Mini' is a control (a click is taken)",
    "lm-apple-card-missing": "SettingsAIPhoneModelPage.swift: the Apple Intelligence card is not drawn above the model's card, or its line says nothing",
    "lm-ready-model-only": "SAIPhoneModelWords.swift: the line says Ready only when the downloaded model is ready (Apple Intelligence ready reads Download)",
}


def selftest():
    global WAIT_S, DL_WAIT_S
    Stand.catalogue = {k: {"localizations": {l: {"stringUnit": {"value": "x"}} for l in CATALOGUE_LANGS}} for k in _literals()}   # the stand-in's catalogue holds every sentence: the real one is read on the app's tree
    WAIT_S, DL_WAIT_S = 0.6, 3.0     # the stand-in answers at once: a step that does not come is red soon
    bad = 0
    base = []
    for modes in ({"src", "main"}, {"relaunch"}):      # a run is one launch: the relaunch cases start from a fresh model
        base += with_fake(Model(set()), lambda c, m=modes: run_cases(c, m, stand_left))
    for cid, v, d in base:
        if v != "PASS":
            bad += 1
            print("  BASE %s %s: %s" % (v, cid, d))
    print("base model: %d checks, %d not green" % (len(base), sum(1 for r in base if r[1] != "PASS")))
    # a welcome that stays: every driven case says NOT JUDGED with the remedy
    held = with_fake(Model(set()), lambda c: run_cases(c, {"main"}, lambda cc: WELCOME))
    ok_held = all(v == "NOT JUDGED" and "RIG_LEAVE_WELCOME" in d for _c, v, d in held) and bool(held)
    bad += 0 if ok_held else 1
    print("welcome stays: %d driven cases, every one NOT JUDGED with the remedy: %s" % (len(held), "yes" if ok_held else "NO"))
    print("| mutant | broken copy of the app | case | seen red |")
    print("|---|---|---|---|")
    seen = set()
    for cid, mut, words, mode, _fn in CASES:
        if (cid, mut) in seen:
            continue
        seen.add((cid, mut))
        flags = MUTANT_FLAGS.get(mut, {})
        res = with_fake(Model({mut}), lambda c: run_cases(c, {mode}, stand_left), **flags)
        red = [r[0] for r in res if r[1] == "FAIL"]
        ok = cid in red
        bad += 0 if ok else 1
        print("| %s | %s | %s | %s |" % (mut, MUTANT_FILES.get(mut, words), cid, "RED on this case" if ok else "NOT RED (red: %s)" % red))
    print("selftest: %s" % ("every case seen red on its mutant" if not bad else "%d problem(s)" % bad))
    print("%d checks, %d failed, 0 not judged" % (len(base) + len(seen), bad))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    modes = {"src", "relaunch"} if "--relaunch" in argv else {"src", "main"}
    try:
        from lib.phonestart import leave_welcome
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.stderr.write("not driven: %s\n" % e)
        res = [(cid, "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)") for cid, _m, _w, mode, _f in CASES if mode in modes and mode != "src"]
        res += run_cases(None, {"src"})
        return report(res)
    return report(run_cases(c, modes, leave_welcome))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
