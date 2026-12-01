#!/usr/bin/env python3
"""People and notes (iPhone): the people list (screen 49), a person's page with Merge (50), the notes list (51). Row IP-people-1 of docs/TEST-PLAN.md
(risks RI-10: Merge joins addresses that are not the same person; RI-15: a control that does nothing).

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR, docs/CONTROL-SOCKET.md) through journeys/lib/ctl.py and reads the app's own words:
  rows iphone-people.page|people|contact|contact.messages     rows iphone-notes.page|notes     (Sources/Features/PeoplePhone/PeoplePhoneProbe.swift)
  click <id>   every id of Sources/Features/PeoplePhone/PeoplePhoneIds.swift; the foot is the frame's, from this part's key sets: iphone-people.key.way-out|field|field-key and iphone-notes.key.* (the way-out reads Cancel while the find holds the keyboard); a person's page also has the frame's top link iphone-people.top.back
  uistate      surface, overlay, empty_state
Expected values come from docs/design/fixtures/mac-main-sample.json (the people, Linea Supply with orders@ and billing@) and from the corpus carried inside this file
(CORPUS_JSON below: Linea Supply, Linea Supply Billing and Linea Supply Press at one domain, one stranger), never from a built screen.
The words the pictures must show are in docs/lanes/people.md. The pictures are the lead's to read; this check reads the screens' words and effects.

Order of a run, and why: the test copy starts on the welcome (RIG_LEAVE_WELCOME=1 leaves it; else this check leaves it through the flow's own controls, else
every driven case says NOT JUDGED with that remedy). Each case starts from `fixture reset` (the inbox) and walks its own door. A step waits for the word it
wants up to WAIT_S, never for two equal reads. A control is judged by its EFFECT (a row, a count, a screen word), never by the verb's answer.
The Mailboxes rows `iphone-mailboxes.people` and `.notes` are drawn by MailboxesPhone (Sources/Features/MailboxesPhone/, MailboxesModel.doors): without them the door cases FAIL
("the screen did not open"), and that is the finding.
This file opens nothing under _captures/: the built tree is a sparse checkout that leaves _captures/ out (git sparse-checkout list: !/_captures/), so a file there is
tracked and still not on disk. The corpus is carried here and written to a temp file for `fixture corpus`.

Run on a build:  WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/peoplephone-check.py
Self-test:       python3 checks/peoplephone-check.py --selftest     a stand-in phone: clean is green; each mutant below turns its own case red
Last line:       'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
Limits, said once: the self-test proves the judges, the order and the ids this file assumes, never the app. The driven run is the lead's.
Not driven here: a reminder that is due (it needs a draft with "remind me if no reply" and the clock moved; the reply part drives it, this check reads the empty
Reminders tab and the tab switch), and the swipe-back gesture (the pages hide the system bar).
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
FOLDER = os.path.join(ROOT, "Sources", "Features", "PeoplePhone")
PATCH = os.path.join(ROOT, "_captures", "people", "outside-owns.patch")    # only the older tree, where MailboxesPhone has no doors yet; read when it exists
MAILBOXES = os.path.join(ROOT, "Sources", "Features", "MailboxesPhone")
CORPUS_JSON = r'''
{
 "schema": "whoosh-search-corpus/1",
 "note": "people part: the Merge case with a third look-alike at the same domain. Linea Supply (orders@) and Linea Supply Billing (billing@) are the two the owner joins; Linea Supply Press (press@) is at the same domain and must NOT join (a Merge that joins every address of the domain is the broken copy). Marta Voss is the unrelated control. Fictional people and domains.",
 "today": "2026-11-07",
 "messages": [
  {
   "id": "msg-la-1",
   "thread": "thr-la-1",
   "account": "acc-04",
   "from_name": "Linea Supply",
   "from": "orders@linea-supply-example.com",
   "date": "2026-11-06T09:12:00",
   "subject": "Order 7 confirmed",
   "body": "Your order 7 is confirmed."
  },
  {
   "id": "msg-la-2",
   "thread": "thr-la-2",
   "account": "acc-04",
   "from_name": "Linea Supply Billing",
   "from": "billing@linea-supply-example.com",
   "date": "2026-11-06T09:20:00",
   "subject": "Invoice 7",
   "body": "Invoice 7 is attached to this mail."
  },
  {
   "id": "msg-la-4",
   "thread": "thr-la-4",
   "account": "acc-04",
   "from_name": "Linea Supply Press",
   "from": "press@linea-supply-example.com",
   "date": "2026-11-06T09:30:00",
   "subject": "Press kit for the Q1 launch",
   "body": "The press kit is attached to this mail."
  },
  {
   "id": "msg-la-3",
   "thread": "thr-la-3",
   "account": "acc-04",
   "from_name": "Marta Voss",
   "from": "marta@voss-atelier-example.com",
   "date": "2026-11-05T14:00:00",
   "subject": "Sketches",
   "body": "Here are the sketches you asked for."
  }
 ]
}
'''
_CORPUS_FILE = []


def corpus_doc():
    return json.loads(CORPUS_JSON)


def corpus_path():
    """The corpus the app loads with `fixture corpus <path>`: written once to a temp file (never a file of the tree)."""
    if not _CORPUS_FILE:
        d = tempfile.mkdtemp(prefix="peoplephone-corpus-")
        p = os.path.join(d, "corpus-linea-three.json")
        with open(p, "w", encoding="utf-8") as f:
            f.write(CORPUS_JSON)
        _CORPUS_FILE.append(p)
    return _CORPUS_FILE[0]
CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
LANGS = ["en", "fr", "es", "pt", "de", "it", "nl", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]
P, N = "iphone-people", "iphone-notes"
WAIT_S, STEP_S = 5.0, 0.1                       # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
WELCOME = "iphone-welcome-accounts"
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"
NO_MATCH, NO_NOTES, NO_REMINDERS, NO_VIPS = "No match", "No notes yet.", "No reminder due.", "No VIP yet."   # catalogue keys: the app speaks English in the rig
NOTE = "Check the paper weight with Nina before I confirm."                                              # the board's own first note (screen 51)
OWNER, OWNER_NAME = "assem@nexus-example.io", "Assem"                                                   # the owner's own address: a person row of the real list, with no VIP row
SIGNIN = "Ton Verheyden"                                                                                    # a person whose account needs a sign-in: the engine refuses a VIP mark there
LINEA, LINEA_BILLING, LINEA_PRESS, MARTA = "Linea Supply", "Linea Supply Billing", "Linea Supply Press", "Marta Voss"

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead; docs/lanes/people.md)
# MUT merge-all-domain      | IP-people-1.merge-exact      | the Merge joins every address of the domain, so Linea Supply Press joins too (PhoneContactReader.merge calls mergeContacts for each person at the domain)
# MUT merge-dead            | IP-people-1.merge-joins      | act removed: the Merge control's action is `{}` (PeoplePhoneState.merge returns false), so two cards stay
# MUT merge-drops-mail      | IP-people-1.merge-mail       | after the Merge the card lists only the mail of the first address (PhoneContactReader.read reads one card)
# MUT merge-list-keeps-two  | IP-people-1.merge-list       | after the Merge the people list still shows the joined person apart (the list reads a cached copy)
# MUT no-offer              | IP-people-1.merge-offered    | the page offers no look-alike (PhoneContactReader.read answers lookAlike nil)
# MUT list-empty            | IP-people-1.list             | PeopleReader.rows answers no one
# MUT list-misses-linea     | IP-people-1.list             | the list drops the person whose address is declared by the fixture's contacts block (the decl join is lost)
# MUT vips-ignored          | IP-people-1.vips             | the VIPs only control toggles its flag but the list keeps everyone
# MUT vips-dead             | IP-people-1.vips             | act removed: the VIPs only control's action is `{}`
# MUT find-ignores-text     | IP-people-1.find             | the typed words reach no filter (PeopleReader.rows ignores `query`)
# MUT find-case-blind-lost  | IP-people-1.find             | the filter compares without lowercasing, so LINEA finds no Linea
# MUT find-none-lists-all   | IP-people-1.find-none        | a query that matches no one still lists everyone
# MUT find-cancel-dead      | IP-people-1.find-cancel      | act removed: Cancel's action is `{}`; the field and the words stay
# MUT person-opens-first    | IP-people-1.contact          | every row opens the first person (the row's index is not the page it opens)
# MUT mail-oldest-first     | IP-people-1.merge-order      | the merged page lists the person's mail oldest first
# MUT mail-account-lost     | IP-people-1.contact-account  | every mail row of the person's page names the first account, not its own mail's (PR4)
# MUT mail-misses-one       | IP-people-1.merge-mail       | the page drops one mail of the person (a mail missing after the Merge)
# MUT mail-opens-nothing    | IP-people-1.contact-opens    | a mail row's action is `{}`
# MUT mail-opens-wrong      | IP-people-1.contact-opens    | a mail row opens another mail (the inbox's focused row), not its own
# MUT mail-back-lands-inbox | IP-people-1.contact-back     | Back from the opened mail lands on the inbox, not on the person's page
# MUT way-out-dead          | IP-people-1.keys             | act removed: the way-out key's action is `{}`
# MUT compose-dead          | IP-people-1.keys             | act removed: the Compose key's action is `{}`
# MUT sender-search-dead    | IP-people-1.keys             | act removed: the field on a person's page opens no search
# MUT page-back-leaves      | IP-people-1.keys             | the way-out key on a person's page leaves the screen instead of returning to the list
# MUT door-dead             | IP-people-1.list             | the Mailboxes People row opens nothing (the patch not applied, or its action empty)
# MUT notes-door-dead       | IP-people-1.notes-door       | the Mailboxes Notes row opens nothing
# MUT note-not-listed       | IP-people-1.note-listed      | a note written on a mail is not read by the list (PhoneNotesReader.notes walks no row)
# MUT note-wrong-mail       | IP-people-1.note-listed      | the note's line names another mail
# MUT note-opens-nothing    | IP-people-1.note-opens       | a note line's action is `{}`
# MUT note-opens-wrong      | IP-people-1.note-opens       | a note line opens the inbox's first mail, not the mail the note is on
# MUT note-back-lands-inbox | IP-people-1.note-back        | Back from the opened mail lands on the inbox, not on the notes
# MUT notes-find-dead       | IP-people-1.notes-find       | the typed words reach no filter on the notes screen
# MUT notes-tab-dead        | IP-people-1.notes-tab        | the tabs' action is `{}`
# MUT notes-empty-silent    | IP-people-1.notes-empty      | the empty notes screen says nothing (no empty state)
# MUT vip-dead              | IP-people-1.vip              | act removed: the VIP row's action is `{}`
# MUT vip-wrong-way         | IP-people-1.vip              | the VIP row only ever switches VIP on, never off
# MUT block-one-tap         | IP-people-1.block-cancel     | the Block row blocks on its first tap, with no confirm
# MUT block-cancel-blocks   | IP-people-1.block-cancel     | Cancel on the confirm blocks the sender
# MUT block-wrong-address   | IP-people-1.block-cancel     | the confirm names another address than the person's
# MUT block-confirm-dead    | IP-people-1.block-confirm    | act removed: the confirm's Block action is `{}`
# MUT notes-new-dead        | IP-people-1.notes-new        | act removed: the plus key at the Notes field's end does nothing
# MUT src-title-centre      | IP-people-src.title-left     | the shared large title of the lists is centred in PeoplePhoneParts.swift
# MUT vip-fails-on-row      | IP-people-1.every-person     | the VIP row of one person (the fourth) fails: "Could not change VIP." (the owner's own page did, at integration 12)
# MUT person-row-dead       | IP-people-1.every-person     | the tap on one row (the third) opens nothing, a row the other cases do not use (the mailboxes check's NOT JUDGED at integration 12)
# MUT src-typed-colour      | IP-people-src.mark           | a colour typed by hand in a PeoplePhone file (owner: no logo and no colour drawn or typed by hand)
# MUT owner-listed          | IP-people-1.list             | the owner's own address is listed as a person (a row with no name, the picture round at integration 12)
# MUT src-two-fields        | IP-people-src.one-field      | a second find field is drawn at the top of the list beside the foot's (two fields on one screen)
# MUT signin-silent         | IP-people-1.every-person     | a person whose account needs a sign-in has no VIP switch and no sentence saying why (a dead control, or a hole)
# MUT src-block-own-text    | IP-people-src.block-text     | the Block confirm writes its own sentence, not the open mail's (ThreadPhoneWords.blockLine)
# MUT src-uncatalogued      | IP-people-src.catalogue      | a sentence in Words.text( that is no key of the catalogue (it would show in English on a French phone)
# MUT reset-keeps            | IP-people-1.fixture-reset    | `fixture reset` leaves the people and notes screens' state as the last check left it (a find, a filter, a page, a tab, typed words)
# MUT src-no-top-line       | IP-people-src.top-line       | a pushed screen (Notes) draws no PhoneTopLine, so it has no way back
# MUT top-back-dead         | IP-people-1.keys             | the top link on a person's page does nothing (the foot key still works)
# MUT src-block-key-colour  | IP-people-src.block-ask      | the confirming Block key is drawn in another red than the Mac's danger colour
# MUT src-title-band        | IP-people-src.title-left     | the title keeps the large title's own top room under the frame's top line (a blank band, picture round of 20 Nov)
# MUT src-vip-tick          | IP-people-src.person-page    | the VIP row is a button with a tick, not the drawn switch
# MUT src-section-sentence  | IP-people-src.person-page    | a section of the person's page is a sentence-case title, not the small-capitals eyebrow with the count
# MUT src-no-find-notes     | IP-people-src.one-field      | Notes hands the frame no typing find (its field would be the button form: no typing in the find)
# MUT src-no-foot-back      | IP-people-src.foot-back      | a key set of the list holds no way-out (the Back at the foot's left is missing)
# MUT src-top-unserved      | IP-people-src.top-served     | nothing serves the top link's id (the frame serves keys only): the press reads "nothing to click"
# MUT src-look-list         | IP-people-src.look-list      | a name drawn semibold again (frame 49 draws weight 500)
# MUT src-look-person       | IP-people-src.look-person    | the person's mark is the grey list mark again (frame 50 draws the accent tint)
# MUT src-look-notes        | IP-people-src.look-notes     | a note's words drawn semibold again (frame 51 draws weight 500)
# MUT src-look-count        | IP-people-src.look-count     | the list row keeps a full gutter on its right (the count ends 21 from the edge, the drawing 17)
# MUT src-look-name         | IP-people-src.person-page   | the person's name is the title3 style again (the drawing: 23 bold)
# MUT src-look-gap          | IP-people-src.look-gap       | the title has no drawn 52 box (the list starts 9 points high)
# MUT src-look-count-ink    | IP-people-src.look-gap       | the count is near ink again (the drawing: the tertiary ink, 14)
# MUT src-group-own-sign    | IP-people-src.group-shared   | the card tile types its own sign size again
# MUT src-look-row          | IP-people-src.look-row-head  | the list row is the old 56 row again (the ledger and the drawing: 57)
# MUT src-look-star         | IP-people-src.look-pair8     | the VIP star is the footnote size again (pair 054)
# MUT src-look-head-gap     | IP-people-src.look-head2     | the mark-to-name gap is 1 again (the name stands 3 high, pair 055)
# MUT src-look-action-row   | IP-people-src.look-head2     | the card rows are the 44 mailbox row again (45 apart, drawn 49)
# MUT src-back-word         | IP-people-src.back-word      | a back key reads the screen's name instead of Back
# MUT welcome-stays         | (every driven case NOT JUDGED) | the app cannot leave the welcome
# MUT src-inner-stack       | IP-people-src.one-stack      | a NavigationStack( opened in a PeoplePhone file (the selftest copies the folder)
# MUT src-literal           | IP-people-src.literals       | a literal user-facing word in a Text( of a PeoplePhone file
# MUT src-device            | IP-people-src.device-reads   | UIScreen.main read in a PeoplePhone file
# MUT src-duo-size          | IP-people-src.device-reads   | the literal 466 typed in a PeoplePhone file
# MUT src-act-no-control    | IP-people-src.act-control    | the merge control drawn without its id (`.whooshAx(PeopleIds.merge)` removed from PersonPagePhone.swift)
# MUT src-control-no-act    | IP-people-src.act-control    | a control drawn with an id the feature serves no click for (the VIPs click removed from PeoplePhoneFeature.swift)
# MUT src-door-bad          | IP-people-src.registration   | the People screen's door is not an id (grammar) in PeoplePhoneRegistration.swift
# MUT src-screen-missing    | IP-people-src.registration   | the Notes screen is not registered


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Run:
    def __init__(self, ctl, clock):
        self.ctl, self.clock, self.cases = ctl, clock, []

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged (a read that failed, a step that could not be walked)."""
        try:
            ok, detail = fn()
        except Exception as e:      # a read that failed: the case is not judged, never green
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        if ok is False:      # a lost screen move: the navigation stack's own record says who took it back (journeys/lib/pagedrawn.py, the root's)
            try:
                from lib.pagedrawn import stack_rows
                detail += " | navigation record: %s" % (stack_rows(self.ctl),)
            except Exception as e:
                detail += " | navigation record unavailable (%s)" % type(e).__name__
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def wait_for(self, read, want):
        """Reads until the value is the one the step wants, up to WAIT_S; returns the last value read (a word follows a tap by 0.1 s or more)."""
        end, got = self.clock.now() + WAIT_S, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def wait_until(self, read, test):
        end, got = self.clock.now() + WAIT_S, read()
        while not test(got) and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    # reads
    def surface(self):
        return self.ctl.uistate().get("surface")

    def one(self, ax):
        rows = self.ctl.rows(ax)
        if not rows:
            raise RuntimeError("no row at %s" % ax)
        return rows[0]

    def row_or(self, ax, default):
        """The row, or `default` when the screen serves none (it is closed): a read that finds no row is an answer, never a stop."""
        rows = self.ctl.rows(ax)
        return rows[0] if rows else default

    def page(self):
        return self.one(P + ".page")

    def people(self):
        return self.ctl.rows(P + ".people")

    def contact(self):
        return self.one(P + ".contact")

    def notes_page(self):
        return self.one(N + ".page")

    def notes(self):
        return self.ctl.rows(N + ".notes")

    def empty_title(self):
        e = self.ctl.uistate().get("empty_state")
        return (e or {}).get("title")

    # acts: a click the app refused is a finding of the control, said in the case's words
    def click(self, ax):
        try:
            self.ctl.click(ax)
            return None
        except Exception as e:
            return "%s: %s" % (ax, e)

    def go(self, ax, surface):
        """Click a door and wait for the screen; (ok, words)."""
        err = self.click(ax)
        got = self.wait_for(self.surface, surface)
        return got == surface, "after %s: surface %s (wanted %s)%s" % (ax, got, surface, " [%s]" % err if err else "")

    def reset(self):
        self.ctl.send("fixture", "reset")
        got = self.wait_for(self.surface, "iphone-inbox")
        if got != "iphone-inbox":
            raise RuntimeError("fixture reset did not land on the inbox (surface %s)" % got)

    def to_mailboxes(self, reset=True):
        if reset:
            self.reset()
        ok, why = self.go("iphone-inbox.back", "iphone-mailboxes")
        if not ok:
            raise RuntimeError(why)

    def open_people(self, reset=True):
        """A walk from the inbox: `fixture reset` first, except after a corpus load (a reset would bring the launch sample back)."""
        self.to_mailboxes(reset)
        return self.go("iphone-mailboxes.people", P)

    def open_notes(self):
        self.to_mailboxes()
        return self.go("iphone-mailboxes.notes", N)

    def person_index(self, name):
        for i, p in enumerate(self.people()):
            if p["name"] == name:
                return i
        return None

    def open_person(self, name):
        """From the people list: the row of `name`, tapped; (ok, words)."""
        i = self.person_index(name)
        if i is None:
            return None, "no person named %s in %s" % (name, [p["name"] for p in self.people()])
        err = self.click("%s.list.person.%d" % (P, i))
        got = self.wait_until(lambda: self.page()["kind"], lambda k: k == "contact")
        return got == "contact", "after the tap on row %d: page kind %s%s" % (i, got, " [%s]" % err if err else "")


def fixture_expectations():
    from lib.fixture import FX
    msgs = FX["messages"]
    linea = FX["contacts"][0]
    addrs = sorted(a.lower() for a in linea["addresses"])
    return {"senders": sorted({m["sender"] for m in msgs}), "linea": linea["name"], "addresses": addrs,
            "mail": sorted(m["subject"] for m in msgs if m["from"].lower() in addrs),
            "accounts": {m["id"]: m["account"] for m in msgs if m["from"].lower() in addrs}}   # PR4: each mail's account (J2.7 each-row-has-account)


def corpus_expectations():
    c = corpus_doc()
    by = {m["from"].lower(): m for m in c["messages"]}
    two = ["orders@linea-supply-example.com", "billing@linea-supply-example.com"]
    return {"two": sorted(two), "third": "press@linea-supply-example.com", "mail_ids": sorted(by[a]["id"] for a in two),
            "names": [LINEA, LINEA_BILLING, LINEA_PRESS, MARTA]}


# ---------------------------------------------------------------------------------------------------------------- the driven cases
def people_cases(r, exp):
    def listed():
        ok, why = r.open_people()
        if not ok:
            return False, why
        page, rows = r.page(), r.people()
        names = [p["name"] for p in rows]
        miss = [n for n in exp["senders"] if n not in names]
        linea = next((p for p in rows if p["name"] == exp["linea"]), None)
        both = linea is not None and sorted(a.lower() for a in linea["addresses"]) == exp["addresses"]
        nameless = [p["address"] for p in rows if not p["name"].strip()]
        owner = [p["name"] for p in rows if OWNER in p["addresses"]]
        good = page["kind"] == "list" and bool(rows) and not miss and both and not nameless and not owner
        return good, "kind=%s, %d people, fixture senders missing %s, %s addresses %s (wanted %s); rows with no name %s, the owner's own address listed as %s (wanted none)" % (
            page["kind"], len(rows), miss, exp["linea"], linea and linea["addresses"], exp["addresses"], nameless, owner)
    if not r.case("IP-people-1.list", listed):
        return

    def vips():
        rows = r.people()
        err = r.click(PEOPLE_VIPS)
        got = r.wait_until(lambda: r.page()["vips_only"], lambda v: v is True)
        shown = r.people()
        want = [p["id"] for p in rows if p["vip"]]
        title = r.empty_title()
        on_ok = got is True and [p["id"] for p in shown] == want and all(p["vip"] for p in shown) and (bool(want) or title == NO_VIPS)
        err2 = r.click(PEOPLE_VIPS)
        back = r.wait_until(lambda: [p["id"] for p in r.people()], lambda ids: ids == [p["id"] for p in rows])
        off_ok = r.page()["vips_only"] is False and back == [p["id"] for p in rows]
        detail = "on: flag %s, rows %s (the VIPs of the list %s), empty title %r; off: flag %s, %d rows back (%d before)%s" % (
            got, [p["name"] for p in shown], [p["name"] for p in rows if p["vip"]], title, r.page()["vips_only"], len(back), len(rows),
            " [%s]" % (err or err2) if (err or err2) else "")
        # a list with nobody to hide cannot judge the filter: the fixture holds non-VIPs, so a filter that hides none is a finding
        return on_ok and off_ok and len(want) < len(rows), detail
    r.case("IP-people-1.vips", vips)

    kept = {}

    def find():
        before = r.people()
        kept["ids"] = [p["id"] for p in before]
        err = r.click(P + ".key.field")
        opened = r.wait_until(lambda: r.page()["finding"], lambda v: v is True)
        r.ctl.type(exp["linea"][:5].upper())
        got = r.wait_until(lambda: r.page()["query"], lambda q: q != "")
        shown = r.people()
        needle = exp["linea"][:5].lower()
        hits = [p["name"] for p in shown if needle in p["name"].lower() or any(needle in a.lower() for a in p["addresses"])]
        good = opened is True and got == exp["linea"][:5].upper() and bool(shown) and len(hits) == len(shown) and exp["linea"] in hits and len(shown) < len(before)
        return good, "field %s, query %r, %d of %d rows %s match the needle %r%s" % (opened, got, len(hits), len(shown), [p["name"] for p in shown], needle, " [%s]" % err if err else "")
    r.case("IP-people-1.find", find)

    def find_none():
        r.ctl.type(" zzqx")
        shown = r.wait_until(lambda: r.people(), lambda rows: rows == [])
        title = r.empty_title()
        return shown == [] and title == NO_MATCH, "rows %s, empty title %r (wanted %r)" % ([p["name"] for p in shown], title, NO_MATCH)
    r.case("IP-people-1.find-none", find_none)

    def find_cancel():
        err = r.click(P + ".key.way-out")
        page = r.wait_until(lambda: r.page(), lambda p: p["finding"] is False)
        rows = r.people()
        same = [p["id"] for p in rows] == kept.get("ids")
        return page["finding"] is False and page["query"] == "" and same, \
            "finding %s, query %r, %d people (%d before the find; the same people: %s)%s" % (
                page["finding"], page["query"], len(rows), len(kept.get("ids") or []), same, " [%s]" % err if err else "")
    r.case("IP-people-1.find-cancel", find_cancel)

    contact_ok = []

    def contact():
        last = r.people()[-1]["name"]       # a row far from the first: a screen that opens the first person for every row is found here
        ok, why = r.open_person(last)
        if not ok:
            return ok, why
        other = r.contact()["name"]
        ok, why = r.open_people()          # a fresh walk: this case never leans on the way-out key, the keys case judges it
        if not ok:
            return ok, why
        i = r.person_index(exp["linea"])
        ok, why = r.open_person(exp["linea"])
        if not ok:
            return ok, why
        c = r.contact()
        good = c["name"] == exp["linea"] and sorted(a.lower() for a in c["addresses"]) == exp["addresses"] and c["initials"] != "" and other == last
        contact_ok.append(good)
        return good, "row %s opened %r with %s (wanted %s, %s); the last row opened %r (wanted %r)" % (i, c["name"], c["addresses"], exp["linea"], exp["addresses"], other, last)
    r.case("IP-people-1.contact", contact)
    if not contact_ok or not contact_ok[0]:
        return

    def vip():
        v0 = r.contact()["vip"]
        e1 = r.click(P + ".contact.vip")
        v1 = r.wait_until(lambda: r.contact()["vip"], lambda v: v != v0)
        e2 = r.click(P + ".contact.vip")
        v2 = r.wait_until(lambda: r.contact()["vip"], lambda v: v == v0)
        return v1 == (not v0) and v2 == v0, "VIP before %s, after one tap %s (wanted %s), after a second tap %s (wanted %s)%s" % (
            v0, v1, not v0, v2, v0, " [%s]" % (e1 or e2) if (e1 or e2) else "")
    r.case("IP-people-1.vip", vip)

    def every_person():
        """Every row of the list opens its own person, and the VIP row (where the page draws one) works there: a page that offers a VIP it cannot set,
        or a row whose tap opens nothing, is found on the row it happens on, not on the one row the other cases chose."""
        ok, why = r.open_people()
        if not ok:
            return ok, why
        names = [p["name"] for p in r.people()][:20]
        problems, offered = [], 0
        for n in names:
            ok, why = r.open_people()
            if ok:
                ok, why = r.open_person(n)
            if not ok:
                problems.append("%s: %s" % (n, why))
                continue
            c = r.contact()
            if c["name"] != n:
                problems.append("row %r opened %r" % (n, c["name"]))
                continue
            if not c.get("vip_offered"):
                if not c.get("vip_note"):
                    problems.append("%s: no VIP switch and no sentence saying why" % n)
                if c.get("act_failure"):
                    problems.append("%s: no VIP row, yet the failure %r" % (n, c["act_failure"]))
                continue
            offered += 1
            v0 = c["vip"]
            err = r.click(P + ".contact.vip")
            v1 = r.wait_until(lambda: r.contact()["vip"], lambda v: v != v0)
            fail = r.contact().get("act_failure")
            r.click(P + ".contact.vip")
            r.wait_until(lambda: r.contact()["vip"], lambda v: v == v0)
            if err or fail or v1 != (not v0):
                problems.append("%s: VIP before %s, after a tap %s, failure %r%s" % (n, v0, v1, fail, " [%s]" % err if err else ""))
        r.open_people()
        r.open_person(exp["linea"])      # the cases after this one start on Linea's page
        return not problems and offered > 0, "%d rows opened their own person, the VIP row set and cleared on %d; %s" % (len(names), offered, "; ".join(problems) if problems else "no row failed")
    r.case("IP-people-1.every-person", every_person)

    def block_cancel():
        a = r.contact()["addresses"][0]
        e = r.click(P + ".contact.block")
        c1 = r.wait_until(lambda: r.contact(), lambda c: c["confirming_block"] is not None or c["blocked"])
        asked = c1["confirming_block"] == a and c1["blocked"] is False
        e2 = r.click(P + ".contact.block.cancel")
        c2 = r.wait_until(lambda: r.contact(), lambda c: c["confirming_block"] is None)
        return asked and c2["confirming_block"] is None and c2["blocked"] is False, \
            "after one tap on Block: confirm names %r, blocked %s (wanted the address %r, nothing blocked); after Cancel: confirm %r, blocked %s (wanted nothing blocked)%s" % (
                c1["confirming_block"], c1["blocked"], a, c2["confirming_block"], c2["blocked"], " [%s]" % (e or e2) if (e or e2) else "")
    r.case("IP-people-1.block-cancel", block_cancel)

    def block_confirm():
        a = r.contact()["addresses"][0]
        r.click(P + ".contact.block")
        e = r.click(P + ".contact.block.confirm")
        c = r.wait_until(lambda: r.contact(), lambda c: c["blocked"] is True)
        return c["blocked"] is True and c["confirming_block"] is None and c["act_failure"] is None, \
            "after Block and its confirm: blocked %s, confirm %r, failure %r (wanted %s blocked, no confirm left)%s" % (c["blocked"], c["confirming_block"], c["act_failure"], a, " [%s]" % e if e else "")
    r.case("IP-people-1.block-confirm", block_confirm)

    def mail():
        subjects = sorted(m["subject"] for m in r.ctl.rows(P + ".contact.messages"))
        return subjects == exp["mail"], "subjects %s (wanted every mail of %s)" % (subjects, exp["addresses"])
    r.case("IP-people-1.contact-mail", mail)

    def accounts():
        # PR4 (the lead, 30 Nov; the Mac journey's J2.7/each-row-has-account): each mail row of the person's page names its own mail's account
        # (PeoplePhoneProbe.swift:42 serves `account`: r.accountId)
        got = {m["id"]: m["account"] for m in r.ctl.rows(P + ".contact.messages")}
        return bool(got) and got == {i: a for i, a in exp["accounts"].items() if i in got} and set(got) == set(exp["accounts"]), \
            "each mail row's account %s (wanted %s)" % (got, exp["accounts"])
    r.case("IP-people-1.contact-account", accounts)

    def opens():
        rows = r.ctl.rows(P + ".contact.messages")
        first = rows[0]["id"]
        err = r.click(P + ".contact.messages.0")
        got = r.wait_for(r.surface, "iphone-thread")
        shown = r.one("iphone-thread.open")["message"] if got == "iphone-thread" else None
        return got == "iphone-thread" and shown == first, "after the tap: surface %s, the thread shows %s (wanted %s)%s" % (got, shown, first, " [%s]" % err if err else "")
    r.case("IP-people-1.contact-opens", opens)

    def back():
        err = r.click("iphone-thread.back")
        got = r.wait_for(r.surface, P)
        kind = r.page()["kind"] if got == P else None
        return got == P and kind == "contact", "after Back from the mail: surface %s, page %s (wanted the person's page)%s" % (got, kind, " [%s]" % err if err else "")
    r.case("IP-people-1.contact-back", back)

    def keys():
        words = []
        # the field of a person's page opens the inbox's search
        err = r.click(P + ".key.field")
        s1 = r.wait_for(r.surface, "iphone-search")
        words.append("field on the page: surface %s%s" % (s1, " [%s]" % err if err else ""))
        ok1 = s1 == "iphone-search"
        # Compose, from a person's page
        r.open_people()
        r.open_person(exp["linea"])
        err = r.click(P + ".key.field-key")
        up = r.wait_until(lambda: (r.ctl.uistate().get("overlay"), r.surface()), lambda t: "iphone-composer" in t)
        words.append("Compose: overlay, surface %s%s" % (up, " [%s]" % err if err else ""))
        ok2 = "iphone-composer" in up
        # the way out on a person's page returns to the list (the top link and the foot key, one each); on the list the foot key leaves for Mailboxes
        ok3 = True
        for label, ax in (("top link", P + ".top.back"), ("foot key", P + ".key.way-out")):
            r.open_people()
            r.open_person(exp["linea"])
            try:      # the frame's own record at the click, pass or fail: which test of the top link's guard held
                fs = r.ctl.rows("iphone-frame.state") or [{}]
                seen = " (frame: surface %s, top_back %s, top_back_fault %r)" % (fs[0].get("surface"), fs[0].get("top_back"), fs[0].get("top_back_fault"))
            except Exception as e:
                seen = " (frame state unreadable: %s)" % type(e).__name__
            err = r.click(ax)
            kind = r.wait_until(lambda: r.page()["kind"], lambda k: k == "list")
            words.append("way-out on the page (%s)%s: kind %s%s" % (label, seen if label == "top link" else "", kind, " [%s]" % err if err else ""))
            ok3 = ok3 and kind == "list" and not err      # a press the app refused ("nothing to click") proves nothing, even when the page is gone anyway
        err = r.click(P + ".key.way-out")
        s4 = r.wait_for(r.surface, "iphone-mailboxes")
        words.append("way-out on the list: surface %s%s" % (s4, " [%s]" % err if err else ""))
        ok4 = s4 == "iphone-mailboxes"
        return ok1 and ok2 and ok3 and ok4, "; ".join(words)
    r.case("IP-people-1.keys", keys)


def merge_cases(r, ce):
    """The Merge, on the corpus of this folder. The launch sample comes back when the case ends (`fixture reset`)."""
    try:
        r.reset()
        r.ctl.send("fixture", "corpus", corpus_path())
        ok, why = r.open_people(reset=False)
        if not ok:
            r.case("IP-people-1.merge-offered", lambda: (False, why))
            return
        names = [p["name"] for p in r.people()]
        absent = [n for n in ce["names"] if n not in names]
        if absent:
            r.case("IP-people-1.merge-offered", lambda: (None, "the corpus did not load: %s missing from %s" % (absent, names)))
            return
        before = len(names)
        ok, why = r.open_person(LINEA)
        if not ok:
            r.case("IP-people-1.merge-offered", lambda: (ok, why))
            return

        def offered():
            c = r.contact()
            want = "billing@linea-supply-example.com"
            return c["look_alike"] == want, "the offer names %r (wanted %s: the first look-alike, not the third address %s)" % (c["look_alike"], want, ce["third"])
        r.case("IP-people-1.merge-offered", offered)
        err = r.click(P + ".contact.merge")
        r.wait_until(lambda: r.contact()["look_alike"], lambda v: v is None or v == ce["third"])
        c = r.contact()

        def joins():
            return sorted(a.lower() for a in c["addresses"]) == ce["two"] and c["look_alike"] != "billing@linea-supply-example.com", \
                "after Merge: addresses %s (wanted exactly %s), offer %r%s" % (c["addresses"], ce["two"], c["look_alike"], " [%s]" % err if err else "")
        r.case("IP-people-1.merge-joins", joins)

        def exact():
            return ce["third"] not in [a.lower() for a in c["addresses"]] and len(c["addresses"]) == 2 and r.page()["merge_failure"] is None, \
                "after Merge: %s; the third address %s must stay apart; failure %r" % (c["addresses"], ce["third"], r.page()["merge_failure"])
        r.case("IP-people-1.merge-exact", exact)

        def order():
            rows = r.ctl.rows(P + ".contact.messages")
            ms = [m["received_ms"] for m in rows]
            return len(ms) == len(ce["mail_ids"]) and all(a >= b for a, b in zip(ms, ms[1:])), "received_ms down the merged page %s (newest first: never rising; %d mails wanted)" % (ms, len(ce["mail_ids"]))
        r.case("IP-people-1.merge-order", order)

        def mail():
            ids = sorted(m["id"] for m in r.ctl.rows(P + ".contact.messages"))
            return ids == ce["mail_ids"] and c["mail"] == len(ce["mail_ids"]), "the card lists %s (wanted the mail of both addresses %s)" % (ids, ce["mail_ids"])
        r.case("IP-people-1.merge-mail", mail)

        def listing():
            r.click(P + ".key.way-out")
            r.wait_for(lambda: r.page()["kind"], "list")
            rows = r.people()
            apart = [p["name"] for p in rows if p["addresses"] == ["billing@linea-supply-example.com"]]
            names = [p["name"] for p in rows]
            return not apart and LINEA_PRESS in names and MARTA in names and len(rows) == before - 1, \
                "people after Merge %s (%d, was %d); the joined person still apart: %s" % (names, len(rows), before, apart)
        r.case("IP-people-1.merge-list", listing)
    except RuntimeError as e:      # a row that is gone (the person's page taken back): a judged line with the navigation record, never a stop
        detail = "the Merge walk lost a screen: %s" % e
        try:
            from lib.pagedrawn import stack_rows
            detail += " | navigation record: %s" % (stack_rows(r.ctl),)
        except Exception as e2:
            detail += " | navigation record unavailable (%s)" % type(e2).__name__
        r.case("IP-people-1.merge-walk", lambda: (False, detail))
        for cid in ("merge-joins", "merge-exact", "merge-order", "merge-mail", "merge-list"):
            if not any(c[0] == "IP-people-1." + cid for c in r.cases):
                r.case("IP-people-1." + cid, lambda: (None, "not judged: the Merge walk lost the person's page (see IP-people-1.merge-walk)"))
    finally:
        try:
            r.ctl.send("fixture", "reset")
        except Exception:
            pass


def notes_cases(r):
    ok, why = r.open_notes()
    r.case("IP-people-1.notes-door", lambda: (ok, why))
    if not ok:
        return

    def empty():
        page = r.notes_page()
        title = r.empty_title()
        return page["all"] == 0 and page["tab"] == "all" and r.notes() == [] and title == NO_NOTES, \
            "all=%s, tab=%s, rows %s, empty title %r (wanted %r)" % (page["all"], page["tab"], r.notes(), title, NO_NOTES)
    r.case("IP-people-1.notes-empty", empty)

    def tabs():
        err = r.click(N + ".tab.due")
        tab = r.wait_until(lambda: r.notes_page()["tab"], lambda t: t == "due")
        title = r.empty_title()
        err2 = r.click(N + ".tab.all")
        back = r.wait_until(lambda: r.notes_page()["tab"], lambda t: t == "all")
        return tab == "due" and back == "all" and title == NO_REMINDERS, "tab after Reminders due: %s (empty title %r, wanted %r); after All notes: %s%s" % (
            tab, title, NO_REMINDERS, back, " [%s]" % (err or err2) if (err or err2) else "")
    r.case("IP-people-1.notes-tab", tabs)

    def new_note():
        err = r.click(N + ".key.field-key")
        got = r.wait_for(r.surface, "iphone-thread")
        subject = r.one("iphone-thread.subject")["subject"] if got == "iphone-thread" else None
        return got == "iphone-thread" and bool(subject), "after the plus key: surface %s, the thread's subject %r (wanted a mail opened to write a note on)%s" % (got, subject, " [%s]" % err if err else "")
    r.case("IP-people-1.notes-new", new_note)

    # a note is written on its mail, the way a person writes it (More, then Note), then read here
    r.reset()
    rows = r.ctl.rows("iphone-inbox.list")
    if not rows:
        r.case("IP-people-1.note-listed", lambda: (None, "the inbox lists no mail to write a note on"))
        return
    idx = 1 if len(rows) > 1 else 0      # not the first row: a line that opens "the first mail of the inbox" is then a different mail
    first = rows[0]["id"]
    try:
        r.ctl.click("iphone-inbox.list.row.%d" % idx)
        r.wait_for(r.surface, "iphone-thread")
        subject = r.one("iphone-thread.subject")["subject"]
        r.ctl.click("iphone-thread.key.field-key")
        r.ctl.click("iphone-thread.more.note")
        r.ctl.type(NOTE)
        r.ctl.click("iphone-thread.note.save")
        r.ctl.click("iphone-thread.back")
        r.wait_for(r.surface, "iphone-inbox")
    except Exception as e:
        r.case("IP-people-1.note-listed", lambda: (None, "the note could not be written through the thread (%s): the open-mail part's ids moved" % e))
        return
    ok, why = r.go("iphone-inbox.back", "iphone-mailboxes")
    ok, why = r.go("iphone-mailboxes.notes", N) if ok else (ok, why)
    if not ok:
        r.case("IP-people-1.note-listed", lambda: (False, why))
        return

    def listed():
        page, rows = r.notes_page(), r.notes()
        row = rows[0] if rows else None
        good = page["all"] == 1 and row is not None and row["text"] == NOTE and row["subject"] == subject and row["due"] is False
        return good, "all=%s, first line %s (wanted the note %r on the mail %r)" % (page["all"], row and (row["text"], row["subject"]), NOTE, subject)
    r.case("IP-people-1.note-listed", listed)

    def opens():
        rows = r.notes()
        want = rows[0]["message"] if rows else None
        err = r.click(N + ".list.note.0")
        got = r.wait_for(r.surface, "iphone-thread")
        shown = r.one("iphone-thread.open")["message"] if got == "iphone-thread" else None
        return got == "iphone-thread" and shown == want, "after the tap: surface %s, the thread shows %s (wanted the note's mail %s; inbox row 0 is %s)%s" % (
            got, shown, want, first, " [%s]" % err if err else "")
    r.case("IP-people-1.note-opens", opens)

    def back():
        err = r.click("iphone-thread.back")
        got = r.wait_for(r.surface, N)
        return got == N, "after Back from the note's mail: surface %s (wanted %s)%s" % (got, N, " [%s]" % err if err else "")
    r.case("IP-people-1.note-back", back)

    def find():
        err = r.click(N + ".key.field")
        opened = r.wait_until(lambda: r.notes_page()["finding"], lambda v: v is True)
        r.ctl.type("zzqx")
        none = r.wait_until(lambda: r.notes(), lambda rows: rows == [])
        title = r.empty_title()
        err2 = r.click(N + ".key.way-out")
        back = r.wait_until(lambda: r.notes(), lambda rows: len(rows) == 1)
        page = r.notes_page()
        return opened is True and none == [] and title == NO_MATCH and len(back) == 1 and page["finding"] is False and page["query"] == "", \
            "field %s, rows for zzqx %s, empty title %r, after Cancel %d row(s), query %r%s" % (opened, none, title, len(back), page["query"], " [%s]" % (err or err2) if (err or err2) else "")
    r.case("IP-people-1.notes-find", find)

    def way_out():
        err = r.click(N + ".key.way-out")
        got = r.wait_for(r.surface, "iphone-mailboxes")
        return got == "iphone-mailboxes", "way-out: surface %s%s" % (got, " [%s]" % err if err else "")
    r.case("IP-people-1.notes-way-out", way_out)


PEOPLE_VIPS = P + ".vips"


# ---------------------------------------------------------------------------------------------------------------- the source cases (no app)
def read_folder(folder):
    out = {}
    for n in sorted(os.listdir(folder)):
        if n.endswith(".swift"):
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                out[n] = f.read()
    return out


def code_only(text):
    return "\n".join(re.sub(r"//.*$", "", ln) for ln in text.splitlines())


def catalogue_langs(path=CATALOGUE):
    """key -> the languages the string catalogue holds a non-empty value for."""
    with open(path, encoding="utf-8") as f:
        strings = json.load(f)["strings"]
    return {k: {l for l, v in (e.get("localizations") or {}).items() if (v.get("stringUnit") or {}).get("value")} for k, e in strings.items()}


def source_cases(r, folder=FOLDER, patch=PATCH, catalogue=None):
    files = read_folder(folder)
    code = {n: code_only(t) for n, t in files.items()}

    def one_stack():
        bad = [n for n, t in code.items() if re.search(r"\b(NavigationStack|NavigationView|NavigationSplitView)\b", t)]
        return not bad, "a NavigationStack, NavigationView or NavigationSplitView in %s: the phone has ONE stack, the root's" % bad if bad else "no NavigationStack in %d files" % len(files)
    r.case("IP-people-src.one-stack", one_stack)

    def literals():
        rx = re.compile(r'\b(Text|Button|TextField|Label|SecureField|navigationTitle|accessibilityLabel|Section)\("[^"\\]*[A-Za-z]')
        bad = sorted({"%s: %s" % (n, m.group(0)) for n, t in code.items() for m in rx.finditer(t)})
        return not bad, "literal user-facing words %s: every word goes through Words.text (PeoplePhoneWords)" % bad if bad else "no literal word in a Text(, Button(, TextField(, Label("
    r.case("IP-people-src.literals", literals)

    def device():
        rx = re.compile(r"UIScreen\.main|UIDevice\.current|userInterfaceIdiom|UIDeviceOrientation|interfaceOrientation|safeAreaInsets|\b(466|951|669|678|469|402|874)\b")
        bad = sorted({"%s: %s" % (n, m.group(0)) for n, t in code.items() for m in rx.finditer(t)})
        return not bad, "reads of the device or a typed Duo size %s: the layout comes from the space the app is given" % bad if bad else "no UIScreen.main, UIDevice.current, orientation, inset read or Duo size"
    r.case("IP-people-src.device-reads", device)

    def registration():
        text = code.get("PeoplePhoneRegistration.swift", "")
        add = re.compile(r'PhoneRegistry\.addScreen\(surface:\s*"([^"]*)",\s*overlay:\s*(nil|"[^"]*"),\s*door:\s*\[([^\]]*)\]')
        surf = re.compile(r"^iphone-[a-z0-9]+(-[a-z0-9]+)*$")
        door = re.compile(r"^iphone-[a-z0-9]+(-[a-z0-9]+)*(\.[A-Za-z0-9-]+)+$")
        screens = [(m.group(1), [d.strip().strip('"') for d in m.group(3).split(",") if d.strip()]) for m in add.finditer(text)]
        names = [s for s, _ in screens]
        problems = []
        for want in (P, N):
            if want not in names:
                problems.append("screen %s not registered" % want)
        for s, doors in screens:
            if not surf.match(s):
                problems.append("surface %r breaks the grammar" % s)
            if not doors:
                problems.append("%s has no door" % s)
            problems += ["door %r of %s breaks the grammar" % (d, s) for d in doors if not door.match(d)]
        pages = re.findall(r'addPages\(owner:\s*"([^"]*)"', text)
        problems += ["pages owner %s is no registered screen" % o for o in pages if o not in names]
        keys = re.findall(r'PhoneFrameKeys\.add\(surface:\s*"([^"]*)"', text)
        problems += ["no keys registered with the frame for %s" % s for s in (P, N) if s not in keys]
        grounds = re.findall(r'PhoneFrameGrounds\.add\(surface:\s*"([^"]*)"', text)
        problems += ["no ground declared for %s" % s for s in (P, N) if s not in grounds]
        titles = re.findall(r'PhoneTitles\.add\(surface:\s*"([^"]*)"', text)
        problems += ["no title registered with the frame's top line for %s" % s for s in (P, N) if s not in titles]
        return not problems, "; ".join(problems) if problems else "screens %s, pages %s, keys %s, grounds %s" % (names, pages, keys, grounds)
    r.case("IP-people-src.registration", registration)

    def mark():
        bad = sorted({"%s: %s" % (n, m.group(0)) for n, tx in code.items() for m in re.finditer(r"\bColor\(\s*(red|white|hex|\.sRGB|UIColor|NSColor)|#[0-9A-Fa-f]{6}\b|UIColor\(|NSColor\(", tx)})
        parts = (code.get("PeoplePhoneParts.swift", "") + code.get("PeoplePhoneTokens.swift", ""))
        problems = ["a colour typed by hand %s" % bad] if bad else []
        if "PhonePersonMark(" not in parts:
            problems.append("PeopleAvatar does not draw the frame's PhonePersonMark")
        return not problems, "; ".join(problems) if problems else "the person's mark is the frame's PhonePersonMark; no colour typed in any PeoplePhone file"
    r.case("IP-people-src.mark", mark)

    def one_field():
        """ONE field per screen, the frame's: the list and Notes hand the frame a typing find (PhoneFootFind: words = the screen's query, keyboard = its
        `finding`); no screen draws a foot or a find field of its own."""
        keys = code.get("PeoplePhoneKeys.swift", "")
        problems = []
        if len(re.findall(r"PhoneFootFind\(text:", keys)) != 2 or keys.count("find: find") != 2:
            problems.append("the list and Notes do not both hand the frame a typing find")
        for n, tx in code.items():
            if re.search(r"PeopleFoot|PeopleFindField|TextField\(", tx):
                problems.append("%s draws a foot or a find field of its own" % n)
        return not problems, "; ".join(problems) if problems else "the list and Notes hand the frame a typing find; no screen draws its own foot or field"
    r.case("IP-people-src.one-field", one_field)

    def block_text():
        words, page = code.get("PeoplePhoneWords.swift", ""), code.get("PersonPagePhone.swift", "")
        problems = []
        if "ThreadPhoneWords.blockLine" not in page:
            problems.append("PersonPagePhone does not show the open mail's Block sentence (ThreadPhoneWords.blockLine)")
        if re.search(r"cannot be undone|stops reaching|goes to Junk", words):
            problems.append("PeoplePhoneWords holds a sentence of its own about what Block does")
        return not problems, "; ".join(problems) if problems else "the Block confirm names the address and shows the open mail's sentence; no sentence of its own"
    r.case("IP-people-src.block-text", block_text)

    def catalogued():
        """Every sentence of the part is a key of the string catalogue with all 14 languages: a sentence listed in a lane report is not a translation."""
        have = catalogue if catalogue is not None else catalogue_langs()
        keys = sorted({m.group(1) for tx in code.values() for m in re.finditer(r'Words\.text\("((?:[^"\\]|\\.)*)"', tx)})
        short = {k: sorted(set(LANGS) - have.get(k, set())) for k in keys if set(LANGS) - have.get(k, set())}
        return not short, "%d of %d sentences are short of the 14 languages in the catalogue: %s" % (len(short), len(keys), short) if short else "%d sentences, each a catalogue key with 14 languages" % len(keys)
    r.case("IP-people-src.catalogue", catalogued)

    def foot_back():
        """Each screen's key set holds the Back (the way-out slot; on the list and Notes it reads Cancel while the find holds the keyboard), as frames 49, 50, 51."""
        keys = code.get("PeoplePhoneKeys.swift", "")
        n = len(re.findall(r"slot: \.wayOut", keys))
        return n >= 5, "%d way-out keys in the key sets (wanted 5: the person's page, and Back and Cancel on the list and on Notes)" % n
    r.case("IP-people-src.foot-back", foot_back)

    def block_ask():
        """The Block ask is the Mac's destructive rule and the open mail's ask: the confirming key in the danger colour (Settings' Remove account), the address
        broken only at its "@" (a zero-width space before it), and the open mail's sentence under the title."""
        page = code.get("PersonPagePhone.swift", "")
        problems = []
        if not re.search(r"Text\(PeoplePhoneWords\.block\)\.phoneText\(PhoneType\.headline\)\.foregroundStyle\(WhooshSystemHue\.danger\)", page):
            problems.append("the confirming Block key is not in the danger colour")
        if 'replacingOccurrences(of: "@", with: "\\u{200B}@")' not in page:
            problems.append("the address in the title can break inside a word (no zero-width space before the @)")
        if "ThreadPhoneWords.blockLine" not in page:
            problems.append("the sentence under the title is not the open mail's")
        return not problems, "; ".join(problems) if problems else "the confirming key is the danger colour, the address breaks only at the @, the sentence is the open mail's"
    r.case("IP-people-src.block-ask", block_ask)

    def top_served():
        """The top link is a drawn view the frame does not serve (it serves keys only): this part serves `<surface>.top.back`, and on a person's page."""
        feat = code.get("PeoplePhoneFeature.swift", "")
        ok = 'ax + ".top.back"' in feat and "people.currentAddress != nil" in feat
        return ok, "the feature serves iphone-people.top.back while the top line draws it" if ok else "no part serves iphone-people.top.back: a case pressing it would press an id nothing answers"
    r.case("IP-people-src.top-served", top_served)

    def top_line():
        """Every pushed screen draws the frame's top line, which draws the Back (`<surface>.top.back`): without it the screen has no way back."""
        problems = []
        for n in ("PeopleListPhone.swift", "NotesListPhone.swift", "PersonPagePhone.swift", "ContactPagePhone.swift"):
            if "PhoneTopLine(surface:" not in code.get(n, ""):
                problems.append("%s draws no PhoneTopLine" % n)
        if "PhoneBackButton" in "".join(code.values()):
            problems.append("a screen draws its own PhoneBackButton")
        return not problems, "; ".join(problems) if problems else "four screens draw the frame's top line; no own Back button"
    r.case("IP-people-src.top-line", top_line)

    def person_page():
        """Frame 50: the VIP row is a switch; every section is the small-capitals eyebrow with the count; the name is the title3 style."""
        page = code.get("PersonPagePhone.swift", "")
        problems = []
        if "Toggle(isOn:" not in page or "whooshAx(PeopleIds.vip)" not in page:
            problems.append("the VIP row is not a switch carrying its id")
        if "PhoneSectionTitle(" in page or page.count("PeopleEyebrow(") < 2:
            problems.append("a section is not the small-capitals eyebrow with its count")
        if "Text(c.name).phoneText(PeoplePhoneDrawn.headName)" not in page or "size: 23" not in (code.get("PeoplePhoneParts.swift", "") + code.get("PeoplePhoneTokens.swift", "")):
            problems.append("the name is not the drawn 23 bold style (index.html:253)")
        return not problems, "; ".join(problems) if problems else "the VIP row is a switch, both sections are eyebrows with the count, the name is the drawn 23 bold style"
    r.case("IP-people-src.person-page", person_page)

    def look_list():
        """Frame 49's look (index.html:39, :175): a name regular, the lines and the title's hairline across the full width, the count one step above the address."""
        page = code.get("PeopleListPhone.swift", "")
        problems = []
        if re.search(r"Text\(p\.name\)\.phoneText\(PhoneType\.body, emphasized: true\)", page):
            problems.append("a person's name is semibold (the drawing's `.pp b` is weight 500)")
        if "PeoplePhoneMetrics.avatarRow" in page or ".padding(.leading" in page.split("private func list(")[1].split("private func row(")[0]:
            problems.append("the lines between people start at the name (the drawing's `.pp` border runs the full width)")
        if page.split("private func list(")[1].split("ForEach")[0].count("Rectangle()") < 1:
            problems.append("no hairline across the full width under the title (`.list{border-top}`)")
        return not problems, "; ".join(problems) if problems else "regular names, full-width lines, the title's hairline"
    r.case("IP-people-src.look-list", look_list)

    def look_person():
        """Frame 50's order and look (index.html:137-141, :237, :253): the accent mark 64 across, the name and address, ONE card of rows with tiles, the dashed merge note,
        then the mail; the page takes no title room under the top line (the drawing's mark stands at 106)."""
        page = code.get("PersonPagePhone.swift", "")
        problems = []
        if "PeopleHeadMark(name: c.name)" not in page:
            problems.append("the person's mark is not the accent-tint head mark")
        if "titleTop" in page:
            problems.append("the head keeps the large title's room under the top line")
        body = page.split("private func page(")[1].split("private func actions(")[0] if "private func page(" in page else ""
        if not (body.find("actions(c)") != -1 and body.find("actions(c)") < body.find("PeopleEyebrow(title: PeoplePhoneWords.mailWith")):
            problems.append("the VIP and Block card does not come before the mail")
        if page.count("PeopleActionTile(") < 2:
            problems.append("a card row has no tile")
        if "StrokeStyle(lineWidth" not in page or "dash:" not in page:
            problems.append("the merge offer is not the dashed note")
        return not problems, "; ".join(problems) if problems else "head mark, card before mail, tiles, dashed merge note"
    r.case("IP-people-src.look-person", look_person)

    def look_count():
        """Frame 49's count ends 17 from the edge (`.pp{padding:9px 16px}`; pair 051): the row's trailing room is the gutter less one step, not a full gutter."""
        page = code.get("PeopleListPhone.swift", "")
        ok = ".padding(.trailing, PhoneMetrics.gutter - WhooshSpacing.s4)" in page
        return ok, "the count's trailing room follows the drawn 17" if ok else "the row keeps a full gutter on its right: the count ends 21 from the edge, the drawing 17"
    r.case("IP-people-src.look-count", look_count)

    def look_gap():
        """Frame 49's first line starts 9 points lower (`.ttl{height:52px}`, index.html:36): the title takes its drawn box, and the count is the drawn 14 in the tertiary ink (`.cntp`, :252)."""
        parts, page = (code.get("PeoplePhoneParts.swift", "") + code.get("PeoplePhoneTokens.swift", "")), code.get("PeopleListPhone.swift", "")
        problems = []
        if "minHeight: PeoplePhoneMetrics.titleHeight" not in parts or "titleHeight: CGFloat = 52" not in parts:
            problems.append("the title has no 52 tall box (the first line starts 9 points too high)")
        if "PeoplePhoneDrawn.count).foregroundStyle(WhooshPalette.secondaryLabel)" not in page or "size: 14" not in parts:
            problems.append("the count is not the drawn 14 in the second ink")
        return not problems, "; ".join(problems) if problems else "the title's 52 box and the drawn count"
    r.case("IP-people-src.look-gap", look_gap)

    def group_shared():
        """A group card's sign, chevron and count come from the frame's shared views (PhoneGroupSign, PhoneGroupChevron, PhoneGroupCount): no sign size is typed in the card's tile."""
        parts = (code.get("PeoplePhoneParts.swift", "") + code.get("PeoplePhoneTokens.swift", ""))
        tile = parts.split("struct PeopleActionTile")[1].split("\n}\n")[0] if "struct PeopleActionTile" in parts else ""
        problems = []
        if "PhoneGroupSign(symbol: symbol)" not in tile:
            problems.append("the card tile does not draw its sign through PhoneGroupSign")
        if re.search(r"Image\(systemName: symbol\)|\.font\(\.system\(size:", tile):
            problems.append("the card tile types its own sign size")
        return not problems, "; ".join(problems) if problems else "the card tile's sign is the frame's shared PhoneGroupSign (compiles with root 714f61676)"
    r.case("IP-people-src.group-shared", group_shared)

    def look_row_head():
        """The list row is the ledger's drawn two-line row (PHONE_TWO_LINE_ROW_PT, 57), and the head mark is the drawn gradient from the accent token (index.html:253), no typed colour."""
        page, parts = code.get("PeopleListPhone.swift", ""), (code.get("PeoplePhoneParts.swift", "") + code.get("PeoplePhoneTokens.swift", ""))
        problems = []
        if "WhooshConstants.PHONE_TWO_LINE_ROW_PT" not in page:
            problems.append("the row height is not the ledger's two-line row")
        if "LinearGradient(colors:" not in parts.split("struct PeopleHeadMark")[1].split("\n}\n")[0]:
            problems.append("the head mark is not the drawn gradient")
        return not problems, "; ".join(problems) if problems else "the ledger's two-line row and the gradient head mark"
    r.case("IP-people-src.look-row-head", look_row_head)

    def look_pair8():
        """Pair 054 to 057: the VIP star at the drawn size, the person head's three gaps, and a note's text running to the row's right limit."""
        lst, per, notes = code.get("PeopleListPhone.swift", ""), code.get("PersonPagePhone.swift", ""), code.get("NotesListPhone.swift", "")
        problems = []
        if "PeoplePhoneMetrics.vipStar" not in lst:
            problems.append("the VIP star is the footnote size again (15 across, drawn 11)")
        if not all(k in per for k in ("headGapName", "headGapMark", "headGapCard")):
            problems.append("the person head's gaps are not the measured three")
        if "Spacer(minLength" in notes.split("private func row(")[1].split("private func mail(")[0] or notes.split("private func row(")[1].split("private func mail(")[0].count("frame(maxWidth: .infinity, alignment: .leading)") < 2:
            problems.append("a note's text stops 25 points before the row's right limit (a spacer in front of the edge)")
        return not problems, "; ".join(problems) if problems else "VIP star 10, head gaps, note text to the right limit"
    r.case("IP-people-src.look-pair8", look_pair8)

    def look_head2():
        """Pair 055 on build c102811fb: the head's top room is gone (the circle's centre 160), mark to name 6 (the name at 213), and the card's rows 49 apart."""
        per, parts = code.get("PersonPagePhone.swift", ""), (code.get("PeoplePhoneParts.swift", "") + code.get("PeoplePhoneTokens.swift", ""))
        problems = []
        if "headGapMark: CGFloat = 6" not in parts:
            problems.append("the mark-to-name gap is not the measured 6 (the name stands 3 high)")
        if ".padding(.top, WhooshSpacing.s2).padding(.bottom, PeoplePhoneMetrics.headGapCard)" in per:
            problems.append("the head keeps 2 points of top room (the circle stands 2 low)")
        if "actionRow: CGFloat = 49" not in parts or per.split("private func actions(")[1].split("private func blockConfirm(")[0].count("PeoplePhoneMetrics.actionRow") < 3:
            problems.append("the card's rows are not the drawn 49 apart")
        return not problems, "; ".join(problems) if problems else "head gaps 6, no top room, card rows 49"
    r.case("IP-people-src.look-head2", look_head2)

    def back_word():
        """The drawings draw the foot's back key as the chevron alone (`bar(I.back, field, key)`, g3.mjs:25 to 27; the parent's name is the top link's); its word is the one every back key of the phone reads."""
        keys = code.get("PeoplePhoneKeys.swift", "")
        bad = re.findall(r'symbol: "chevron\.left", word: "([^"]*)"', keys)
        wrong = [w for w in bad if w != "Back"]
        return bool(bad) and not wrong, "back keys read %s (wanted Back on every one)" % bad
    r.case("IP-people-src.back-word", back_word)

    def look_notes():
        """Frame 51's look (index.html:37, :256, :257): a note's words regular, its time a semibold run, full-width lines, a hairline under the tabs with the chosen tab's mark on it."""
        page = code.get("NotesListPhone.swift", "")
        problems = []
        if "Text(n.text).phoneText(PhoneType.callout)" not in page:
            problems.append("a note's words are not the regular callout (`.nrow b` weight 500)")
        if ".padding(.leading, PhoneMetrics.gutter + PeoplePhoneMetrics.noteIcon" in page:
            problems.append("the lines between notes start at the words (the drawing's border runs the full width)")
        tabs = page.split("private func tabs(")[1].split("private func tab(")[0] if "private func tabs(" in page else ""
        if "Rectangle().fill(WhooshPalette.separator)" not in tabs:
            problems.append("no hairline under the tabs")
        if "PhoneTime.words(n.writtenAtMs)" not in page or "emphasized: true) }" not in page:
            problems.append("a note's time is not its own semibold run")
        return not problems, "; ".join(problems) if problems else "regular words, semibold time, full-width lines, the tabs' hairline"
    r.case("IP-people-src.look-notes", look_notes)

    def title_left():
        parts = (code.get("PeoplePhoneParts.swift", "") + code.get("PeoplePhoneTokens.swift", ""))
        m = re.search(r"struct PeopleTitle\b.*?\n\}", parts, re.S)
        body = m.group(0) if m else ""
        problems = []
        if "PhoneType.largeTitle" not in body or not re.search(r"\.frame\(maxWidth:\s*\.infinity,[^)]*alignment:\s*\.(topLeading|leading)\)", body):
            problems.append("PeopleTitle is not a large title on the full width aligned .leading (the board's .ttl is at the left on 49 and on 51)")
        if "titleTop" in body or "PhoneLargeTitle" in body:
            problems.append("PeopleTitle adds the title's own top room under the frame's top line (a blank band between the top line and the title)")
        for n, word in (("PeopleListPhone.swift", "people"), ("NotesListPhone.swift", "notes")):
            if "PeopleTitle(text: PeoplePhoneWords.%s)" % word not in code.get(n, ""):
                problems.append("%s does not draw its title through PeopleTitle" % n)
            if re.search(r"PhoneLargeTitle\(", code.get(n, "")):
                problems.append("%s draws a bare PhoneLargeTitle" % n)
        return not problems, "; ".join(problems) if problems else "both lists draw their title through PeopleTitle, large, full width, aligned left"
    r.case("IP-people-src.title-left", title_left)

    def act_control():
        ids = code.get("PeoplePhoneIds.swift", "")
        raw = files.get("PeoplePhoneIds.swift", "")
        acts = []
        for ln in raw.splitlines():
            m = re.search(r"static (?:let|func) (\w+)\b.*//\s*(act|content)\b", ln)
            if m:
                acts.append((m.group(1), m.group(2)))
        views = "\n".join(t for n, t in code.items() if n.endswith("Phone.swift") or n in ("PeoplePhoneParts.swift",))
        feature = code.get("PeoplePhoneFeature.swift", "")
        problems = []
        for name, kind in acts:
            ref = "PeopleIds." + name
            drawn = any(ref in ln and "whooshAx(" in ln for ln in views.splitlines())
            if name == "vips":      # drawn by the frame's top line from the act's id
                drawn = "PhoneTopAct(id: PeopleIds.vips" in views
            served = ref in feature
            if name.startswith("door"):
                drawn = patch_draws(patch, name)
            if kind == "act" and not drawn:
                problems.append("%s is served but no control draws it" % name)
            if kind == "act" and not served:
                problems.append("%s is drawn but the feature serves no click for it" % name)
        if not acts:
            problems.append("PeoplePhoneIds.swift lists no id")
        loose = sorted({m.group(1) for ln in views.splitlines() for m in re.finditer(r"whooshAx\(PeopleIds\.(\w+)", ln) if m.group(1) not in {a for a, _ in acts}})
        problems += ["%s is drawn with an id PeopleIds does not list" % n for n in loose]
        # the id of a control may be drawn through a parameter of a shared view (the find field): the caller names it
        return not problems, "; ".join(problems) if problems else "%d ids, every act has its control and its click; every drawn id is listed" % len(acts)
    r.case("IP-people-src.act-control", act_control)


def patch_draws(patch, name):
    """The two door ids are drawn by MailboxesPhone: its rows (kind .door, key people|notes) are drawn by one card whose id is iphone-mailboxes.<key>.
    The tree that holds them is read; the patch of _captures/people is read only when it exists and the tree has no doors yet."""
    key = {"doorPeople": "people", "doorNotes": "notes"}.get(name)
    if key is None:
        return False
    rx = re.compile(r'MailboxesRow\(kind:\s*\.door,\s*key:\s*"%s"' % key)
    try:
        for n in sorted(os.listdir(MAILBOXES)):
            if n.endswith(".swift"):
                with open(os.path.join(MAILBOXES, n), encoding="utf-8") as f:
                    if rx.search(f.read()):
                        return True
    except OSError:
        pass
    if os.path.exists(patch):
        with open(patch, encoding="utf-8") as f:
            return ('accessibilityIdentifier("iphone-mailboxes.%s")' % key) in f.read()
    return False


# ---------------------------------------------------------------------------------------------------------------- one launch
def reset_cases(r):
    """`fixture reset` puts the screens' own state back (PeoplePhoneState and NotesPhoneState register for it): the worst leftovers a check or a person can
    leave (a typed find and VIPs only on People, the find and the All notes tab on Notes) are gone after one reset, and a key answers."""
    errs, seen = [], {}
    ok, why = r.open_people()
    if ok:
        errs.append(r.click(P + ".key.field"))
        r.ctl.type("zzqxreset")      # a text no other case types: the stand-in's broken copy keeps state only for these resets
        errs.append(r.click(PEOPLE_VIPS))
    r.reset()
    closed = {"depth": 0, "finding": False, "query": "", "vips_only": False, "picked": None}      # a closed screen serves no row: nothing is left on it
    seen["people"] = r.row_or(P + ".page", closed)
    ok2, why2 = r.open_notes()
    if ok2:
        errs.append(r.click(N + ".tab.all"))
        errs.append(r.click(N + ".key.field"))
        r.ctl.type("zzqxreset")
    r.reset()
    seen["notes"] = r.row_or(N + ".page", closed)

    def clean():
        p, n = seen["people"], seen["notes"]
        gone = p["depth"] == 0 and p["finding"] is False and p["query"] == "" and p["vips_only"] is False \
            and n["finding"] is False and n["query"] == "" and n["picked"] is None
        ok1, why1 = r.open_people()
        err = r.click(P + ".key.field")
        answers = r.wait_until(lambda: r.row_or(P + ".page", {"finding": None})["finding"], lambda v: v is True)
        r.click(P + ".key.way-out")
        return gone and ok and ok2 and ok1 and answers is True, "after `fixture reset`: people depth %s finding %s query %r vips_only %s; notes finding %s query %r picked %s; the foot field then answers: finding %s%s%s" % (
            p["depth"], p["finding"], p["query"], p["vips_only"], n["finding"], n["query"], n["picked"], answers, " [%s]" % err if err else "", "" if ok and ok2 else " (could not dirty the screens: %s %s)" % (why if not ok else "", why2 if not ok2 else ""))
    r.case("IP-people-1.fixture-reset", clean)


def judge(ctl, clock, argv, env, folder=FOLDER, patch=PATCH, welcome_left=None, catalogue=None):
    r = Run(ctl, clock)
    source_cases(r, folder, patch, catalogue)
    if ctl is None:
        r.case("IP-people-1.driven", lambda: (None, "not driven: no phone app socket ($WHOOSH_SOCKET_DIR)"))
        return r.cases
    surface = None
    if welcome_left is not None:
        surface = welcome_left(ctl)
    if surface is None:
        try:
            surface = ctl.uistate().get("surface")
        except Exception:
            surface = None
    if surface == WELCOME:
        r.case("IP-people-1.driven", lambda: (None, REMEDY_WELCOME))
        return r.cases
    exp = fixture_expectations()
    for name, phase in (("people", lambda: people_cases(r, exp)), ("merge", lambda: merge_cases(r, corpus_expectations())),
                        ("notes", lambda: notes_cases(r)), ("reset", lambda: reset_cases(r))):
        try:
            phase()
        except RuntimeError as e:      # a row that is not there: the phase says so and the next one runs, the totals line prints
            detail = "the %s walk could not read a row: %s" % (name, e)
            try:
                from lib.pagedrawn import stack_rows
                detail += " | navigation record: %s" % (stack_rows(r.ctl),)
            except Exception:
                pass
            r.case("IP-people-1.walk-" + name, lambda d=detail: (None, d))
    return r.cases


def report(cases):
    fails = [c for c in cases if c[1] == "FAIL"]
    nj = [c for c in cases if c[1] == "NOT JUDGED"]
    for cid, verdict, detail in cases:
        print("%-5s %-34s %s" % ({"PASS": "ok", "FAIL": "FAIL", "NOT JUDGED": "n/j"}[verdict], cid, detail))
    print("%d checks, %d failed, %d not judged" % (len(cases), len(fails), len(nj)))
    return 1 if fails or nj else 0


# ---------------------------------------------------------------------------------------------------------------- the stand-in phone
class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Refused(Exception):
    """The app said ok:false: the control is not there or it did nothing."""


def _initials(name):
    return "".join(w[0] for w in name.split()[:2]).upper()


class StandIn:
    """The people and notes screens of the app as the socket shows them, built from the same fixture and corpus the check reads. A mutant breaks one thing."""

    def __init__(self, mut=(), clock=None):
        self.mut = set(mut)
        self.clock = clock or FakeClock()
        self.world = "sample"
        self.reset_state()

    def has(self, m):
        return m in self.mut

    def reset_state(self):
        self.stack = ["iphone-inbox"]
        self.overlay = None
        self.path = []
        self.finding = False
        self.query = ""
        self.vips_only = False
        self.merge_failure = None
        self.tab_pick = None
        self.nfinding, self.nquery = False, ""
        self.notes_written = []
        self.blocked, self.confirm = set(), None
        self.thread = None
        self.more_open = self.note_open = False
        self.note_draft = ""
        self.typed_search = ""
        self.build_world()

    # ----- the world: people and mail
    def build_world(self):
        from lib.fixture import FX
        if self.world == "sample":
            msgs = [{"id": m["id"], "name": m["sender"], "from": m["from"].lower(), "subject": m["subject"], "ms": 2000 - i, "account": m["account"]}
                    for i, m in enumerate(FX["messages"])]
            decl = {FX["contacts"][0]["name"]: [a.lower() for a in FX["contacts"][0]["addresses"]]}
            msgs += [{"id": "own-%d" % k, "name": OWNER_NAME, "from": OWNER, "subject": "Sent %d" % k, "ms": 10 + k} for k in range(1, 5)]     # the owner's sent mail: row 0 of the real list
        else:
            c = corpus_doc()
            msgs = [{"id": m["id"], "name": m["from_name"], "from": m["from"].lower(), "subject": m["subject"], "ms": int(m["date"][8:10]) * 100000 + int(m["date"][11:13]) * 3600 + int(m["date"][14:16]) * 60} for m in c["messages"]]
            decl = {LINEA: ["orders@linea-supply-example.com", "billing@linea-supply-example.com"]}
        self.msgs = msgs
        self.cards = []
        for m in msgs:
            card = next((c for c in self.cards if m["from"] in c["addresses"]), None)
            if card is None:
                self.cards.append({"id": "ct-%d" % (len(self.cards) + 1), "name": m["name"], "addresses": [m["from"]]})
        self.decl = decl
        self.vip_names = {"Linea Supply", "Karim Haddad"}

    def mail_of(self, addrs):
        return sorted([m for m in self.msgs if m["from"] in addrs], key=lambda m: -m["ms"])

    def persons(self):
        out = []
        for c in self.cards:
            p = next((q for q in out if q["name"].lower() == c["name"].lower()), None)
            if p is None:
                out.append({"id": c["id"], "name": c["name"], "addresses": list(c["addresses"]), "cards": [c["id"]]})
            else:
                p["addresses"] += [a for a in c["addresses"] if a not in p["addresses"]]
        for p in out:
            for a in self.decl.get(p["name"], []):
                if a not in p["addresses"]:
                    p["addresses"].append(a)
        out.sort(key=lambda p: -len(self.mail_of(p["addresses"])))
        return out

    def person_rows(self):
        if self.has("list-empty"):
            return []
        rows = []
        for p in self.persons():
            if OWNER in p["addresses"] and not (self.has("owner-listed")):
                continue
            if self.has("list-misses-linea") and p["name"] == LINEA and self.world == "sample":
                continue
            vip = p["name"] in self.vip_names
            if self.vips_only and not vip and not self.has("vips-ignored"):
                continue
            q = self.query.strip()
            hay = (p["name"] + " " + " ".join(p["addresses"]))
            if q and not self.has("find-ignores-text"):
                if self.has("find-case-blind-lost"):
                    if q not in hay:
                        continue
                elif q.lower() not in hay.lower():
                    continue
            rows.append({"id": p["id"], "name": p["name"], "address": p["addresses"][0], "addresses": list(p["addresses"]), "mail": len(self.mail_of(p["addresses"])), "vip": vip})
        if self.query.strip() and not rows and self.has("find-none-lists-all"):
            self.query_none_all = True
            return [{"id": p["id"], "name": p["name"], "address": p["addresses"][0], "addresses": list(p["addresses"]), "mail": 1, "vip": False} for p in self.persons()]
        return rows

    def current_person(self):
        if not self.path:
            return None
        a = self.path[-1]
        return next((p for p in self.persons() if a in p["addresses"]), None)

    def look_alike(self, p):
        if self.has("no-offer"):
            return None
        domains = {a.split("@")[1] for a in p["addresses"]}
        for q in self.persons():
            if q["id"] != p["id"] and (q["name"].lower() == p["name"].lower() or any(a.split("@")[1] in domains for a in q["addresses"])):
                return q
        return None

    def merge(self):
        p = self.current_person()
        other = self.look_alike(p) if p else None
        if other is None or self.has("merge-dead"):
            raise Refused("the Merge did nothing")
        keep = next(c for c in self.cards if a_in(self.path[-1], c))
        drop = [c for c in self.cards if c["addresses"][0] in other["addresses"]]
        if self.has("merge-all-domain"):
            domains = {a.split("@")[1] for a in p["addresses"]}
            drop = [c for c in self.cards if c is not keep and c["addresses"][0].split("@")[1] in domains]
        for c in drop:
            keep["addresses"] += [a for a in c["addresses"] if a not in keep["addresses"]]
            self.cards.remove(c)

    def contact_mail(self, p):
        addrs = p["addresses"]
        if self.has("merge-drops-mail") and self.world == "corpus" and len(addrs) > 1:
            addrs = addrs[:1]
        rows = self.mail_of(addrs)
        if self.has("mail-oldest-first"):
            rows = list(reversed(rows))
        if self.has("mail-misses-one") and len(rows) > 1:
            rows = rows[:-1]
        return rows

    # ----- the verbs
    def uistate(self):
        empty = None
        if self.stack[-1] == P and not self.path and not self.person_rows() and not self.has("list-empty-silent"):
            q = self.query.strip()
            empty = {"title": NO_MATCH if q else (NO_VIPS if self.vips_only else "No people yet."), "line": "", "key_hint": ""}
        if self.stack[-1] == N and not self.notes_view() and not self.has("notes-empty-silent"):
            if self.nquery.strip():
                empty = {"title": NO_MATCH, "line": "", "key_hint": ""}
            else:
                empty = {"title": NO_REMINDERS if self.notes_tab() == "due" else NO_NOTES, "line": "", "key_hint": ""}
        return {"surface": "iphone-welcome-accounts" if self.has("welcome-stays") else self.stack[-1], "overlay": self.overlay, "empty_state": empty}

    def send(self, verb, *args):
        if verb == "fixture" and args == ("reset",):
            self.world = "sample"
            keep = (self.finding, self.query, self.vips_only, list(self.path), self.tab_pick, self.nfinding, self.nquery)
            self.reset_state()
            if self.has("reset-keeps") and (keep[6].startswith("zzqxreset") or keep[1].startswith("zzqxreset")):
                self.finding, self.query, self.vips_only, self.path, self.tab_pick, self.nfinding, self.nquery = keep
            return {"ok": True}
        if verb == "fixture" and args[:1] == ("corpus",):
            self.world = "corpus"
            self.cards = []
            self.build_world()
            return {"ok": True}
        raise Refused("not modelled: %s %s" % (verb, args))

    def type(self, text):
        if self.stack[-1] == P and self.finding:
            self.query += text
            return
        if self.stack[-1] == N and self.nfinding:
            if not self.has("notes-find-dead"):
                self.nquery += text
            return
        if self.note_open:
            self.note_draft += text
            return
        raise Refused("no field took the text")

    def notes_tab(self):
        due = 0
        return self.tab_pick or ("due" if due else "all")

    def notes_view(self):
        if self.notes_tab() == "due":
            return []
        rows = []
        for n in self.notes_written:
            if self.has("note-not-listed"):
                break
            m = next(x for x in self.msgs if x["id"] == n["mail"])
            other = next(x for x in self.msgs if x["id"] != n["mail"])
            shown = other if self.has("note-wrong-mail") else m
            rows.append({"id": n["id"], "text": n["text"], "message": shown["id"], "subject": shown["subject"], "sender": shown["name"], "due": False, "written_ms": 1})
        q = self.nquery.strip().lower()
        if q and not self.has("notes-find-dead"):
            rows = [x for x in rows if q in (x["text"] + x["subject"] + x["sender"]).lower()]
        return rows

    def rows(self, ax):
        if ax == "iphone-frame.state":
            return [{"surface": self.stack[-1], "top_back": bool(self.path), "top_back_fault": ""}]
        if ax == P + ".page":
            kind = "contact" if self.path else ("list" if self.stack[-1] == P else "closed")
            return [{"kind": kind, "depth": len(self.path), "finding": self.finding, "query": self.query, "vips_only": self.vips_only, "merge_failure": self.merge_failure}]
        if ax == P + ".people":
            return self.person_rows()
        if ax == P + ".contact":
            p = self.current_person()
            if p is None:
                return []
            alike = self.look_alike(p)
            return [{"id": p["id"], "name": p["name"], "initials": _initials(p["name"]), "addresses": list(p["addresses"]), "mail": len(self.contact_mail(p)),
                     "mark": "none", "look_alike": alike["addresses"][0] if alike else None, "vip": p["name"] in self.vip_names, "vip_offered": p["name"] != SIGNIN,
                     "vip_note": None if p["name"] != SIGNIN or self.has("signin-silent") else "Sign in again to Provanta RFP to change VIP.",
                     "blocked": p["addresses"][0] in self.blocked, "confirming_block": self.confirm, "act_failure": None}]
        if ax == P + ".contact.messages":
            p = self.current_person()
            return [{"ax": "%s.contact.messages.%d" % (P, i), "id": m["id"], "subject": m["subject"], "received_ms": m["ms"], "sender": m["name"], "address": m["from"],
                     "account": "acc-01" if self.has("mail-account-lost") else m.get("account", "acc")}
                    for i, m in enumerate(self.contact_mail(p))] if p else []
        if ax == N + ".page":
            return [{"tab": self.notes_tab(), "picked": self.tab_pick, "due": 0, "all": len(self.notes_written) if not self.has("note-not-listed") else 0,
                     "finding": self.nfinding, "query": self.nquery}]
        if ax == N + ".notes":
            return self.notes_view()
        if ax == "iphone-inbox.list":
            return [{"ax": "iphone-inbox.list.row.%d" % i, "id": m["id"], "subject": m["subject"]} for i, m in enumerate(self.msgs)]
        if ax == "iphone-thread.open":
            return [{"message": self.thread}] if self.thread else []
        if ax == "iphone-thread.subject":
            m = next((m for m in self.msgs if m["id"] == self.thread), None)
            return [{"subject": m["subject"]}] if m else []
        raise Refused("rows %s: not modelled" % ax)

    def push(self, s):
        self.stack.append(s)

    def open_mail(self, mid):
        self.thread = mid
        self.push("iphone-thread")
        self.overlay = "iphone-thread"

    def click(self, ax):
        s = self.stack[-1]
        if ax == "iphone-inbox.back" and s == "iphone-inbox":
            self.stack = ["iphone-mailboxes"]
            return
        if ax == "iphone-mailboxes.people" and s == "iphone-mailboxes" and not self.has("door-dead"):
            self.push(P)
            return
        if ax == "iphone-mailboxes.notes" and s == "iphone-mailboxes" and not self.has("notes-door-dead"):
            self.push(N)
            return
        if ax == PEOPLE_VIPS and s == P and not self.path and not self.has("vips-dead"):
            self.vips_only = not self.vips_only
            return
        if ax == P + ".key.way-out" and s == P and self.finding:
            if not self.has("find-cancel-dead"):
                self.finding, self.query = False, ""
            return
        if ax.startswith(P + ".list.person.") and s == P and not self.path:
            i = int(ax.rsplit(".", 1)[1])
            rows = self.person_rows()
            if i < len(rows):
                row = rows[0] if self.has("person-opens-first") else rows[i]
                if self.has("person-row-dead") and i == 2:
                    return
                self.path = [row["address"]]
                return
        if ax == P + ".contact.merge" and s == P and self.path:
            self.merge()
            self.after_merge()
            return
        if ax == P + ".contact.vip" and s == P and self.path and self.has("vip-fails-on-row") and self.current_person() is not None \
                and self.current_person()["name"] == [q["name"] for q in self.person_rows()][3]:
            raise Refused("click %s: did nothing (Could not change VIP.)" % ax)
        if ax == P + ".contact.vip" and s == P and self.path and not self.has("vip-dead"):
            p = self.current_person()
            if p["name"] in self.vip_names and not self.has("vip-wrong-way"):
                self.vip_names.discard(p["name"])
            else:
                self.vip_names.add(p["name"])
            return
        if ax == P + ".contact.block" and s == P and self.path and self.confirm is None:
            a = self.current_person()["addresses"][0]
            if self.has("block-one-tap"):
                self.blocked.add(a)
            else:
                self.confirm = "other@example.com" if self.has("block-wrong-address") else a
            return
        if ax == P + ".contact.block.cancel" and s == P and self.confirm is not None:
            if self.has("block-cancel-blocks"):
                self.blocked.add(self.confirm)
            self.confirm = None
            return
        if ax == P + ".contact.block.confirm" and s == P and self.confirm is not None and not self.has("block-confirm-dead"):
            self.blocked.add(self.confirm)
            self.confirm = None
            return
        if ax.startswith(P + ".contact.messages.") and s == P and self.path:
            i = int(ax.rsplit(".", 1)[1])
            rows = self.contact_mail(self.current_person())
            if i < len(rows) and not self.has("mail-opens-nothing"):
                self.open_mail(self.msgs[1]["id"] if self.has("mail-opens-wrong") else rows[i]["id"])
                self.back_to = P
                return
        if ax == N + ".tab.due" and s == N and not self.has("notes-tab-dead"):
            self.tab_pick = "due"
            return
        if ax == N + ".tab.all" and s == N and not self.has("notes-tab-dead"):
            self.tab_pick = "all"
            return
        if ax == N + ".key.way-out" and s == N and self.nfinding:
            self.nfinding, self.nquery = False, ""
            return
        if ax.startswith(N + ".list.note.") and s == N and not self.has("note-opens-nothing"):
            rows = self.notes_view()
            i = int(ax.rsplit(".", 1)[1])
            if i < len(rows):
                self.open_mail(self.msgs[0]["id"] if self.has("note-opens-wrong") else rows[i]["message"])
                self.back_to = N
                return
        # the frame's keys
        if ax == P + ".top.back" and s == P and not self.path:
            raise Refused("click %s: no top link on the list (the stack's root child draws none)" % ax)
        if ax == P + ".top.back" and self.has("top-back-dead"):
            return
        if ax in (P + ".top.back", P + ".key.way-out") and s == P and not self.has("way-out-dead"):
            if self.path:
                if self.has("page-back-leaves"):
                    self.stack.pop()
                    self.path = []
                else:
                    self.path.pop()
            else:
                self.stack = ["iphone-mailboxes"]
            return
        if ax == P + ".key.field" and s == P:
            if self.path:
                if not self.has("sender-search-dead"):
                    self.push("iphone-search")
                    return
            else:
                self.finding = True
                return
        if ax == P + ".key.field-key" and s == P and not self.has("compose-dead"):
            self.overlay = "iphone-composer"
            return
        if ax == N + ".key.way-out" and s == N:
            self.stack = ["iphone-mailboxes"]
            return
        if ax == N + ".key.field-key" and s == N and not self.has("notes-new-dead"):
            self.open_mail(self.msgs[0]["id"])
            self.back_to = N
            return
        if ax == N + ".key.field" and s == N:
            self.nfinding = True
            return
        # the inbox and the thread (the open-mail part's ids)
        if ax.startswith("iphone-inbox.list.row.") and s == "iphone-inbox":
            self.open_mail(self.msgs[int(ax.rsplit(".", 1)[1])]["id"])
            self.back_to = "iphone-inbox"
            return
        if ax == "iphone-thread.key.field-key" and s == "iphone-thread":
            self.more_open = True
            return
        if ax == "iphone-thread.more.note" and s == "iphone-thread" and self.more_open:
            self.note_open, self.note_draft = True, ""
            return
        if ax == "iphone-thread.note.save" and s == "iphone-thread" and self.note_open:
            self.notes_written.append({"id": "note-%d" % (len(self.notes_written) + 1), "text": self.note_draft, "mail": self.thread})
            self.note_open = self.more_open = False
            return
        if ax == "iphone-thread.back" and s == "iphone-thread":
            self.stack.pop()
            self.overlay = None
            if self.has("mail-back-lands-inbox") and self.back_to == P or self.has("note-back-lands-inbox") and self.back_to == N:
                self.stack = ["iphone-inbox"]
            return
        raise Refused("click %s: did nothing" % ax)

    def after_merge(self):
        if self.has("merge-list-keeps-two") and self.world == "corpus":
            self.decl_extra = True
            self.cards.append({"id": "ct-ghost", "name": "Linea Supply Billing", "addresses": ["billing@linea-supply-example.com"]})


def a_in(address, card):
    return address in card["addresses"]


class Phone:
    """The Ctl surface the check uses, over the stand-in."""

    def __init__(self, app):
        self.app = app
        self.mut = app.mut

    def call(self, fn, *a):
        try:
            return fn(*a)
        except Refused as e:
            raise RuntimeError(str(e))

    def send(self, verb, *a):
        return self.call(self.app.send, verb, *a)

    def click(self, ax):
        return self.call(self.app.click, ax)

    def type(self, text):
        return self.call(self.app.type, text)

    def rows(self, ax):
        return self.call(self.app.rows, ax)

    def uistate(self):
        return self.app.uistate()


SRC_MUTANTS = {
    "src-inner-stack": ("PeoplePhoneParts.swift", None, "\nstruct PeopleExtra: View { var body: some View { NavigationStack { EmptyView() } } }\n"),
    "src-literal": ("PeopleListPhone.swift", "PeopleTitle(text: PeoplePhoneWords.people)", 'PeopleTitle(text: PeoplePhoneWords.people); Text("Contacts")'),
    "src-device": ("PeoplePhoneParts.swift", None, "\nlet probe = UIScreen.main.bounds\n"),
    "src-duo-size": ("PeoplePhoneParts.swift", None, "\nlet width = 466\n"),
    "src-title-band": ("PeoplePhoneParts.swift", ".padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s2)", ".padding(.horizontal, PhoneMetrics.gutter).padding(.top, PhoneMetrics.titleTop)"),
    "src-vip-tick": ("PersonPagePhone.swift", "Toggle(isOn: Binding(get: { vip }, set: { _ in _ = state.toggleVip(c, m) })) {", "Button { _ = state.toggleVip(c, m) } label: {"),
    "src-section-sentence": ("PersonPagePhone.swift", "PeopleEyebrow(title: PeoplePhoneWords.addresses, count: c.addresses.count)", "PhoneSectionTitle(PeoplePhoneWords.addresses, trailing: \"\\(c.addresses.count)\")"),
    "src-title-centre": ("PeoplePhoneParts.swift", "alignment: .topLeading)\n            .accessibilityAddTraits(.isHeader)", "alignment: .center)\n            .accessibilityAddTraits(.isHeader)"),
    "src-typed-colour": ("PeoplePhoneParts.swift", None, "\nlet typed = Color(red: 0.1, green: 0.3, blue: 0.9)\n"),
    "src-two-fields": ("PeopleListPhone.swift", "                    PeopleTitle(text:", "                    PeopleFindField(); PeopleTitle(text:"),
    "src-block-own-text": ("PeoplePhoneWords.swift", 'Words.text("Block %@?", address)', 'Words.text("Block %@? Their mail stops reaching your inbox.", address)'),
    "src-uncatalogued": ("PeoplePhoneWords.swift", None, '\nlet extra = Words.text("A sentence nobody translated")\n'),
    "src-no-top-line": ("NotesListPhone.swift", "PhoneTopLine(surface: PeopleIds.notes)", "EmptyView()"),
    "src-block-key-colour": ("PersonPagePhone.swift", "foregroundStyle(WhooshSystemHue.danger)", "foregroundStyle(WhooshSystemHue.red)"),
    "src-no-find-notes": ("PeoplePhoneKeys.swift", "keys: s.finding && !columnUp ? [way, field] : [way, field, plus], find: find)", "keys: [way, field, plus])"),
    "src-no-foot-back": ("PeoplePhoneKeys.swift", 'PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "chevron.left", word: "Back") { _ = s.back(AppModel.shared) }', 'PhoneKey(id: id(.fieldKey), slot: .act, symbol: "chevron.left", word: "Back") { _ = s.back(AppModel.shared) }'),
    "src-top-unserved": ("PeoplePhoneFeature.swift", 'ax + ".top.back":', 'ax + ".top.gone":'),
    "src-look-list": ("PeopleListPhone.swift", "Text(p.name).phoneText(PhoneType.body)", "Text(p.name).phoneText(PhoneType.body, emphasized: true)"),
    "src-look-person": ("PersonPagePhone.swift", "PeopleHeadMark(name: c.name)", "PeopleAvatar(name: c.name, prominent: true)"),
    "src-look-notes": ("NotesListPhone.swift", "Text(n.text).phoneText(PhoneType.callout)", "Text(n.text).phoneText(PhoneType.body, emphasized: true)"),
    "src-look-count": ("PeopleListPhone.swift", ".padding(.trailing, PhoneMetrics.gutter - WhooshSpacing.s4)", ".padding(.trailing, PhoneMetrics.gutter)"),
    "src-look-name": ("PersonPagePhone.swift", "Text(c.name).phoneText(PeoplePhoneDrawn.headName)", "Text(c.name).phoneText(PhoneType.title3, emphasized: true)"),
    "src-look-gap": ("PeoplePhoneParts.swift", "minHeight: PeoplePhoneMetrics.titleHeight", "minHeight: 0"),
    "src-look-count-ink": ("PeopleListPhone.swift", "PeoplePhoneDrawn.count).foregroundStyle(WhooshPalette.secondaryLabel)", "PeoplePhoneDrawn.count).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)"),
    "src-group-own-sign": ("PeoplePhoneParts.swift", "PhoneGroupSign(symbol: symbol)", "Image(systemName: symbol).font(.system(size: 15))"),
    "src-look-row": ("PeopleListPhone.swift", "minHeight: CGFloat(WhooshConstants.PHONE_TWO_LINE_ROW_PT)", "minHeight: PhoneMetrics.accountRow"),
    "src-look-star": ("PeopleListPhone.swift", "PeoplePhoneMetrics.vipStar", "PhoneType.footnote.size"),
    "src-look-head-gap": ("PeoplePhoneTokens.swift", "headGapMark: CGFloat = 6", "headGapMark: CGFloat = 1"),
    "src-look-action-row": ("PeoplePhoneTokens.swift", "actionRow: CGFloat = 49", "actionRow: CGFloat = 44"),
    "src-back-word": ("PeoplePhoneKeys.swift", 'symbol: "chevron.left", word: "Back") { _ = s.back(AppModel.shared) },\n                PhoneKey(id: id(.field)', 'symbol: "chevron.left", word: "People") { _ = s.back(AppModel.shared) },\n                PhoneKey(id: id(.field)'),
    "src-act-no-control": ("PersonPagePhone.swift", ".whooshAx(PeopleIds.merge)", ""),
    "src-control-no-act": ("PeoplePhoneFeature.swift", "PeopleIds.vips: {", "PeopleIds.vipx: {"),
    "src-door-bad": ("PeoplePhoneRegistration.swift", '"iphone-mailboxes.people"]', '"people"]'),
    "src-screen-missing": ("PeoplePhoneRegistration.swift", 'PhoneRegistry.addScreen(surface: "iphone-notes"', 'PhoneRegistry.addScreen(surface: "iphone-note-list"'),
}


def mutated_folder(name):
    fname, old, new = SRC_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="peoplephone-mutant-")
    for f in os.listdir(FOLDER):
        if f.endswith(".swift"):
            shutil.copy(os.path.join(FOLDER, f), d)
    p = os.path.join(d, fname)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    if old is None:
        text += new
    else:
        if old not in text:
            raise RuntimeError("mutant %s: %r not found in %s" % (name, old, fname))
        text = text.replace(old, new, 1)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return d


def stand_in_catalogue():
    """The self-test's catalogue: every sentence of the real folder with all 14 languages (the judge is proved, not the catalogue)."""
    keys = {m.group(1) for tx in read_folder(FOLDER).values() for m in re.finditer(r'Words\.text\("((?:[^"\\]|\\.)*)"', tx)}
    return {k: set(LANGS) for k in keys}


def standin_run(mut=(), folder=FOLDER):
    clock = FakeClock()
    app = StandIn(mut, clock)
    welcome = (lambda c: "iphone-welcome-accounts") if "welcome-stays" in mut else (lambda c: "iphone-inbox")
    cases = judge(Phone(app), clock, [], {}, folder=folder, welcome_left=welcome, catalogue=stand_in_catalogue())
    out = {}
    for cid, verdict, detail in cases:
        out.setdefault(cid, []).append((verdict, detail))
    return out


def selftest():
    table = []
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        for line in f:
            if line.startswith("# MUT "):
                table.append([p.strip() for p in line[len("# MUT "):].split("|")])
    clean = standin_run()
    bad_clean = {c: v for c, v in clean.items() if any(x[0] != "PASS" for x in v)}
    for cid, v in sorted(clean.items()):
        print("clean  %-34s %s" % (cid, ",".join(x[0] for x in v)))
    for cid, v in sorted(bad_clean.items()):
        print("clean case not green: %s %s" % (cid, v))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        folder = None
        try:
            folder = mutated_folder(name) if name in SRC_MUTANTS else FOLDER
            res = standin_run((name,), folder)
        finally:
            if folder and folder != FOLDER:
                shutil.rmtree(folder, ignore_errors=True)
        if name == "welcome-stays":
            red = any(x[0] == "NOT JUDGED" for v in res.values() for x in v) and not any(c.startswith("IP-people-1.list") for c in res)
        else:
            red = any(x[0] == "FAIL" for x in res.get(case, []))
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(name)
    print("clean launch: %d cases, %d not green %s; %d mutants, %d not seen red %s" % (len(clean), len(bad_clean), sorted(bad_clean), len(table), len(missed), missed))
    n = len(clean) + len(table)
    f = len(bad_clean) + len(missed)
    print("%d checks, %d failed, 0 not judged" % (n, f))
    return 0 if f == 0 and table else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    from lib.ctl import Ctl, CouldNotDrive
    from lib.phonestart import leave_welcome
    try:
        ctl = Ctl().connect()
    except CouldNotDrive as e:
        sys.stderr.write("not driven: %s\n" % e)
        ctl = None
    return report(judge(ctl, Clock, argv, os.environ, welcome_left=leave_welcome))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
