#!/usr/bin/env python3
"""Labels (iPhone), screens 44 to 48 of the accepted design: the list with Edit and its drag, a label's three steps with their counts, the entry
rules with a field menu and a condition menu on every line, the AI sorting with its trust level, Preview, Save and Re-run.

Test rows IP-labels-1 to IP-labels-4 (docs/TEST-PLAN.md, "iPhone build of 18 Nov 2026"); ids of this part start with `IP-labels-` (docs/IPHONE-CONTRACT.md section 8).
Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR) through journeys/lib/ctl.py, inside scripts/iphone-rig.sh. Expected values come from
docs/design/fixtures/mac-main-sample.json (the labels, the mails) and from the Mac's own words (Sources/Features/LabelsContactsMac), never from a built screen.
The ids the screen registers are in Sources/Features/LabelsPhone (LabelsContactsPhoneFeature.swift, LabelsPhoneChainClicks.swift, LabelsContactsPhoneProbe.swift).

Run in the rig:  WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/labelsphone-check.py
Self-test:       python3 checks/labelsphone-check.py --selftest     the cases against a stand-in phone written from the acceptance (no app), each case red on its mutant
Last line:       'N checks, F failed, U not judged' (exit 1 when F or U is above 0: a check that could not run is not green).

Words that must be read on each picture, and words that must be absent: docs/lanes/labels.md, "Words for the lead's picture check".
The surface word is `iphone-labels-contacts` until the root renames its built-in route (PhoneRoutes.swift); every id below is built from the one constant S.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.fixture import FX, FLOW_EXAMPLE                                     # noqa: E402

S = "iphone-labels-contacts"
WELCOME = "iphone-welcome-accounts"
SRC = os.path.join(ROOT, "Sources", "Features", "LabelsPhone")
DESIGN = os.path.join(ROOT, "docs", "DESIGN.md")
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"
EDIT_NOTE = "Rules are edited on the Mac."
CEILING_S = 6.0                         # a step waits for the word it wants up to this, never for two equal reads
MODE_ALL = "all"
CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
CATALOGUE_OVERRIDE = [None]              # the self-test's own catalogue (key -> number of languages); a real run reads the app's string catalogue
ANSWER_OVERRIDE = [None]                 # the self-test's own answer of the owner (Q3); a real run reads docs/DESIGN.md

# ---- MUTANTS (a check is green only after it has been seen red on its mutant; the self-test makes each one and names the case that goes red)
# MUT drag-writes-nothing        | IP-labels-1.drag            | the stand-in's drop lands nowhere: Atelier Mérel keeps its place
# MUT box-head-75                | IP-labels-7.box-head       | the head card is 75 tall, not the board's 72
# MUT box-steps-78               | IP-labels-7.box-steps      | the step cards stand 78 apart, not the board's 74
# MUT box-rulings-60             | IP-labels-7.box-rulings    | the ruling lines stand 60.5 apart, not the ledger's 57
# MUT box-page-old                | IP-labels-7.box-page       | the head card is 71.5 and the gaps 11, as on the build of 21 Nov
# MUT box-rule-old               | IP-labels-7.box-rule-line  | the value chip ends at 307.5, the minus at 348 and Add a rule stands 47.5 under
# MUT note-plain                 | IP-labels-7.note-bold      | the dashed note names no bold part
# MUT box-caption-old             | IP-labels-7.box-rule-line  | the first rule line stands 29.5 under the chain's caption
# MUT box-steps-65               | IP-labels-7.box-steps      | the step cards are 65.7 tall (pitch 75.7), as on the build of 21 Nov
# MUT sheet-unfocused            | IP-labels-7.sheet-focus    | the Rule sheet's value field holds no focus when the sheet stands
# MUT box-rule-scaled             | IP-labels-7.box-rule-line  | the value chip reads 0.42 of its width (a frame read mid-dismissal)
# MUT sheet-never-opens          | IP-labels-2.preview-save   | Add a rule opens no Rule sheet, so its chips cannot be clicked
# MUT box-home-high              | IP-labels-7.box-home       | the home's second card stands 14 high, as the build of 23 Nov drew it
# MUT box-dropped-on-return      | IP-labels-7.box-after-return | the page come back to serves no box (top_box null), as device session s104 read build 08a0f17ac
# MUT rest stand-in box-dropped-on-return | IP-labels-7.box-after-return, box-home FAIL: no box for a page at rest | rule B1: a page at rest with no box is judged, never late
# MUT box-chips-52               | IP-labels-7.box-chips      | the Rule sheet's chip rows stand 52 apart, not the board's 42
# MUT handles-edit-only         | IP-labels-1.edit-handles    | the handles show only in Edit, not at rest
# MUT drag-edit-only             | IP-labels-1.drag            | a drag on a handle works only in Edit, not at rest
# MUT tabs-no-handle             | IP-labels-1.edit-handles    | the tabs have no handle, the Mac's list drags every row
# MUT accents-lost               | IP-labels-1.list            | the list serves "Atelier M?rel"
# MUT step-count-missing         | IP-labels-1.steps           | the AI step has no count
# MUT one-menu-per-row           | IP-labels-2.rule-line       | a rule line has one menu, not a field and a condition
# MUT sheet-fields-short         | IP-labels-2.rule-sheet      | the sheet leaves out a field the rule model takes
# MUT first-remove-hidden        | IP-labels-2.rule-line       | the first line has no remove control
# MUT count-stays                | IP-labels-2.count           | the count does not follow the typed value
# MUT preview-unlike-save        | IP-labels-2.preview-save    | the preview names one more joiner than Save then files
# MUT failed-answer-is-no        | IP-labels-3.failed-not-no   | a failed answer is shown as a No
# MUT refusal-without-numbers    | IP-labels-3.refusal         | the AI card says nothing of judged, best and the bar
# MUT trust-line-wrong           | IP-labels-3.trust           | the page shows a level other than the ledger's MODEL_TRUST_LABEL
# MUT edit-note-shown            | IP-labels-4.edit-on-mac-line  | the line "Rules are edited on the Mac." shows after a "drop" answer
# MUT edit-note-missing          | IP-labels-4.edit-on-mac-line  | the line is absent after a "keep" answer
# MUT control-dead               | IP-labels-5.controls        | a pin does nothing
# MUT id-renamed                 | IP-labels-src.ids           | a drawn control's id is changed in a copy of the source
# MUT literal-word               | IP-labels-src.no-literal-text | a view draws a typed word
# MUT second-stack               | IP-labels-src.one-stack     | a page opens a NavigationStack
# MUT second-back                | IP-labels-src.keys-once     | the list draws a Back the frame also draws
# MUT slider-drawn                | IP-labels-src.no-slider     | a Slider or a per-mail score read is added while the contracts have none
# MUT typed-device               | IP-labels-src.no-typed-device | a page types "your Mac" or "This iPhone"
# MUT device-size                | IP-labels-src.no-size       | the list reads UIScreen.main
# MUT door-gone                  | IP-labels-src.rest-facts    | the part registers no no-op door `test.settle`
# MUT page-unmarked              | IP-labels-src.rest-facts    | a label's page counts no drawn copy
# MUT copy-never-leaves          | IP-labels-src.rest-facts    | a copy that disappeared is still counted
# MUT rest-on-a-timer            | IP-labels-src.rest-facts    | a copy is counted after a timer, not at its appear
# MUT box-dropped-at-leave       | IP-labels-src.rest-facts    | a copy that leaves drops its box and gets nothing back when it comes back (the app of 08a0f17ac)
# MUT left-only-from-binding     | IP-labels-src.rest-facts    | the sheet's last copy gone does not say it left (only SwiftUI's nil does, never sent after Done)
# MUT rest stand-in r2-values+sheet-left-unsaid | IP-labels-7.box-rule-line FAIL: the sheet gone, its row never says it left (rule C7.3; not judged: late until 0efd41d7d) | device run 1 of 8d95521bb, run 3 of 9f94f84b2
# MUT sheet-left-unsaid          | IP-labels-7.box-rule-line   | Done closes the Rule sheet, its copy goes, the row never says it left (9f94f84b2 run 3)
# MUT left-unsaid-at-close       | IP-labels-src.sheet-left-fact | a close that comes after the sheet's last copy went says nothing left
# MUT rest stand-in r2-values+stuck-under-sheet+drive-d4f102efc | IP-labels-7.box-rulings not judged: late, FALSE one copy on top | the drive before round 2 left under the open sheet
# MUT rest stand-in off-place    | each place case not judged: late, FALSE page placed | device run 1 of 8d95521bb: [-201, -437, 402, 874] against [0, 62, 402, 778]
# MUT rest stand-in slow         | every driven case ok        | the page moves 499 up (a rule line 201 left) for two reads after each act, then rests right
# MUT rest stand-in rests-wrong  | IP-labels-7.box-page, box-rule-line, box-home FAIL | it rests where the device read it moving
# MUT rest stand-in never-rests  | each place case not judged: late | the page swings on every read
# MUT rest stand-in busy-still   | each place case not judged: late | the boxes stand still, the app is never idle
# MUT rest stand-in two-copies   | each place case not judged: late | a second copy of the page (or the sheet) stays drawn


def trust_level():
    """The ledger's level, from the generated constant (Sources/CoreBridge/Generated/Constants.swift), never typed here."""
    text = open(os.path.join(ROOT, "Sources", "CoreBridge", "Generated", "Constants.swift"), encoding="utf-8").read()
    return int(round(float(re.search(r"MODEL_TRUST_LABEL: Double = ([0-9.]+)", text).group(1)) * 100))


def slug(name):
    return "L" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def flat_labels():
    """The fixture's labels in tree order: (id, name, parent id, depth, pinned)."""
    out = []

    def walk(nodes, parent, depth):
        for n in nodes:
            out.append((slug(n["name"]), n["name"], parent, depth, bool(n.get("pinned"))))
            walk(n.get("children", []), slug(n["name"]), depth + 1)
    walk(FX["labels"], None, 1)
    return out


OWNER = flat_labels()


def fixture_colours():
    """The labels' own colours as the fixture gives them (the Mac's `colour` field): name -> "#RRGGBB"; a label with none is absent."""
    out = {}

    def walk(nodes):
        for n in nodes:
            if n.get("colour"):
                out[n["name"]] = n["colour"]
            walk(n.get("children", []))
    walk(FX["labels"])
    return out


COLOURS = fixture_colours()


def rule_kinds():
    """The fields the Mac's rule model takes, in its order, read from its source (LabelDraft.swift `enum RuleKind`): never typed here."""
    text = open(os.path.join(ROOT, "Sources", "Features", "LabelsContactsMac", "LabelDraft.swift"), encoding="utf-8").read()
    m = re.search(r"enum RuleKind: String.*?case ([a-zA-Z, ]+)\n", text, re.S)
    return [w.strip() for w in m.group(1).split(",")]


RULE_KINDS = rule_kinds()
BUILTIN = [("needs-reply", "Needs Reply"), ("updates", "Updates"), ("promotions", "Promotions"), ("social", "Social")]
MAILS = [{"id": m["id"], "from": m["from"].lower(), "subject": m["subject"].lower()} for m in FX["messages"]] + \
        [{"id": r["id"], "from": r["from"].lower(), "subject": r["subject"].lower()} for r in FLOW_EXAMPLE]
DOMAIN = "linea-supply-example.com"
N_DOMAIN = len([m for m in MAILS if m["from"].endswith("@" + DOMAIN)])      # "these rules pick N mails" with N from the fixture
SIBLINGS = [n for n in OWNER if n[2] == slug("Clients")]                    # Nordlicht, Atelier Mérel, LHG, Provanta in the fixture's order
MOVER = "Atelier Mérel"


class Refused(Exception):
    """An action the app refused, or a control that is not drawn."""


class NotJudged(Exception):
    """A read the check could not make: the case is not judged, never passed."""


class AtRestFail(Exception):
    """A page at rest that serves a wrong fact (unit C7, rule B1: no box for a page that stands): the case FAILS with the facts read."""


class Clock:
    @staticmethod
    def now():
        return time.time()

    @staticmethod
    def sleep(d):
        time.sleep(d)


class Phone:
    """The real app over the control socket: the same calls the stand-in answers."""
    def __init__(self, ctl):
        self.ctl = ctl

    def click(self, ax):
        from lib.ctl import Unreadable
        try:
            self.ctl.click(ax)
        except Unreadable as e:
            raise Refused("%s: %s" % (ax, e))

    def type(self, text):
        self.ctl.type(text)                          # the verb answers ok even when nothing takes the text: a case reads the effect

    def rows(self, ax):
        return self.ctl.rows(ax)

    def uistate(self):
        return self.ctl.uistate()

    def measure(self, ax):
        return self.ctl.measure(ax)["frame"]                  # the view's drawn box {x, y, w, h}, published by its `whooshAx`

    def phases(self):
        """The socket's own phases of the last event (InteractionProbe, `measure mac-main.interaction.phases`): where the main thread's time went."""
        return self.ctl.measure(PHASES).get("phases") or {}

    def core(self, path):
        return self.ctl.core(path)

    def fixture(self, *args):
        self.ctl.send("fixture", *args)


def until(clock, pred, secs=CEILING_S, step=0.1):
    """The value of pred() the first time it is truthy, within secs; else its last value. A step waits for the word it wants, never for two equal reads."""
    end, v = clock.now() + secs, None
    while True:
        v = pred()
        if v:
            return v
        if clock.now() >= end:
            return v
        clock.sleep(step)


class Drive:
    def __init__(self, phone, clock):
        self.p, self.clock = phone, clock

    def click(self, ax):
        self.p.click(ax)

    def type_then_click(self, text, ax):
        self.p.type(text)
        self.p.click(ax)

    def row(self, ax):
        r = self.p.rows(ax)
        if not r:
            raise Refused("no row for %s" % ax)
        return r[0]

    def wait_row(self, ax, pred, secs=CEILING_S):
        """The first row of the region whose value satisfies pred, waited for up to the ceiling; the last row read when none does."""
        last = {}

        def look():
            nonlocal last
            r = self.p.rows(ax)
            last = r[0] if r else {}
            return last if r and pred(r[0]) else None
        got = until(self.clock, look, secs)
        return got if got else last

    def page(self):
        return self.row(S + ".page")["kind"]

    def label_rows(self):
        return self.p.rows(S + ".labels")

    def label_id(self, name):
        for r in self.label_rows():
            if r["name"] == name:
                return r["id"]
        raise Refused("no label named %r in %s.labels" % (name, S))

    def to_list(self):
        """From the inbox through the door the screen registers (Mailboxes, then Labels); a screen already on the labels list stays."""
        if self.p.uistate().get("overlay") != S:
            self.click("iphone-inbox.back")
            self.click("iphone-mailboxes.labels")
        until(self.clock, lambda: self.p.uistate().get("overlay") == S and self.p.rows(S + ".page"))
        for _ in range(6):                                  # a pushed page is left through the way out until the list shows
            if self.page() == "list":
                break
            self.click(S + ".key.way-out")
        if self.page() != "list":
            raise NotJudged("the labels list did not show: the screen on top is %r" % self.page())
        return self

    def open_label(self, name):
        lid = self.to_list().label_id(name)
        self.click(S + ".list.label." + lid)
        if not until(self.clock, lambda: self.page() == "label" and self.p.rows(S + ".label")):
            raise Refused("the page of %s did not open" % name)
        return lid

    def step(self, key):
        self.click(S + ".step." + key)
        if not until(self.clock, lambda: self.page() == key):
            raise Refused("step %s did not open its page" % key)

    def leave(self):
        """Back to the list, dropping the draft (the way out is the frame's key). An open Rule sheet is closed by its own Done first and its copy waited
        for until it has gone (round 2, 8d95521bb: sheet-focus left the sheet open; the way out pressed under it moved the path but the drawn stack kept
        Tenders' page, so box-rulings found its page drawn in 0 copies). A person cannot press the way out under the sheet."""
        if LEAVE_CLOSES_SHEET[0]:
            sh = self.row(S + ".rulesheet")
            if sh.get("open") and sh.get("rule"):
                self.click(sh["rule"] + ".sheet.done")
                until(self.clock, lambda: not (self.row(S + ".page").get("copies") or {}).get("sheet"))
        for _ in range(6):
            if self.page() == "list":
                return
            self.click(S + ".key.way-out")


# ---------------------------------------------------------------------------------------------- the driven cases
def c_list(d):
    d.to_list()
    rows = d.label_rows()
    names = [r["name"] for r in rows]
    owner_want = [(n[1], n[3]) for n in OWNER]
    got = [(r["name"], r["depth"]) for r in rows if r.get("section") == "yours"]
    tabs = [r["name"] for r in rows if r.get("section") == "tabs"]
    accents = MOVER in names and not any("?" in n for n in names)
    eng = d.row(S + ".list").get("engine", "")
    engine_ok = eng.startswith("Sorted by ") and "Mac" not in eng and "iPhone" not in eng and eng == "Sorted by " + ENGINE_WORD.get(d.row(S + ".list").get("who_state"), "?")
    return got == owner_want and set(n for _, n in BUILTIN) <= set(tabs) and accents and engine_ok, \
        "Yours: %d of %d labels in tree order with their depth; Tabs: %s; %r read %s; the engine tag reads %r" % (
            len([1 for a, b in zip(got, owner_want) if a == b]), len(owner_want), tabs, MOVER, "with its accent" if accents else "WITHOUT it: %s" % names, eng)


# who sorts now (the quick start's own word, `WelcomeSorting`: mac, jev, rulesOnly) -> the word the engine tag ends with: the AI settings' engine names
# (Laya is the Mac's model, Jev its own, Rules the rules alone). A phone that works alone with rules only reads "Rules", never "Laya".
ENGINE_WORD = {"mac": "Laya", "jev": "Jev", "rulesOnly": "Rules"}


def c_parent(d):
    """A back link names the page it returns to: a label's page returns to the list ("Labels"), a step page to the label's page, named by the label."""
    name = "Suppliers"
    d.open_label(name)
    on_label = d.row(S + ".page").get("parent_title")
    d.step("entry")
    on_step = d.row(S + ".page").get("parent_title")
    return on_label == "Labels" and on_step == name, "on the label's page the top line returns to %r; on its entry rules page it returns to %r (want 'Labels' and %r)" % (on_label, on_step, name)


def c_engine(d):
    d.to_list()
    row = d.row(S + ".list")
    who, eng = row.get("who_state"), row.get("engine", "")
    if who not in ENGINE_WORD:
        raise NotJudged("the list serves no who_state (%r): the engine in force is not readable" % (who,))
    return eng == "Sorted by " + ENGINE_WORD[who], "who sorts now reads %r; the engine tag reads %r (want %r)" % (who, eng, "Sorted by " + ENGINE_WORD[who])


def c_marks(d):
    """A label with a colour of its own shows that colour as a dot; a label with none, and a built-in category, show the tag. The colours are the fixture's."""
    d.to_list()
    rows = d.label_rows()
    bad = []
    for r in rows:
        want_colour = COLOURS.get(r["name"]) if r.get("section") == "yours" else None
        want_mark = "dot" if want_colour else "tag"
        if r.get("mark") != want_mark or (r.get("section") == "yours" and (r.get("colour") or None) != want_colour):
            bad.append("%s: mark %r colour %r (want %s %r)" % (r["name"], r.get("mark"), r.get("colour"), want_mark, want_colour))
    dots = [r["name"] for r in rows if r.get("mark") == "dot"]
    return not bad and sorted(dots) == sorted(COLOURS), "%d labels read; dots on %s (the fixture's coloured labels: %s)%s" % (
        len(rows), sorted(dots), sorted(COLOURS), "; wrong: " + "; ".join(bad[:4]) if bad else "")


def c_handles(d):
    """The drawing's frame 44 draws the handle on every line you own at rest; Edit keeps only its word (Done) and drops a lift in flight. A built-in
    label has none."""
    d.to_list()
    at_rest = d.label_rows()
    off = not d.row(S + ".list")["editing"]
    rest_owner = all(r["handle"] for r in at_rest if r["section"] == "yours")
    rest_built = all(r["handle"] for r in at_rest if r["section"] == "tabs")        # the Mac's list drags every row it lists, the tabs too (LabelsSidebar.swift:101)
    d.click(S + ".key.tools.0")
    on = d.wait_row(S + ".list", lambda r: r["editing"])
    rows = d.label_rows()
    owner = all(r["handle"] for r in rows if r["section"] == "yours")
    built = all(r["handle"] for r in rows if r["section"] == "tabs")
    d.click(S + ".key.tools.0")
    return off and on["editing"] and rest_owner and rest_built and owner and built, \
        "at rest: a handle on each of %d labels you own (%s) and on the tabs (%s); Edit on: the same (%s, %s)" % (
            len([1 for r in rows if r["section"] == "yours"]), rest_owner, rest_built, owner, built)


def sibling_order(d):
    keep = [n[1] for n in SIBLINGS]
    return [r["name"] for r in d.label_rows() if r["name"] in keep]


def c_drag(d):
    d.to_list()                                            # a drag at rest: Edit is not turned on
    before = sibling_order(d)
    mover, above = d.label_id(MOVER), d.label_id(before[before.index(MOVER) - 1])
    d.click(S + ".list.handle." + mover)
    d.click(S + ".list.label." + above + ".drop-before")
    after = until(d.clock, lambda: (lambda s: s if s != before else None)(sibling_order(d)))
    want = list(before)
    i = want.index(MOVER)
    want[i - 1], want[i] = want[i], want[i - 1]
    return after == want, "%s one up among its siblings: %s -> %s (want %s)" % (MOVER, before, after, want)


def as_json(raw):
    """A core read as the socket serves it: the real control socket hands back the parsed value (a dict, a bool), the stand-in a JSON string."""
    return json.loads(raw) if isinstance(raw, (str, bytes, bytearray)) else raw


def expected_counts(d, lid):
    """The three steps' words from the core's own figures (LabelFlowModel.swift: entryCountText, aiCountText, exitCountText)."""
    c = as_json(d.p.core("label/%s/flow/counts" % lid))
    ai_on = as_json(d.p.core("label/%s/flow/ai_enabled" % lid))
    entry = "picks %d" % c["caught_by_entry"]
    waiting = c.get("waiting_for_ai", 0) if ai_on and c["caught_by_entry"] > c["sorted_by_ai"] else 0
    ai = ("%d accepted · %d waiting for the AI" % (c["sorted_by_ai"], waiting)) if waiting else "%d accepted" % c["sorted_by_ai"]
    ex = "keeps %d of %d" % (c["kept_by_exit"], c["sorted_by_ai"] if ai_on else c["caught_by_entry"])
    return entry, ai, ex


def c_steps(d):
    lid = d.open_label("Suppliers")
    d.wait_row(S + ".steps", lambda r: r.get("step") == "entry")
    steps = d.p.rows(S + ".steps")
    titles = [r["title"] for r in steps]
    got = [r["count"] for r in steps]
    want = list(expected_counts(d, lid))
    # a count may carry " · N after Save" while the draft is changed; here the draft is clean, so the count is the whole line
    return titles == ["Entry rules", "AI sorting", "Exit filter"] and got == want and all(got), \
        "three steps %s each with its count %s (want %s from label/%s/flow/counts)" % (titles, got, want, lid)


def tenders_entry(d):
    """Tenders holds no rule: its entry page, the AI card off so the label is filed by its rules alone (Save and Re-run are then exact)."""
    d.open_label("Tenders")
    d.click(S + ".step.ai.switch")
    d.step("entry")


def add_rule_sheet(d):
    """Add a rule and wait for the Rule sheet to stand on the new line: the sheet's own doors (`kind.*`, `op.*`, `value`, `sheet.done`) exist only while it is open on that rule,
    so a click on one right after Add a rule can find nothing (IP-labels-2.preview-save of the 22 Nov run). Returns the line's id base."""
    d.click(S + ".chain.entry.rule.add")
    sh = d.wait_row(S + ".rulesheet", lambda r: r.get("open"))
    if not sh.get("open"):
        raise Refused("Add a rule did not open the Rule sheet: sheet row %s" % (sh,))
    return sh["rule"]


def sheet_left(d):
    """After a close: wait for the sheet's own fact that it has finished leaving (the row's `left`), then the page is the page's; the ceiling ends the wait, the box case judges what it reads."""
    until(d.clock, lambda: d.row(S + ".rulesheet").get("left"))


# ---- AT REST (labels r3, 24 Nov): the six device runs of 23 and 24 Nov read the same build red, then green; each red fits a page read while it still
# moved (_captures/labelsphone/dossier-labels-r3.md). Every case that measures a place now judges the page AT REST: the app idle (the part's no-op door
# `test.settle`, then the socket's own phases of that event: its wait before dispatch and its queued work after it within REST_IDLE_MS, the Duo settle's
# own bar), the page's own served facts (the page on top stands in ONE drawn copy, the sheet stands or has left as the case needs), and two reads in a
# row that agree. At rest and wrong: FAIL. Never at rest within REST_MAX_S: "not judged: late". The bound ends the wait only; it judges nothing.
REST_DOOR = S + ".test.settle"
PHASES = "mac-main.interaction.phases"
REST_IDLE_MS = 5.0          # the Duo settle's own bar (checks/duopanes-check.py SETTLE_IDLE_MS)
REST_MAX_S = 15.0           # LATE's bound only (the Duo's FOCUS_MAX_S)
REST_STEP_S = 0.05
REST_SAME_PT = 0.05         # two reads agree when every figure lies within this
PLACED_ASKED = [True]       # ruling L1 (round 3): the page on top must stand in its place (the self-test also runs the rest of f1a622aca, False)
FRAME_ROW = "iphone-frame.state"   # the frame's own row: the window's safe box (`safe_*`) and the keyboard's (`keyboard_y`, `keyboard_h`)
PLACED_PT = 1.0
LEAVE_CLOSES_SHEET = [True]  # the drive closes an open Rule sheet before it leaves (the self-test also runs the drive of d4f102efc, False)


def same_read(a, b):
    """Two reads of boxes or tops agree: the same shape, every number within REST_SAME_PT."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same_read(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same_read(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < REST_SAME_PT
    return a == b


def app_idle(d):
    """One no-op through the part's door and its phases: (idle, the phases read). A build with no door serves no rest sign: the case is not judged."""
    try:
        d.p.click(REST_DOOR)
    except Refused as e:
        raise NotJudged("the app serves no rest sign: the no-op door %s is not there (%s)" % (REST_DOOR, e))
    try:
        ph = d.p.phases()
    except Exception as e:                       # a phases read that failed: not idle on this pass
        return False, {"error": str(e)[:80]}
    return float(ph.get("arrival.queue") or 0) <= REST_IDLE_MS and float(ph.get("update.queue") or 0) <= REST_IDLE_MS, \
        {k: ph.get(k) for k in ("arrival.queue", "update.queue")}


def resting_box(fr):
    """The box a page of this part has when it stands, from the frame's own row (never typed here): the window's safe box, its bottom raised to the
    keyboard's top while the keyboard is up (device run 1 of 8d95521bb: [0, 62, 402, 778] at rest, [0, 62, 402, 484] under the Rule sheet's keyboard)."""
    x, y, w, h = (float(fr[k]) for k in ("safe_x", "safe_y", "safe_w", "safe_h"))
    if float(fr.get("keyboard_h") or 0) > 0 and y < float(fr.get("keyboard_y") or 0) < y + h:
        h = float(fr["keyboard_y"]) - y
    return [x, y, w, h]


def page_facts(kind, sheet):
    """The page's own rest facts, as the `page` row serves them (LabelsPhoneRest.swift): the page on top is `kind` and stands in one copy; `sheet` is
    "open" (the Rule sheet stands in one copy), "gone" (no copy of it is drawn and the sheet row says it has left) or None (not asked).
    Returns (all true, the words, each condition by name with its value, the faults: a condition name -> the app's fault when it is false at rest).
    Unit C7, rule B1: a page at rest whose row serves no box is a FAIL (at_rest), not a wait: the box is a fact of the page that stands.
    Rule C7.3: likewise the Rule sheet gone (no copy drawn) while its row does not say it left: a FAIL with those facts."""
    def facts(d):
        pg = d.row(S + ".page")
        if "top_copies" not in pg:
            raise NotJudged("the app serves no rest sign: the page row has no top_copies (a build before labels r3)")
        copies = pg.get("copies") or {}
        conds = {"page is %s" % kind: pg.get("kind") == kind, "one copy on top": pg.get("top_copies") == 1}
        rest_box, faults = None, {}
        if PLACED_ASKED[0]:
            frs = d.p.rows(FRAME_ROW)
            if not frs or "safe_y" not in frs[0]:
                raise NotJudged("the app serves no resting box: %s has no safe_* (the frame's row)" % FRAME_ROW)
            rest_box = resting_box(frs[0])
            box = pg.get("top_box")
            conds["page placed"] = isinstance(box, list) and len(box) == 4 and all(abs(float(a) - b) <= PLACED_PT for a, b in zip(box, rest_box))
            if box is None:
                faults["page placed"] = "the app serves no box for a page at rest"
        if sheet == "open":
            sh = d.row(S + ".rulesheet")
            conds["sheet drawn in one copy"] = copies.get("sheet") == 1
            conds["sheet open"] = bool(sh.get("open"))
        if sheet == "gone":
            sh = d.row(S + ".rulesheet")
            conds["no sheet copy drawn"] = not copies.get("sheet")
            conds["sheet row says left"] = bool(sh.get("left"))
            if conds["no sheet copy drawn"] and not conds["sheet row says left"]:      # rule C7.3: gone, and the app never says so
                faults["sheet row says left"] = "the Rule sheet is gone (no copy of it drawn) and its row never says it left"
        words = "page %s, top %s, %s copies on top, copies %s, page box %s, resting box %s (%s safe_* less the keyboard)" % (
            pg.get("kind"), pg.get("top_key"), pg.get("top_copies"), copies, pg.get("top_box"), rest_box, FRAME_ROW)
        return all(conds.values()), words, conds, faults
    return facts


def at_rest(d, read, facts):
    """The value of read() once the page is at rest: the app idle and the page's facts right on two passes in a row, and read() the same on both.
    Returns (value, words saying how it came to rest). Never at rest within REST_MAX_S: NotJudged "not judged: late", with the last pass's signs."""
    t0, prev, last, tries, bare_prev = d.clock.now(), None, None, 0, None
    while True:
        tries += 1
        idle, ph = app_idle(d)
        ok, seen, conds, faults = facts(d)
        try:
            now, err = read(), None
        except NotJudged:
            raise
        except Exception as e:                   # a box no reader serves yet, a row not there yet: not a read on this pass
            now, err = None, e
        ready = idle and ok and now is not None
        agree = last is not None and now is not None and same_read(now, last)          # this read against the pass before, ready or not (named when late)
        last = now
        if ready and prev is not None and same_read(now, prev):
            return now, "at rest after %d passes, %.2f s (app idle: phases %s; %s; two reads agree)" % (tries, d.clock.now() - t0, ph, seen)
        # unit C7, rule B1: idle, the wanted page on top in ONE copy (every other sign true), two reads in a row agree, and the row serves NO box: the
        # page is at rest and its box is missing. That is the app's fault, judged now: FAIL with the facts (never a wait that ends "late").
        # rule C7.3: the same for the Rule sheet gone while its row never says it left
        bare = idle and bool(faults) and now is not None and all(v for k, v in conds.items() if k not in faults)
        if bare and bare_prev is not None and same_read(now, bare_prev):
            raise AtRestFail("%s: after %d passes, %.2f s (app idle: phases %s; %s; %s; two reads agree)" % (
                "; ".join(faults.values()), tries, d.clock.now() - t0, ph, ", ".join("%s=%s" % kv for kv in conds.items()), seen))
        bare_prev = now if bare else None
        if d.clock.now() - t0 >= REST_MAX_S:
            named = dict([("app idle", idle)] + list(conds.items()) + [("boxes read", now is not None), ("read agrees with the pass before", agree)])
            false = [k for k, v in named.items() if not v]
            raise NotJudged("not judged: late: the page never came to rest in %.0f s (%d passes); the last pass: FALSE %s; %s; phases %s; %s; read %s%s" % (
                REST_MAX_S, tries, false, ", ".join("%s=%s" % kv for kv in named.items()), ph, seen, now, "; read refused: %s" % str(err)[:120] if err else ""))
        prev = now if ready else None
        d.clock.sleep(REST_STEP_S)


def c_rule_line(d):
    tenders_entry(d)
    n0 = len(d.p.rows(S + ".rules"))
    d.click(S + ".chain.entry.rule.add")
    rules = until(d.clock, lambda: (lambda r: r if len(r) == n0 + 1 else None)(d.p.rows(S + ".rules")))
    if not rules:
        return False, "Add a rule did not add a line (%d lines before)" % n0
    menus_ok = all(r.get("menus") == 2 for r in rules)
    remove_ok = all(r.get("remove") for r in rules)
    base = S + ".chain.entry.rule.%d" % (len(rules) - 1)
    d.click(base + ".kind.domain")
    d.click(base + ".op.is")
    d.click(base + ".kind.subject")                                           # both menus answer, and a field offers its own conditions
    d.click(base + ".op.contains")
    d.click(base + ".kind.domain")
    d.click(base + ".op.is")
    last = until(d.clock, lambda: (lambda r: r if r and r[-1]["kind"] == "domain" and r[-1]["op"] == "is" else None)(d.p.rows(S + ".rules")))
    first = rules[0]
    return menus_ok and remove_ok and bool(first.get("field")) and bool(first.get("condition")) and bool(last), \
        "%d line(s): each has a field menu and a condition menu (%s) and its remove control at rest, the first included (%s); the line reads %r %r" % (
            len(rules), menus_ok, remove_ok, first.get("field"), first.get("condition"))


def c_rule_sheet(d):
    """Frame 47: a tap on a rule line (and Add a rule) opens the Rule sheet; its field chips are the fields the Mac's rule model takes, its condition chips
    the picked field's two; a pick and the typed value write at once; Done closes it and the line reads what was picked. A failure prints the sheet's state
    row, the page row and the lines, so a red names its own cause."""
    tenders_entry(d)
    d.click(S + ".chain.entry.rule.add")
    sh = d.wait_row(S + ".rulesheet", lambda r: r.get("open"))
    if not sh.get("open"):
        raise Refused("Add a rule did not open the Rule sheet: sheet row %s; page row %s; %d line(s)" % (
            sh, d.p.rows(S + ".page"), len(d.p.rows(S + ".rules"))))
    base = sh["rule"]
    fields = list(sh["field_ids"])
    ops_domain = list(sh["condition_ids"])
    d.click(base + ".kind.subject")
    sub = d.wait_row(S + ".rulesheet", lambda r: r.get("field_on") == "subject")
    ops_subject = list(sub.get("condition_ids", []))
    d.click(base + ".op.does_not_contain")
    d.type_then_click("quote", base + ".value")
    picked = d.wait_row(S + ".rulesheet", lambda r: r.get("value") == "quote" and r.get("condition_on") == "does_not_contain")
    d.click(base + ".sheet.done")
    closed = until(d.clock, lambda: not d.row(S + ".rulesheet").get("open"))
    line = d.p.rows(S + ".rules")[-1]
    try:
        d.click(base + ".open")
    except Refused as e:
        raise Refused("%s: page row %s; sheet row %s; rules %s" % (e, d.p.rows(S + ".page"), d.p.rows(S + ".rulesheet"), d.p.rows(S + ".rules")))
    again = d.wait_row(S + ".rulesheet", lambda r: r.get("open"))
    d.click(base + ".sheet.done")
    ok = (sh.get("title") == "Rule" and fields == RULE_KINDS and ops_domain == ["is", "is_not"] and ops_subject == ["contains", "does_not_contain"]
          and bool(picked.get("value")) and bool(closed) and line["kind"] == "subject" and line["op"] == "does_not_contain" and line["values"] == ["quote"] and again.get("open"))
    return ok, "the sheet opened on Add a rule titled %r; field chips %s (the Mac's %d fields); Domain offers %s, Subject %s; after Done the line reads %s %s %s; a tap on the line opens it again (%s)" % (
        sh.get("title"), fields, len(RULE_KINDS), ops_domain, ops_subject, line["kind"], line["op"], line["values"], again.get("open"))


BOX_TOL = 1.5      # points: a box within this of the board's number is the board's number (a rounded layout)


# The served tops are SwiftUI `.global` minY; the drawing's figures are the screen's. The two frames differ by one constant, read once off a device build (233 - 187.3 = 45.7, 371 - 325.3 = 45.7).
GLOBAL_ORIGIN_PT = 45.7


def c_box_home(d):
    """LB15 box: the home's rows stand where drawing 44 puts them (the lead's reading of the drawing, in points): the first tab row (Needs Reply) at 233, the last tab (Social) at 371, the first
    row under YOURS at 459.5; each within 1.5. A caption's own box and paddings moved every block under it by 5 to 14 points once (23 Nov). The tops are the ones the labels rows serve (`top`,
    written by each row's geometry): the accessibility walk finds no id on the home, so the case reads no box. Read at rest (at_rest: the app idle, the list in one copy, two reads agree)."""
    d.to_list()

    def tops():
        rows = d.label_rows()
        tabs, yours = [r for r in rows if r["section"] == "tabs"], [r for r in rows if r["section"] == "yours"]
        now = [r.get("top") for r in (tabs[0], tabs[-1], yours[0])]
        if not all(isinstance(x, (int, float)) for x in now):
            raise ValueError("a row serves no top yet: %s" % (now,))
        return now, len(tabs)
    (now, n_tabs), rest = at_rest(d, tops, page_facts("list", None))
    drawn = (233, 233 + 46 * (n_tabs - 1), 459.5)
    want = [w - GLOBAL_ORIGIN_PT for w in drawn]
    ok = all(abs(y - w) <= 1.5 for y, w in zip(now, want))
    return ok, "row tops (the served `frame(in: .global).minY`): first tab %.1f, last tab %.1f, first of Yours %.1f; the drawn row tops 233, 371, 459.5 are in the screen's frame, whose origin lies %.1f above the served one (measured on build a81bc0070: 233 - 187.3 and 371 - 325.3; the pictures there lay within 1 point of the drawing), so %.1f, %.1f, %.1f are expected, tolerance 1.5; %s" % (now[0], now[1], now[2], GLOBAL_ORIGIN_PT, want[0], want[1], want[2], rest)


def c_box_after_return(d):
    """Unit C7, rule B2: open the first label of the list, leave by the way-out key, and judge that the list's served `top_box` equals the resting box
    (the frame's safe box, read from its own row), each figure within PLACED_PT. Device session s104 (build 08a0f17ac): the box was null after every
    return, 3 round trips of 3, while the list stood in its place. Read at rest (at_rest): a page at rest with no box FAILS there (rule B1)."""
    d.to_list()
    first = d.label_rows()[0]
    d.click(S + ".list.label." + first["id"])
    if not until(d.clock, lambda: d.page() == "label"):
        raise Refused("the page of %s did not open" % first["name"])
    d.click(S + ".key.way-out")
    if not until(d.clock, lambda: d.page() == "list"):
        raise Refused("the way-out key did not bring the list back: the page on top is %r" % d.page())

    def served():
        return [d.row(S + ".page").get("top_box")]
    (box,), rest = at_rest(d, served, page_facts("list", None))
    fr = d.p.rows(FRAME_ROW)
    want = resting_box(fr[0])
    ok = isinstance(box, list) and len(box) == 4 and all(abs(float(a) - b) <= PLACED_PT for a, b in zip(box, want))
    return ok, "after %s and the way out, the list serves top_box %s; the resting box %s (%s safe_* less the keyboard), tolerance %.1f; %s" % (
        first["name"], box, want, FRAME_ROW, PLACED_PT, rest)


def c_box_head(d):
    """The head card of a label's page is 72 tall (kit.css `.lhead`: 14 of padding around 44 of two lines). Boxes printed: the card's own. Read at rest."""
    d.open_label("Suppliers")
    f, rest = at_rest(d, lambda: d.p.measure(S + ".label.head"), page_facts("label", None))
    return abs(f["h"] - 72) <= BOX_TOL, "head card box h %.1f (the board: 72, tolerance %.1f); %s" % (f["h"], BOX_TOL, rest)


def c_box_steps(d):
    """The step cards stand 74 apart (kit.css `.stp`: a 63 card and the 10 under it, 74 as the lead measured the drawing). Boxes: the three cards, read at rest
    (at_rest), so the two pitches come from one layout of a page that stands: each is judged."""
    d.open_label("Suppliers")
    cards, rest = at_rest(d, lambda: [d.p.measure(S + ".step.%s.card" % k) for k in ("entry", "ai", "exit")], page_facts("label", None))
    p1, p2 = cards[1]["y"] - cards[0]["y"], cards[2]["y"] - cards[1]["y"]
    seen = "step cards: y %s, h %s, pitches %.1f and %.1f" % ([round(c["y"], 1) for c in cards], [round(c["h"], 1) for c in cards], p1, p2)
    return abs(p1 - 73.75) <= 1 and abs(p2 - 73.75) <= 1 and all(abs(c["h"] - 64) <= 1 for c in cards), "%s (the board: pitch 73.75, card 64, tolerance 1); %s" % (seen, rest)


def c_box_page(d):
    """LB6, the label page (kit.css `.lhead`, `.meanc`, `.stp`): the head card is 72.5 tall (the lead's reading of the drawing), 12 stand between it and the Meaning card and 12 between that and
    the first step. Boxes: the head card, the Meaning card, the Entry step; each within 1.0. The three are read in one pass, at rest (at_rest)."""
    d.open_label("Suppliers")
    (h, m, e), rest = at_rest(d, lambda: (d.p.measure(S + ".label.head"), d.p.measure(S + ".label.meaning.card"), d.p.measure(S + ".step.entry.card")), page_facts("label", None))
    g1, g2 = m["y"] - (h["y"] + h["h"]), e["y"] - (m["y"] + m["h"])
    ok = abs(h["h"] - 72.5) <= 1 and abs(g1 - 12) <= 1 and abs(g2 - 10) <= 1
    return ok, "head h %.1f (72.5), gap head to Meaning %.1f (12), gap Meaning to Entry %.1f (10); boxes y %.1f, %.1f, %.1f; %s" % (h["h"], g1, g2, h["y"], m["y"], e["y"], rest)


def c_box_rule_line(d):
    """LB7 and LB8, a rule's line on Entry rules (kit.css `.rl`, `.addr`): the value chip ends at 343.5 and the minus is centred at 363 (402 wide), 12 from the card's edge;
    "Add a rule" stands 39 under the last rule (centre to centre). Boxes: the value chip, the minus, the rule row's chip, the Add a rule button, read in one pass
    once the Rule sheet has left and the page is at rest (at_rest)."""
    tenders_entry(d)
    base = add_rule_sheet(d)
    d.click(base + ".sheet.done")

    def boxes():                                 # the line's own id, as the sheet row served it (not a typed index)
        return (d.p.measure(base + ".value.box"), d.p.measure(base + ".remove.box"), d.p.measure(S + ".chain.entry.rule.add.box"), d.p.measure(S + ".chain.entry.head.box"))
    (v, r, a, hd), rest = at_rest(d, boxes, page_facts("entry", "gone"))
    cap = (v["y"] + v["h"] / 2) - (hd["y"] + hd["h"] / 2)
    end, cx = v["x"] + v["w"], r["x"] + r["w"] / 2
    gap = (a["y"] + a["h"] / 2) - (v["y"] + v["h"] / 2)
    ok = abs(end - 343.5) <= 1.5 and abs(cx - 363) <= 1.5 and abs(gap - 39) <= 1.5 and abs(cap - 30.5) <= 1.0
    return ok, "value chip ends %.1f (343.5), minus centre %.1f (363), Add a rule %.1f under the rule (39), rule chip %.1f under the caption (30.5; within 1); value chip x %.1f w %.1f; %s" % (end, cx, gap, cap, v["x"], v["w"], rest)


def c_note_bold(d):
    """LB10, the dashed note sets its count in bold (kit.css `.stline b`): the state row names the bold part and it stands inside the line. The weight itself is not readable from a row."""
    tenders_entry(d)
    d.click(S + ".chain.entry.rule.add")
    d.wait_row(S + ".rulesheet", lambda r: r.get("open"))
    d.click(S + ".chain.entry.rule.0.sheet.done")
    row = d.row(S + ".entry")
    return bool(row.get("bold")) and row["bold"] in row.get("line", ""), "the note %r sets %r in bold" % (row.get("line"), row.get("bold"))


def c_sheet_focus(d):
    """LB13: the Rule sheet's value field holds the keyboard focus when the sheet stands (a typed word then lands in it); the row's `focused` says so."""
    tenders_entry(d)
    add_rule_sheet(d)                                                          # raises with the sheet row when it never stands
    sh = d.wait_row(S + ".rulesheet", lambda r: r.get("open") and r.get("focused"))
    return bool(sh.get("open") and sh.get("focused")), "the sheet is open: %s; its value field is focused: %s; the sheet's log %s" % (sh.get("open"), sh.get("focused"), sh.get("log"))


def c_box_rulings(d):
    """A ruling line of the AI page is a two-line group row, 57 tall (the ledger's PHONE_TWO_LINE_ROW_PT: the board renders such a row at 57.0), so two lines stand 57 apart.
    Boxes: the first two ruling lines, read at rest (at_rest)."""
    d.open_label("Needs Reply")
    d.step("ai")
    d.wait_row(S + ".ai", lambda r: True)
    (a, b), rest = at_rest(d, lambda: (d.p.measure(S + ".ai.ruling.0"), d.p.measure(S + ".ai.ruling.1")), page_facts("ai", None))
    pitch = b["y"] - a["y"]
    return abs(pitch - 57) <= 0.5, "ruling lines: first y %.1f h %.1f, second y %.1f h %.1f, pitch %.1f (the ledger: 57, tolerance 0.5); %s" % (a["y"], a["h"], b["y"], b["h"], pitch, rest)


def c_box_chips(d):
    """The Rule sheet's chip rows stand 42 apart (kit.css `.chipw span{height:34px}` with `gap:8px`). The tops come from the sheet's own row (`chip_tops`, written by the chips'
    geometry), read at rest (at_rest: the sheet stands in one copy, the app idle, two reads agree): no accessibility walk, so a keyboard window on top cannot hide them."""
    tenders_entry(d)
    add_rule_sheet(d)

    def tops():
        now = list(d.row(S + ".rulesheet").get("chip_tops") or [])
        if len(now) != len(RULE_KINDS):
            raise ValueError("the sheet serves %d chip tops of %d" % (len(now), len(RULE_KINDS)))
        return now
    now, rest = at_rest(d, tops, page_facts("entry", "open"))
    ys = []
    for y in sorted(now):                                                      # one row = the chips whose tops lie within 3 points
        if not ys or y - ys[-1] > 3:
            ys.append(round(y, 1))
    if len(ys) < 2:
        return False, "the field chips stand on one row at rest: %s; %s" % (ys, rest)
    pitch = ys[1] - ys[0]
    return abs(pitch - 42) <= BOX_TOL, "field chip rows at y %s, pitch %.1f (the board: 42, tolerance %.1f); %s" % (ys, pitch, BOX_TOL, rest)


def c_count(d):
    """'these rules pick N mails' with N from the fixture: the count is not N for an empty line, N once the domain is typed, and not N once the line is removed."""
    tenders_entry(d)
    base = add_rule_sheet(d)
    d.click(base + ".kind.domain")
    d.click(base + ".op.is")
    empty = d.wait_row(S + ".entry", lambda r: not r["counting"])["count"]
    d.type_then_click(DOMAIN, base + ".value")
    typed = d.wait_row(S + ".entry", lambda r: r["count"] == N_DOMAIN and not r["counting"])
    d.click(base + ".sheet.done")                                              # the sheet closes; the line stays
    try:
        d.click(base + ".remove")
    except Refused as e:
        raise Refused("%s: page row %s; sheet row %s; rules %s" % (e, d.p.rows(S + ".page"), d.p.rows(S + ".rulesheet"), d.p.rows(S + ".rules")))
    gone = d.wait_row(S + ".entry", lambda r: r["count"] != N_DOMAIN and not r["counting"])
    line = typed.get("line", "")
    return empty != N_DOMAIN and typed.get("count") == N_DOMAIN and gone.get("count") != N_DOMAIN and str(N_DOMAIN) in line and "message" in line, \
        "an empty line picks %s; Domain is %s picks %s (fixture %d): %r; the line removed picks %s" % (empty, DOMAIN, typed.get("count"), N_DOMAIN, line, gone.get("count"))


def c_preview_save(d):
    """Preview shows who joins and who leaves; Save then Re-run files exactly them."""
    tenders_entry(d)
    base = add_rule_sheet(d)
    d.click(base + ".kind.domain")
    d.click(base + ".op.is")
    d.type_then_click(DOMAIN, base + ".value")
    until(d.clock, lambda: d.p.rows(S + ".entry") and d.p.rows(S + ".entry")[0]["count"] == N_DOMAIN)
    d.click(base + ".sheet.done")
    d.click(S + ".key.act")                                                    # Done: back to the label page, the draft kept
    if not until(d.clock, lambda: d.page() == "label"):
        raise Refused("Done did not return to the label page")
    pre = d.wait_row(S + ".preview", lambda r: r["has"])
    before = d.row(S + ".label")["mail"]
    d.click(S + ".key.field-key")                                              # the eye: Preview
    if not until(d.clock, lambda: d.page() == "preview"):
        raise Refused("the preview did not open")
    rows = d.p.rows(S + ".preview.rows")
    joined = [r["id"] for r in rows if r["edge"] == "join"]
    left = [r["id"] for r in rows if r["edge"] == "leave"]
    d.click(S + ".key.way-out")
    d.click(S + ".key.act")                                                    # Save
    # the offer opens with its counts at 0 and fills them when the core's preview lands (LabelInspectorModel.settleOffer): wait for the counts, never read the first open row
    offer = d.wait_row(S + ".offer", lambda r: r["open"] and r.get("join") == len(joined) and r.get("leave") == len(left))
    ok_offer = offer.get("join") == len(joined) and offer.get("leave") == len(left)
    d.click(S + ".offer.rerun")
    want = before + len(joined) - len(left)
    after = until(d.clock, lambda: (lambda r: r if r["mail"] == want else None)(d.row(S + ".label")))
    return pre.get("join") == len(joined) and pre.get("leave") == len(left) and ok_offer and bool(after), \
        "Preview: %d join, %d leave; Save offered %s join, %s leave; after Re-run the label holds %s (was %s, want %d)" % (
            len(joined), len(left), offer.get("join"), offer.get("leave"), after["mail"] if after else d.row(S + ".label")["mail"], before, want)


def numbers(words):
    return [int(x) for x in re.findall(r"\d+", words or "")]


def c_refusal(d):
    """The fixture's AI answers no for Social (served as ai_under_trust): the card says judged N, the best score and the bar, the engine's numbers."""
    lid = d.open_label("Social")
    raw = d.p.core("label/%s/flow/ai_refusal" % lid)
    o = json.loads(raw) if isinstance(raw, str) and raw else (raw or {})
    if not o or o.get("code") != "ai_under_trust":
        raise NotJudged("the core serves no ai_under_trust for Social: nothing to judge (label/social/flow/ai_refusal = %r)" % (raw,))
    d.step("ai")
    ai = d.wait_row(S + ".ai", lambda r: r.get("refusal"))
    got = numbers(ai.get("refusal"))
    want = [o["judged"], o["highest_percent"], o["trust_percent"]]
    return got == want, "the AI card says %r: judged %s, best %s %%, the bar %s %% (engine: %s)" % (ai.get("refusal"), got[:1], got[1:2], got[2:3], want)


def c_failed_not_no(d):
    """A failed answer is never a No: the mail the AI could not answer about has its own mark, and the others keep their Yes and No."""
    d.open_label("Needs Reply")
    d.step("ai")
    d.wait_row(S + ".ai", lambda r: True)
    rulings = d.p.rows(S + ".ai.rulings")
    if not rulings:
        raise NotJudged("Needs Reply has no ruling row: the fixture's example rows are not in this copy")
    victim = rulings[0]["id"]
    d.p.fixture("filing-refuse", victim, "The writing model is not installed on this Mac.")
    d.leave()
    d.open_label("Needs Reply")
    d.step("ai")
    now = until(d.clock, lambda: [r for r in d.p.rows(S + ".ai.rulings") if r["id"] == victim and r["verdict"] == "could_not_sort"])
    others = [r["verdict"] for r in d.p.rows(S + ".ai.rulings") if r["id"] != victim]
    return bool(now), "the mail the AI could not answer about reads %s (never no); %d other rulings read %s" % (
        [r["verdict"] for r in now] or "its old verdict", len(others), sorted(set(others)))


def c_trust(d):
    """The page says the level in force: the ledger's MODEL_TRUST_LABEL, read from the generated constant. No slider, no per-mail score (the engine serves none)."""
    d.open_label("Needs Reply")
    d.step("ai")
    row = d.wait_row(S + ".ai", lambda r: "trust" in r)
    want = trust_level()
    return row.get("trust") == want and str(want) in row.get("trust_line", ""), "the AI page says %r; the level in force is %d %% (MODEL_TRUST_LABEL)" % (row.get("trust_line"), want)


def design_answer():
    """Q3 (docs/lanes/iphone-plan.json): keep the line 'edit on the Mac'? The owner's answer is a line of docs/DESIGN.md: `labels-edit-on-mac: keep` or `: drop`."""
    if ANSWER_OVERRIDE[0]:
        return ANSWER_OVERRIDE[0]
    try:
        for line in open(DESIGN, encoding="utf-8"):
            m = re.match(r"\s*labels-edit-on-mac\s*:\s*(keep|drop)\b", line, re.I)
            if m:
                return m.group(1).lower()
    except OSError:
        pass
    return "unanswered"


def c_reset(d):
    """`fixture reset` puts the screen's state back: Edit on, the find field open and a label's page open are the worst a check leaves; after the reset the
    pages are popped, Edit and find are off, and a key of the screen answers again."""
    lid = d.to_list().label_id("Suppliers")
    d.click(S + ".key.tools.0")
    d.click(S + ".key.field")
    d.click(S + ".list.label." + lid)
    if not until(d.clock, lambda: d.page() == "label"):
        raise Refused("the label page did not open before the reset")
    d.p.fixture("reset")
    clean = until(d.clock, lambda: (lambda l, g: l if not l.get("editing") and not l.get("finding") and not l.get("find") and g.get("depth") == 0 and not g.get("editor_open") else None)(
        d.row(S + ".list"), d.row(S + ".page")))
    left = d.row(S + ".list")
    pg = d.row(S + ".page")
    answering = False
    if clean:
        d.to_list()
        d.click(S + ".key.tools.0")
        answering = bool(until(d.clock, lambda: d.row(S + ".list").get("editing")))
        d.click(S + ".key.tools.0")                                              # Edit off again: the next case starts from the list as it found it
    return bool(clean) and answering, "after fixture reset: editing %s, finding %s, find %r, pages %s, editor open %s; the Edit key then answers: %s" % (
        left.get("editing"), left.get("finding"), left.get("find"), pg.get("depth"), pg.get("editor_open"), answering)


def c_no_edit_on_mac(d):
    ans = design_answer()
    d.open_label("Suppliers")
    row = d.row(S + ".label")
    shown = row.get("edit_note") == EDIT_NOTE
    want = ans != "drop"                  # the line stays until the owner says drop (the plan's ruling)
    return shown == want, "Q3 answer in docs/DESIGN.md: %s; the label page %s the line %r (it stays until the owner says drop)" % (ans, "shows" if shown else "does not show", EDIT_NOTE)


def c_controls(d):
    """Every control of the screen is pressed once and its visible outcome is read: N of M (M is this list)."""
    done = []

    def step(name, ok):
        done.append((name, bool(ok)))
    d.to_list()
    lid = d.label_id("Provanta")
    pinned = [r["pinned"] for r in d.label_rows() if r["id"] == lid][0]
    d.click(S + ".list.pin." + lid)
    step("list.pin", until(d.clock, lambda: [r["pinned"] for r in d.label_rows() if r["id"] == lid][0] != pinned))
    d.click(S + ".list.pin." + lid)
    d.click(S + ".key.tools.0")
    step("key.tools.0 (Edit)", until(d.clock, lambda: d.row(S + ".list")["editing"]))
    d.click(S + ".key.tools.0")
    step("key.tools.0 (Done)", until(d.clock, lambda: not d.row(S + ".list")["editing"]))
    d.click(S + ".key.field")
    step("key.field (find)", until(d.clock, lambda: d.row(S + ".list")["finding"]))
    d.p.type("Zzz")
    d.click(S + ".find")
    d.click(S + ".list.new")
    step("list.new", until(d.clock, lambda: d.page() == "label"))
    d.click(S + ".label.edit")
    step("label.edit", until(d.clock, lambda: d.row(S + ".label")["header_editing"]))
    d.click(S + ".label.colour.1")
    step("label.colour", until(d.clock, lambda: d.row(S + ".label")["colour"]))
    d.click(S + ".step.ai.switch")
    step("step.ai.switch", until(d.clock, lambda: d.row(S + ".label")["dirty"]))
    d.click(S + ".step.entry")
    step("step.entry", until(d.clock, lambda: d.page() == "entry"))
    d.click(S + ".chain.entry.rule.add")
    step("chain.entry.rule.add", until(d.clock, lambda: len(d.p.rows(S + ".rules")) > 0))
    d.click(S + ".chain.entry.rule.0.remove")
    step("rule.remove", until(d.clock, lambda: len(d.p.rows(S + ".rules")) == 0))
    d.click(S + ".chain.add")
    step("chain.add", until(d.clock, lambda: any(r["key"] == "other1" for r in d.p.rows(S + ".chains"))))
    d.click(S + ".key.act")
    step("key.act (Done)", until(d.clock, lambda: d.page() == "label"))
    d.click(S + ".step.ai")
    step("step.ai", until(d.clock, lambda: d.page() == "ai"))
    d.click(S + ".ai.reads.attachments")
    step("ai.reads", until(d.clock, lambda: d.row(S + ".ai")["reads"]["attachments"]))
    d.click(S + ".key.way-out")
    step("key.way-out", until(d.clock, lambda: d.page() == "label"))
    d.click(S + ".preview.open")
    step("preview.open", until(d.clock, lambda: d.page() == "preview"))
    d.leave()
    bad = [n for n, ok in done if not ok]
    return not bad, "%d of %d controls pressed once, each with its outcome read%s" % (len(done) - len(bad), len(done), ("; no outcome: " + ", ".join(bad)) if bad else "")


DRIVEN = [("IP-labels-1.list", "44 lists the labels in tree order, with their accents", c_list),
          ("IP-labels-1.engine", "the engine tag says who sorts now: a phone alone with its rules reads Rules", c_engine),
          ("IP-labels-1.parent", "a back link names the page it returns to", c_parent),
          ("IP-labels-1.marks", "a label's own colour shows as a dot, no colour shows the tag", c_marks),
          ("IP-labels-1.edit-handles", "Edit shows a handle on each label you own", c_handles),
          ("IP-labels-1.drag", "a drag by socket moves Atelier Mérel one up", c_drag),
          ("IP-labels-1.steps", "45 shows the three steps, each with its count", c_steps),
          ("IP-labels-2.rule-line", "46 Add a rule: a field menu, a condition menu, a remove control on every line", c_rule_line),
          ("IP-labels-2.rule-sheet", "47 the Rule sheet: field chips, the field's conditions, the value, Done", c_rule_sheet),
          ("IP-labels-7.box-home", "the home's rows stand where drawing 44 puts them: 233, 371 and 459.5 (read on the app)", c_box_home),
          ("IP-labels-7.box-after-return", "after a label's page and the way out, the list serves the resting box (read on the app)", c_box_after_return),
          ("IP-labels-7.box-head", "the head card is the board's 72 tall (read on the app)", c_box_head),
          ("IP-labels-7.box-steps", "the step cards stand the board's 74 apart (read on the app)", c_box_steps),
          ("IP-labels-7.box-page", "the label page's cards stand the drawn 72.5 and 12 and 12 (read on the app)", c_box_page),
          ("IP-labels-7.box-rule-line", "a rule's value chip, minus and Add a rule stand where the board puts them (read on the app)", c_box_rule_line),
          ("IP-labels-7.note-bold", "the dashed note sets its count in bold", c_note_bold),
          ("IP-labels-7.sheet-focus", "the Rule sheet's value field is focused when the sheet stands", c_sheet_focus),
          ("IP-labels-7.box-rulings", "the ruling lines stand the ledger's 57 apart (read on the app)", c_box_rulings),
          ("IP-labels-7.box-chips", "the Rule sheet's chip rows stand the board's 42 apart (read on the app)", c_box_chips),
          ("IP-labels-2.count", "the count follows the typed value: N from the fixture", c_count),
          ("IP-labels-2.preview-save", "Preview's joins and leaves equal what Save then files", c_preview_save),
          ("IP-labels-3.refusal", "48 the AI card says judged N, the best score and the bar", c_refusal),
          ("IP-labels-3.failed-not-no", "a failed answer is not counted as a no", c_failed_not_no),
          ("IP-labels-3.trust", "48 the page shows the trust level in force", c_trust),
          ("IP-labels-4.edit-on-mac-line", "the 'edit on the Mac' line follows the owner's answer", c_no_edit_on_mac),
          ("IP-labels-6.reset", "fixture reset puts the screen's state back", c_reset),
          ("IP-labels-5.controls", "every control is pressed once with its outcome read", c_controls)]


# ---------------------------------------------------------------------------------------------- the source cases
def source_text(folder):
    out = {}
    for n in sorted(os.listdir(folder)):
        if n.endswith(".swift"):
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                out[n] = f.read()
    return out


SURFACE_EXPR = ("Probe.ax", "LabelsContactsPhoneState.surface", "LabelsContactsPhoneState.shared.surface")


def file_vars(text):
    """The strings a file builds its ids from: `let ax = "iphone-labels-contacts.step"`, `private var ax: String { "..." }`, `let p = "\\(ax).chain.\\(key)"`."""
    out = {}
    for m in re.finditer(r'(?:let|var)\s+(\w+)(?::\s*String)?\s*(?:=|\{)\s*"((?:[^"\\]|\\.)*)"', text):
        out[m.group(1)] = m.group(2)
    for m in re.finditer(r'(?:let|var)\s+(\w+)\s*=\s*(?:Probe\.ax|LabelsContactsPhoneState\.surface)', text):
        out[m.group(1)] = S
    return out


def norm(i, names):
    """An id as a pattern: the file's own id strings put in, the surface word dropped, every other interpolation replaced by `*`."""
    for _ in range(4):
        i = re.sub(r"\\\((\w+)\)", lambda m: names.get(m.group(1), m.group(0)), i)
    for e in SURFACE_EXPR:
        i = i.replace("\\(%s)" % e, S)
    i = re.sub(r"\\\([^)]*\)", "*", i)
    return i[len(S) + 1:] if i.startswith(S + ".") else i


def drawn_ids(src):
    ids = set()
    for n, t in src.items():
        if n in ("LabelsContactsPhoneFeature.swift", "LabelsPhoneChainClicks.swift") or n.startswith("LabelsContactsPhoneProbe"):
            continue
        names = file_vars(t)
        for m in re.finditer(r'accessibilityIdentifier\("((?:[^"\\]|\\.)*)"\)', t):
            ids.add(norm(m.group(1), names))
    return ids


def act_ids(src):
    ids = set()
    for n in ("LabelsContactsPhoneFeature.swift", "LabelsPhoneChainClicks.swift"):
        t = src.get(n, "")
        names = file_vars(t)
        for m in re.finditer(r'\bc\["((?:[^"\\]|\\.)*)"\]\s*=', t):
            ids.add(norm(m.group(1), names))
    return ids


# the ids drawn by a page that is not this part's (the people part's contact page and its Back), and the alias the root's routes check clicks
# unit L1.2: "find" (the socket's typing click) is drawn by the frame's foot field now (PhoneFootFindField, `<surface>.find.field`), not by this part
FOREIGN = {"find", "chain.*.rule.*.sheet.done", "contact.merge", "contact.messages.*", "list.person.*", "mail.row.*", "back", "mail.count", "mail.empty", "contact.name", "contact.address.*"}
# a drawn thing that is read, not pressed: a figure, a sentence, an edge of a row, a menu whose items are the acts
NOT_ACTS = {"list.failure", "list.engine", "label.title", "label.meaning", "preview.line", "status", "trouble", "offer", "entry.count", "entry.trouble", "exit.trouble",
            "ai.refusal", "ai.off", "ai.question", "ai.trust", "label.edit-on-mac", "ai.who", "ai.reads.trouble", "preview.head", "preview.row.*.*", "ai.ruling.*",
            "smart-folders.*", "list.label.*.drop-before", "list.label.*.drop-after", "list.label.*.drop-into", "chain.*.rule.*.field", "chain.*.rule.*.cond",
            "chain.*.match", "step.*.count", "chain.*.rule.*.sheet"}


def s_ids(src):
    drawn, acts = drawn_ids(src), act_ids(src)
    no_act = sorted(i for i in drawn if i not in acts and i not in NOT_ACTS and i not in FOREIGN)
    no_control = sorted(i for i in acts if i not in drawn and i not in FOREIGN and ".drop-" not in i)
    return not no_act and not no_control, "%d drawn ids, %d acts; drawn without an act: %s; act without a drawn control: %s" % (len(drawn), len(acts), no_act, no_control)


def s_no_literal_text(src):
    bad = []
    for n, t in src.items():
        for m in re.finditer(r'\bText\("((?:[^"\\]|\\.)*)"\)', t):
            words = re.sub(r"\\\([^)]*\)", "", m.group(1))
            if re.search(r"[A-Za-z]", words):
                bad.append("%s: Text(%r)" % (n, m.group(1)))
    return not bad, "no literal user-facing text in code" if not bad else "; ".join(bad)


def s_one_stack(src):
    hits = [n for n, t in src.items() if "NavigationStack(" in t or "NavigationStack {" in t]
    return not hits, "no NavigationStack in this part (the root's is the only one)" if not hits else "NavigationStack in %s" % hits


def s_no_size(src):
    bad = []
    for n, t in src.items():
        code = re.sub(r"//.*", "", t)
        for pat in (r"UIScreen\.main", r"UIDevice\.current", r"\b(466|678|951|669|469|402|874)\b", r"interfaceOrientation", r"horizontalSizeClass"):
            if re.search(pat, code):
                bad.append("%s: %s" % (n, pat))
    return not bad, "no screen size, device or orientation read for layout" if not bad else "; ".join(bad)


def s_keys_once(src):
    """The way out, the act and the tools are the frame's keys: a page of this part does not draw a second Back (the contact page is the people part's)."""
    bad = [n for n, t in src.items() if re.search(r"PhoneBackButton\s*\{", t)]
    reg = "PhoneFrameKeys.add(surface:" in src.get("LabelsPhoneRegistration.swift", "")
    return reg and not bad, "keys registered once with the frame: %s; a page that draws its own Back: %s" % (reg, bad or "none")


def s_top_keys(src):
    """No top key of this part is drawn outside the frame's top line (PhoneTopLine, look S1: the chevron with the parent's name at the left, accent words at
    the right): LabelsTopBar draws it, every act goes through PhoneTopAct, and a titled page draws the top line in flow, above its title, never over it."""
    form = src.get("PhoneGroupParts.swift", "")
    m = re.search(r"struct LabelsTopBar: View \{.*?\n\}\n", form, re.S)
    form_ok = bool(m) and "PhoneTopLine(surface:" in m.group(0) and "whooshGlass" not in form
    stray = []
    for n, t in src.items():
        if n in ("LabelsPhoneKeys.swift", "PhoneGroupParts.swift"):
            continue
        for line in t.splitlines():
            if re.search(r"LabelsPhoneKeys\.id\(\.(act|tools)", line) and "PhoneTopAct(" not in line:
                stray.append("%s: %s" % (n, line.strip()[:60]))
    over = [n for n, t in src.items() if re.search(r"\.overlay\(alignment: \.top\)[^\n]*(topBar|LabelsTopBar)|\.overlay\(alignment: \.top\) \{\s*LabelsTopBar", t)]
    return form_ok and not stray and not over, "LabelsTopBar draws the frame's PhoneTopLine and no glass capsule: %s; an act outside PhoneTopAct: %s; a top line laid over its page: %s" % (
        form_ok, stray or "none", over or "none")


def s_list_frame44(src):
    """Frame 44 as the lead read it: the list's top line holds Edit/Done as its LEFT act and "Sorted by ..." as its quiet NOTE (the title stands alone);
    the section captions are small capitals with no count; a line is LabelsPhoneMetrics.row tall with the small pin; the foot's left key is Back."""
    lst = src.get("LabelsListPhone.swift", "")
    top = bool(re.search(r"LabelsTopBar\(left: PhoneTopAct\(id: LabelsPhoneKeys\.id\(\.tools, 0\)", lst)) and bool(re.search(r"note: PhoneTopNote\(id: \"iphone-labels-contacts\.list\.engine\", words: LabelsPhoneWords\.sortedBy", lst)) \
        and bool(re.search(r"PhoneTitleLine\(title: LabelsWords\.labels\)", lst))
    caps = bool(re.search(r"PhoneSectionTitle\(LabelsPhoneWords\.tabs, caps: true\)", lst)) and bool(re.search(r"PhoneSectionTitle\(LabelsPhoneWords\.yours, caps: true\)", lst))
    row = src.get("LabelListRowPhone.swift", "")
    sized = "phoneGroupRow()" in row and "PhoneMetrics.mailboxRow" not in row and "PhoneType.groupRow" in row and 'Image(systemName: "pin")' in row and "LabelsPhoneMetrics" not in row.replace("LabelsPhoneMetrics.colourDot","").replace("LabelsPhoneMetrics.tagBox","").replace("LabelsPhoneMetrics.dotLead","").replace("LabelsPhoneMetrics.dotTrail","").replace("LabelsPhoneMetrics.nest","").replace("LabelsPhoneMetrics.pinGlyph","").replace("LabelsPhoneMetrics.handleGlyph","") and "if editing" not in row and row.count("PhoneType.footnote.size, weight: .light") >= 1 and row.count("WhooshPalette.tertiaryLabel") >= 2
    stack0 = "spacing: 0) {       // the board stacks" in lst
    caps = caps and stack0 and "caps ? LabelsPhoneMetrics.capTop : WhooshSpacing.s12" in src.get("PhoneGroupParts.swift", "") and "capBottom: CGFloat = 7" in src.get("PhoneGroupParts.swift", "")
    pg = src.get("PhoneGroupParts.swift", "")
    named = "static let nest: CGFloat = 40 - PhoneMetrics.groupRowLead" in pg and "pinGlyph: CGFloat = 17" in pg and "handleGlyph: CGFloat = 20" in pg \
        and "LabelsPhoneMetrics.pinGlyph" in row and "LabelsPhoneMetrics.handleGlyph" in row
    shared = "PhoneGroupCount(words:" in row and 'PhoneGroupSign(symbol: "tag")' in row and 'systemName: "tag"' not in row \
        and all("PhoneGroupChevron()" in src.get(f, "") and 'systemName: "chevron.right"' not in src.get(f, "") for f in ("LabelStepsPhone.swift", "LabelAiPhone.swift"))
    sized = sized and named and shared
    keys = src.get("LabelsPhoneKeys.swift", "")
    back = bool(re.search(r'slot: \.wayOut, symbol: "chevron\.left", word: "Back"', keys)) and '"tray"' not in keys
    contact = bool(re.search(r"case \.contact\?:\s*return PhoneKeySet\(surface: surface, keys: \[back\]", keys))
    back = back and contact
    return top and caps and sized and back, "left act and note on the top line, title alone: %s; captions in capitals without a count: %s; line height and small pin: %s; foot Back at the left on every page: %s" % (top, caps, sized, back)


def s_frames_45_46(src):
    """Frames 45 and 46 as the lead read them, tokens from the drawing's kit.css: the captions "Meaning" and "Preview" are small capitals (`.meanc > small`);
    the command field has its dictation microphone; a rule is ONE line, the field, the verb, the value, an outlined minus (`.rl`); a chain's caption is one
    line in capitals with its all/any choice in it (`.chn > small`); Read and Replied stand open with a three-way switch each, the other facts folded."""
    page, steps = src.get("LabelPagePhone.swift", ""), src.get("LabelStepsPhone.swift", "")
    caps = "Text(LabelsPhoneWords.meaning).textCase(.uppercase)" in page and "Text(LabelsPhoneWords.preview).textCase(.uppercase)" in steps
    keys = src.get("LabelsPhoneKeys.swift", "")
    mic = keys.count("fieldAccessory: mic") >= 3 and '.mic"' in keys
    rule = src.get("LabelRuleLinePhone.swift", "")
    one_line = "ViewThatFits" not in rule and "VStack" not in rule and 'systemName: "minus.circle"' in rule and "minus.circle.fill" not in rule
    chain = src.get("LabelChainPhone.swift", "")
    head = re.search(r"private func head\(.*?\n    \}\n", chain, re.S)
    head_ok = bool(head) and "textCase(.uppercase)" in head.group(0) and "PhoneChip" not in head.group(0)
    facts_ok = "static func drawn(" in chain and ".unread" in chain and ".repliedByMe" in chain and "if Self.drawn(fact) { factRow" in chain
    h32 = "PhoneMetrics.trackHeight" not in rule and "PhoneMetrics.trackHeight" not in src.get("PhoneGroupParts.swift", "") and "PhoneMetrics.segmentHeight" in rule
    one_line = one_line and h32
    return caps and mic and one_line and head_ok and facts_ok, "captions in capitals: %s; microphone on the command field: %s; one line per rule with an outlined minus: %s; the chain caption in capitals with its choice: %s; Read and Replied open: %s" % (
        caps, mic, one_line, head_ok, facts_ok)


def s_rule_sheet(src):
    """Frame 47, tokens from kit.css `.chipw` and `.sheet`: the sheet is hosted by the step pages, titled "Rule", with FIELD and CONDITION captions in capitals;
    its chips are capsules (the picked one in the accent with white words, the others on the card) that wrap; the field chips are every field of the rule
    model (RuleKind.allCases), the condition chips the picked field's (rule.kind.operators); a line opens it with a tap."""
    sheet = src.get("LabelRuleSheetPhone.swift", "")
    host = ".phoneSheet(item:" in src.get("LabelStepPagesPhone.swift", "") and "LabelRuleSheetPhone(target:" in src.get("LabelStepPagesPhone.swift", "")
    chip = re.search(r"struct PhoneCapsuleChip: View \{.*?\n\}\n", sheet, re.S)
    cb = chip.group(0) if chip else ""
    chips = "in: Capsule()" in cb and "WhooshPalette.accent" in cb and "WhooshPalette.onAccent" in cb and "PhoneGround.card" in cb and "LabelsPhoneMetrics.chip" in cb
    wrap = "RuleChipFlow" in sheet and sheet.count("RuleChipFlow {") >= 2
    model = "ForEach(RuleKind.allCases)" in sheet and "ForEach(rule.kind.operators)" in sheet
    caps = "textCase(.uppercase)" in sheet and 'Words.text("Rule")' in sheet and 'Words.text("Field")' in sheet and 'Words.text("Condition")' in sheet
    opens = "state.openRule(key, rule.id)" in src.get("LabelRuleLinePhone.swift", "") and "state.addRuleAndOpen(key, ref)" in src.get("LabelChainPhone.swift", "")
    inp = "LabelsPhoneMetrics.inputHeight" in sheet and "LabelsPhoneMetrics.chip" in sheet and "LabelsPhoneMetrics.sheetInset" in sheet and "chip: CGFloat = 34" in src.get("PhoneGroupParts.swift", "") and "inputHeight: CGFloat = 50" in src.get("PhoneGroupParts.swift", "")
    chips = chips and inp
    ai = src.get("LabelAiPhone.swift", "")
    reads = "PhoneCapsuleChip(word: word, on: on)" in ai and "RuleChipFlow {" in ai and "LazyVGrid" not in ai and "PhoneChip(" not in ai
    chips = chips and reads
    stay = "if pages != path { closeRuleSheet(" in src.get("LabelsContactsPhoneState.swift", "") and ".phoneSheet(item:" in src.get("LabelStepPagesPhone.swift", "") \
        and not any(re.search(r"\.sheet\(item:|\.sheet\(isPresented:|RuleSheetShown", t) for t in src.values())
    opens = opens and stay
    return host and chips and wrap and model and caps and opens, "sheet hosted by the step pages: %s; chips are accent/card capsules of the set height: %s; they wrap: %s; fields and conditions from the rule model: %s; title and captions: %s; a line and Add a rule open it: %s" % (
        host, chips, wrap, model, caps, opens)


def s_frame48_eyebrows(src):
    """Frames 44 to 48: one eyebrow style, small capitals (`.sh`, `.meanc > small`): every section title of the part is a PhoneSectionTitle with `caps: true`, and the
    eyebrow words inside cards ("The question", "Trust level", "or") are uppercased. The AI page's trust card is a reading (a bar, the Mac's accepted count, the
    level), never a slider; "Who decides" carries a sign and a chevron and opens the AI settings."""
    bad = []
    for n, t in src.items():
        for m in re.finditer(r"PhoneSectionTitle\((.*)\)", re.sub(r"//.*", "", t)):
            if "caps: true" not in m.group(1) and n != "PhoneGroupParts.swift":
                bad.append("%s: %s" % (n, m.group(1)[:40]))
    ai = src.get("LabelAiPhone.swift", "")
    words = "Text(LabelsPhoneWords.theQuestion).textCase(.uppercase)" in ai and 'Text(Words.text("Trust level")).textCase(.uppercase)' in ai \
        and 'Text(Words.text("or")).textCase(.uppercase)' in src.get("LabelStepPagesPhone.swift", "")
    trust = "Capsule().fill(PhoneGround.trackFill)" in ai and "model.aiCountText" in ai and "LabelsPhoneWords.percent(LabelsPhoneWords.trustLevel)" in ai
    pill = "width: LabelsPhoneMetrics.verdictWidth" in ai and "LabelsPhoneMetrics.yesTint" in ai and ".phoneGroupRow()" in ai and "accountRow" not in ai
    trust = trust and pill
    who = "PhoneGroupChevron()" in ai and "whoSign" in ai and 'who.open"' in ai
    return not bad and words and trust and who, "section titles without capitals: %s; eyebrow words in capitals: %s; the trust card is a bar with the count and the level: %s; Who decides has its sign, a chevron and opens the settings: %s" % (bad or "none", words, trust, who)


def s_group_card(src):
    """The shared group card follows the board's `.gl` and `.gr` (kit.css): radius, gap and the row's paddings are the frame's named metrics (groupRadius, groupGap,
    groupRowMin, groupRowPadV, groupRowLead, groupRowTrail, groupRowGap, PhoneType.groupRow), none typed; the hairline runs the card's full width."""
    g = src.get("PhoneGroupParts.swift", "")
    card = re.search(r"struct PhoneGroupCard<C: View>.*?\n\}\n", g, re.S)
    cb = card.group(0) if card else ""
    names = all(n in cb for n in ("PhoneMetrics.groupRadius", "PhoneMetrics.groupGap")) and "cardRadius" not in cb
    row = re.search(r"func phoneGroupRow\(\).*?\n    \}\n", g, re.S)
    rb = row.group(0) if row else ""
    rnames = all(n in rb for n in ("groupRowLead", "groupRowTrail", "groupRowPadV", "groupRowMin"))
    old = [n for n, t in src.items() if re.search(r"PhoneMetrics\.groupRow\b|cardRadius", t)]
    hair = re.search(r"struct PhoneHair: View \{\s*var inset: CGFloat = 0", g) is not None
    names = names and not old
    return names and rnames and hair, "(old 52 row or 24 radius still read in: %s) card radius and gap from the frame's names: %s; the row's paddings and floor from the frame's names: %s; the hairline runs the full width: %s" % (old or "none", names, rnames, hair)


def s_boxes_45_48(src):
    """Frames 45, 47, 48 against the board's css (kit.css lines in the code): the committing act is semibold; the head card pads 14 and its dot is 22; the small-label cards
    (Meaning, Preview, The question, Trust level) pad 12 by 14 and set their text at 15.5; the preview is ONE sentence ending in its link; a step's two lines have no gap;
    the page's cards start 4 under the top line, a step page's title directly under it; the Mail door and Who decides carry the frame's tile and sign; the Rule sheet has
    no Done of its own (the keyboard's), a panel ground, chips on the fill, and chips laid out at 34 with no 44 frame."""
    pg, steps, ai, sheet, shell = (src.get(n, "") for n in ("LabelPagePhone.swift", "LabelStepsPhone.swift", "LabelAiPhone.swift", "LabelRuleSheetPhone.swift", "LabelStepPagesPhone.swift"))
    act = 'word: "Save", emphasized: true' in pg and 'word: "Done", emphasized: true' in shell
    head = ".padding(WhooshSpacing.s14)" in pg and "LabelsPhoneMetrics.headDot" in pg and "minWidth: PhoneMetrics.roundButton" not in pg
    mean = all(t.count("LabelsPhoneMetrics.meanPadV") >= 1 for t in (pg, steps, ai)) and ai.count("LabelsPhoneMetrics.meanPadV") >= 2 and "LabelsPhoneType.mean" in pg
    prev = "+ Text(LabelsPhoneWords.seeThem)" in steps and "spacing: LabelsPhoneMetrics.stepLineGap) {\n                        Text(s.title)" in steps
    page = ".padding(.top, WhooshSpacing.s4)" in pg and "VStack(alignment: .leading, spacing: 0) {\n                        LabelsTopBar" in shell
    tiles = "PhoneMetrics.groupTile" in steps and "PhoneMetrics.groupTile" in ai
    sh = "sheet.done" not in sheet.replace("keyboard done", "") and ".submitLabel(.done)" in sheet and "WhooshPalette.panel" in sheet and "onSheet ? AnyShapeStyle(WhooshPalette.fill)" in sheet \
        and ".frame(minHeight: PhoneMetrics.roundButton)" not in sheet
    return act and head and mean and prev and page and tiles and sh, "committing acts semibold: %s; head card: %s; small-label cards: %s; preview one sentence and step lines: %s; page starts: %s; tiles: %s; sheet: %s" % (act, head, mean, prev, page, tiles, sh)


def s_pitch_46_48(src):
    """Frames 44, 46, 48 pitches: a list line's hairline is an overlay (no height: the pitch is the row's 46); a rule line is 32 laid out with 5 and 5 (`.rl`), rows touching, so
    they stand 42 apart; a step page's first card follows the title line directly."""
    lst, chip, rl, ch, shell = (src.get(n, "") for n in ("LabelsListPhone.swift", "PhoneGroupParts.swift", "LabelRuleLinePhone.swift", "LabelChainPhone.swift", "LabelStepPagesPhone.swift"))
    hair = ".overlay(alignment: .top) { if i > 0 { PhoneHair() } }" in lst
    m = re.search(r"struct PhoneChip: View.*?\n\}\n", chip, re.S)
    chip_ok = bool(m) and "PhoneMetrics.roundButton" not in m.group(0)
    rule = "LabelsPhoneMetrics.ruleRowPad" in rl and "spacing: 0) {      // the rule rows touch" in ch
    first = "{ content }       // the board's first card" in shell
    return hair and chip_ok and rule and first, "list hairline takes no height: %s; chip laid out at 32: %s; rule rows 42 apart: %s; first card under the title: %s" % (hair, chip_ok, rule, first)


def s_rule_row_height(src):
    """A rule row is 42 (`.rl`: 32 and 5 and 5): its field chip, its value field AND its minus are 32 laid out (the minus at 44 made rows 54 apart); the head card's lines
    hold 44 so the card is the drawn 72 whatever the Edit word's box."""
    rl, pg = src.get("LabelRuleLinePhone.swift", ""), src.get("LabelPagePhone.swift", "")
    m = re.search(r"private var remove: some View.*?\n    \}\n", rl, re.S)
    rem = bool(m) and "height: PhoneMetrics.segmentHeight" in m.group(0) and "height: PhoneMetrics.roundButton" not in m.group(0) and "LabelsPhoneMetrics.minusBox" in m.group(0)
    head = ".frame(minHeight: LabelsPhoneMetrics.headLines)" in pg
    return rem and head, "the minus is laid out at 32: %s; the head card's lines hold 44: %s" % (rem, head)


def s_step_height_focus(src):
    """The step card's two texts are framed at their tokens' line heights (the system's natural line made the card 65.7 for the drawn 64), and the Rule sheet asks for its
    field's focus after the first pass (defaultFocus and a task), serving it on the row."""
    st, sh = src.get("LabelStepsPhone.swift", ""), src.get("LabelRuleSheetPhone.swift", "")
    frames = ".frame(height: PhoneType.headline.lineHeight)" in st and ".frame(height: LabelsPhoneType.stepSmall.lineHeight)" in st
    focus = ".defaultFocus($focus," in sh and "await Task.yield()" in sh and "state.ruleSheetFocused = now" in sh
    return frames and focus, "step texts framed at their line heights: %s; the sheet's focus asked after the first pass and served: %s" % (frames, focus)


def s_no_swallowed_code(src):
    """No line of the folder carries a call after its `//` (a mid-line comment swallowed `.focused($focus)` and a `.padding(.top` on 23 Nov), and the sheet's field is focused on a code line."""
    import re
    bad = []
    for name, text in src.items():
        for i, line in enumerate(text.splitlines(), 1):
            if "//" in line and not line.lstrip().startswith("///"):
                tail = line.split("//", 1)[1]
                if re.search(r"[A-Za-z)]\.[a-z]\w*\(", tail) and "`" not in tail.split(re.search(r"[A-Za-z)]\.[a-z]\w*\(", tail).group(0))[0][-1:]:
                    bad.append("%s:%d" % (name, i))
    sh = src.get("LabelRuleSheetPhone.swift", "")
    focused = any(".focused($focus)" in l.split("//")[0] for l in sh.splitlines())
    return (not bad) and focused, "code after a comment on: %s; the field's .focused($focus) is on a code line: %s" % (bad[:4] or "none", focused)


def s_no_double_declaration(src):
    """No `static let` name is declared twice in one file of the folder (swiftc -parse does not see a redeclaration; 2e223c94b declared capTop and capBottom twice)."""
    import re
    dup = []
    for name, text in src.items():
        seen = {}
        for m in re.finditer(r"^\s*static (?:let|var) (\w+)", text, re.M):
            seen[m.group(1)] = seen.get(m.group(1), 0) + 1
        dup += ["%s:%s" % (name, k) for k, v in seen.items() if v > 1]
    return not dup, "static names declared twice: %s" % (dup[:4] or "none")


def s_sheet_left_fact(src):
    """The sheet serves `left` (the nil SwiftUI writes once a closed sheet has finished leaving) and the box case waits on it before it measures the page."""
    st, pr = src.get("LabelsContactsPhoneState+List.swift", ""), src.get("LabelsContactsPhoneProbe.swift", "")
    ok = "ruleSheetLeft = false" in st and "if ruleSheet == nil { ruleSheetLeft = true" in st and '"left": state.ruleSheetLeft' in pr
    # rule C7.2: a close that comes after the sheet's last copy went says it left (the copy's disappear covers the other order, rest-facts)
    at_close = 'if pageCopies[LabelsPhoneRestKey.sheet] == nil { ruleSheetLeft = true; noteRuleSheet("left: no copy drawn at the close") }' in re.sub(r"//.*", "", st)
    return ok and at_close, "the sheet's row says when it has left: %s; a close after the last copy went says it left: %s" % (ok, at_close)


def s_row_tops_served(src):
    """The list rows serve their own top on the labels rows (geometry into state, no accessibility id), and the home's box case reads that."""
    row, pr, stt = src.get("LabelListRowPhone.swift", ""), src.get("LabelsContactsPhoneProbe.swift", ""), src.get("LabelsContactsPhoneState.swift", "")
    ok = "labelRowTops[label.id] = $0" in row and 'row["top"] = state.labelRowTops[l.id]' in pr and "var labelRowTops" in stt
    return ok, "the rows serve their tops: %s" % ok


def s_focus_retry(src):
    """The Rule sheet's field asks for its focus again until it holds it (once in onAppear or after one pass was lost on the device)."""
    sh = src.get("LabelRuleSheetPhone.swift", "")
    ok = "LabelsPhoneMetrics.focusTries where !state.ruleSheetFocused" in sh and "LabelsPhoneMetrics.focusEveryMs" in sh
    return ok, "the sheet's field asks for its focus until it says it holds it: %s" % ok


def s_sheet_wait_rows(src):
    """The Rule sheet serves its chips' tops on its own row (written by geometry, never read by a view), a row that answers only while the field holds the focus (a picture state
    waits on it before typing), and presents at the large detent only (the field above the keyboard)."""
    sh, pr, ft, st = (src.get(n, "") for n in ("LabelRuleSheetPhone.swift", "LabelsContactsPhoneProbe.swift", "LabelsContactsPhoneFeature.swift", "LabelsContactsPhoneState.swift"))
    tops = ".onGeometryChange(for: Double.self" in sh and "state.ruleChipTops[box]" in sh and '"chip_tops"' in pr
    focus = "throw ControlFailure" in pr and "rulesheet.focus" in ft and "guard state.ruleSheetFocused" in pr
    large = ".presentationDetents([.large])" in sh
    sync = "if now != LabelRuleLinePhone.values(text) { text = now.joined" in sh
    focus = focus and sync
    return tops and focus and large, "chip tops on the sheet's row: %s; the focus row answers only when focused: %s; large detent: %s" % (tops, focus, large)


def s_no_hand_colour(src):
    """No colour is typed by hand (owner): a label's colour (data) goes through the palette's RGBA(hex:), no channel is built here."""
    bad = [n for n, t in src.items() if re.search(r"\bColor\(red:|\bColor\(\.sRGB|\bColor\(hue:|\bColor\(white:|UIColor\(red:|NSColor\(red:", re.sub(r"//.*", "", t))]
    via = "RGBA(hex: v).color" in src.get("PhoneGroupParts.swift", "")
    return not bad and via, "a colour built from channels in: %s; label colour through RGBA(hex:): %s" % (bad or "none", via)


def s_types_file(src):
    """The part's type sizes live in their own tokens file, LabelsPhoneTypes.swift (tokens only, no view); no file that holds views types a `size: N`."""
    t = src.get("LabelsPhoneTypes.swift", "")
    own = "enum LabelsPhoneType" in t and not re.search(r"\bstruct \w+: View\b|\bvar body\b", t)
    typed = [n for n, x in src.items() if n != "LabelsPhoneTypes.swift" and re.search(r"TextStyleToken\(size: \d", x)]
    return own and not typed, "LabelsPhoneType in its tokens-only file: %s; a size typed in a file with views: %s" % (own, typed or "none")


def s_typed_value_ink(src):
    """LB14: the value typed in the Rule sheet is in the text colour (frame 47), not the accent."""
    m = re.search(r"TextField\(rule\.kind\.placeholder.*", src.get("LabelRuleSheetPhone.swift", ""))
    ok = bool(m) and "foregroundStyle(WhooshPalette.label)" in m.group(0)
    return ok, "the typed value is in the text colour: %s" % ok


def s_caption_30(src):
    """LB15: a caption outside a card is `.sh`: 30 from the screen's edge (not the 32 of twice the gutter), 12.5 with tracking .04 (not the footnote's 13)."""
    g, ty = src.get("PhoneGroupParts.swift", ""), src.get("LabelsPhoneTypes.swift", "")
    ok = "caps ? LabelsPhoneMetrics.capInset" in g and "capInset: CGFloat = 30" in g and "caps ? LabelsPhoneType.caption" in g and "size: 12.5" in ty and "tracking: 0.5" in ty
    return ok, "caption inset 30 and 12.5 type: %s" % ok


def s_row_sign_box(src):
    """LB16: a list line's sign box is the drawn one (tag 17 wide; dot 12 with margins 3 and 5), so the name starts where the drawing puts it (60.5, not 55.5)."""
    r, g = src.get("LabelListRowPhone.swift", ""), src.get("PhoneGroupParts.swift", "")
    ok = ".frame(width: LabelsPhoneMetrics.tagBox)" in r and "LabelsPhoneMetrics.dotLead" in r and "LabelsPhoneMetrics.dotTrail" in r and "tagBox: CGFloat = 17" in g and "dotTrail: CGFloat = 5" in g
    return ok, "tag box 17 and dot margins 3/5: %s" % ok


def s_step_sides(src):
    """LB17: a step card pads 14 in front and 12 behind (`.stp`), so the circle stands at 30 and the chevron 12 from the card's edge."""
    st, g = src.get("LabelStepsPhone.swift", ""), src.get("PhoneGroupParts.swift", "")
    ok = ".padding(.leading, LabelsPhoneMetrics.stepPadLead).padding(.trailing, LabelsPhoneMetrics.stepPadTrail)" in st and "stepPadLead: CGFloat = 14" in g and "stepPadTrail: CGFloat = 12" in g
    return ok, "step card sides 14 and 12: %s" % ok


def s_rule_chip_ink(src):
    """LB18 and LB19: the condition chip's word is in the second ink (`.rl .c`); the minus circle is 15 across in its 22 box (k.mjs `minus`: r 7.5 of 24)."""
    rl, g = src.get("LabelRuleLinePhone.swift", ""), src.get("PhoneGroupParts.swift", "")
    ok = "PhoneChip(text: rule.op.title, quiet: true)" in rl and "quiet ? WhooshPalette.secondaryLabel" in g
    ink = "size: LabelsPhoneMetrics.minusInk" in rl and "minusInk: CGFloat = 22 * 15 / 24" in g
    return ok and ink, "condition chip in the second ink: %s; minus 15 across: %s" % (ok, ink)


def s_late_nil_window(src):
    """The sheet's own nil before the sheet just asked for has appeared is dropped (the previous sheet's late nil closed the sheet "Add a rule" had just opened, 23 Nov)."""
    st, sl, sh = src.get("LabelsContactsPhoneState+List.swift", ""), src.get("LabelStepPagesPhone.swift", ""), src.get("LabelRuleSheetPhone.swift", "")
    ok = ("state.sheetSaysClosed()" in sl and "if ruleSheetAppeared < ruleSheetAsked {" in st and "ruleSheetAsked += 1" in st
          and "ruleSheetAppeared = ruleSheetAsked" in st and "state.ruleSheetDidAppear()" in sh and "lateNilMs" not in st)
    return ok, "a nil before the asked sheet has appeared is dropped (a fact, no clock): %s" % ok


def s_engine_source(src):
    """The engine tag, the AI card's Who decides and the probe read one function, LabelsPhoneWords.engine, which reads the quick start's WelcomeSorting.now;
    none reads the core's decision setting alone (it says "Laya" on a phone that has no Mac)."""
    direct = [n for n, t in src.items() if n != "LabelsPhoneWords.swift" and "decisionModel()" in re.sub(r"//.*", "", t)]
    words = src.get("LabelsPhoneWords.swift", "")
    reads = "WelcomeSorting.now" in words and "case .rulesOnly: return provider(.rules)" in words
    return reads and not direct, "LabelsPhoneWords.engine reads WelcomeSorting.now and gives Rules for rulesOnly: %s; a file that reads the core's decision setting for the word: %s" % (reads, direct or "none")


def s_full_width(src):
    """A step page's column is as wide as the screen (frame maxWidth infinity, leading): a scroll view centres a narrower column, and a nearly empty
    page (the preview with nothing changed) then starts its title far from the gutter."""
    t = src.get("LabelStepPagesPhone.swift", "")
    m = re.search(r"struct LabelPageShell.*?\.scrollIndicators", t, re.S)
    ok = bool(m) and ".frame(maxWidth: .infinity, alignment: .leading)" in m.group(0)
    return ok, "the step pages' column is full width and leading: %s" % ok


def catalogue_languages():
    """key -> number of languages of the app's string catalogue (Sources/Resources/Localizable.xcstrings)."""
    if CATALOGUE_OVERRIDE[0] is not None:
        return CATALOGUE_OVERRIDE[0]
    with open(CATALOGUE, encoding="utf-8") as f:
        return {k: len(v.get("localizations", {})) for k, v in json.load(f)["strings"].items()}


def part_sentences(src):
    """Every literal sentence the part passes to Words.text, as the catalogue spells it (a sentence with an interpolation is not a key)."""
    out = set()
    for t in src.values():
        for m in re.finditer(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"', re.sub(r"//.*", "", t)):
            k = m.group(1)
            if "\\(" not in k:
                out.add(k.replace('\\"', '"').replace("\\n", "\n"))
    return out


ADDITIONS_OVERRIDE = [None]              # the self-test's own additions: key -> {language: value}


def part_additions():
    """The sentences this part's additions files hold in all 14 languages with no dash: key -> True. This is the ONE allowed read of `_captures` at run time
    (the class rule of the search and sign-in parts): a sentence the tree's catalogue lacks and these files hold is "awaiting the catalogue merge", not a
    failure. The strict judge stays the whole-app catalogue check on the merged tree."""
    if ADDITIONS_OVERRIDE[0] == "absent":
        return None
    if ADDITIONS_OVERRIDE[0] is not None:
        files = [ADDITIONS_OVERRIDE[0]]
    else:
        files = []
        folder = os.path.join(ROOT, "_captures", "labels")
        if not os.path.isdir(folder):
            return None                                   # a sparse checkout without `_captures`: the additions cannot be read
        for n in sorted(os.listdir(folder)):
            if n.startswith("catalogue-additions") and n.endswith(".json"):
                try:
                    with open(os.path.join(folder, n), encoding="utf-8") as f:
                        files.append({k: v.get("values", {}) for k, v in json.load(f).items()})
                except (OSError, ValueError):
                    pass
    ok = {}
    for f in files:
        for k, vals in f.items():
            if len(vals) >= 14 and all(isinstance(v, str) and v and not re.search(r"[‐-―−]| - ", v) for v in vals.values()):
                ok[k] = True
    return ok


def s_catalogue(src):
    """No sentence of the part stays English on a French phone: each literal sentence is a key of the string catalogue with 14 languages. A list in a
    lane report never stands for the catalogue."""
    cat = catalogue_languages()
    short = sorted(k for k in part_sentences(src) if cat.get(k, 0) < 14)
    held = part_additions()
    # ruling C7.1 (lead, 25 Nov): a tree with no `_captures/labels` (the sparse device tree) reads no additions, so a sentence missing from the
    # catalogue FAILS there too (the "awaiting the catalogue merge" path of 3a08275e5 is gone; on 33de9c68d no sentence of the part was missing)
    sparse = held is None
    if sparse:
        held = {}
    waiting = [k for k in short if k in held]
    failing = [k for k in short if k not in held]
    if failing:
        return False, "%d sentence(s) absent or short of 14 languages, in no additions file either%s: %s" % (
            len(failing), " (this tree has no `_captures/labels` to read)" if sparse else "", failing[:5])
    if waiting:
        return True, "awaiting the catalogue merge (held in 14 languages in this part's additions files): %s" % waiting
    return True, "every sentence of the part is a catalogue key in 14 languages"


def s_no_slider(src):
    bad = [n for n, t in src.items() if re.search(r"\bSlider\(|ai_scores|PhoneAiScore", re.sub(r"//.*", "", t))]
    return not bad, "no slider and no per-mail score: the contracts have no such read" if not bad else "a slider or a score read in %s" % bad


def s_no_typed_device(src):
    bad = [n for n, t in src.items() if re.search(r'"[^"\n]*(your Mac|This iPhone)[^"\n]*"', re.sub(r"//.*", "", t))]
    return not bad, "no typed device word: the tag and Who decides read the decision engine in force" if not bad else "typed device word in %s" % bad


def s_rest_facts(src):
    """Labels r3: the app serves its own rest sign for the place cases: the no-op door `test.settle` (its phases say the app is idle), every page of the part and
    the Rule sheet marked by LabelsPageMark (a copy counted from its appear to its disappear, no clock), and the page row serving the copies of the page on top."""
    ft, pr, rest = src.get("LabelsContactsPhoneFeature.swift", ""), src.get("LabelsContactsPhoneProbe.swift", ""), src.get("LabelsPhoneRest.swift", "")
    door = '"\\(ax).test.settle": { _ in true }' in ft
    served = 'row["top_copies"] = copies[top]?.count ?? 0' in pr and 'row["copies"] = copies.mapValues' in pr and 'row["top_key"] = top' in pr
    counted = ".onAppear { LabelsContactsPhoneState.shared.pageStands(key, copy) }" in rest and ".onDisappear { LabelsContactsPhoneState.shared.pageLeft(key, copy) }" in rest \
        and "pageCopies[key]?.remove(copy)" in rest and not re.search(r"Timer|asyncAfter|Task\.sleep|DispatchQueue", rest) \
        and 'if key == LabelsPhoneRestKey.sheet, pageCopies[key] == nil, ruleSheet == nil, !ruleSheetLeft {\n            ruleSheetLeft = true' in rest
    pages = ("LabelsListPhone.swift", "LabelPagePhone.swift", "LabelMailPhone.swift", "LabelStepPagesPhone.swift", "LabelRuleSheetPhone.swift")
    unmarked = [n for n in pages if ".labelsPageMark(" not in re.sub(r"//.*", "", src.get(n, ""))]
    # unit C7, rule A1: a copy that comes back gets back the box it stood in (its geometry did not change, so nothing else writes it again)
    code = re.sub(r"//.*", "", rest)
    kept = "if let box = pageBoxes.removeValue(forKey: copy) { pageKept[key] = (copy: copy, box: box) }" in code \
        and "if pageBoxes[copy] == nil, let kept = pageKept[key], kept.copy == copy { pageBoxes[copy] = kept.box }" in code
    return door and served and counted and kept and not unmarked, "the no-op door: %s; the page row serves the copies on top: %s; a copy counted from appear to disappear, no clock: %s; a copy come back gets its box back: %s; pages not marked: %s" % (
        door, served, counted, kept, unmarked or "none")


STATIC = [("IP-labels-src.ids", "every drawn control has an act, every act a drawn control", s_ids),
          ("IP-labels-src.no-literal-text", "no literal text in the views", s_no_literal_text),
          ("IP-labels-src.one-stack", "the part opens no NavigationStack", s_one_stack),
          ("IP-labels-src.no-size", "no screen size or device read for layout", s_no_size),
          ("IP-labels-src.no-slider", "no slider, no per-mail score", s_no_slider),
          ("IP-labels-src.no-typed-device", "no typed 'your Mac' or 'This iPhone'", s_no_typed_device),
          ("IP-labels-src.keys-once", "the keys are the frame's, drawn once", s_keys_once),
          ("IP-labels-src.top-keys", "every top key is drawn in the frame's key form, in the band above the title", s_top_keys),
          ("IP-labels-src.catalogue", "every sentence is a catalogue key in 14 languages", s_catalogue),
          ("IP-labels-src.full-width", "a step page's column is full width, its title at the gutter", s_full_width),
          ("IP-labels-src.list-frame44", "the list follows frame 44: left Edit, quiet note, capitals, line height, foot Back", s_list_frame44),
          ("IP-labels-src.frames-45-46", "frames 45 and 46: capitals, microphone, one-line rules, one caption, Read and Replied open", s_frames_45_46),
          ("IP-labels-src.rule-sheet", "the Rule sheet follows the kit's chip rule and the rule model", s_rule_sheet),
          ("IP-labels-src.frame48-eyebrows", "one eyebrow style; the trust card a reading; Who decides with a sign and a chevron", s_frame48_eyebrows),
          ("IP-labels-src.group-card", "the group card and its rows follow the board's .gl and .gr by the frame's names", s_group_card),
          ("IP-labels-src.boxes-45-48", "frames 45, 47, 48: paddings, sentence, tiles and the sheet follow the css", s_boxes_45_48),
          ("IP-labels-src.pitch-46-48", "list pitch 46, rule rows 42, the first card under the title", s_pitch_46_48),
          ("IP-labels-src.rule-row-height", "the rule row's minus is 32 laid out; the head card's lines hold 44", s_rule_row_height),
          ("IP-labels-src.step-height-focus", "the step texts are framed; the sheet's focus is asked after the first pass", s_step_height_focus),
          ("IP-labels-src.no-swallowed-code", "no call hides after a // on its line; the field takes its focus", s_no_swallowed_code),
          ("IP-labels-src.no-double-declaration", "no static name is declared twice in a file", s_no_double_declaration),
          ("IP-labels-src.sheet-left-fact", "the sheet serves that it has finished leaving", s_sheet_left_fact),
          ("IP-labels-src.row-tops", "the list rows serve their tops on the labels rows", s_row_tops_served),
          ("IP-labels-src.focus-retry", "the sheet's field asks for its focus until it holds it", s_focus_retry),
          ("IP-labels-src.sheet-wait-rows", "the sheet serves chip tops and a focus-gated row, at the large detent", s_sheet_wait_rows),
          ("IP-labels-src.no-hand-colour", "no colour is typed by hand", s_no_hand_colour),
          ("IP-labels-src.types-file", "the type sizes live in a tokens-only file", s_types_file),
          ("IP-labels-src.typed-value-ink", "the typed value is in the text colour", s_typed_value_ink),
          ("IP-labels-src.caption-30", "a caption is 30 in and 12.5", s_caption_30),
          ("IP-labels-src.row-sign-box", "a list line sign box is the drawn one", s_row_sign_box),
          ("IP-labels-src.step-sides", "a step card pads 14 and 12", s_step_sides),
          ("IP-labels-src.rule-chip-ink", "the condition chip is quiet; the minus is 15", s_rule_chip_ink),
          ("IP-labels-src.late-nil-window", "a nil right after an opening is dropped", s_late_nil_window),
          ("IP-labels-src.engine-source", "the engine word is read from the quick start's own state", s_engine_source),
          ("IP-labels-src.rest-facts", "the app serves its own rest sign: the no-op door and each page's drawn copies", s_rest_facts)]


def run_static(folder):
    src = source_text(folder)
    return [(cid, "ok" if ok else "FAIL", "%s :: %s" % (name, detail)) for cid, name, fn in STATIC for ok, detail in [fn(src)]]


def run_driven(phone, clock):
    out = []
    for cid, name, fn in DRIVEN:
        d = Drive(phone, clock)
        try:
            ok, detail = fn(d)
            out.append((cid, "ok" if ok else "FAIL", "%s :: %s" % (name, detail)))
        except Refused as e:
            out.append((cid, "FAIL", "%s :: refused: %s" % (name, e)))
        except NotJudged as e:
            out.append((cid, "NOT JUDGED", "%s :: %s" % (name, e)))
        except AtRestFail as e:
            out.append((cid, "FAIL", "%s :: %s" % (name, e)))
        except (KeyError, IndexError, TypeError, ValueError, StopIteration) as e:
            out.append((cid, "FAIL", "%s :: unreadable: %s %s" % (name, type(e).__name__, e)))
        except Exception as e:                                  # Unreadable from lib.ctl: the read failed, the case is not judged
            out.append((cid, "NOT JUDGED", "%s :: %s" % (name, e)))
        try:
            d.leave()
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------------------------- the stand-in phone (the acceptance as a model)
class Unmeasured(Exception):
    """The stand-in's answer for a box nothing on its screen carries (the real socket's `no measurement at ...`)."""


# the stand-in's motion (labels r3): what the six device runs of 23 and 24 Nov show (_captures/labelsphone/lead-r1): a page read while it still moves
# stands 499 above its rest (box-steps y -226.5 for 272.5, box-rulings 84.6 for 583.6, box-page's head read before its Meaning card: gap 511 for 12),
# a rule line 201 left of it (value chip end 143 for 344, minus centre 161 for 362: one shift, no scale)
MOVE_DY, MOVE_DX = -499.0, -201.0
REST_MUTS = {"slow", "rests-wrong", "never-rests"}       # a stand-in that moves after each act; "never-rests" never stops
# round 2 (device run 1 of 8d95521bb, _captures/labelsphone/lead-r2): the figures that run served, served again by the `r2-values` stand-in
R2_BOXES = {".rule.0.value.box": dict(h=32, w=204, x=140, y=190.33333333333331), ".rule.0.remove.box": dict(h=32, w=24, x=350, y=190.40299479166666),
            ".chain.entry.rule.add.box": dict(h=37.59960937499997, w=346, x=28, y=227.65299479166666), ".chain.entry.head.box": dict(h=19.152994791666657, w=346, x=28, y=166)}
R2_PAGE_BOX = [0, 62, 402, 778]
R2_OFF_BOX = [-201, -437, 402, 874]          # the same run's box-head and box-steps: idle, one copy, two equal reads, off its place


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += max(0.0, d)


class StandIn:
    """The labels screen as the acceptance says it behaves; each mutant is one way a wrong build behaves. No app, no engine: the counts are the fixture's."""
    def __init__(self, mut=()):
        self.mut = set(mut)
        self.surface, self.overlay = "iphone-inbox", None
        self.path, self.editing, self.finding, self.find, self.lifted, self.typed = [], False, False, "", None, ""
        self.header_editing = False
        self.never_open = "sheet-never-opens" in self.mut
        self.sheet = None                                  # the Rule sheet: the index of the rule it edits, or None
        owner = [dict(id=i, name=n, parent=p, depth=dp, pinned=pn, kind="owner") for i, n, p, dp, pn in OWNER]
        self.labels = [dict(id=i, name=n, parent=None, depth=1, pinned=False, kind="builtIn") for i, n in BUILTIN] + owner
        self.mail = {l["id"]: [] for l in self.labels}
        self.saved, self.draft, self.editor, self.offer, self.result = {}, {}, None, None, None
        self.refused = set()
        for l in self.labels:
            self.saved[l["id"]] = dict(ai_on=l["id"] != slug("Tenders"), rows=[], mode=MODE_ALL)
        sup = slug("Suppliers")
        self.saved[sup] = dict(ai_on=False, mode="any", rows=[dict(kind="domain", op="is", values=[DOMAIN]), dict(kind="subject", op="contains", values=["quote"])])
        self.mail[sup] = [m["id"] for m in MAILS if m["from"].endswith("@" + DOMAIN) or "quote" in m["subject"]]
        self.rulings_ids = [m["id"] for m in FLOW_EXAMPLE[:8]]
        self.motion, self.reads = 0, 0                  # reads left before the page stands; reads made (a page that never rests moves on each)
        self.frozen, self.frozen_empties = None, 0      # `stuck-under-sheet`: the drawn stack's pages while it no longer follows the path
        self.closed_by_done = False                     # the Rule sheet was last closed by its Done door
        self.unboxed = set()                            # `box-dropped-on-return` (the app of 08a0f17ac): pages come back to, whose copy lost its box

    # -- motion and rest (labels r3)
    def moving(self):
        return "never-rests" in self.mut or self.motion > 0

    def tick(self):
        """One read or no-op of the drive: a moving page goes one step on."""
        self.reads += 1
        if self.motion > 0:
            self.motion -= 1

    def shift(self):
        """(dx, dy) of the page as read now: its motion, or none at rest; a page that never rests swings between two places."""
        if "never-rests" in self.mut:
            return (MOVE_DX, MOVE_DY) if self.reads % 2 else (0.0, 0.0)
        return (MOVE_DX, MOVE_DY) if self.motion > 0 else (0.0, 0.0)

    def phases(self):
        """The socket's phases of the last event: the main thread busy while the page moves (or always, `busy-still`)."""
        busy = self.moving() or "busy-still" in self.mut
        return {"arrival.queue": 31.0 if busy else 0.4, "update.queue": 18.0 if busy else 0.3, "dispatch": 0.1}

    def copies(self):
        """The page row's rest facts: the copies of the page on top (two while one leaves) and of the sheet."""
        two = self.moving() or "two-copies" in self.mut
        kind = self.path[-1][0] if self.path else "list"
        top = "list" if kind == "list" else "%s:%s" % (kind, self.path[-1][1])
        out = {top: 2 if two else 1}
        if self.frozen is not None:                      # the stack draws what it drew when it stopped following the path
            out = {k: 1 for k in self.frozen}
        if self.sheet is not None:
            out["sheet"] = 2 if two else 1
        elif self.moving():
            out["sheet"] = 1                                 # a closed sheet still leaving
        return top, out

    # -- the app's state
    def uistate(self):
        return {"surface": self.surface, "overlay": self.overlay}

    def measure(self, ax):
        """The box as read now: the rest box moved by the page's motion; `rests-wrong` rests where the device read it moving (the Meaning card 499 low, the
        rule line 201 left)."""
        if self.frozen is not None and self.copies()[0] not in self.frozen:
            raise Unmeasured("no measurement at %s: nothing on screen carries that id" % ax)
        f = dict(self.rest_box(ax))
        dx, dy = self.shift()
        self.tick()
        if "rests-wrong" in self.mut:
            if ax.endswith(".label.meaning.card"):
                f["y"] += -MOVE_DY
            if ax.endswith(".value.box") or ax.endswith(".remove.box"):
                f["x"] += MOVE_DX
        if ax.endswith(".value.box") or ax.endswith(".remove.box") or ax.endswith(".chain.entry.head.box") or ax.endswith(".rule.add.box"):
            f["x"] += dx
        else:
            f["y"] += dy
        return f

    def rest_box(self, ax):
        """Boxes as the acceptance draws them; each mutant is this build's wrong number (head 75, step pitch 78, chip rows 52). `r2-values`: the rule line's
        four boxes as device run 1 of 8d95521bb read them, the ruling lines as the round 1 runs read them at rest."""
        if "r2-values" in self.mut:
            for end, b in R2_BOXES.items():
                if ax.endswith(end):
                    return b
            if ax.startswith(S + ".ai.ruling.") and self.editor:
                return dict(x=16, y=583.6 + int(ax.rsplit(".", 1)[1]) * 57.3, w=370, h=57.3)
        if ax == S + ".label.head" and self.editor:
            return dict(x=16, y=116, w=370, h=75 if "box-head-75" in self.mut else (71.5 if "box-page-old" in self.mut else 72.5))
        if ax.startswith(S + ".step.") and ax.endswith(".card") and self.editor:
            i = ["entry", "ai", "exit"].index(ax.split(".")[-2])
            return dict(x=16, y=280.5 + i * (78 if "box-steps-78" in self.mut else (75.7 if "box-steps-65" in self.mut else 73.75)), w=370, h=65.7 if "box-steps-65" in self.mut else 64)
        if ax == S + ".label.meaning.card" and self.editor:
            return dict(x=16, y=116 + (71.5 if "box-page-old" in self.mut else 72.5) + (11 if "box-page-old" in self.mut else 12), w=370, h=70)
        old = "box-rule-old" in self.mut
        if ax.endswith(".rule.0.value.box"):
            return dict(x=60, y=229, w=((307.5 if old else 343.5) - 60) * (0.42 if "box-rule-scaled" in self.mut else 1), h=32)
        if ax.endswith(".chain.entry.head.box"):
            return dict(x=28, y=229 + 16 - 30.5 - 10 + (1.5 if "box-caption-old" in self.mut else 0), w=200, h=20)
        if ax.endswith(".rule.0.remove.box"):
            return dict(x=337 if old else 352, y=229, w=22 if old else 22, h=32)
        if ax.endswith(".chain.entry.rule.add.box"):
            return dict(x=28, y=245 + (47.5 if old else 39) - 10, w=80, h=20)
        if ax.startswith(S + ".ai.ruling.") and self.editor:
            return dict(x=16, y=400 + int(ax.rsplit(".", 1)[1]) * (60.5 if "box-rulings-60" in self.mut else 57), w=370, h=57)
        if ".kind." in ax and ax.endswith(".box") and self.sheet is not None:
            i = RULE_KINDS.index(ax.split(".kind.")[1][:-4])
            return dict(x=22 + 90 * (i % 4), y=200 + (i // 4) * (52 if "box-chips-52" in self.mut else 42), w=80, h=34)
        raise Unmeasured("no measurement at %s: nothing on screen carries that id" % ax)

    def type(self, t):
        self.typed = t

    def take(self):
        t, self.typed = self.typed, ""
        return t

    def fixture(self, *a):
        if a[0] == "filing-refuse":
            self.refused.add(a[1])
        if a[0] == "reset" and "reset-keeps" not in self.mut:
            self.surface, self.overlay, self.path = "iphone-inbox", None, []
            self.editing, self.finding, self.find, self.lifted, self.header_editing, self.editor = False, False, "", None, False, None
            self.sheet = None

    def core(self, path):
        p = path.split("/")
        lid = p[1] if len(p) > 1 else ""
        if p[:1] == ["label"] and p[2:4] == ["flow", "counts"]:
            n = len(self.mail.get(lid, []))
            return {"caught_by_entry": n, "sorted_by_ai": n if self.saved[lid]["ai_on"] else 0, "kept_by_exit": n, "sent_to_fallback": 0, "waiting_for_ai": 0}   # parsed, as the real socket serves it
        if p[:1] == ["label"] and p[2:4] == ["flow", "ai_enabled"]:
            return self.saved[lid]["ai_on"]
        if p[:1] == ["label"] and p[2:4] == ["flow", "ai_refusal"]:
            if lid == "social":
                return dict(code="ai_under_trust", highest_percent=58, judged=42, trust_percent=80, words="x")
            return None
        return None

    def matches(self, rows, mode):
        live = [r for r in rows if r["values"]]
        if not live:
            return []

        def hit(m, r):
            v = r["values"][0].lower()
            ok = m["from"].endswith("@" + v) if r["kind"] == "domain" else v in m["subject"]
            return ok if r["op"] in ("is", "contains") else not ok
        pick = any if mode == "any" else all
        return [m["id"] for m in MAILS if pick(hit(m, r) for r in live)]

    # -- clicks
    def click(self, ax):
        fn = self.controls().get(ax)
        if fn is None:
            raise Refused("no control %s" % ax)
        depth = len(self.path)
        fn()
        if len(self.path) > depth:                           # a page pushed is a new copy: its box is written by its first geometry
            self.unboxed.discard(self.copies()[0])
        if ax == S + ".test.settle":
            self.tick()
            if self.frozen is not None and self.path:
                self.path = self.path[:len(self.frozen)]     # the stack, settling, writes back the path it draws
        elif self.mut & REST_MUTS:
            self.motion = 2                                  # the act's page moves for the next two reads

    def controls(self):
        c = {}
        if self.surface == "iphone-inbox":
            c["iphone-inbox.back"] = lambda: setattr(self, "surface", "iphone-mailboxes")
            return c
        if self.surface == "iphone-mailboxes":
            c["iphone-mailboxes.labels"] = self.open_list
            return c
        c[S + ".back"] = self.back
        c[S + ".key.way-out"] = self.back
        c[S + ".test.settle"] = lambda: None                 # the no-op door: its phases say whether the app is idle
        kind = self.path[-1][0] if self.path else "list"
        {"list": self.list_controls, "label": self.label_controls, "entry": self.entry_controls, "ai": self.ai_controls, "preview": lambda c: None, "mail": lambda c: None}[kind](c)
        return c

    def open_list(self):
        self.surface, self.overlay, self.path = "iphone-labels-contacts", S, []
        self.unboxed.discard("list")                         # the list drawn anew: a new copy, its box written by its first geometry

    def back(self):
        if not self.path:
            self.surface, self.overlay, self.editing = "iphone-mailboxes", None, False
            return
        if "stuck-under-sheet" in self.mut and self.sheet is not None and self.frozen is None:
            self.frozen, self.frozen_empties = ["%s:%s" % self.path[0]], 0      # the pop under the sheet is dropped: the stack keeps the label's page
        self.path.pop()
        if "box-dropped-on-return" in self.mut:              # 08a0f17ac: the copy come back to is counted again, its box was dropped when it was covered
            self.unboxed.add(self.copies()[0])
        self.sheet = None                                    # a page that leaves takes its Rule sheet with it (the app's setPath closes it)
        if self.frozen is not None and not self.path:
            self.frozen_empties += 1
            if self.frozen_empties >= 2:                     # the device's next place case found its pages drawn again
                self.frozen = None
        if not any(k in ("label", "entry", "ai", "exit", "preview", "mail") for k, _ in self.path):
            self.editor, self.header_editing = None, False

    def lab(self, lid):
        return next(l for l in self.labels if l["id"] == lid)

    def pin(self, l):
        if "control-dead" not in self.mut:
            l["pinned"] = not l["pinned"]

    def list_controls(self, c):
        c[S + ".key.tools.0"] = lambda: setattr(self, "editing", not self.editing)
        c[S + ".key.field"] = lambda: setattr(self, "finding", True)
        c[S + ".find"] = lambda: (setattr(self, "finding", True), setattr(self, "find", self.take() or self.find))
        if self.find and not any(l["name"].lower() == self.find.lower() for l in self.labels):
            c[S + ".list.new"] = lambda: self.new_label(self.find)
        c[S + ".key.field-key"] = lambda: self.new_label(self.find or "New label")
        for l in self.labels:
            c[S + ".list.label." + l["id"]] = lambda l=l: self.open_label(l["id"])
            c[S + ".list.pin." + l["id"]] = lambda l=l: self.pin(l)
            if ((self.editing or not self.mut & {"handles-edit-only", "drag-edit-only"}) and not ("tabs-no-handle" in self.mut and l["kind"] != "owner")):
                c[S + ".list.handle." + l["id"]] = lambda l=l: setattr(self, "lifted", l["id"])
                for z in ("before", "into", "after"):
                    c[S + ".list.label.%s.drop-%s" % (l["id"], z)] = lambda l=l, z=z: self.drop(l["id"], z)

    def drop(self, over, zone):
        if "drag-writes-nothing" in self.mut or not self.lifted or self.lifted == over:
            return
        mover = next(l for l in self.labels if l["id"] == self.lifted)
        self.labels.remove(mover)
        i = next(k for k, l in enumerate(self.labels) if l["id"] == over)
        self.labels.insert(i if zone == "before" else i + 1, mover)
        self.lifted = None

    def new_label(self, name):
        i = slug(name)
        self.labels.append(dict(id=i, name=name, parent=None, depth=1, pinned=False, kind="owner"))
        self.saved[i], self.mail[i] = dict(ai_on=True, rows=[], mode=MODE_ALL), []
        self.find, self.finding = "", False
        self.open_label(i)
        self.header_editing = name == "New label"

    def open_label(self, lid):
        self.path = self.path + [("label", lid)]
        self.editor = lid
        s = self.saved[lid]
        self.draft = dict(ai_on=s["ai_on"], rows=[dict(r, values=list(r["values"])) for r in s["rows"]], mode=s["mode"], name=self.lab(lid)["name"], colour=None, others=0)

    def live_rows(self, rows):
        return [(r["kind"], r["op"], tuple(r["values"])) for r in rows if r["values"]]

    def dirty(self):
        s = self.saved[self.editor]
        return bool(self.draft["ai_on"] != s["ai_on"] or self.live_rows(self.draft["rows"]) != self.live_rows(s["rows"]) or self.draft["colour"])

    def label_controls(self, c):
        lid = self.editor
        c[S + ".label.edit"] = lambda: setattr(self, "header_editing", not self.header_editing)
        c[S + ".label.mail"] = lambda: self.path.append(("mail", lid))
        c[S + ".preview.open"] = lambda: self.path.append(("preview", lid))
        c[S + ".key.field-key"] = lambda: self.path.append(("preview", lid))
        c[S + ".key.act"] = self.save
        if self.header_editing:
            for i in range(6):
                c[S + ".label.colour.%d" % i] = lambda i=i: self.draft.update(colour="#%d" % i)
        for k in ("entry", "ai", "exit"):
            c[S + ".step." + k] = lambda k=k: self.path.append((k, lid))
            c[S + ".step.%s.switch" % k] = lambda k=k: self.draft.update(ai_on=not self.draft["ai_on"]) if k == "ai" else None
        if self.offer:
            c[S + ".offer.notnow"] = lambda: setattr(self, "offer", None)
            c[S + ".offer.rerun"] = self.rerun

    def preview(self):
        lid = self.editor
        now = set(self.mail[lid])
        if self.live_rows(self.draft["rows"]):
            want = set(self.matches(self.draft["rows"], self.draft["mode"]))
        else:
            want = set(now) if not self.saved[lid]["rows"] else set()
        join, leave = sorted(want - now), sorted(now - want)
        if "preview-unlike-save" in self.mut and join:
            join = join + ["extra"]
        return join, leave, sorted(now & want)

    def save(self):
        if not self.dirty():
            return
        join, leave, stay = self.preview()
        self.saved[self.editor] = dict(ai_on=self.draft["ai_on"], rows=[dict(r) for r in self.draft["rows"] if r["values"]], mode=self.draft["mode"])
        if "preview-unlike-save" in self.mut and join and join[-1] == "extra":
            join = join[:-1]
        self.offer = dict(filed=len(self.mail[self.editor]), join=len(join), leave=len(leave), stay=len(stay), plan=(join, leave))

    def rerun(self):
        join, leave = self.offer["plan"]
        self.mail[self.editor] = [m for m in self.mail[self.editor] if m not in leave] + join
        self.offer, self.result = None, dict(filed=len(join))

    def set_value(self, r):
        r.update(values=[self.take()])

    def entry_controls(self, c):
        rows = self.draft["rows"]
        c[S + ".key.act"] = self.back
        c[S + ".chain.add"] = lambda: self.draft.update(others=self.draft["others"] + 1)
        for key in ["entry"] + ["other%d" % (n + 1) for n in range(self.draft["others"])]:
            p = S + ".chain." + key
            c[p + ".match.all"] = lambda: self.draft.update(mode="all")
            c[p + ".match.any"] = lambda: self.draft.update(mode="any")
            c[p + ".facts"] = lambda: None
            if key != "entry":
                c[p + ".remove"] = lambda: self.draft.update(others=self.draft["others"] - 1)
        c[S + ".chain.entry.rule.add"] = lambda: (rows.append(dict(kind="domain", op="is", values=[])), setattr(self, "sheet", None if self.never_open else len(rows) - 1), setattr(self, "closed_by_done", False))
        for i, r in enumerate(rows):
            q = "%s.chain.entry.rule.%d" % (S, i)
            c[q + ".remove"] = lambda r=r: (rows.remove(r), setattr(self, "sheet", None))
            c[q + ".open"] = lambda i=i: setattr(self, "sheet", i)
            if self.sheet != i:
                continue                                    # the sheet's own controls exist only while the sheet is open on this rule
            c[q + ".sheet.done"] = lambda: (setattr(self, "sheet", None), setattr(self, "closed_by_done", True))
            c[q + ".value"] = lambda r=r: self.set_value(r)
            for k in ("domain", "from", "subject", "body", "account", "to", "cc", "listHeader"):
                c[q + ".kind." + k] = lambda r=r, k=k: r.update(kind=k, op="is" if k in ("domain", "account") else "contains")
            for o in (("is", "is_not") if r["kind"] in ("domain", "account") else ("contains", "does_not_contain")):
                c[q + ".op." + o] = lambda r=r, o=o: r.update(op=o)

    def ai_controls(self, c):
        lid = self.editor
        c[S + ".key.act"] = self.back
        c[S + ".ai.who.open"] = lambda: None
        for k in ("subject", "body", "rest_of_thread", "attachments"):
            c[S + ".ai.reads." + k] = lambda k=k: self.draft.setdefault("reads", {}).update({k: not self.draft.get("reads", {}).get(k, False)})

    # -- rows
    def rows(self, ax):
        kind = self.path[-1][0] if self.path else "list"
        lid = self.editor
        if ax == FRAME_ROW:                              # the frame's row: the window's safe box, no keyboard
            sx, sy, sw, sh = R2_PAGE_BOX if self.mut & {"r2-values", "off-place"} else [0.0, 0.0, 402.0, 874.0]
            return [dict(safe_x=sx, safe_y=sy, safe_w=sw, safe_h=sh, keyboard_y=0, keyboard_h=0)]
        if ax == S + ".page":
            parent = "Labels" if "parent-always-labels" in self.mut or len(self.path) < 2 else next(l["name"] for l in self.labels if l["id"] == self.path[-2][1])
            top, copies = self.copies()
            box = R2_OFF_BOX if "off-place" in self.mut else (R2_PAGE_BOX if "r2-values" in self.mut else [0.0, 0.0, 402.0, 874.0])
            return [dict(kind=kind if self.surface == "iphone-labels-contacts" else "closed", depth=len(self.path), overlay=self.overlay, label_id=lid, editor_open=bool(lid), parent_title=parent,
                         top_key=top, top_copies=copies.get(top, 0), copies=copies, top_box=None if copies.get(top, 0) != 1 or top in self.unboxed else box)]
        if ax == S + ".list":
            alone = bool(self.mut & {"alone", "alone-says-laya"})            # a phone that works alone with its rules only: who: rulesOnly
            word = "Laya" if "alone-says-laya" in self.mut or not alone else "Rules"
            return [dict(editing=self.editing, finding=self.finding, find=self.find, engine="Sorted by " + word, who_state="rulesOnly" if alone else "mac")]
        if ax == S + ".labels":
            dy = self.shift()[1] + (MOVE_DY if "rests-wrong" in self.mut else 0)
            self.tick()
            return [dict(id=l["id"], name=l["name"].replace("é", "?") if "accents-lost" in self.mut else l["name"], depth=l["depth"], pinned=l["pinned"],
                         section="yours" if l["kind"] == "owner" else "tabs",
                         top=dy + (459.5 if l["kind"] == "owner" else 233) - GLOBAL_ORIGIN_PT - (14 if "box-home-high" in self.mut else 0) + 46 * [x for x in self.labels if (x["kind"] == "owner") == (l["kind"] == "owner")].index(l),
                         colour=COLOURS.get(l["name"]) if l["kind"] == "owner" else None,
                         mark="dot" if "marks-all-dots" in self.mut or (l["kind"] == "owner" and COLOURS.get(l["name"])) else "tag",
                         handle=bool(((self.editing or "handles-edit-only" not in self.mut) and not ("tabs-no-handle" in self.mut and l["kind"] != "owner")))) for l in self.labels]
        if ax == S + ".label" and lid:
            row = dict(id=lid, name=self.draft["name"], mail=len(self.mail[lid]), dirty=self.dirty(), header_editing=self.header_editing, colour=self.draft["colour"])
            if ("edit-note-missing" not in self.mut and design_answer() != "drop") or "edit-note-shown" in self.mut:
                row["edit_note"] = EDIT_NOTE
            return [row]
        if ax == S + ".steps" and lid:
            n = len(self.mail[lid])
            on = self.saved[lid]["ai_on"]
            ai = "" if "step-count-missing" in self.mut else "%d accepted" % (n if on else 0)
            return [dict(step="entry", title="Entry rules", count="picks %d" % n), dict(step="ai", title="AI sorting", count=ai),
                    dict(step="exit", title="Exit filter", count="keeps %d of %d" % (n, n if on else n))]
        if ax == S + ".rules" and lid:
            return [dict(chain="entry", index=i, kind=r["kind"], field=r["kind"].title(), op=r["op"], condition=r["op"], values=r["values"],
                         menus=1 if "one-menu-per-row" in self.mut else 2, remove=not ("first-remove-hidden" in self.mut and i == 0)) for i, r in enumerate(self.draft["rows"])]
        if ax == S + ".rulesheet":
            if self.sheet is None or self.sheet >= len(self.draft.get("rows", [])):
                return [dict(open=False, target_set=False, left=not ("sheet-left-unsaid" in self.mut and self.closed_by_done))]   # 8d95521bb: Done closed it, nothing said it left
            r = self.draft["rows"][self.sheet]
            dy = self.shift()[1]
            self.tick()
            ops = ("is", "is_not") if r["kind"] in ("domain", "account") else ("contains", "does_not_contain")
            return [dict(open=True, title="Rule", rule="%s.chain.entry.rule.%d" % (S, self.sheet),
                         chip_tops=[dy + 200 + (i // 4) * (52 if "box-chips-52" in self.mut else 42) for i, _k in enumerate(RULE_KINDS)],
                         field_ids=[k for k in RULE_KINDS if "sheet-fields-short" not in self.mut or k != "listHeader"], field_on=r["kind"],
                         condition_ids=list(ops), condition_on=r["op"], value=", ".join(r["values"]), focused="sheet-unfocused" not in self.mut)]
        if ax == S + ".chains" and lid:
            return [dict(key="entry")] + [dict(key="other%d" % (n + 1)) for n in range(self.draft["others"])]
        if ax == S + ".entry" and lid:
            n = len(self.mail[lid]) if "count-stays" in self.mut else len(self.matches(self.draft["rows"], self.draft["mode"]))
            return [dict(count=n, line="These rules pick %d messages." % n, counting=False, bold="" if "note-plain" in self.mut else "%d messages" % n)]
        if ax == S + ".preview" and lid:
            j, l, s = self.preview()
            return [dict(has=self.dirty() or bool(self.saved[lid]["rows"]), join=len(j), leave=len(l), stay=len(s))]
        if ax == S + ".preview.rows" and lid:
            j, l, s = self.preview()
            return [dict(edge="join", id=i) for i in j] + [dict(edge="leave", id=i) for i in l]
        if ax == S + ".offer" and lid:
            o = self.offer
            if o and not o.get("read"):                    # the app opens the offer with its counts at 0 and settles them when the core's preview lands
                o["read"] = True
                return [dict(open=True, join=0, leave=0)]
            return [dict(open=bool(o), join=o["join"] if o else 0, leave=o["leave"] if o else 0)]
        if ax == S + ".ai" and lid:
            level = 50 if "trust-line-wrong" in self.mut else trust_level()
            row = dict(trust=level, trust_line="The AI files a mail from %d %%" % level, reads=self.draft.get("reads", {}), refusal=None)
            for k in ("subject", "body", "rest_of_thread", "attachments"):
                row["reads"].setdefault(k, k in ("subject", "body"))
            if lid == "social":
                row["refusal"] = "The AI is not sure." if "refusal-without-numbers" in self.mut else "The AI judged 42 mails and was sure of none: its best was 58 %, and it files from 80 %."
            return [row]
        if ax == S + ".ai.rulings" and lid:
            out = []
            for i in self.rulings_ids:
                v = "could_not_sort" if i in self.refused else "yes"
                if i in self.refused and "failed-answer-is-no" in self.mut:
                    v = "no"
                out.append(dict(id=i, verdict=v))
            return out
        return []


# ---------------------------------------------------------------------------------------------- the self-test
MUTANTS = {
    "drag-writes-nothing": "IP-labels-1.drag", "tabs-no-handle": "IP-labels-1.edit-handles", "handles-edit-only": "IP-labels-1.edit-handles", "drag-edit-only": "IP-labels-1.drag", "accents-lost": "IP-labels-1.list",
    "step-count-missing": "IP-labels-1.steps", "one-menu-per-row": "IP-labels-2.rule-line", "first-remove-hidden": "IP-labels-2.rule-line", "sheet-fields-short": "IP-labels-2.rule-sheet",
    "count-stays": "IP-labels-2.count", "preview-unlike-save": "IP-labels-2.preview-save", "failed-answer-is-no": "IP-labels-3.failed-not-no",
    "refusal-without-numbers": "IP-labels-3.refusal", "trust-line-wrong": "IP-labels-3.trust", "edit-note-shown": "IP-labels-4.edit-on-mac-line", "edit-note-missing": "IP-labels-4.edit-on-mac-line",
    "control-dead": "IP-labels-5.controls", "reset-keeps": "IP-labels-6.reset", "box-head-75": "IP-labels-7.box-head", "box-steps-78": "IP-labels-7.box-steps", "box-steps-65": "IP-labels-7.box-steps", "sheet-unfocused": "IP-labels-7.sheet-focus", "box-chips-52": "IP-labels-7.box-chips", "box-home-high": "IP-labels-7.box-home", "box-rulings-60": "IP-labels-7.box-rulings", "box-page-old": "IP-labels-7.box-page", "box-rule-old": "IP-labels-7.box-rule-line", "box-caption-old": "IP-labels-7.box-rule-line", "box-rule-scaled": "IP-labels-7.box-rule-line", "sheet-never-opens": "IP-labels-2.preview-save", "note-plain": "IP-labels-7.note-bold", "parent-always-labels": "IP-labels-1.parent", "alone-says-laya": "IP-labels-1.engine", "marks-all-dots": "IP-labels-1.marks",
    "box-dropped-on-return": "IP-labels-7.box-after-return",
    "sheet-left-unsaid": "IP-labels-7.box-rule-line",
}
SOURCE_MUTANTS = {
    "id-renamed": ("IP-labels-src.ids", lambda t: t.replace('"\\(ax).edit")', '"\\(ax).editx")')),
    "literal-word": ("IP-labels-src.no-literal-text", lambda t: t.replace("LabelsTopBar(acts:", 'Text("Hello"); LabelsTopBar(acts:', 1)),
    "second-stack": ("IP-labels-src.one-stack", lambda t: t.replace("ZStack(alignment: .top) {", "NavigationStack { ZStack(alignment: .top) {", 1)),
    "second-back": ("IP-labels-src.keys-once", lambda t: t.replace("private var topBar: some View {", "private var topBar: some View {\n        let _ = PhoneBackButton { }", 1)),
    "slider-drawn": ("IP-labels-src.no-slider", lambda t: t.replace("private var trust: some View {", "private var trust: some View {\n        let _ = Slider(value: .constant(0.5))", 1)),
    "typed-device": ("IP-labels-src.no-typed-device", lambda t: t.replace("private var topBar: some View {", 'private var topBar: some View {\n        let _ = "Sorted by your Mac"', 1)),
    "key-form-lost": ("IP-labels-src.top-keys", lambda t: t.replace("PhoneTopLine(surface:", "PlainBar(surface:")),
    "plain-top-key": ("IP-labels-src.top-keys", lambda t: t.replace("PhoneTopAct(id: LabelsPhoneKeys.id(.act), word: \"Save\", emphasized: true)", "PlainKey(id: LabelsPhoneKeys.id(.act), word: \"Save\")")),
    "band-back": ("IP-labels-src.top-keys", lambda t: t.replace("            .scrollIndicators(.hidden)\n        }\n        .onAppear { WelcomeSorting", "            .scrollIndicators(.hidden)\n            .overlay(alignment: .top) { topBar }\n        }\n        .onAppear { WelcomeSorting", 1)),
    "engine-from-core": ("IP-labels-src.engine-source", lambda t: t.replace("case .rulesOnly: return provider(.rules)", "case .rulesOnly: return provider(.local)")),
    "column-narrow": ("IP-labels-src.full-width", lambda t: t.replace(".frame(maxWidth: .infinity, alignment: .leading)     // a page", "// a page")),
    "sentence-uncatalogued": ("IP-labels-src.catalogue", lambda t: t.replace('Words.text("Meaning")', 'Words.text("Meaning, not in the catalogue")')),
    "title-line-again": ("IP-labels-src.list-frame44", lambda t: t.replace("PhoneTitleLine(title: LabelsWords.labels)", "PhoneTitleLine(title: LabelsWords.labels, line: (\"x\", \"y\"))")),
    "count-captions": ("IP-labels-src.list-frame44", lambda t: t.replace("PhoneSectionTitle(LabelsPhoneWords.tabs, caps: true)", "PhoneSectionTitle(LabelsPhoneWords.tabs, trailing: \"4\")")),
    "tall-row": ("IP-labels-src.list-frame44", lambda t: t.replace(".phoneGroupRow()", ".padding(.vertical, 20)")),
    "contact-no-foot": ("IP-labels-src.list-frame44", lambda t: t.replace("return PhoneKeySet(surface: surface, keys: [back])      //", "return nil      //")),
    "handle-second-ink": ("IP-labels-src.list-frame44", lambda t: t.replace(".foregroundStyle(WhooshPalette.tertiaryLabel)       // `.s1 .hd`", ".foregroundStyle(WhooshPalette.secondaryLabel)       // `.s1 .hd`")),
    "pin-big": ("IP-labels-src.list-frame44", lambda t: t.replace("PhoneType.footnote.size, weight: .light", "PhoneType.body.size, weight: .regular")),
    "list-gap-8": ("IP-labels-src.list-frame44", lambda t: t.replace("VStack(alignment: .leading, spacing: 0) {       // the board stacks", "VStack(alignment: .leading, spacing: WhooshSpacing.s8) {       // the board stacks")),
    "chip-36": ("IP-labels-src.frames-45-46", lambda t: t.replace("minHeight: PhoneMetrics.segmentHeight", "minHeight: PhoneMetrics.trackHeight")),
    "pin-24": ("IP-labels-src.list-frame44", lambda t: t.replace("LabelsPhoneMetrics.pinGlyph", "WhooshSpacing.s24")),
    "chip-32": ("IP-labels-src.rule-sheet", lambda t: t.replace("minHeight: LabelsPhoneMetrics.chip", "minHeight: PhoneMetrics.segmentHeight")),
    "input-44": ("IP-labels-src.rule-sheet", lambda t: t.replace("minHeight: LabelsPhoneMetrics.inputHeight", "minHeight: PhoneMetrics.roundButton")),
    "pill-grey": ("IP-labels-src.frame48-eyebrows", lambda t: t.replace("WhooshPalette.factYes.opacity(LabelsPhoneMetrics.yesTint)", "PhoneGround.trackFill")),
    "late-nil-taken": ("IP-labels-src.rule-sheet", lambda t: t.replace(".phoneSheet(item:", ".sheet(item:")),
    "foot-tray": ("IP-labels-src.list-frame44", lambda t: t.replace('symbol: "chevron.left", word: "Back") { _ = s.back(m) },\n                PhoneKey(id: id(.tools, 0)', 'symbol: "tray", word: "Mailboxes") { _ = s.back(m) },\n                PhoneKey(id: id(.tools, 0)')),
    "meaning-lower": ("IP-labels-src.frames-45-46", lambda t: t.replace("Text(LabelsPhoneWords.meaning).textCase(.uppercase)", "Text(LabelsPhoneWords.meaning)")),
    "no-mic": ("IP-labels-src.frames-45-46", lambda t: t.replace(", fieldAccessory: mic)", ")")),
    "two-line-rule": ("IP-labels-src.frames-45-46", lambda t: t.replace("        HStack(spacing: WhooshSpacing.s6) {\n            Button { state.openRule", "        ViewThatFits { HStack(spacing: WhooshSpacing.s6) {\n            Button { state.openRule")),
    "filled-minus": ("IP-labels-src.frames-45-46", lambda t: t.replace('systemName: "minus.circle")', 'systemName: "minus.circle.fill")')),
    "chain-capsule": ("IP-labels-src.frames-45-46", lambda t: t.replace("Text(lead).textCase(.uppercase)", "PhoneChip(text: lead)")),
    "facts-folded": ("IP-labels-src.frames-45-46", lambda t: t.replace("if Self.drawn(fact) { factRow(i, fact, chain) }", "")),
    "path-write-closes": ("IP-labels-src.rule-sheet", lambda t: t.replace("if pages != path { closeRuleSheet(", "if true { closeRuleSheet(")),
    "chip-rounded-rect": ("IP-labels-src.rule-sheet", lambda t: t.replace("in: Capsule())", "in: RoundedRectangle(cornerRadius: 4))")),
    "chip-on-card": ("IP-labels-src.rule-sheet", lambda t: t.replace("on ? AnyShapeStyle(WhooshPalette.accent) :", "on ? AnyShapeStyle(PhoneGround.card) :")),
    "sheet-not-hosted": ("IP-labels-src.rule-sheet", lambda t: t.replace(".phoneSheet(item:", ".fullScreenCover(item:")),
    "fields-typed": ("IP-labels-src.rule-sheet", lambda t: t.replace("ForEach(RuleKind.allCases)", "ForEach([RuleKind.domain])")),
    "line-no-open": ("IP-labels-src.rule-sheet", lambda t: t.replace("state.openRule(key, rule.id)", "_ = key")),
    "reads-grid": ("IP-labels-src.rule-sheet", lambda t: t.replace("            RuleChipFlow {      // the drawing", "            LazyVGrid(columns: [GridItem(.flexible())]) {      // the drawing")),
    "ai-title-sentence-case": ("IP-labels-src.frame48-eyebrows", lambda t: t.replace('PhoneSectionTitle(Words.text("The AI reads"), caps: true)', 'PhoneSectionTitle(Words.text("The AI reads"))')),
    "question-sentence-case": ("IP-labels-src.frame48-eyebrows", lambda t: t.replace("Text(LabelsPhoneWords.theQuestion).textCase(.uppercase)", "Text(LabelsPhoneWords.theQuestion)")),
    "who-no-chevron": ("IP-labels-src.frame48-eyebrows", lambda t: t.replace("PhoneGroupChevron()", "EmptyView()")),
    "count-own-style": ("IP-labels-src.list-frame44", lambda t: t.replace("PhoneGroupCount(words:", "Text(")),
    "tag-own-style": ("IP-labels-src.list-frame44", lambda t: t.replace('PhoneGroupSign(symbol: "tag")', 'Image(systemName: "tag")')),
    "chevron-own-style": ("IP-labels-src.list-frame44", lambda t: t.replace("PhoneGroupChevron()", 'Image(systemName: "chevron.right")')),
    "card-radius-24": ("IP-labels-src.group-card", lambda t: t.replace("cornerRadius: PhoneMetrics.groupRadius", "cornerRadius: PhoneMetrics.cardRadius")),
    "row-floor-lost": ("IP-labels-src.group-card", lambda t: t.replace("minHeight: PhoneMetrics.groupRowMin", "minHeight: 52")),
    "old-row-back": ("IP-labels-src.group-card", lambda t: t.replace(".phoneGroupRow()", ".frame(minHeight: PhoneMetrics.groupRow)", 1) if "LabelAiPhone" in t[:0] or "ruling" in t else t),
    "hair-inset": ("IP-labels-src.group-card", lambda t: t.replace("var inset: CGFloat = 0", "var inset: CGFloat = PhoneMetrics.gutter")),
    "save-regular": ("IP-labels-src.boxes-45-48", lambda t: t.replace("word: \"Save\", emphasized: true", "word: \"Save\"")),
    "head-16": ("IP-labels-src.boxes-45-48", lambda t: t.replace(".padding(WhooshSpacing.s14)       // `.lhead", ".padding(PhoneMetrics.gutter)       // `.lhead")),
    "mean-16": ("IP-labels-src.boxes-45-48", lambda t: t.replace("LabelsPhoneMetrics.meanPadV", "PhoneMetrics.gutter")),
    "preview-two-lines": ("IP-labels-src.boxes-45-48", lambda t: t.replace("+ Text(LabelsPhoneWords.seeThem)", "+ Text(\"\")")),
    "step-gap": ("IP-labels-src.boxes-45-48", lambda t: t.replace("spacing: LabelsPhoneMetrics.stepLineGap) {\n                        Text(s.title)", "spacing: 6) {\n                        Text(s.title)")),
    "title-gap-10": ("IP-labels-src.boxes-45-48", lambda t: t.replace("VStack(alignment: .leading, spacing: 0) {\n                        LabelsTopBar", "VStack(alignment: .leading, spacing: WhooshSpacing.s10) {\n                        LabelsTopBar")),
    "sheet-own-done": ("IP-labels-src.boxes-45-48", lambda t: t.replace(".submitLabel(.done)", ".submitLabel(.return)")),
    "chip-44-frame": ("IP-labels-src.boxes-45-48", lambda t: t.replace(".contentShape(Rectangle().inset(by: -WhooshSpacing.s4))", ".frame(minHeight: PhoneMetrics.roundButton)")),
    "hair-height": ("IP-labels-src.pitch-46-48", lambda t: t.replace(".overlay(alignment: .top) { if i > 0 { PhoneHair() } }", "")),
    "chip-44-layout": ("IP-labels-src.pitch-46-48", lambda t: t.replace(".contentShape(Rectangle().inset(by: -WhooshSpacing.s6))", ".frame(minHeight: PhoneMetrics.roundButton)") if "struct PhoneChip" in t else t),
    "rule-pad-2": ("IP-labels-src.pitch-46-48", lambda t: t.replace("LabelsPhoneMetrics.ruleRowPad", "WhooshSpacing.s2")),
    "title-gap-back": ("IP-labels-src.pitch-46-48", lambda t: t.replace("{ content }       // the board's first card", "{ content }.padding(.top, WhooshSpacing.s10)       // the board's first card")),
    "minus-44": ("IP-labels-src.rule-row-height", lambda t: t.replace("height: PhoneMetrics.segmentHeight).contentShape(Rectangle().inset(by: -WhooshSpacing.s10))      // 32 laid out like its chips", "height: PhoneMetrics.roundButton).contentShape(Rectangle())      // 32 laid out like its chips")),
    "head-lines-free": ("IP-labels-src.rule-row-height", lambda t: t.replace(".frame(minHeight: LabelsPhoneMetrics.headLines)", "")),
    "step-text-free": ("IP-labels-src.step-height-focus", lambda t: t.replace(".frame(height: PhoneType.headline.lineHeight)", "")),
    "focus-in-appear": ("IP-labels-src.step-height-focus", lambda t: t.replace("await Task.yield()", "")),
    "swallowed-focus": ("IP-labels-src.no-swallowed-code", lambda t: t.replace(".foregroundStyle(WhooshPalette.label).focused($focus)", ".foregroundStyle(WhooshPalette.label)      // typed.focused($focus)")),
    "caption-bottom-6": ("IP-labels-src.list-frame44", lambda t: t.replace("capBottom: CGFloat = 7", "capBottom: CGFloat = 6")),
    "cap-declared-twice": ("IP-labels-src.no-double-declaration", lambda t: t.replace("    static let capInset: CGFloat = 30 ", "    static let capTop: CGFloat = 6\n    static let capInset: CGFloat = 30 ")),
    "left-never-said": ("IP-labels-src.sheet-left-fact", lambda t: t.replace("if ruleSheet == nil { ruleSheetLeft = true", "if ruleSheet == nil { ruleSheetLeft = false")),
    "row-tops-unserved": ("IP-labels-src.row-tops", lambda t: t.replace('row["top"] = state.labelRowTops[l.id]', 'row["top"] = NSNull(); _ = state.labelRowTops[l.id]')),
    "focus-once": ("IP-labels-src.focus-retry", lambda t: t.replace("where !state.ruleSheetFocused", "where false")),
    "focus-row-always": ("IP-labels-src.sheet-wait-rows", lambda t: t.replace("guard state.ruleSheetFocused", "guard true")),
    "no-sync-back": ("IP-labels-src.sheet-wait-rows", lambda t: t.replace("if now != LabelRuleLinePhone.values(text) { text = now.joined", "if false { text = now.joined")),
    "medium-detent": ("IP-labels-src.sheet-wait-rows", lambda t: t.replace(".presentationDetents([.large])", ".presentationDetents([.medium, .large])")),
    "hand-colour": ("IP-labels-src.no-hand-colour", lambda t: t.replace("RGBA(hex: v).color", "Color(red: 0.5, green: 0.5, blue: 0.5)")),
    "size-in-view": ("IP-labels-src.types-file", lambda t: t.replace("struct LabelsTopBar: View {", "struct LabelsTopBar: View {\n    static let x = TextStyleToken(size: 13, lineHeight: 13, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)") if "struct LabelsTopBar" in t else t),
    "typed-accent": ("IP-labels-src.typed-value-ink", lambda t: t.replace("TextField(rule.kind.placeholder, text: $text).textFieldStyle(.plain).foregroundStyle(WhooshPalette.label)", "TextField(rule.kind.placeholder, text: $text).textFieldStyle(.plain).foregroundStyle(WhooshPalette.accent)")),
    "caption-32": ("IP-labels-src.caption-30", lambda t: t.replace("caps ? LabelsPhoneMetrics.capInset", "caps ? PhoneMetrics.gutter * 2")),
    "caption-13": ("IP-labels-src.caption-30", lambda t: t.replace("size: 12.5", "size: 13")),
    "tag-box-12": ("IP-labels-src.row-sign-box", lambda t: t.replace(".frame(width: LabelsPhoneMetrics.tagBox)", ".frame(width: LabelsPhoneMetrics.colourDot)")),
    "step-sides-16": ("IP-labels-src.step-sides", lambda t: t.replace(".padding(.leading, LabelsPhoneMetrics.stepPadLead)", ".padding(.leading, PhoneMetrics.gutter)")),
    "condition-loud": ("IP-labels-src.rule-chip-ink", lambda t: t.replace("PhoneChip(text: rule.op.title, quiet: true)", "PhoneChip(text: rule.op.title)")),
    "minus-22": ("IP-labels-src.rule-chip-ink", lambda t: t.replace("size: LabelsPhoneMetrics.minusInk", "size: LabelsPhoneMetrics.minusBox")),
    "late-nil-taken-2": ("IP-labels-src.late-nil-window", lambda t: t.replace("if ruleSheetAppeared < ruleSheetAsked {", "if false {")),
    "door-gone": ("IP-labels-src.rest-facts", lambda t: t.replace('"\\(ax).test.settle": { _ in true },', "")),
    "page-unmarked": ("IP-labels-src.rest-facts", lambda t: t.replace(".labelsPageMark(LabelsContactsPhoneState.pageKey(.label(id)))", "")),
    "copy-never-leaves": ("IP-labels-src.rest-facts", lambda t: t.replace("pageCopies[key]?.remove(copy)", "_ = copy")),
    "rest-on-a-timer": ("IP-labels-src.rest-facts", lambda t: t.replace(".onAppear { LabelsContactsPhoneState.shared.pageStands(key, copy) }", ".onAppear { DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { LabelsContactsPhoneState.shared.pageStands(key, copy) } }")),
    "left-only-from-binding": ("IP-labels-src.rest-facts", lambda t: t.replace("ruleSheetLeft = true; noteRuleSheet(\"left: its last copy disappeared\")", "noteRuleSheet(\"left: its last copy disappeared\")")),
    "left-unsaid-at-close": ("IP-labels-src.sheet-left-fact", lambda t: t.replace('; if pageCopies[LabelsPhoneRestKey.sheet] == nil { ruleSheetLeft = true; noteRuleSheet("left: no copy drawn at the close") }', "")),
    "box-dropped-at-leave": ("IP-labels-src.rest-facts", lambda t: t.replace("if let box = pageBoxes.removeValue(forKey: copy) { pageKept[key] = (copy: copy, box: box) }", "pageBoxes[copy] = nil")),
    "device-size": ("IP-labels-src.no-size", lambda t: t.replace("private var topBar: some View {", "private var topBar: some View {\n        let _ = UIScreen.main.bounds", 1)),
}


PLACE_CASES = ["IP-labels-7.box-home", "IP-labels-7.box-after-return", "IP-labels-7.box-head", "IP-labels-7.box-steps", "IP-labels-7.box-page", "IP-labels-7.box-rule-line", "IP-labels-7.box-rulings", "IP-labels-7.box-chips"]
LATE = ("NOT JUDGED", "not judged: late")
REST_TABLE = [
    (["slow"], {}),                                                                            # moves after each act, then rests right: every case ok
    (["rests-wrong"], {"IP-labels-7.box-page": ("FAIL", ""), "IP-labels-7.box-rule-line": ("FAIL", ""), "IP-labels-7.box-home": ("FAIL", "")}),   # rests where the device read it moving
    (["never-rests"], {c: LATE for c in PLACE_CASES}),                                         # the page swings on every read
    (["busy-still"], {c: LATE for c in PLACE_CASES}),                                          # the boxes stand still, the app is never idle
    (["two-copies"], {c: LATE for c in PLACE_CASES}),                                          # a second copy of the page (or the sheet) stays drawn
    # round 2, device run 1 of 8d95521bb served again: before the change, the state the device showed with the false condition named; after it, judged
    # rule C7.3 (lead, round 2): the app of d4f102efc (and 9f94f84b2 run 3): the sheet gone, nothing says it left. Was ("NOT JUDGED", "FALSE ['sheet row
    # says left']") until 0efd41d7d; at rest with no sheet copy drawn and the row not saying left, it now FAILS with those facts
    (["r2-values", "sheet-left-unsaid"], {"IP-labels-7.box-rule-line": ("FAIL", "its row never says it left")}),
    (["r2-values"], {}),                                                                       # the app now: the sheet's last copy gone says it left
    (["r2-values", "stuck-under-sheet", "drive-d4f102efc"], {"IP-labels-7.box-rulings": ("NOT JUDGED", "FALSE ['page is ai', 'one copy on top', 'page placed', 'boxes read', 'read agrees with the pass before']")}),
    (["r2-values", "stuck-under-sheet"], {}),                                                  # the drive now closes the sheet before it leaves
    # round 3, ruling L1: the run's off-place page with every other sign true; the rest of f1a622aca judged it (the red), now each place case is late
    # (unit C7: box-after-return judges the served box itself against the resting box, so the rest of f1a622aca, which did not ask the place, finds it off)
    (["off-place", "rest-f1a622aca"], {"IP-labels-7.box-after-return": ("FAIL", "the resting box")}),
    (["off-place"], {c: ("NOT JUDGED", "FALSE ['page placed']") for c in PLACE_CASES}),
    # unit C7, rule B1: the app of 08a0f17ac (device session s104): the list come back to stands in one copy, idle, still, and serves NO box. Each
    # place case on the list FAILS with that fact; the cases on a page just pushed (a new copy) stay green
    (["box-dropped-on-return"], {"IP-labels-7.box-after-return": ("FAIL", "the app serves no box for a page at rest"),
                                 "IP-labels-7.box-home": ("FAIL", "the app serves no box for a page at rest")}),
]


def selftest():
    bad = []
    for name, got, want in (("one line", numbers("The AI judged 42 mails: best 58 %, from 80 %"), [42, 58, 80]), ("none", numbers("no numbers"), [])):
        print("  number judge %-9s -> %s" % (name, got))
        if got != want:
            bad.append("numbers() read %s on %s" % (got, name))
    base = []
    for ans in ("keep", "drop", None):                  # the owner's answer: the line follows it; unanswered, it stays
        ANSWER_OVERRIDE[0] = ans
        base += run_driven(StandIn(), FakeClock()) if ans == "keep" else [r for r in run_driven(StandIn(), FakeClock()) if r[0].startswith("IP-labels-4")]
    ANSWER_OVERRIDE[0] = None
    base += [r for r in run_driven(StandIn(["alone"]), FakeClock()) if r[0] in ("IP-labels-1.list", "IP-labels-1.engine")]    # a phone alone, rules only: the tag reads Rules
    CATALOGUE_OVERRIDE[0] = {k: 14 for k in part_sentences(source_text(SRC))}      # the stand-in's catalogue holds every sentence of the part
    base += run_static(SRC)
    CATALOGUE_OVERRIDE[0] = None
    for cid, st, detail in base:
        if st != "ok":
            bad.append("baseline %s is %s on the stand-in: %s" % (cid, st, detail))
    print("selftest: %d cases on the stand-in, %d green" % (len(base), len([b for b in base if b[1] == "ok"])))
    for m, case in MUTANTS.items():
        ANSWER_OVERRIDE[0] = "drop" if m == "edit-note-shown" else "keep"
        got = {r[0]: r[1] for r in run_driven(StandIn([m]), FakeClock())}
        ANSWER_OVERRIDE[0] = None
        red = got.get(case) == "FAIL"
        print("  mutant %-24s -> %s RED on this case: %s" % (m, case, red))
        if not red:
            bad.append("mutant %s did not turn %s red" % (m, case))
    # THE REST CASES (labels r3): a stand-in that moves after each act and then rests right (every case green: the check is steady on a slow app), one
    # that rests WRONG after moving (red), and three that never rest by one of the three signs (the page keeps moving, the app stays busy, a second copy
    # of the page stays drawn): each place case "not judged: late", never a pass or a fail
    for muts, want in REST_TABLE:
        ANSWER_OVERRIDE[0] = "keep"
        LEAVE_CLOSES_SHEET[0] = "drive-d4f102efc" not in muts                  # the drive of d4f102efc pressed the way out under an open sheet
        PLACED_ASKED[0] = "rest-f1a622aca" not in muts                        # the rest of f1a622aca did not ask where the page stands
        got = {r[0]: (r[1], r[2]) for r in run_driven(StandIn(muts), FakeClock())}
        LEAVE_CLOSES_SHEET[0], PLACED_ASKED[0] = True, True
        ANSWER_OVERRIDE[0] = None
        wrong = []
        for cid, _n, _f in DRIVEN:
            st, word = want.get(cid, ("ok", ""))
            if got.get(cid, ("absent", ""))[0] != st or (word and word not in got[cid][1]):
                wrong.append("%s is %s (want %s%s): %s" % (cid, got.get(cid, ("absent",))[0], st, " with %r" % word if word else "", got.get(cid, ("", ""))[1][-160:]))
        print("  rest stand-in %-28s -> %s" % ("+".join(muts), "as wanted on all %d driven cases" % len(DRIVEN) if not wrong else "WRONG: " + "; ".join(wrong)))
        if wrong:
            bad.append("rest stand-in %s: %s" % ("+".join(muts), "; ".join(wrong)))
    # the catalogue rule, both sides (the catalogue lacks the sentence; the additions file holds it, or does not)
    sents = sorted(part_sentences(source_text(SRC)))
    probe = sents[0]
    full = {l: "x" + l for l in ["en", "fr", "es", "pt", "de", "it", "nl", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]}
    for name, adds, want_ok, word in (("held-awaits", {probe: full}, True, "awaiting"),
                                      ("sparse-fails", "absent", False, "no `_captures/labels`"),
                                      ("in-neither-fails", {}, False, "in no additions file"),
                                      ("short-language-fails", {probe: dict(list(full.items())[:13])}, False, "in no additions file"),
                                      ("dash-fails", {probe: dict(full, fr="a — b")}, False, "in no additions file")):
        CATALOGUE_OVERRIDE[0] = {k: 14 for k in sents if k != probe}
        ADDITIONS_OVERRIDE[0] = adds
        ok, detail = s_catalogue(source_text(SRC))
        CATALOGUE_OVERRIDE[0] = ADDITIONS_OVERRIDE[0] = None
        good = ok == want_ok and word in detail
        print("  catalogue rule %-22s -> ok %s, %s: %s" % (name, ok, "as wanted" if good else "WRONG", detail[:70]))
        if not good:
            bad.append("catalogue rule %s read ok=%s (%s)" % (name, ok, detail))
    tmp = tempfile.mkdtemp(prefix="labelsphone-selftest-")
    try:
        for m, (case, edit) in SOURCE_MUTANTS.items():
            dst = os.path.join(tmp, m)
            shutil.copytree(SRC, dst)
            changed = False
            for n in os.listdir(dst):
                p = os.path.join(dst, n)
                with open(p, encoding="utf-8") as f:
                    t = f.read()
                u = edit(t)
                if u != t:
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(u)
                    changed = True
            # the mutant's own world, whatever the tree (unit C7, rule C1): the catalogue holds every sentence of the part, and the part's additions
            # files are read and hold none of the mutant's. Before, the run read the tree's `_captures/labels`; on a sparse checkout without `_captures`
            # (the lead's premerge tree at 08a0f17ac) the case's own rule says "awaiting the catalogue merge" for ANY missing sentence (since 3a08275e5),
            # so `sentence-uncatalogued` stood for that rule, not for its fault, and was green
            CATALOGUE_OVERRIDE[0] = {k: 14 for k in part_sentences(source_text(SRC))}
            ADDITIONS_OVERRIDE[0] = {}
            got = {r[0]: r[1] for r in run_static(dst)}
            CATALOGUE_OVERRIDE[0] = ADDITIONS_OVERRIDE[0] = None
            red = changed and got.get(case) == "FAIL"
            print("  mutant %-24s -> %s RED on this case: %s" % (m, case, red))
            if not red:
                bad.append("source mutant %s did not turn %s red (edit applied: %s)" % (m, case, changed))
    finally:
        shutil.rmtree(tmp)
    total = len(base) + len(MUTANTS) + len(SOURCE_MUTANTS) + len(REST_TABLE)
    if bad:
        for b in bad:
            sys.stderr.write("SELFTEST FAIL %s\n" % b)
        print("%d checks, %d failed, 0 not judged" % (total, len(bad)))
        return 1
    print("%d checks, 0 failed, 0 not judged" % total)
    return 0


# ---------------------------------------------------------------------------------------------- the driven run
def report(results):
    for cid, st, detail in results:
        print("%-34s %-10s %s" % (cid, st, detail))
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| mutant | case it turns red | how it is made |")
    print("|---|---|---|")
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            print("| " + " | ".join(p.strip() for p in line[len("# MUT "):].split("|")) + " |")
    failed = len([r for r in results if r[1] == "FAIL"])
    unjudged = len([r for r in results if r[1] == "NOT JUDGED"])
    print("%d checks, %d failed, %d not judged" % (len(results), failed, unjudged))
    return 0 if failed == 0 and unjudged == 0 and results else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    results = run_static(SRC)
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    if not d or not os.path.exists(os.path.join(d, "whoosh.sock")):
        results += [(cid, "NOT JUDGED", "no iPhone app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)") for cid, _, _ in DRIVEN]
        return report(results)
    from lib.ctl import Ctl
    from lib.phonestart import leave_welcome
    ctl = Ctl().connect()
    try:
        landed = leave_welcome(ctl)
        if landed == WELCOME:
            results += [(cid, "NOT JUDGED", REMEDY_WELCOME) for cid, _, _ in DRIVEN]
        else:
            results += run_driven(Phone(ctl), Clock)
    finally:
        ctl.close()
    return report(results)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
