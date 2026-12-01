#!/usr/bin/env python3
"""The phone's provider sign-in (A208, part phonesignin; owner 19 Nov 2026).

Drives the RUNNING iPhone app on the TEST ENGINE (--fixture-core: no provider, no network, no real account) over the control socket
(journeys/lib/ctl.py), on the add-account screen (`iphone-add-account`, the same card as the quick start's screen 6), and reads the block's
own row (Sources/Features/SignIn/SignInFeature.swift, PhoneSignInActs.rows):
  rows iphone-add-account.add.oauth   shown, phase, words, sign_in_enabled, sheet, redirect_uri, code_challenge_method,
                                      state/code_challenge/client_id as "present" or "absent" (never their values), refusal, accounts
The test doors `iphone-add-account.test-sheet-{approve,wrong-state,refuse,cancel}` hand the held sheet an answer as the iPhone's own sign-in
sheet would (test copies only). Cases:
  IP-phonesignin-1  a Microsoft address, found: the Mac's sign-in block is shown, Sign in enabled
  IP-phonesignin-2  a plain address (fastmail.com): no block
  IP-phonesignin-3  Sign in starts a sign-in whose authorize URL returns to whoosh://oauth/callback, with a state and an S256 challenge
  IP-phonesignin-4  the right answer adds the account and the screen hands back (the password add's landing)
  IP-phonesignin-5  a wrong state shows words on the screen and adds nothing
  IP-phonesignin-6  a cancel shows the Mac's sentence for a cancelled sign-in, Sign in usable again
  IP-phonesignin-7  a provider's refusal shows words on the screen and adds nothing
  IP-phonesignin-8  an address on a company's OWN domain (in no domain list) that the detection finds at Microsoft 365 by Autodiscover
                    shows the block: the provider comes from the detected server, never from a domain list (the owner's account, 19 Nov)
  THE PROVIDER (unit PP1, the lead's drawing addaccount-provider-r1 P1, his rulings of 29 Nov): read from the card's row iphone-add-account.add
  IP-phonesignin-11 a Microsoft address typed, before Continue: named "Microsoft account" by the address, no password field, the key "Sign in with Microsoft"
  IP-phonesignin-12 Change opens the sheet: six rows in the drawing's order, the tick on Microsoft
  IP-phonesignin-13 the row Google: the sheet closes, the line says Google, the field asks for an app password
  IP-phonesignin-14 the rows iCloud, Yahoo, Fastmail: each closes the sheet and names its provider, the password field back
  IP-phonesignin-15 the row Another provider: the line "Another provider" (its Change kept), the password field
  IP-phonesignin-16 Type my address instead: offered only while a pick stands; it gives the provider back to the address
  IP-phonesignin-17 the sheet's own close: the sheet goes, the pick stays
  IP-phonesignin-18 Google's page from the hint: the link recorded (the test engine opens nothing)
  IP-phonesignin-19 a company domain, after Continue: "Microsoft 365, found for this domain", named by the detection
  IP-phonesignin-20 "Sign in with Microsoft" at entry: one press finds the servers and starts the sign-in (the held sheet waits)
  IP-phonesignin-src-4  Settings' "Sign in again" on an iPhone, for a Microsoft account, runs the core's in-app sign-in (StartOAuthSignInInApp,
                        the return address whoosh://oauth/callback), never the Mac's loopback (StartOAuthSignIn) nor the Swift route that needs a
                        plist client ID (source: SignInController.beginMailSignIn and PhoneReSignIn)
  IP-phonesignin-src-5  Settings' "Sign in again" picks the route by the account's STORED provider (the core's Account.provider), never by the
                        address's domain: SignInController.signInAgain(accountId:) and the Settings act that calls it
  IP-phonesignin-src-6  every sentence the part draws on the phone (the sheet, the block, the Sign in again route, the rows) is a key of
                        Sources/Resources/Localizable.xcstrings with all 14 languages and no dash; a SignInWords sentence is shown only
                        through Words.text (the owner)
  IP-phonesignin-src-10 ruling E2: the Swift twin (OAuthEndpoints.redirectURI, its default scheme) and the test engine's appRedirect
                        (Sources/CoreBridge/FixtureOAuth.swift) equal the core's OAUTH_APP_REDIRECT_URI, a scheme followed by ://
Source cases (IP-phonesignin-src-*) run with no app.

The account a relaunch keeps (--keychain-relaunch, the REAL engine against the rig's one loopback mail server, kind `s`):
  IP-phonesignin-9    after an add by address and password, the inbox lists the server's INBOX: its count, its first subject
  IP-phonesignin-10a  the rig's relaunch verb really ended the app (the old control connection is closed, a new one answers)
  IP-phonesignin-10   after the relaunch (WHOOSH_CORE_DEVICE_KEYCHAIN=1), a mail put on the server after it reaches the list: a new IMAP sign-in
  Details, the run line and the real-app broken copy: the section "the account a relaunch keeps" below.

The Mac's "Sign in again" on the REAL core (A208, --mac-real): the hidden rig copy (scripts/launch-one.sh, WHOOSH_RIG_HIDDEN=1) with
WHOOSH_CORE_PLAIN_LOOPBACK, WHOOSH_CORE_CHECK_SERVERS (checks/realcore_mailfake.py) and WHOOSH_CORE_CHECK_AUTHORITY (checks/realcore_authfake.py),
all on 127.0.0.1. The account is added through the sheet (realcore-check.py drive2b); the mail fake then refuses its token, Pause and Resume
make the sync sign in and fail ("Needs sign-in"); a click on the account's Sign in again runs the core's own loopback sign-in, the copy
playing the browser itself (the rig copy's core uses its test browser, never /usr/bin/open: sign_in/mod.rs SignInParts::production, and
the system opener refuses a non-HTTPS page, sign_in/browser.rs); the mail fake accepts again only after that new sign-in. No list is read
after the add. Cases MAC-1, MAC-2a (the core's state), MAC-2 (the row), MAC-3, MAC-4, MAC-5a, MAC-5, MAC-6, MAC-src. Run:
  WHOOSH_RIG_HIDDEN=1 python3 checks/phonesignin-check.py --mac-real <Mac .app>                         (green: 10 checks, 0 failed, 0 not judged; add --all-accounts to drive with every account shown, no account selected)
  WHOOSH_RIG_HIDDEN=1 python3 checks/phonesignin-check.py --mac-real <Mac .app> --mutant oauth-no-resume  (the hook off: MAC-5a must be red) Nothing here prints a client ID, a code, a state or a token.
Run: WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/phonesignin-check.py
Self-test: python3 checks/phonesignin-check.py --selftest   (a stand-in phone written from the brief: clean is green; every mutant turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import os
import re
import shutil
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
SIGNIN = os.path.join(ROOT, "Sources", "Features", "SignIn")
SCREEN, WELCOME = "iphone-add-account", "iphone-welcome-accounts"
P = SCREEN + "."
ROW = P + "add.oauth"
# The add-account screen's door is read at run time from its part's registration, with the root's own reader (checks/iphone/lib/routes.py,
# the one `run.py --routes` walks): never a typed list, so a change of the door by its part is followed (19 Nov: the door gained a step).


def registered_door(root=ROOT):
    """The door of SCREEN as registered (`PhoneRegistry.addScreen(surface: SCREEN, …, door: [...])`); [] when no part registers it."""
    lib = os.path.join(root, "checks", "iphone", "lib")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import routes
    screens, _folders = routes.registrations(root)
    found = [doors for _folder, surface, _overlay, doors in screens if surface == SCREEN]
    return found[0] if found else []


def typed_door_case(text):
    """IP-phonesignin-src-7: the driven case types no door of its own (a list literal of door ids in this file)."""
    typed = re.findall(r'\[\s*"iphone-[a-z-]+\.[a-z.-]+"\s*,', text)
    return (not typed, "door lists typed in the check: %s" % (typed or "none"))
ADDRESS, CONTINUE, SIGN_IN, WAY_OUT = P + "add.address", P + "add.continue", P + "add.oauth.sign-in", P + "key.way-out"
APPROVE, WRONG, REFUSE, CANCEL = P + "test-sheet-approve", P + "test-sheet-wrong-state", P + "test-sheet-refuse", P + "test-sheet-cancel"
MICROSOFT, PLAIN = "person@outlook.com", "person@fastmail.com"   # recorded domains of the test engine (FixtureAddAccount.swift)
OWN_DOMAIN = "person@fernhill-works.example.test"                # a made-up company domain in no list; its record answers Microsoft 365 by Autodiscover
CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
LANGS = ["en", "fr", "nl", "de", "es", "it", "pt", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]
# the phone-drawn files of this part: the SignIn ones are read from the folder judged (a mutated copy in the self-test)
PART_SIGNIN = ["PhoneSignInSheet.swift", "PhoneReSignIn.swift", "SignInFeature.swift"]
PART_ADDACCOUNT = [os.path.join(ROOT, "Sources", "Features", "AddAccount", f) for f in ("AddAccountOAuth.swift", "AddAccountOAuthView.swift")]
# the one key this part adds (docs/lanes/phonesignin.md, round 4); the lead merges its 14 languages into the catalogue
PHONE_KEYS_ADDED = ["Paste it once. It stays in this iPhone’s Keychain."]
DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015"
SETTINGS_ACTS = os.path.join(ROOT, "Sources", "Features", "SettingsPhone", "SettingsPhoneAccountActs.swift")
# The Settings act's change as this part delivers it (the lead applies it from the part's patch; the self-test may not read _captures/:
# the round runs it in a sparse build tree). Old text -> new text, applied to a temp copy while the tree file is not changed yet.
SETTINGS_CHANGE = [
    ("        guard let e = session.entry(id) else { return false }\n", "        guard session.entry(id) != nil else { return false }\n"),
    ("        let p = SignInController.provider(forAddress: e.address)\n"
     "        if p == .microsoft || p == .fastmail || p == .google { return session.signInAgain(id, model: m) }\n",
     "        if let started = SignInController.shared.signInAgain(accountId: id, model: m) { return started }\n"),
]
CARD_ROW, PV = P + "add", P + "add.provider."       # unit PP1: the card's row and the provider's controls (WelcomeProviderPick.swift)
PROVIDER_ROWS = ["Microsoft 365 or Outlook", "Google", "iCloud", "Yahoo", "Fastmail", "Another provider"]   # the drawing's order (build.mjs:35)
GOOGLE_PAGE = "https://myaccount.google.com/apppasswords"   # AddAccountProviders.swift:20, Google's own page
RETURN = "whoosh://oauth/callback"                               # OAUTH_APP_REDIRECT_URI (core/crates/contracts/src/oauth.rs), ruling E2
CANCELLED = "Sign-in was cancelled. Nothing was saved."          # SignInWords.cancelled, the Mac's sentence
WAIT_S, STEP_S = 5.0, 0.1   # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md): a word follows a tap by 0.1 s or more

# MUT block-not-mounted | IP-phonesignin-1 | the stand-in's screen 6 never draws the block (the patch's mount missing)
# MUT block-on-plain | IP-phonesignin-2 | the stand-in draws the block for any found address
# MUT loopback-redirect | IP-phonesignin-3 | the stand-in's sign-in returns to http://localhost:<port>/ (the Mac's loopback)
# MUT no-state | IP-phonesignin-3 | the stand-in's authorize URL carries no state
# MUT approve-no-land | IP-phonesignin-4 | the right answer adds nothing (the sign-in's Done never reaches the add)
# MUT wrong-state-adds | IP-phonesignin-5 | the stand-in accepts any state and adds the account
# MUT cancel-silent | IP-phonesignin-6 | a cancel leaves the screen with no words
# MUT cancel-reads-refused | IP-phonesignin-6 | a cancel reads the provider's refusal (round 19: "The provider refused the sign-in.")
# MUT src-poll-swallows-cancel | IP-phonesignin-src-8 | a copy of AddAccountOAuth.swift whose state watch reads on after its cancel
# MUT refusal-silent | IP-phonesignin-7 | a provider's refusal leaves the screen with no words
# MUT custom-domain-by-list | IP-phonesignin-8 | the stand-in shows the block only for a domain on its list (outlook.com), not for a found Microsoft 365 server
# MUT src-stored-by-domain | IP-phonesignin-src-5 | a copy of SignInController.swift whose signInAgain(accountId:) picks the route from the address's domain
# MUT src-cat-language-gone | IP-phonesignin-src-6 | the stand-in catalogue without the French value of the part's iPhone hint
# MUT src-bare-words | IP-phonesignin-src-6 | a copy of PhoneReSignIn.swift that shows SignInWords.noRegistration without Words.text
# MUT src-unlisted-sentence | IP-phonesignin-src-6 | a copy of PhoneSignInSheet.swift with a Words.text sentence the catalogue does not hold
# MUT src-typed-door | IP-phonesignin-src-7 | a copy of this check's text with a typed list of door ids
# MUT src-no-act | IP-phonesignin-src-1 | a copy of SignInFeature.swift without the Sign in act
# MUT src-literal-id | IP-phonesignin-src-2 | a copy of SignIn/ with a GUID-shaped client ID typed in Swift
# MUT src-resignin-loopback | IP-phonesignin-src-4 | a copy of SignIn/ whose phone Sign in again starts StartOAuthSignIn (the Mac's loopback)
# MUT src-resignin-unrouted | IP-phonesignin-src-4 | a copy of SignInController.swift whose beginMailSignIn never takes the phone's route
# MUT src-twin-differs | IP-phonesignin-src-10 | a copy of SignIn/ whose OAuthEndpoints.redirectURI differs from the core's OAUTH_APP_REDIRECT_URI
# MUT src-warn-panel | IP-phonesignin-src-9 | WelcomeAddCard.swift as at 582bc6b80: the refusal box filled with WhooshPalette.panel, not the drawn warning box
# MUT entry-asks-password | IP-phonesignin-11 | unit PP1: the stand-in's card keeps the password field for a Microsoft address typed (no one-key form at entry)
# MUT change-dead | IP-phonesignin-12 | the found line's Change opens no sheet
# MUT row-no-pick | IP-phonesignin-13 | a row of the sheet closes it but sets no pick
# MUT row-keeps-sheet | IP-phonesignin-14 | a row of the sheet sets its pick but leaves the sheet open
# MUT other-drops-line | IP-phonesignin-15 | Another provider picked leaves no line (and no Change to come back)
# MUT by-address-dead | IP-phonesignin-16 | Type my address instead does nothing
# MUT close-drops-pick | IP-phonesignin-17 | the sheet's own close throws the pick away
# MUT google-link-dead | IP-phonesignin-18 | Google's page under the field opens nothing
# MUT own-domain-typed-word | IP-phonesignin-19 | a Microsoft 365 found for a company domain reads "Microsoft account"
# MUT entry-sign-in-dead | IP-phonesignin-20 | Sign in with Microsoft at entry does nothing (it waits for a Continue)
# MUT src-warn-typed | IP-phonesignin-src-9 | the refusal box's amber typed by hand (Color(red:green:blue:)) in place of the Mac's warning token
SRC_MUTANTS = {"src-twin-differs", "src-bare-words", "src-unlisted-sentence", "src-no-act", "src-literal-id", "src-resignin-loopback", "src-resignin-unrouted", "src-stored-by-domain"}


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Run:
    def __init__(self, ctl, clock):
        self.ctl, self.clock, self.cases = ctl, clock, []

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged. A read that failed is not judged, never green."""
        try:
            ok, detail = fn()
        except Exception as e:      # noqa: BLE001
            ok, detail = None, "%s: %s" % (type(e).__name__, str(e)[:160])
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def row(self):
        rows = self.ctl.rows(ROW)
        return rows[0] if rows else {}

    def until(self, test, secs=WAIT_S):
        """Reads the block's row until `test` holds, up to a ceiling; returns the last row read."""
        end, got = self.clock.now() + secs, self.row()
        while not test(got) and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = self.row()
        return got

    def surface(self):
        return self.ctl.uistate().get("surface", "")

    def click(self, ax):
        try:
            self.ctl.click(ax)
        except Exception:      # noqa: BLE001 - a refused act is judged by its effect, never by the verb's answer
            pass

    def open_screen(self, address):
        """The add-account screen, fresh, with `address` typed and Continue pressed. True when the screen is on top. The walk is the
        registered door from a `fixture reset`, as `run.py --routes` walks it."""
        self.ctl.send("fixture", "reset")
        for ax in self.door:
            self.click(ax)
        end = self.clock.now() + WAIT_S
        while self.surface() != SCREEN and self.clock.now() < end:
            self.clock.sleep(STEP_S)
        if self.surface() != SCREEN:
            return False
        self.click(ADDRESS)
        self.ctl.type(address)
        self.click(CONTINUE)
        return True

    def card(self):
        rows = self.ctl.rows(CARD_ROW)
        return rows[0] if rows else {}

    def until_card(self, test, secs=WAIT_S):
        end, got = self.clock.now() + secs, self.card()
        while not test(got) and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = self.card()
        return got

    def open_typed(self, address):
        """The add-account screen, fresh, with `address` typed and NOT continued (the provider named as typed). True when it is on top."""
        self.ctl.send("fixture", "reset")
        for ax in self.door:
            self.click(ax)
        end = self.clock.now() + WAIT_S
        while self.surface() != SCREEN and self.clock.now() < end:
            self.clock.sleep(STEP_S)
        if self.surface() != SCREEN:
            return False
        self.click(ADDRESS)
        self.ctl.type(address)
        return True

    def count_accounts(self):
        """(the number of accounts, None) or (None, why). The test engine's own state path `account/count`
        (Sources/CoreBridge/FixtureCore.swift, `case ("account", 2) where p[1] == "count"`); the real engine answers the same path.
        A read that cannot be made is a reason, never a crash."""
        try:
            v = self.ctl.core("account/count")
            return int(v), None
        except Exception as e:      # noqa: BLE001
            return None, "core account/count: %s: %s" % (type(e).__name__, str(e)[:120])

    def sign_in(self):
        self.click(SIGN_IN)
        return self.until(lambda r: r.get("sheet") == "waiting")


def driven_cases(r):
    r.door = registered_door()
    if not r.door:
        r.cases.append(("IP-phonesignin-driven", "NOT JUDGED", "no part registers the screen %s: there is no door to walk" % SCREEN))
        return
    if not r.open_screen(PLAIN):
        r.cases.append(("IP-phonesignin-driven", "NOT JUDGED", "the add-account screen did not open from its registered door %s (surface %s)" % (r.door, r.surface())))
        return
    plain = r.until(lambda x: x.get("phase") is not None, secs=1.0)
    r.case("IP-phonesignin-2", lambda: (plain.get("shown") is False, "plain address: shown=%s" % plain.get("shown")))
    if not r.open_screen(MICROSOFT):
        r.cases.append(("IP-phonesignin-driven", "NOT JUDGED", "the add-account screen did not open again from its registered door %s" % r.door))
        return
    shown = r.until(lambda x: x.get("shown") is True)
    r.case("IP-phonesignin-1", lambda: (shown.get("shown") is True and shown.get("sign_in_enabled") is True,
                                        "shown=%s sign_in_enabled=%s" % (shown.get("shown"), shown.get("sign_in_enabled"))))
    before = shown.get("accounts", 0)
    w = r.sign_in()
    r.case("IP-phonesignin-3", lambda: (w.get("redirect_uri") == RETURN and w.get("state") == "present" and w.get("code_challenge") == "present"
                                        and w.get("code_challenge_method") == "S256" and w.get("client_id") == "present",
                                        "redirect_uri=%s state=%s challenge=%s method=%s client_id=%s" % (
                                            w.get("redirect_uri"), w.get("state"), w.get("code_challenge"), w.get("code_challenge_method"), w.get("client_id"))))
    r.click(WRONG)
    bad = r.until(lambda x: bool(x.get("refusal") or (x.get("phase") == "refused" and x.get("words"))))
    r.case("IP-phonesignin-5", lambda: (bool(bad.get("refusal") or bad.get("words")) and bad.get("accounts") == before,
                                        "words=%s accounts %s -> %s" % (bool(bad.get("refusal") or bad.get("words")), before, bad.get("accounts"))))
    r.sign_in()
    r.click(CANCEL)
    gone = r.until(lambda x: x.get("words") == CANCELLED)
    r.case("IP-phonesignin-6", lambda: (gone.get("words") == CANCELLED and gone.get("sign_in_enabled") is True,
                                        "words=%r sign_in_enabled=%s" % (gone.get("words"), gone.get("sign_in_enabled"))))
    r.sign_in()
    r.click(REFUSE)
    no = r.until(lambda x: "declined" in (x.get("refusal") or "") + (x.get("words") or "") or bool(x.get("refusal")))
    r.case("IP-phonesignin-7", lambda: (bool(no.get("refusal") or no.get("words")) and no.get("accounts") == before,
                                        "words=%s accounts %s -> %s" % (bool(no.get("refusal") or no.get("words")), before, no.get("accounts"))))
    if r.open_screen(OWN_DOMAIN):
        own = r.until(lambda x: x.get("shown") is True)
        r.case("IP-phonesignin-8", lambda: (own.get("shown") is True and own.get("sign_in_enabled") is True,
                                            "own domain, found at Microsoft 365: shown=%s sign_in_enabled=%s" % (own.get("shown"), own.get("sign_in_enabled"))))
    else:
        r.cases.append(("IP-phonesignin-8", "NOT JUDGED", "the add-account screen did not open from its registered door %s for the own-domain address" % r.door))
    r.open_screen(MICROSOFT)
    r.until(lambda x: x.get("shown") is True)
    r.sign_in()
    before_n, before_why = r.count_accounts()
    r.click(APPROVE)
    end = r.clock.now() + WAIT_S
    while r.surface() == SCREEN and r.clock.now() < end:
        r.clock.sleep(STEP_S)
    left = r.surface()
    after = r.ctl.rows("iphone-add-account.state")
    returns = after[0].get("returns") if after else None
    after_n, after_why = r.count_accounts()
    if before_n is None or after_n is None:
        r.cases.append(("IP-phonesignin-4", "NOT JUDGED", "the account count could not be read (%s): screen after=%s returns=%s" % (before_why or after_why, left, returns)))
    else:
        r.case("IP-phonesignin-4", lambda: (left != SCREEN and bool(returns) and after_n == before_n + 1,
                                            "screen after=%s returns=%s accounts %d -> %d" % (left, returns, before_n, after_n)))


def poll_stops_case(text):
    """IP-phonesignin-src-8 (round 19): the sign-in's state watch (AddAccountOAuth.swift `watchOAuth`) ends as soon as it is cancelled: a
    cancellation check right after its sleep and right after its read, before it writes the state. Without them a closed sheet's words
    ("Sign-in was cancelled. Nothing was saved.") were written over by the engine's refusal."""
    m = re.search(r"func watchOAuth\(.*?\n    \}\n", text, re.S)
    body = m.group(0) if m else ""
    after_sleep = re.search(r"Task\.sleep\(nanoseconds: 500_000_000\)\n(?:\s*//[^\n]*\n)*\s*if Task\.isCancelled \{ return \}", body)
    after_read = re.search(r"oauthSignInState\(accountDraftId: id\) \}\.value\n\s*if Task\.isCancelled \{ return \}", body)
    return (bool(after_sleep and after_read), "cancel checked after the sleep: %s, after the read: %s" % (bool(after_sleep), bool(after_read)))


# IP-phonesignin-src-9: the add-account screen's refusal box (the Microsoft sentence above the sign-in block, g0.mjs frame 6b `<div class="warn">`) is the
# drawn warning box. Every drawn frame is `ph s1`, so brand.css:17 wins over kit.css:107: `.s1 .warn{background:color-mix(in srgb,var(--amber) 12%,
# var(--ground));color:var(--ink)}`, with b.mjs:95-99 `--ground:${pal("background")}`, `--ink:${pal("label")}`, `--amber:${pal("warning")}`: the Mac's
# warning token at 12 % over its background, the words in its label colour, nothing typed by hand. The sign-in block itself
# (AddAccountOAuthView.swift) draws no warning box; the box is WelcomeAddRefusal (Sources/Features/WelcomePhone/WelcomeAddCard.swift, the quick
# start's file, line 123 at 582bc6b80: `.fill(WhooshPalette.panel)`), changed by its owner in lane/quickstart 0aba44b9d (a named share,
# WelcomeMetrics.warnMix = 0.12, read where it is declared). CARD_OLD and CARD_NEW stay as the self-test's before and after.
CARD = os.path.join(ROOT, "Sources", "Features", "WelcomePhone", "WelcomeAddCard.swift")
CARD_OLD = ("        .padding(WhooshSpacing.s12).frame(maxWidth: .infinity, alignment: .leading)\n"
            "        .background(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.panel))\n")
CARD_NEW = ("        .padding(WhooshSpacing.s12).frame(maxWidth: .infinity, alignment: .leading)\n"
            "        // the drawn warning box, `.s1 .warn` (docs/design/boards/iphone-screens-s1/brand.css:17): the amber (the Mac's warning token) at 12 % over\n"
            "        // the page's ground (the Mac's background), the words in the first ink (label); the kit's #fff6e0 does not apply to a `ph s1` frame\n"
            "        .background(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.background)\n"
            "            .overlay(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.warning.opacity(0.12))))\n")


# the refusal box as WelcomeAddCard.swift holds it since 0aba44b9d (its two lines), the text both copies change (PP1b)
CARD_BOX_NOW = ("        .background(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.background)\n"
                "            .overlay(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.warning.opacity(WelcomeMetrics.warnMix))))\n")


def copy_of(text, old, new, name):
    """A broken copy that must change the text it is given: its text gone from the file is a failure of the copy, said by name, never a green."""
    if old not in text:
        raise AssertionError("the broken copy %s finds its text no more in WelcomeAddCard.swift: %r" % (name, old[:80]))
    return text.replace(old, new, 1)


def swift_double(name, root=None):
    """The value of a Swift `static let <name>: Double = <number>` (or `static let <name> = <number>`) under Sources/, or None."""
    rx = re.compile(r"static let %s(?:\s*:\s*(?:Double|CGFloat))?\s*=\s*([0-9]*\.?[0-9]+)" % re.escape(name))
    for base, _dirs, files in os.walk(os.path.join(root or ROOT, "Sources")):
        for f in files:
            if f.endswith(".swift"):
                m = rx.search(open(os.path.join(base, f), encoding="utf-8").read())
                if m:
                    return float(m.group(1))
    return None


def warn_box_case(card, consts=None):
    """`consts`: name -> value for a named share (the self-test's); else read from Sources/ (swift_double)."""
    body = body_of(card, "struct WelcomeAddRefusal")
    if not body:
        return None, "no struct WelcomeAddRefusal in WelcomeAddCard.swift"
    body = re.sub(r"//[^\n]*", "", body)   # the code only: a comment may name the kit's colour it does not draw
    ground = ".fill(WhooshPalette.background)" in body
    share = re.search(r"\.fill\(WhooshPalette\.warning\.opacity\(([A-Za-z_][A-Za-z0-9_.]*|[0-9]*\.?[0-9]+)\)\)", body)
    value = None
    if share:
        arg = share.group(1)
        if re.fullmatch(r"[0-9]*\.?[0-9]+", arg):
            value = float(arg)
        else:   # a named share (the quick start's WelcomeMetrics.warnMix): its value, read where it is declared
            name = arg.rsplit(".", 1)[-1]
            value = consts.get(name) if consts is not None else swift_double(name)
    amber = value is not None and abs(value - 0.12) < 1e-9
    panel = "WhooshPalette.panel" in body
    typed = re.search(r"RGBA\(|Color\(red:|Color\(#|0x[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{6}", body)
    ink = "foregroundStyle(WhooshPalette.label)" in body
    return (ground and amber and ink and not panel and typed is None,
            "the refusal box: ground (background) %s, the warning token's share %s (%s; want 0.12), words in label %s, panel fill %s, a colour typed %s" % (
                ground, share.group(1) if share else None, value, ink, panel, typed.group(0) if typed else None))


QUICKSTART_REF = "lane/quickstart"   # the card's owner made the change itself: 0aba44b9d (20 Nov), merged by the lead


def owner_card():
    """The card as its owner's branch holds it (git show lane/quickstart:<path>), or None when that cannot be read (a merged tree needs none)."""
    import subprocess
    try:
        p = subprocess.run(["git", "-C", ROOT, "show", "%s:Sources/Features/WelcomePhone/WelcomeAddCard.swift" % QUICKSTART_REF],
                           capture_output=True, text=True, timeout=20)
    except Exception:      # noqa: BLE001 - no git, no ref: nothing awaits
        return None
    return p.stdout if p.returncode == 0 else None


def swift_double_at(ref, name):
    """swift_double on a git ref's Sources/ (git grep), or None."""
    import subprocess
    pattern = r"static let %s([[:space:]]*:[[:space:]]*(Double|CGFloat))?[[:space:]]*=" % re.escape(name)   # POSIX classes: git grep -E has no backslash-s
    try:
        p = subprocess.run(["git", "-C", ROOT, "grep", "-h", "-E", pattern, ref, "--", "Sources"], capture_output=True, text=True, timeout=20)
    except Exception:      # noqa: BLE001
        return None
    m = re.search(r"=\s*([0-9]*\.?[0-9]+)", p.stdout) if p.returncode == 0 else None
    return float(m.group(1)) if m else None


def tree_warn_box_case():
    """src-9 on the tree's own file. On a tree that still holds the old line (CARD_OLD) while the card's owner already holds the drawn box on
    its own branch, the case names it as awaiting the merge of that branch instead of failing a clean tree; red otherwise."""
    tree = open(CARD, encoding="utf-8").read()
    ok, detail = warn_box_case(tree)
    if ok or CARD_OLD not in tree:
        return ok, detail
    owner = owner_card()
    if owner is not None:
        # a named share is read where the OWNER's branch declares it (this tree does not hold that declaration before the merge)
        names = re.findall(r"WhooshPalette\.warning\.opacity\(([A-Za-z_][A-Za-z0-9_.]*)\)", owner)
        ok2, detail2 = warn_box_case(owner, {n.rsplit(".", 1)[-1]: swift_double_at(QUICKSTART_REF, n.rsplit(".", 1)[-1]) for n in names})
        if ok2:
            return True, "awaiting the merge of %s (the card's owner holds the drawn box: %s); this tree: %s" % (QUICKSTART_REF, detail2, detail)
    return ok, detail


def card_patched(text):
    """WelcomeAddCard.swift as the merged tree will hold it: refusal-warn-box.patch applied in memory (nothing under _captures/ is read)."""
    return text.replace(CARD_OLD, CARD_NEW, 1)


def source_cases(r, folder, settings=None, catalogue=None, own=None, addaccount=None, card=None):
    addaccount = addaccount if addaccount is not None else open(PART_ADDACCOUNT[0], encoding="utf-8").read()
    feature = open(os.path.join(folder, "SignInFeature.swift"), encoding="utf-8").read()
    view = open(os.path.join(ROOT, "Sources", "Features", "AddAccount", "AddAccountOAuthView.swift"), encoding="utf-8").read()
    drawn = set(re.findall(r'accessibilityIdentifier\(ax\("([a-z-]+)"\)\)', view)) - {"guide", "state"}   # guide: Mac only; state: a line, no act
    acts = set(re.findall(r'out\["\\\(p\)\.add\.oauth\.([a-z-]+)"\]', feature))
    r.case("IP-phonesignin-src-1", lambda: (drawn and drawn <= acts, "drawn controls %s, acts %s" % (sorted(drawn), sorted(acts))))
    swift = ""
    for base, _dirs, files in os.walk(folder):
        for f in files:
            if f.endswith(".swift"):
                swift += open(os.path.join(base, f), encoding="utf-8").read()
    guid = re.search(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", swift)
    r.case("IP-phonesignin-src-2", lambda: (guid is None and "NavigationStack(" not in swift, "a GUID-shaped ID typed: %s; a NavigationStack: %s" % (
        guid is not None, "NavigationStack(" in swift)))
    r.case("IP-phonesignin-src-4", lambda: resignin_case(folder))
    r.case("IP-phonesignin-src-6", lambda: words_case(folder, catalogue))
    r.case("IP-phonesignin-src-8", lambda: poll_stops_case(addaccount))
    r.case("IP-phonesignin-src-7", lambda: typed_door_case(own if own is not None else open(os.path.abspath(__file__), encoding="utf-8").read()))
    r.case("IP-phonesignin-src-5", lambda: stored_route_case(folder, settings or SETTINGS_ACTS))
    rust = open(os.path.join(ROOT, "core", "crates", "contracts", "src", "oauth.rs"), encoding="utf-8").read()
    r.case("IP-phonesignin-src-3", lambda: ('OAUTH_APP_REDIRECT_URI: &str = "%s"' % RETURN in rust, "the core's return address is %s" % RETURN))
    r.case("IP-phonesignin-src-9", lambda: warn_box_case(card) if card is not None else tree_warn_box_case())
    r.case("IP-phonesignin-src-10", lambda: twin_case(folder, rust))


FIXTURE_OAUTH = os.path.join(ROOT, "Sources", "CoreBridge", "FixtureOAuth.swift")


def twin_case(folder, rust, fixture=None):
    """IP-phonesignin-src-10 (ruling E2): the return address is written once per language and equal in both: the Swift twin
    (OAuthEndpoints.redirectURI with its default scheme, Engine/OAuthTypes.swift of the folder judged) and the test engine's appRedirect
    equal the core's OAUTH_APP_REDIRECT_URI, which is a scheme followed by ://. Red when one of the three differs or cannot be read."""
    types = open(os.path.join(folder, "Engine", "OAuthTypes.swift"), encoding="utf-8").read()
    fixture = fixture if fixture is not None else open(FIXTURE_OAUTH, encoding="utf-8").read()
    scheme = re.search(r'redirectScheme: String = "([^"]+)"', types)
    tail = re.search(r'public var redirectURI: String \{ "\\\(redirectScheme\)([^"]*)" \}', types)
    swift = scheme.group(1) + tail.group(1) if scheme and tail else None
    core = re.search(r'pub const OAUTH_APP_REDIRECT_URI: &str = "([^"]*)";', rust)
    core = core.group(1) if core else None
    fix = re.search(r'static let appRedirect = "([^"]*)"', fixture)
    fix = fix.group(1) if fix else None
    ok = core is not None and "://" in core and swift == core and fix == core
    return (ok, "core %s, Swift twin %s, test engine %s" % (core, swift, fix))


def load_catalogue():
    """The catalogue's values: key -> {language: value}."""
    strings = __import__("json").load(open(CATALOGUE, encoding="utf-8")).get("strings", {})
    return {k: {l: v.get("stringUnit", {}).get("value", "") for l, v in e.get("localizations", {}).items()} for k, e in strings.items()}


def part_sentences(folder):
    """(key, file, problem) for the part's phone sentences: each Words.text literal, each Words.text(SignInWords.x) resolved from
    OAuthTypes.swift, and each SignInWords.x shown WITHOUT Words.text (a problem of its own: it shows in English)."""
    consts = dict(re.findall(r'public static let (\w+) = "((?:[^"\\]|\\.)*)"', open(os.path.join(folder, "Engine", "OAuthTypes.swift"), encoding="utf-8").read()))
    out = []
    paths = [os.path.join(folder, f) for f in PART_SIGNIN] + PART_ADDACCOUNT
    for path in paths:
        if not os.path.exists(path):
            continue
        text = open(path, encoding="utf-8").read()
        name = os.path.basename(path)
        for m in re.finditer(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"', text):
            if "\\(" not in m.group(1):
                out.append((m.group(1).replace('\\"', '"'), name, None))
        for m in re.finditer(r'(Words\.text\(\s*)?SignInWords\.(\w+)', text):
            key = consts.get(m.group(2), "SignInWords." + m.group(2))
            out.append((key, name, None if m.group(1) else "shown without Words.text"))
    return out


ADDITIONS = os.path.join(ROOT, "_captures", "phonesignin", "catalogue-additions.json")


def load_additions():
    """This part's catalogue additions (key -> {language: value}), which the lead merges into the catalogue; {} when the file is gone."""
    try:
        raw = __import__("json").load(open(ADDITIONS, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: (e.get("values", {}) if isinstance(e, dict) else {}) for k, e in raw.items()}


def words_case(folder, catalogue, additions=None):
    """Each sentence the part draws is a catalogue key with 14 languages and no dash. A key the catalogue lacks but this part's additions file
    delivers whole (14 languages, no dash) awaits the lead's merge: named, not a fault of this tree (as the search part's case, 333e86fa2).
    Red only when a sentence is in neither, or short or dashed in the file that holds it."""
    cat = catalogue if catalogue is not None else load_catalogue()
    adds = additions if additions is not None else (load_additions() if catalogue is None else {})
    bad, awaiting = [], []
    for key, name, problem in part_sentences(folder):
        values = cat.get(key, {})
        if not values and not problem and key in adds:
            values = adds[key]
            whole = all(values.get(l) for l in LANGS) and not any(any(ch in values.get(l, "") for ch in DASHES) or " - " in values.get(l, "")
                                                                  or "--" in values.get(l, "") for l in LANGS)
            if whole:
                awaiting.append(key[:48])
                continue
        missing = [l for l in LANGS if not values.get(l)]
        dash = [l for l in LANGS if any(ch in values.get(l, "") for ch in DASHES) or " - " in values.get(l, "") or "--" in values.get(l, "")]
        if problem or missing or dash:
            bad.append("%s %r: %s" % (name, key[:48], problem or ("absent" if not values else "lacks %s" % ",".join(missing)) if (problem or missing) else "dash in %s" % ",".join(dash)))
    n = len(part_sentences(folder))
    wait = "; awaiting the catalogue merge (whole in catalogue-additions.json): %s" % awaiting if awaiting else ""
    return (not bad and n > 0, "%d sentences read; %s%s" % (n, "; ".join(bad[:4]) if bad else "each a key with 14 languages", wait))


def body_of(text, head):
    """The text of a Swift function from its head to its closing brace at the same indent."""
    i = text.find(head)
    if i < 0:
        return ""
    indent = text[text.rfind("\n", 0, i) + 1:i]
    j = text.find("\n" + indent + "}\n", i)
    return text[i:j + len(indent) + 3] if j > 0 else text[i:]


def stored_route_case(folder, settings_path):
    """Sign in again by the account's stored provider: the controller reads the core's account record, maps its provider (Microsoft to the
    Microsoft route), never the address's domain; the Settings act calls it and keeps no domain test of its own."""
    ctrl = open(os.path.join(folder, "SignInController.swift"), encoding="utf-8").read()
    again = body_of(ctrl, "func signInAgain(accountId:")
    mapping = body_of(ctrl, "static func provider(stored")
    ctrl_ok = ".accounts()" in again and "provider(stored:" in again and "forAddress" not in again and re.search(r"case \.microsoft:\s*(return\s*)?\.microsoft", mapping)
    acts = open(settings_path, encoding="utf-8").read()
    sign = body_of(acts, "static func signIn(")
    acts_ok = "SignInController.shared.signInAgain(accountId:" in sign and "forAddress" not in sign
    return (bool(ctrl_ok) and acts_ok, "controller by stored provider: %s; Settings act calls it, no domain test: %s (%s)" % (
        bool(ctrl_ok), acts_ok, os.path.relpath(settings_path, ROOT) if settings_path.startswith(ROOT) else "the patched copy"))


def resignin_case(folder):
    """Sign in again on an iPhone (SettingsPhoneAccountActs -> AccountsSession.signInAgain -> SignInController.beginMailSignIn): its iOS branch
    hands a Microsoft account to PhoneReSignIn, which starts the core's in-app sign-in and never the loopback one."""
    ctrl = open(os.path.join(folder, "SignInController.swift"), encoding="utf-8").read()
    m = re.search(r"func beginMailSignIn\(.*?\n    \}\n", ctrl, re.S)
    body = m.group(0) if m else ""
    routed = "#if os(iOS)" in body and "PhoneReSignIn.begin(" in body
    path = os.path.join(folder, "PhoneReSignIn.swift")
    resign = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    in_app = ".startOAuthSignInInApp(" in resign and ".finishOAuthSignIn(" in resign
    loopback = ".startOAuthSignIn(" in resign
    return (routed and in_app and not loopback,
            "beginMailSignIn routes the phone: %s; PhoneReSignIn starts in-app and finishes: %s; starts the loopback: %s" % (routed, in_app, loopback))


def judge(ctl, clock, folder=SIGNIN, settings=None, catalogue=None, own=None, addaccount=None, card=None):
    r = Run(ctl, clock)
    r.door = []
    source_cases(r, folder, settings, catalogue, own, addaccount, card)
    if ctl is None:
        r.cases.append(("IP-phonesignin-driven", "NOT JUDGED", "no phone app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)"))
        return r.cases
    try:
        if r.surface() == WELCOME:
            r.cases.append(("IP-phonesignin-driven", "NOT JUDGED", "the welcome is up: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md)"))
            return r.cases
        driven_cases(r)
        provider_cases(r)   # unit PP1
    except Exception as e:      # noqa: BLE001 - a read or an act that cannot be made stops the drive as NOT JUDGED, with its words
        r.cases.append(("IP-phonesignin-driven", "NOT JUDGED", "the drive stopped: %s: %s" % (type(e).__name__, str(e)[:200])))
    return r.cases


def report(cases):
    for cid, verdict, detail in cases:
        print("%-28s %-10s %s" % (cid, verdict, detail))
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| mutant | case it turns red | how it is made |")
    print("|---|---|---|")
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        for head in ("# MUT ", "# KMUT "):
            if line.startswith(head):
                print("| " + " | ".join(p.strip() for p in line[len(head):].split("|")) + " |")
    f = sum(1 for c in cases if c[1] == "FAIL")
    u = sum(1 for c in cases if c[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(cases), f, u))
    return 0 if f == 0 and u == 0 and cases else 1


def run_app():
    from lib.ctl import Ctl, CouldNotDrive
    try:
        ctl = Ctl(os.environ.get("WHOOSH_SOCKET_DIR", "")).connect()
    except CouldNotDrive:
        ctl = None
    try:
        try:
            cases = judge(ctl, Clock)
        except Exception as e:      # noqa: BLE001 - the count line always prints
            cases = [("IP-phonesignin-check", "NOT JUDGED", "the check itself stopped: %s: %s" % (type(e).__name__, str(e)[:200]))]
        return report(cases)
    finally:
        if ctl is not None:
            ctl.close()


# ---------------------------------------------------------------- the selftest: a stand-in phone written from the brief, never from the app
class FakeClock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += d


def provider_cases(r):
    """Unit PP1: every control of the provider pressed once on the add-account screen, each judged by what the card's row serves."""
    if not r.door or not r.open_typed(MICROSOFT):
        r.cases.append(("IP-phonesignin-provider", "NOT JUDGED", "the add-account screen did not open from its registered door %s" % r.door))
        return
    def facts(c):
        return {k: c.get(k) for k in ("provider", "provider_by", "provider_line", "password_shown", "google_field", "sheet_open", "sheet_tick", "picked", "main_key")}
    a = r.until_card(lambda c: c.get("provider") == "microsoft")
    r.case("IP-phonesignin-11", lambda: (a.get("provider") == "microsoft" and a.get("provider_by") == "address" and a.get("provider_line") == "Microsoft account"
                                         and a.get("password_shown") is False and a.get("main_key") == "Sign in with Microsoft", "typed, not continued: %s" % facts(a)))
    r.click(PV + "change")
    b = r.until_card(lambda c: c.get("sheet_open") is True)
    r.case("IP-phonesignin-12", lambda: (b.get("sheet_open") is True and b.get("sheet_rows") == PROVIDER_ROWS and b.get("sheet_tick") == "Microsoft 365 or Outlook"
                                         and b.get("sheet_by_address") is False, "Change: %s rows %s" % (facts(b), b.get("sheet_rows"))))
    r.click(PV + "row.google")
    g = r.until_card(lambda c: c.get("picked") == "google")
    r.case("IP-phonesignin-13", lambda: (g.get("sheet_open") is False and g.get("picked") == "google" and g.get("provider_line") == "Google"
                                         and g.get("google_field") is True and g.get("password_shown") is True, "Google: %s" % facts(g)))
    seen = {}
    for kind, word in (("icloud", "iCloud"), ("yahoo", "Yahoo"), ("fastmail", "Fastmail")):
        r.click(PV + "change")
        r.until_card(lambda c: c.get("sheet_open") is True)
        r.click(PV + "row." + kind)
        seen[kind] = facts(r.until_card(lambda c, k=kind: c.get("picked") == k))
    r.case("IP-phonesignin-14", lambda: (all(seen[k].get("sheet_open") is False and seen[k].get("provider_line") == w and seen[k].get("password_shown") is True
                                             for k, w in (("icloud", "iCloud"), ("yahoo", "Yahoo"), ("fastmail", "Fastmail"))), "the three rows: %s" % seen))
    r.click(PV + "change")
    r.until_card(lambda c: c.get("sheet_open") is True)
    r.click(PV + "row.unknown")
    o = r.until_card(lambda c: c.get("picked") == "unknown")
    r.case("IP-phonesignin-15", lambda: (o.get("sheet_open") is False and o.get("picked") == "unknown" and o.get("provider_line") == "Another provider"
                                         and o.get("password_shown") is True, "Another provider: %s" % facts(o)))
    r.click(PV + "change")
    offered = r.until_card(lambda c: c.get("sheet_open") is True).get("sheet_by_address")
    r.click(PV + "by-address")
    t = r.until_card(lambda c: c.get("picked") == "")
    r.case("IP-phonesignin-16", lambda: (offered is True and t.get("picked") == "" and t.get("provider_by") == "address" and t.get("provider_line") == "Microsoft account"
                                         and t.get("sheet_open") is False, "offered with a pick %s; after it: %s" % (offered, facts(t))))
    r.click(PV + "change")
    r.until_card(lambda c: c.get("sheet_open") is True)
    r.click(PV + "row.google")
    r.until_card(lambda c: c.get("picked") == "google")
    r.click(PV + "change")
    r.until_card(lambda c: c.get("sheet_open") is True)
    r.click(PV + "close")
    k = r.until_card(lambda c: c.get("sheet_open") is False)
    r.case("IP-phonesignin-17", lambda: (k.get("sheet_open") is False and k.get("picked") == "google", "closed: %s" % facts(k)))
    r.click(PV + "google-link")
    l = r.until_card(lambda c: GOOGLE_PAGE in (c.get("links_opened") or []))
    r.case("IP-phonesignin-18", lambda: (GOOGLE_PAGE in (l.get("links_opened") or []), "links recorded %s" % l.get("links_opened")))
    if r.open_screen(OWN_DOMAIN):
        d = r.until_card(lambda c: c.get("provider_by") == "detection")
        r.case("IP-phonesignin-19", lambda: (d.get("provider") == "microsoft" and d.get("provider_by") == "detection"
                                             and d.get("provider_line") == "Microsoft 365, found for this domain", "own domain, found: %s" % facts(d)))
    else:
        r.cases.append(("IP-phonesignin-19", "NOT JUDGED", "the add-account screen did not open for the own-domain address"))
    if r.open_typed(MICROSOFT):
        r.until_card(lambda c: c.get("provider") == "microsoft")
        r.click(SIGN_IN)
        w = r.until(lambda x: x.get("sheet") == "waiting")
        r.case("IP-phonesignin-20", lambda: (w.get("sheet") == "waiting" and w.get("shown") is True, "one press at entry: sheet=%s shown=%s" % (w.get("sheet"), w.get("shown"))))
        r.click(CANCEL)
    else:
        r.cases.append(("IP-phonesignin-20", "NOT JUDGED", "the add-account screen did not open for the typed Microsoft address"))


class StandIn:
    """The add-account screen as the brief describes it: the block for a Microsoft or Google address, the held sheet, the four doors."""
    def __init__(self, mut=()):
        self.mut, self.surface, self.typed, self.address, self.accounts, self.returns = set(mut), "iphone-inbox", "", "", 2, 0
        self.phase, self.words, self.refusal, self.url, self.state = "idle", "", "", "", ""
        # the screen opens only by the door its part registered, walked in order from a reset (a stale typed door never opens it)
        self.door, self.walked = registered_door(), []
        self.picked, self.sheet, self.links = None, False, []      # unit PP1: the provider's pick, its sheet, the links opened

    def has(self, m):
        return m in self.mut

    def send(self, verb, *args):
        if (verb, args) == ("fixture", ("reset",)):
            self.surface, self.walked = "iphone-inbox", []

    def click(self, ax):
        if self.door and ax in self.door[:-1]:
            self.walked.append(ax)
        if ax == WAY_OUT:
            self.surface = "iphone-mailboxes"
        elif self.door and ax == self.door[-1] and self.walked == self.door[:-1]:
            self.surface, self.typed, self.address, self.phase, self.words, self.refusal, self.url = SCREEN, "", "", "idle", "", "", ""
            self.picked, self.sheet, self.links = None, False, []
        elif ax.startswith(PV) and self.surface == SCREEN:
            self.provider_click(ax[len(PV):])
        elif ax == SIGN_IN and self.surface == SCREEN and not self.address and self.kind() == "microsoft" and not self.has("entry-sign-in-dead"):
            self.address = self.typed       # PP1: one press at entry: the servers found, then the sign-in
            self.click(SIGN_IN)
        elif ax == CONTINUE and self.surface == SCREEN:
            self.address = self.typed
        elif ax == SIGN_IN and self.shown() and self.phase != "waiting":
            self.state = "s-1"
            back = "http://localhost:51234/" if self.has("loopback-redirect") else RETURN
            self.url = "fixture/authorize?redirect_uri=%s&code_challenge=c&code_challenge_method=S256&client_id=x" % back
            if not self.has("no-state"):
                self.url += "&state=" + self.state
            self.phase, self.words, self.refusal = "waiting", "Waiting for you in the browser…", ""
        elif ax in (APPROVE, WRONG, REFUSE, CANCEL) and self.phase == "waiting":
            self.answer(ax)

    # ---- unit PP1: the provider as WelcomeProviderPick serves it
    TABLE = {"outlook.com": "microsoft", "gmail.com": "google", "icloud.com": "icloud", "yahoo.com": "yahoo", "fastmail.com": "fastmail"}

    def kind(self):
        if self.picked is not None:
            return self.picked
        if not self.address:
            return self.TABLE.get(self.typed.split("@")[-1], "unknown") if "@" in self.typed else None
        if self.address.endswith(OWN_DOMAIN.split("@")[1]):
            return "microsoft"
        return self.TABLE.get(self.address.split("@")[-1], "unknown")

    def origin(self):
        return "hand" if self.picked is not None else ("address" if not self.address else "detection")

    def line(self):
        k = self.kind()
        if k is None:
            return ""
        if k == "unknown":
            return "Another provider" if self.picked == "unknown" and not self.has("other-drops-line") else ""
        if k == "microsoft":
            typed = self.TABLE.get((self.address or self.typed).split("@")[-1]) == "microsoft"
            found = self.origin() == "detection" and (not typed or self.has("typed-says-found"))
            return "Microsoft 365, found for this domain" if found and not self.has("own-domain-typed-word") else "Microsoft account"
        return dict(zip(["google", "icloud", "yahoo", "fastmail"], ["Google", "iCloud", "Yahoo", "Fastmail"]))[k]

    def provider_click(self, what):
        if what == "change":
            self.sheet = not self.has("change-dead")
        elif what.startswith("row.") and self.sheet:
            if not self.has("row-no-pick"):
                self.picked = what[4:]
            self.sheet = self.has("row-keeps-sheet")
        elif what == "by-address" and self.sheet and self.picked is not None and not self.has("by-address-dead"):
            self.picked, self.sheet = None, False
        elif what == "close" and self.sheet:
            self.sheet = False
            if self.has("close-drops-pick"):
                self.picked = None
        elif what == "google-link" and self.kind() == "google" and not self.has("google-link-dead"):
            self.links.append(GOOGLE_PAGE)

    def card_row(self):
        k = self.kind()
        ms = k == "microsoft" and not self.has("entry-asks-password")
        tick = {"microsoft": "Microsoft 365 or Outlook", "google": "Google", "icloud": "iCloud", "yahoo": "Yahoo", "fastmail": "Fastmail"}.get(k, "Another provider")
        return {"ax": CARD_ROW, "provider": "" if k in (None, "unknown") else k, "provider_by": "" if k is None else self.origin(), "provider_line": self.line(),
                "password_shown": not ms, "google_field": k == "google", "sheet_open": self.sheet, "sheet_rows": list(PROVIDER_ROWS), "sheet_tick": tick,
                "sheet_by_address": self.sheet and self.picked is not None, "picked": self.picked or "", "links_opened": list(self.links),
                "main_key": "Sign in with Microsoft" if ms else "Continue"}

    def answer(self, ax):
        if ax == CANCEL:
            words = "The provider refused the sign-in." if self.has("cancel-reads-refused") else CANCELLED
            self.phase, self.words = "refused", "" if self.has("cancel-silent") else words
        elif ax == REFUSE:
            self.phase, self.words = "refused", ""
            self.refusal = "" if self.has("refusal-silent") else "The sign-in failed. The person declined the sign-in."
        elif ax == WRONG and not self.has("wrong-state-adds"):
            self.phase, self.refusal = "refused", "The sign-in failed. The answer did not carry this sign-in's state."
        elif not self.has("approve-no-land"):
            self.accounts += 1
            self.returns += 1
            self.surface = "iphone-mailboxes"
        else:
            self.phase = "done"

    def shown(self):
        if self.has("block-not-mounted"):
            return False
        found_microsoft = self.address.endswith("@outlook.com") or (self.address.endswith(OWN_DOMAIN.split("@")[1]) and not self.has("custom-domain-by-list"))
        return self.surface == SCREEN and (self.has("block-on-plain") and bool(self.address) or found_microsoft)

    def type(self, text):
        self.typed += text

    def rows(self, ax):
        if ax == "iphone-add-account.state":
            return [{"ax": ax, "returns": self.returns}]
        if ax == CARD_ROW and self.surface == SCREEN:
            return [self.card_row()]
        if ax != ROW or self.surface != SCREEN:
            return []
        f = dict(kv.split("=", 1) for kv in self.url.split("?", 1)[1].split("&")) if "?" in self.url else {}
        has = lambda k: "present" if f.get(k) else "absent"      # noqa: E731
        return [{"ax": ROW, "shown": self.shown(), "phase": self.phase, "words": self.words if self.shown() else "",
                 "sign_in_enabled": self.shown() and self.phase not in ("waiting", "done"), "sheet": "waiting" if self.phase == "waiting" else "none",
                 "redirect_uri": f.get("redirect_uri", ""), "code_challenge_method": f.get("code_challenge_method", ""),
                 "state": has("state"), "code_challenge": has("code_challenge"), "client_id": has("client_id"),
                 "refusal": self.refusal, "accounts": self.accounts}]

    def uistate(self):
        return {"surface": self.surface}

    def core(self, path):
        """The test engine's state paths the check reads: `account/count`. A path it does not hold is refused, as the app refuses it
        (journeys/lib/ctl.py raises Unreadable "no core value at <path>"); with the mutant `core-unanswered` every path is refused."""
        if path == "account/count" and "core-unanswered" not in self.mut:
            return self.accounts
        raise RuntimeError("core ('state', %r): no core value at %s" % (path, path))


def mutated_folder(name):
    tmp = tempfile.mkdtemp(prefix="phonesignin-mut-")
    dst = os.path.join(tmp, "SignIn")
    shutil.copytree(SIGNIN, dst)
    p = os.path.join(dst, "SignInFeature.swift")
    s = open(p, encoding="utf-8").read()
    if name == "src-no-act":
        s = s.replace('out["\\(p).add.oauth.sign-in"]', 'out["\\(p).add.oauth.signed"]')
    elif name == "src-literal-id":
        s += "\nlet planted = \"" + "-".join("0" * n for n in (8, 4, 4, 4, 12)) + "\"\n"
    open(p, "w", encoding="utf-8").write(s)
    if name == "src-resignin-loopback":
        q = os.path.join(dst, "PhoneReSignIn.swift")
        t = open(q, encoding="utf-8").read().replace(".startOAuthSignInInApp(", ".startOAuthSignIn(")
        open(q, "w", encoding="utf-8").write(t)
    elif name == "src-bare-words":
        q = os.path.join(dst, "PhoneReSignIn.swift")
        open(q, "a", encoding="utf-8").write("\nlet plainWords = SignInWords.noRegistration\n")
    elif name == "src-unlisted-sentence":
        q = os.path.join(dst, "PhoneSignInSheet.swift")
        open(q, "a", encoding="utf-8").write('\nlet unlisted = Words.text("A sentence no catalogue holds.")\n')
    elif name == "src-stored-by-domain":
        q = os.path.join(dst, "SignInController.swift")
        t = open(q, encoding="utf-8").read().replace("Self.provider(stored: a.provider)", "Self.provider(stored: Self.provider(forAddress: a.address) == .microsoft ? .microsoft : .imap)")
        open(q, "w", encoding="utf-8").write(t)
    elif name == "src-twin-differs":
        q = os.path.join(dst, "Engine", "OAuthTypes.swift")
        t = re.sub(r'(public var redirectURI: String \{ "\\\(redirectScheme\))[^"]*(" \})', r'\1://oauth/elsewhere\2', open(q, encoding="utf-8").read())
        open(q, "w", encoding="utf-8").write(t)
    elif name == "src-resignin-unrouted":
        q = os.path.join(dst, "SignInController.swift")
        t = open(q, encoding="utf-8").read().replace("PhoneReSignIn.begin(", "PhoneReSignIn.skipped(")
        open(q, "w", encoding="utf-8").write(t)
    return dst


def settings_copy():
    """The Settings act as the merged tree holds it: the tree's file when it already routes by the stored provider, else a temp copy with
    SETTINGS_CHANGE applied (the lane cannot edit that file). Reads nothing under _captures/."""
    tree = open(SETTINGS_ACTS, encoding="utf-8").read()
    if "SignInController.shared.signInAgain(accountId:" in tree:
        return SETTINGS_ACTS, None
    for old, new in SETTINGS_CHANGE:
        tree = tree.replace(old, new, 1)
    tmp = tempfile.mkdtemp(prefix="phonesignin-settings-")
    path = os.path.join(tmp, "SettingsPhoneAccountActs.swift")
    open(path, "w", encoding="utf-8").write(tree)
    return path, tmp


def standin_catalogue(mut):
    """The catalogue after the lead's merge: today's, plus this part's added key in 14 languages (placeholders: the self-test judges the
    check's logic; the real values are the lead's merge). The mutant drops one language of that key."""
    cat = load_catalogue()
    for k in PHONE_KEYS_ADDED:
        cat[k] = {l: "value %s" % l for l in LANGS}
        if "src-cat-language-gone" in mut:
            cat[k].pop("fr")
    return cat


def standin_run(mut=(), folder=SIGNIN):
    res = {}
    path, tmp = settings_copy()
    try:
        own = None
        if "src-typed-door" in mut:
            ids = ['"%s"' % x for x in ("iphone-inbox" + ".back", "iphone-mailboxes" + ".add-account")]
            own = open(os.path.abspath(__file__), encoding="utf-8").read() + "\nOLD = [" + ", ".join(ids) + "]\n"
        addaccount = None
        if "src-poll-swallows-cancel" in mut:
            addaccount = open(PART_ADDACCOUNT[0], encoding="utf-8").read().replace("if Task.isCancelled { return }", "")
        card = card_patched(open(CARD, encoding="utf-8").read())
        # PP1b (the lead, 29 Nov 16:0x): both copies are made from the box as the card holds it NOW (the drawn box with the named share,
        # WelcomeMetrics.warnMix, since 0aba44b9d), and each must change the text: a copy whose text is gone from the file cannot turn its case red.
        if "src-warn-panel" in mut:
            card = copy_of(card, CARD_BOX_NOW, "        .background(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.panel))\n", "src-warn-panel")
        if "src-warn-typed" in mut:
            card = copy_of(card, "WhooshPalette.warning.opacity(WelcomeMetrics.warnMix)", "Color(red: 1, green: 0.96, blue: 0.88)", "src-warn-typed")
        cases = judge(StandIn(mut), FakeClock(), folder, path, standin_catalogue(mut), own, addaccount, card)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    for cid, verdict, _d in cases:
        res.setdefault(cid, []).append(verdict)
    return res


# ---------------------------------------------------------------- the Mac's Sign in again on the real core (--mac-real)
MAC_S = "mac-settings-accounts"
MAC_WAIT_S = 60          # a sync's sign-in, its refusal or its resume, on this Mac's loopback servers
MAC_REFUSED_MAX = 10     # refused sign-ins a whole --mac-real run may count: the Resume's sync and each background reader once (MAC-7)
MAC_REFUSED_PER_S = 2    # refused sign-ins in any one second (MAC-7): a failure and the one list-read retry grant 20 gives it
MAC_WATCH_S = 60         # MAC-7's watch: seconds from the refuse flag to Sign in again, the length of the lead's 708-in-60-s measure (round 14e)
MAC_SOURCES = [os.path.join(SIGNIN, "MacReSignIn.swift")]


def mac_inner(flag, all_accounts=False):
    """Inside launch-one: add the account through the sheet, make its sync fail on a refused token, Sign in again, read the row AND the
    core's own sync state (`sync_state/<id>/healthy`, core/crates/engine/src/account_cmds.rs), so a line says which half failed. Every read
    that cannot be made is kept as words; the ANSWER line always prints."""
    import json
    sys.path.insert(0, os.path.join(ROOT, "checks"))
    spec = __import__("importlib.util").util.spec_from_file_location("realcore_check_for_signin", os.path.join(ROOT, "checks", "realcore-check.py"))
    rc = __import__("importlib.util").util.module_from_spec(spec)
    a = {}
    try:
        spec.loader.exec_module(rc)
        from lib.ctl import Ctl
        a["added"] = rc.drive2b()
        # The sheet's Done selects the new account in the main list (AddAccountActions.swift:91, accountFilter); with --all-accounts the
        # list goes back to every account (`mac-main.accounts.all`), so no list read names the account (rust_core.rs inbox_rows: retry_now)
        a["view"] = "all accounts" if all_accounts else "the new account selected (as after Done)"
        c = Ctl().connect()
        if all_accounts:
            c.click("mac-main.accounts.all")
    except Exception as e:      # noqa: BLE001
        a["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        print("ANSWER " + json.dumps(a))
        return 0

    def row(aid):
        try:
            r = c.rows("%s.%s" % (MAC_S, aid))
            return {k: v for k, v in (dict(r[0]) if r else {}).items() if k in ("healthy", "error", "paused")}
        except Exception as e:      # noqa: BLE001
            return {"unread": str(e)[:120]}

    def core_healthy(aid):
        """The core's `sync_state/<id>/healthy` as the words "true" or "false" (the socket hands a JSON value: Python's True and False
        printed 'True' and 'False', and round 14d compared them to "false": the verdict and its reading disagreed), else "unread: ..."."""
        try:
            v = c.core("sync_state/%s/healthy" % aid)
        except Exception as e:      # noqa: BLE001
            return "unread: %s" % str(e)[:120]
        return str(v).strip().lower()

    def wait(test, read):
        t0, got = time.time(), read()
        while not test(got) and time.time() - t0 < MAC_WAIT_S:
            time.sleep(0.3)
            got = read()
        return got
    try:
        c.click(MAC_S + ".open")
        t0, rows = time.time(), []
        while not rows and time.time() - t0 < MAC_WAIT_S:
            rows = c.rows(MAC_S + ".accounts"); time.sleep(0.3)
        aid = rows[0]["id"] if rows else None
        a["account"] = bool(aid)
        if aid:
            open(flag, "w").write("refuse")                          # the mail fake refuses this account's token from now on
            flagged_at = time.time()
            a["pause_steps"] = []
            for paused in (True, False):                             # Pause, then Resume: a new IMAP session signs in again, and is refused
                c.click("%s.%s.pause" % (MAC_S, aid))
                a["pause_steps"].append(wait(lambda r, p=paused: r.get("paused") is p, lambda: row(aid)).get("paused"))
            a["core_failed"] = wait(lambda v: v == "false", lambda: core_healthy(aid))
            a["failed_row"] = wait(lambda r: r.get("healthy") is False, lambda: row(aid))
            a["failing"] = [r.get("ax") for r in c.rows(MAC_S + ".failing")]
            # MAC-7's watch: the refused sign-ins are counted over MAC_WATCH_S from the flag, whatever the waits above took (a measured window,
            # not a wait for a word), so the count compares with the 708 of round 14e
            left = MAC_WATCH_S - (time.time() - flagged_at)
            if left > 0:
                time.sleep(left)
            a["watch_s"] = round(time.time() - flagged_at, 1)
            c.click("%s.%s.sign-in-again" % (MAC_S, aid))
            # the second code exchange is the sign-in again's end at the authority; the outer run marks it (`<flag>.exchanged`): the waits
            # below start from it, so a row or a core that never changed cannot end the run before the sign-in did (round 14c)
            a["exchanged"] = wait(lambda v: v, lambda: os.path.exists(flag + ".exchanged"))
            a["core_after"] = wait(lambda v: v == "true", lambda: core_healthy(aid))
            a["after_row"] = wait(lambda r: r.get("healthy") is True, lambda: row(aid))
            a["accounts"] = len(c.rows(MAC_S + ".accounts"))
    except Exception as e:      # noqa: BLE001
        a["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
    print("ANSWER " + json.dumps(a))
    return 0


def mac_judge(a):
    """(case, verdict, detail) from the inner answer, the two fakes' logs and the mail fake's sign-in counts after the refuse flag
    (`gate`: refused, accepted); never a token, a code or a client ID."""
    log = a.get("authority_log", [])
    codes = sum(1 for l in log if l.endswith("authorization_code"))
    pages = sum(1 for l in log if "/oauth2/v2.0/authorize" in l)
    gate = a.get("gate") or {}
    def side(name):
        g = gate.get(name) or {}
        return "%s %s refused on %s connections, seconds %s to %s, at most %s in one second" % (
            name.upper(), g.get("refused", "?"), g.get("connections", "?"), g.get("first_s", "?"), g.get("last_s", "?"), g.get("max_per_s", "?"))
    signins = "sign-ins after the refuse flag: %s refused, %s accepted (%s; %s)" % (gate.get("refused", "?"), gate.get("accepted", "?"), side("imap"), side("smtp"))
    added = (a.get("added") or {}).get("stage") == "added"
    core_failed = str(a.get("core_failed")).strip().lower() == "false"
    row_failed = (a.get("failed_row") or {}).get("healthy") is False and bool(a.get("failing"))
    out = [("MAC-1 the-account-is-added-on-the-real-core", added, "stage %r, phase %r" % ((a.get("added") or {}).get("stage"), (a.get("added") or {}).get("phase")))]
    out.append(("MAC-2a the-core-marks-the-sync-failed", core_failed,
                "core sync_state healthy %r (compared, lower case, with 'false') after Pause %r; %s" % (a.get("core_failed"), a.get("pause_steps"), signins)))
    out.append(("MAC-2 the-row-reads-needs-sign-in", row_failed, "row %r, failing %r (core %r)" % (a.get("failed_row"), a.get("failing"), a.get("core_failed"))))
    out.append(("MAC-3 sign-in-again-runs-the-cores-sign-in", codes >= 2, "authorization_code exchanges %d (the add, then the sign-in again)" % codes))
    out.append(("MAC-4 the-copy-plays-the-browser-itself", pages >= 2 and codes >= 2 and a.get("browser_refused") is not True,
                "sign-in pages asked by the copy %d; a system browser would have refused the page (not HTTPS) and asked none" % pages))
    out.append(("MAC-5a the-core-resumes-the-sync", str(a.get("core_after")).strip().lower() == "true",
                "core sync_state healthy %r (compared, lower case, with 'true') after Sign in again; %s" % (a.get("core_after"), signins)))
    out.append(("MAC-5 the-row-reads-working-again", (a.get("after_row") or {}).get("healthy") is True, "row after %r" % a.get("after_row")))
    out.append(("MAC-6 one-account-still", a.get("accounts") == 1, "accounts listed %r" % a.get("accounts")))
    # MAC-7: a refused sign-in is not asked again and again (round 14d: 1409 refused in about two minutes, the same in the broken-copy run).
    # The bound follows the engine's rule of grant 20 (core/crates/engine/src/sync.rs `retry_on_list_read`, called by rust_core.rs
    # `inbox_rows`): a failure, then ONE retry at the first list read, spent once per failure; the two may fall in the same second (lead's
    # run 22:25: 2 refused, seconds 0 to 0). So: at most MAC_REFUSED_PER_S (2) refused sign-ins in any second, and at most MAC_REFUSED_MAX in
    # the whole MAC_WATCH_S watch (the Resume's sync, its one list-read retry and each background reader once). Before the rule: 708 in 60 s.
    worst = max((gate.get(x) or {}).get("max_per_s") or 0 for x in ("imap", "smtp"))
    total = gate.get("refused")
    out.append(("MAC-7 a-refused-sign-in-is-not-hammered", isinstance(total, int) and total <= MAC_REFUSED_MAX and worst <= MAC_REFUSED_PER_S,
                "view %r; watched %s s from the refuse flag; %s" % (a.get("view"), a.get("watch_s"), signins)))
    verdicts = []
    for name, ok, detail in out:
        reached = added or name.startswith("MAC-1")
        if not reached:
            verdicts.append((name, "NOT JUDGED", "the account was not added: " + detail))
        elif name.startswith("MAC-5a") and not core_failed:
            verdicts.append((name, "NOT JUDGED", "the core never marked the sync failed, so a resume proves nothing: " + detail))
        elif name.startswith("MAC-5 ") and not row_failed:
            verdicts.append((name, "NOT JUDGED", "the row never read needs sign-in, so working again proves nothing: " + detail))
        else:
            verdicts.append((name, "PASS" if ok else "FAIL", detail))
    if a.get("error"):
        verdicts.append(("MAC-drive", "NOT JUDGED", "the drive stopped: " + a["error"]))
    return verdicts


def mac_source_case():
    """MAC-src: the Mac's sign-in again opens nothing itself (no NSWorkspace, no /usr/bin/open, no Process): the core's opener does."""
    text = "".join(open(p, encoding="utf-8").read() for p in MAC_SOURCES if os.path.exists(p))
    hits = [w for w in ("NSWorkspace", "/usr/bin/open", "Process(", "openURL", ".open(") if w in text]
    return ("MAC-src the-macs-sign-in-again-opens-no-browser-itself", "PASS" if text and not hits else "FAIL", "openers named: %s" % (hits or "none"))


def make_gate(plain_ok, flag, codes, clock=time.monotonic):
    """The mail fake's token check for --mac-real: consulted at each AUTHENTICATE only (realcore_mailfake.py, the IMAP and SMTP XOAUTH2 steps),
    never on a session already signed in. Refused from the moment the inner run writes `flag`, until a NEW sign-in (a code exchange, `codes()`)
    happened. Each refusal is kept with its side (the asking handler's class: IMAP or SMTP), its connection (the client's port) and its time,
    so the answer says WHO asked and how fast (round 14d: 1409 refused in about two minutes). Returns (check, state, summary)."""
    gate = {"base": None, "refused": 0, "accepted": 0, "times": {"imap": [], "smtp": []}, "conns": {"imap": set(), "smtp": set()}}

    def asker():
        handler = sys._getframe(2).f_locals.get("self")
        proto = "smtp" if handler is not None and "smtp" in type(handler).__name__.lower() else "imap"
        return proto, (getattr(handler, "client_address", None) or (None, None))[1]

    def gated(b64):
        if os.path.exists(flag):
            n = codes()
            gate["base"] = n if gate["base"] is None else gate["base"]
            if n <= gate["base"]:
                gate["refused"] += 1
                proto, port = asker()
                gate["times"][proto].append(clock())
                gate["conns"][proto].add(port)
                return False
            ok = plain_ok(b64)
            gate["accepted"] += 1 if ok else 0
            return ok
        return plain_ok(b64)

    def summary():
        out = {"refused": gate["refused"], "accepted": gate["accepted"]}
        t0 = min((t for ts in gate["times"].values() for t in ts), default=None)
        for proto, ts in gate["times"].items():
            per = {}
            for t in ts:
                per[int(t - t0)] = per.get(int(t - t0), 0) + 1
            out[proto] = {"refused": len(ts), "connections": len(gate["conns"][proto]), "first_s": min(per) if per else None,
                          "last_s": max(per) if per else None, "max_per_s": max(per.values()) if per else 0}
        return out
    return gated, gate, summary


def gate_selftest():
    """make_gate on stand-in handlers: an IMAP handler refused three times on two connections in one second, an SMTP one once, then a new
    code exchange lets the next sign-in through. True when every count is the expected one."""
    flag = os.path.join(tempfile.mkdtemp(prefix="psi-gate-"), "refuse")
    n = {"codes": 1}
    t = {"now": 100.0}
    gated, _gate, summary = make_gate(lambda b: True, flag, lambda: n["codes"], clock=lambda: t["now"])

    class ImapFor:
        def __init__(self, port): self.client_address = ("127.0.0.1", port)
        def authenticate(self): return gated("x")

    class Smtp(ImapFor):
        pass
    before = ImapFor(1).authenticate()
    open(flag, "w").write("refuse")
    got = [ImapFor(1).authenticate(), ImapFor(1).authenticate(), ImapFor(2).authenticate()]
    t["now"] = 101.5
    got.append(Smtp(3).authenticate())
    n["codes"] = 2
    after = ImapFor(4).authenticate()
    s = summary()
    ok = (before is True and got == [False] * 4 and after is True and s["refused"] == 4 and s["accepted"] == 1
          and s["imap"] == {"refused": 3, "connections": 2, "first_s": 0, "last_s": 0, "max_per_s": 3}
          and s["smtp"] == {"refused": 1, "connections": 1, "first_s": 1, "last_s": 1, "max_per_s": 1})
    shutil.rmtree(os.path.dirname(flag), ignore_errors=True)
    return ok, s


def mac_real(bundle, mutant, all_accounts=False):
    import json
    import subprocess
    sys.path.insert(0, os.path.join(ROOT, "checks"))
    import realcore_mailfake as fake
    import realcore_authfake as authority
    try:
        mail, imap, smtp = fake.start(0, 0)
        auth_state, auth = authority.start(0)
    except OSError as e:
        print("the local servers did not start: %s" % e); print("1 checks, 0 failed, 1 not judged"); return 1
    work = tempfile.mkdtemp(prefix="psi-mac-")
    flag = os.path.join(work, "refuse")
    gated, gate, gate_summary = make_gate(fake.xoauth2_ok, flag, lambda: sum(1 for l in auth_state["log"] if l.endswith("authorization_code")))
    fake.xoauth2_ok = gated
    done = threading.Event()

    def mark_exchange():
        """Writes `<flag>.exchanged` once the authority has answered a second code exchange (the add was the first)."""
        while not done.wait(0.2):
            if sum(1 for l in auth_state["log"] if l.endswith("authorization_code")) >= 2:
                open(flag + ".exchanged", "w").write("2")
                return
    threading.Thread(target=mark_exchange, daemon=True).start()
    ports = "%d:%d" % (imap.server_address[1], smtp.server_address[1])
    extra = ["WHOOSH_RIG_HIDDEN=1", "WHOOSH_CORE_PLAIN_LOOPBACK=1", "WHOOSH_CORE_CHECK_SERVERS=" + ports, "WHOOSH_CORE_CHECK_AUTHORITY=%d" % auth.server_address[1]]
    if mutant:
        extra.append("WHOOSH_CORE_MUTANT=" + mutant)
    env = dict(os.environ, WHOOSH_RIG_HIDDEN="1", LAUNCH_ENV=" ".join(extra))
    env.pop("WHOOSH_FIXTURE_CORE", None)
    cmd = ["sh", os.path.join(ROOT, "scripts", "launch-one.sh"), bundle, "--", "--rig-hidden",
           "sh", "-c", 'WHOOSH_SOCKET_DIR="$D" python3 "$0" --mac-inner "%s"%s' % (flag, " --all-accounts" if all_accounts else ""), os.path.abspath(__file__)]
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    done.set()
    imap.shutdown(); smtp.shutdown(); auth.shutdown()
    shutil.rmtree(work, ignore_errors=True)
    out = r.stdout + r.stderr
    line = next((l for l in out.splitlines() if l.startswith("ANSWER ")), None)
    print("mac-real: launcher exit %d; %s" % (r.returncode, next((l for l in out.splitlines() if l.startswith("instances:")), "")))
    if line is None:
        print(out.rstrip()[-2000:])
        print("BUSY: another drive holds the rig lock; wait and retry, never kill" if r.returncode == 75 else "the inner drive gave no answer")
        print("1 checks, 0 failed, 1 not judged"); return 1
    try:
        a = json.loads(line[len("ANSWER "):])
    except ValueError as e:
        print("the inner answer is not JSON: %s" % e); print("1 checks, 0 failed, 1 not judged"); return 1
    a["authority_log"] = list(auth_state["log"])
    a["gate"] = gate_summary()
    a["browser_refused"] = "oauth.browser" in json.dumps(a)
    rows = mac_judge(a) + [mac_source_case()]
    for name, verdict, detail in rows:
        print("%-52s %-10s %s" % (name, verdict, detail))
    f = sum(1 for x in rows if x[1] == "FAIL"); u = sum(1 for x in rows if x[1] == "NOT JUDGED")
    if mutant:
        red = any(v == "FAIL" for n, v, _ in rows if n.startswith("MAC-5"))
        print("mutant %s: %s" % (mutant, "RED on MAC-5 as it must be" if red else "SURVIVED: the row read working again with the hook off (NOT RED)"))
        print("%d checks, %d failed, %d not judged (mutant run)" % (len(rows), 0 if red else 1, 0)); return 0 if red else 1
    print("%d checks, %d failed, %d not judged" % (len(rows), f, u))
    return 0 if f == 0 and u == 0 else 1


def mac_selftest():
    """The Mac verdicts on made-up answers: a good run passes every case; each broken answer turns its own case red; a row that never read
    needs sign-in leaves "working again" NOT JUDGED (round 14c: MAC-5 passed on a row that was never unhealthy). Returns misses and a count."""
    ok_row = {"healthy": True, "error": "", "paused": False}
    good = {"added": {"stage": "added", "phase": "done"}, "account": True, "pause_steps": [True, False], "core_failed": "false",
            "failed_row": {"healthy": False, "error": "refused", "paused": False}, "failing": [MAC_S + ".acc-1"], "core_after": "true",
            "after_row": ok_row, "accounts": 1, "gate": {"refused": 1, "accepted": 1, "imap": {"refused": 1, "connections": 1, "first_s": 0, "last_s": 0, "max_per_s": 1}},
            "authority_log": ["GET /x/oauth2/v2.0/authorize", "POST /x/oauth2/v2.0/token authorization_code"] * 2, "browser_refused": False}
    broken = {   # name: (change, case that must be FAIL, cases that must be NOT JUDGED)
        "mac-not-added": ({"added": {"stage": "summary"}}, "MAC-1", ()),
        "mac-core-never-fails": ({"core_failed": "true", "failed_row": ok_row, "failing": []}, "MAC-2a", ("MAC-5a", "MAC-5 ")),
        "mac-row-stale": ({"failed_row": ok_row, "failing": []}, "MAC-2 ", ("MAC-5 ",)),
        "mac-no-new-sign-in": ({"authority_log": ["GET /x/oauth2/v2.0/authorize", "POST /x/oauth2/v2.0/token authorization_code"]}, "MAC-3", ()),
        "mac-system-browser": ({"browser_refused": True}, "MAC-4", ()),
        "mac-core-stays-stopped": ({"core_after": "false"}, "MAC-5a", ()),
        "mac-row-stays-stopped": ({"after_row": {"healthy": False, "error": "refused"}}, "MAC-5 ", ()),
        "mac-second-account": ({"accounts": 2}, "MAC-6", ()),
        "mac-hammered": ({"gate": {"refused": 1409, "accepted": 1, "imap": {"refused": 1409, "connections": 1409, "first_s": 0, "last_s": 119, "max_per_s": 13}}}, "MAC-7", ()),
    }
    misses = []
    clean = [v for _n, v, _d in mac_judge(good)]
    print("mac clean: %s" % ("all PASS" if set(clean) == {"PASS"} else clean))
    if set(clean) != {"PASS"}:
        misses.append("mac-clean")
    for name, (change, case, unjudged) in broken.items():
        b = dict(good); b.update(change)
        got = mac_judge(b)
        red = any(v == "FAIL" and n.startswith(case) for n, v, _d in got)
        calm = all(any(n.startswith(u) and v == "NOT JUDGED" for n, v, _d in got) for u in unjudged)
        print("| %s | %s | %s |" % (name, case.strip(), ("RED on this case" + (", %s NOT JUDGED" % "/".join(u.strip() for u in unjudged) if unjudged else "")) if red and calm else "NOT RED or a later case judged"))
        if not (red and calm):
            misses.append(name)
    # round 14d's own answer: the socket handed the core's healthy as JSON (printed 'False', then 'True'); the verdict must read it as the words
    run14d = dict(good, core_failed="False", core_after="True", failed_row=ok_row, failing=[])
    v14d = {n.split()[0]: v for n, v, _d in mac_judge(run14d)}
    calm14d = v14d.get("MAC-2a") == "PASS" and v14d.get("MAC-5a") == "PASS" and v14d.get("MAC-2") == "FAIL" and v14d.get("MAC-5") == "NOT JUDGED"
    print("| mac-run-14d | MAC-2a | %s |" % ("RED on MAC-2 only: the core failed and resumed, the row stayed healthy" if calm14d else "NOT RED or misread: %r" % v14d))
    if not calm14d:
        misses.append("mac-run-14d")
    gok, gsum = gate_selftest()
    print("mac gate: %s %s" % ("counts right" if gok else "COUNTS WRONG", gsum))
    if not gok:
        misses.append("mac-gate")
    src = mac_source_case()
    print("mac source: %s %s" % (src[1], src[2]))
    if src[1] != "PASS":
        misses.append("mac-src")
    return misses, 1 + len(broken) + 3


# ---------------------------------------------------------------- the account a relaunch keeps (--keychain-relaunch, kind `s`)
# The phone on the REAL engine against the rig's ONE loopback mail server (scripts/iphone-rig.sh --with-mac --shared-server: WHOOSH_SHARED_SERVER=<imap>:<smtp>,
# the phone's socket in WHOOSH_IPHONE_SOCKET_DIR; journeys/lib/sharedserver.py). The server's mail is read from the server itself as a third party (the
# account's own login, read-only EXAMINE, BODY.PEEK so nothing is marked read), never from a typed list. The server prints only its ports
# (realcore_mailfake.py `serve`), so its own count of sign-ins cannot be read from here: the proof of a NEW sign-in after the relaunch is a mail put on
# the server AFTER the relaunch reaching the phone's list. Nothing before the relaunch can have fetched it, and the app reaches the server only by an
# IMAP sign-in. The rows kept in the app's store from before the relaunch are still listed by a copy that cannot sign in: a filled list alone proves nothing.
#   IP-phonesignin-9    after the add (IP-quickstart-3's kind: address and password, the real engine), the phone's inbox lists the server's INBOX: as many
#                       rows as the server holds, and the server's first subject among them. (welcomephone-check.py IP-quickstart-3.inbox-lists-server-mail
#                       asks only for more than 0 rows: `n = r.wait(lambda: len(c.rows("iphone-inbox.list")) > 0, True, LIST_WAIT_S)`.)
#   IP-phonesignin-10a  the relaunch really ended the app: the control connection opened before it is closed, and a new one answers
#   IP-phonesignin-10   after the relaunch (same data container, same environment, WHOOSH_CORE_DEVICE_KEYCHAIN=1), the mail put on the server after it
#                       reaches the phone's list, and the list holds the server's count again
# Real-app broken copy (the lead's run, from the repo root): the test copy's Keychain line in memory only, one line, the test-hooks branch:
#   sed -i '' 's/^                Arc::new(secrets::DeviceKeychain::new(ns))$/                Arc::new(secrets::MemoryKeychain::new(ns))/' core/crates/engine/src/rust_core.rs
#   then a phone build: IP-phonesignin-10 must be red (the stored rows are listed, the mail put after the relaunch never is).
# Run: WHOOSH_RIG_HIDDEN=1 WHOOSH_CORE_DEVICE_KEYCHAIN=1 sh scripts/iphone-rig.sh --with-mac --shared-server <Mac .app> <phone .app> --
#   python3 checks/phonesignin-check.py --keychain-relaunch   (the relaunch verb defaults to `sh scripts/iphone-rig.sh --relaunch` inside the rig)
# KMUT inbox-short | IP-phonesignin-9 | the stand-in phone lists one of the server's mails fewer
# KMUT relaunch-noop | IP-phonesignin-10a | the relaunch verb answers 0 and leaves the same app running
# KMUT password-in-memory | IP-phonesignin-10 | the stand-in keeps the password in the process only: after the relaunch it lists its stored rows and cannot sign in
# The device Keychain refused by an unsigned simulator build (merge 21, 20 Nov: `the Keychain refused: A required entitlement is not present.
# (status -34018)` on the add card, secrets keychain.rs:137 "the Keychain refused (status ...)"): the add cannot land, so nothing here can be judged.
KC_REFUSED = re.compile(r"Keychain refused|status -34018|errSecMissingEntitlement", re.I)
KC_REFUSAL_READ = True   # the self-test's broken copy turns this off: the refusal then stops the check with no cause named
KC_SUBJECT = "Keychain relaunch check"   # the subject of the mail put on the server after the relaunch, with the run's milliseconds (an invented mail)
RELAUNCH_ENV = "RIG_IPHONE_RELAUNCH"     # the rig's relaunch verb as a command line; inside the rig it defaults to RELAUNCH_DEFAULT (relaunch_command)
RELAUNCH_DEFAULT = "sh scripts/iphone-rig.sh --relaunch"   # lane/rig 25d967990: from INSIDE the driven command, no other argument, run from the repo root
RELAUNCH_WAIT_S = 120                    # this check's own ceiling for the verb and for the new app's socket (not a product number)
KC_POLL_S = 1.0                          # sharedserver.POLL_S's pace for the socket's return
# Which list is "everything" (read in the code, 20 Nov): the phone opens on the Primary tab (Sources/App/AppModel.swift:13 `public var tab = "primary"`), and
# `iphone-inbox.list` is that tab's rows (InboxPhoneState.swift:47 "The rows the list shows: the core's rows for the tab, narrowed to the ticked
# accounts, then to the filter"). The store's tab test (core/crates/store/src/read.rs:24-28): "the All view (`?2 = 'all'`) holds every row VISIBLE keeps,
# any category; any other tab id holds the rows filed in it, unfiled rows reading as `?1` (the primary category)". So a server mail the sorting files
# in another category is missing from Primary and present in All, "the mail except spam" (contracts inbox_views.rs:3, its id `const ALL_ID: &str = "all";`
# at :67). The cases compare the server with the All view, opened by its own strip door (InboxPhoneFeature.swift:79 `iphone-inbox.tabs.<i>`, the
# probe's row `ax` for id "all").
ALL_VIEW = "all"


def kc_server_port(env=None):
    return int((env or os.environ).get("WHOOSH_SHARED_SERVER", "").split(":")[0])


def kc_login(port, address, password):
    import imaplib
    box = imaplib.IMAP4("127.0.0.1", port, timeout=10)
    box.login(address, password)
    return box


def kc_server_inbox(port, address, password):
    """The server's INBOX subjects, in UID order, as a third party reads them."""
    box = kc_login(port, address, password)
    try:
        if box.select("INBOX", readonly=True)[0] != "OK":
            raise RuntimeError("the server refused EXAMINE INBOX")
        typ, data = box.uid("SEARCH", None, "ALL")
        subjects = []
        for uid in ((data[0] or b"").split() if data else []):
            typ, msg = box.uid("FETCH", uid, "(BODY.PEEK[HEADER])")
            head = b"".join(x[1] for x in msg or [] if isinstance(x, tuple)).decode("utf-8", "replace")
            m = re.search(r"^Subject:[ \t]*(.*?)\r?$", head, re.M | re.I)
            subjects.append(m.group(1).strip() if m else "")
        return subjects
    finally:
        try:
            box.logout()
        except Exception:      # noqa: BLE001
            pass


def kc_server_append(port, address, password, subject):
    """One new mail on the server's INBOX (IMAP APPEND, the server's --act mode); its IDLE connections announce it."""
    import email.utils
    raw = ("From: Relaunch Check <relaunch@whoosh-check.invalid>\r\nTo: %s\r\nSubject: %s\r\nMessage-ID: <relaunch-%d@whoosh-check.invalid>\r\n"
           "Date: %s\r\n\r\nPut on the server after the relaunch.\r\n" % (address, subject, int(time.time() * 1000), email.utils.formatdate())).encode()
    box = kc_login(port, address, password)
    try:
        typ, data = box.append("INBOX", None, None, raw)
        if typ != "OK":
            raise RuntimeError("the server refused APPEND: %r" % (data,))
    finally:
        try:
            box.logout()
        except Exception:      # noqa: BLE001
            pass


def relaunch_command(env=None):
    """The relaunch verb's command line: RIG_IPHONE_RELAUNCH when set; else, inside a phone rig run (its $D holds relaunch.env, which the verb sources),
    RELAUNCH_DEFAULT; else None. scripts/iphone-rig.sh, lane/rig 25d967990 (the test tool's part; this check never edits it), its header:
      exit 0 = the control socket $D/whoosh.sock answers again; the new pid is in $D/app.pid (RIG_PID stays the first launch's); 6 = hidden mode not set;
      2 = no $D of a rig run; 3 = the app did not come back within the first launch's time limit, ONE line of cause on the last line.
    The data container is kept. WHOOSH_CORE_DEVICE_KEYCHAIN must be exported before the tool starts (it forwards it to the app at both launches)."""
    env = os.environ if env is None else env
    if env.get(RELAUNCH_ENV, "").strip():
        return env[RELAUNCH_ENV]
    d = env.get("D", "")
    if d and os.path.isfile(os.path.join(d, "relaunch.env")):
        return RELAUNCH_DEFAULT
    return None


def app_pid(env=None):
    """The phone app's pid as the rig's relaunch wrote it ($D/app.pid), or None. Never RIG_PID: that stays the first launch's."""
    d = (os.environ if env is None else env).get("D", "")
    try:
        v = open(os.path.join(d, "app.pid"), encoding="utf-8").read().strip() if d else ""
    except OSError:
        return None
    return v if v.isdigit() else None


def relaunch_phone():
    """Runs the relaunch verb (relaunch_command) from the repo root. Returns (ok, words)."""
    import shlex
    import subprocess
    try:
        p = subprocess.run(shlex.split(relaunch_command()), cwd=ROOT, capture_output=True, text=True, timeout=RELAUNCH_WAIT_S)   # RIG VERB: the one line that calls it
    except Exception as e:      # noqa: BLE001 - a verb that cannot run or never ends is a reason, never a crash
        return False, "%s: %s" % (type(e).__name__, str(e)[:200])
    return p.returncode == 0, "exit %d: %s" % (p.returncode, (p.stdout + p.stderr).strip()[-300:])


def keychain_cases(r, connect, relaunch, why_not, port, address, password, waits=None, pid=app_pid):
    """r.ctl is the phone's control connection. connect() opens a new one; relaunch() -> (ok, words), or None with why_not; pid() -> the app's pid as
    the relaunch wrote it ($D/app.pid) or None."""
    from lib import sharedserver as ss
    from lib import phonestart
    w = dict(lists=ss.LIST_WAIT_S, relaunch=RELAUNCH_WAIT_S, poll=KC_POLL_S)
    w.update(waits or {})

    def listed(c):
        return ss.subjects(c, "iphone-inbox.list")

    def wait_for(test):
        try:
            ss.until(test, w["lists"], "", every=w["poll"])
        except ss.Failed:
            pass

    def open_all(c):
        """None once the All view is the open tab; else why not."""
        tabs = ss.rows(c, "iphone-inbox.tabs")
        tab = next((x for x in tabs if x.get("id") == ALL_VIEW), None)
        if tab is None or not tab.get("ax"):
            return "the strip has no All view (tab ids %s)" % [x.get("id") for x in tabs]
        ss.step("phone: open the All view", lambda: c.click(tab["ax"]))
        wait_for(lambda: any(x.get("id") == ALL_VIEW and x.get("on") is True for x in ss.rows(c, "iphone-inbox.tabs")))
        on = any(x.get("id") == ALL_VIEW and x.get("on") is True for x in ss.rows(c, "iphone-inbox.tabs"))
        return None if on else "the All view's door %s did not open it" % tab["ax"]

    server = kc_server_inbox(port, address, password)
    phone = r.ctl
    try:
        added = ss.add_account(phone, "phone", address, password)
    except ss.Failed as e:
        words = kc_refusal_words(phone) if KC_REFUSAL_READ else None
        if words is None:
            raise
        why = "the device Keychain refused the account's password, so the add cannot land on this build (an unsigned simulator app has no Keychain " \
              "access group): the app's words %r; the add's step: %s" % (words, str(e)[:160])
        for cid in ("IP-phonesignin-9", "IP-phonesignin-10a", "IP-phonesignin-10"):
            r.cases.append((cid, "NOT JUDGED", why))
        return
    phonestart.leave_welcome(phone)
    no_all = open_all(phone)
    if no_all:
        r.cases.append(("IP-phonesignin-9", "NOT JUDGED", "the add: %s; %s" % (added, no_all)))
    else:
        wait_for(lambda: len(listed(phone)) >= len(server) > 0)
        server = kc_server_inbox(port, address, password)   # read again at the comparison: a mail the server moved since (a junk move) leaves both lists
        got = listed(phone)
        r.case("IP-phonesignin-9", lambda: (bool(server) and len(got) == len(server) and server[0] in got,
                                            "the add: %s; the server's INBOX holds %d (first %r); the phone's All view lists %d: %s" % (
                                                added, len(server), server[:1], len(got), got[:8])))
    if relaunch is None:
        r.cases.append(("IP-phonesignin-10a", "NOT JUDGED", why_not))
        r.cases.append(("IP-phonesignin-10", "NOT JUDGED", why_not))
        return
    pid_before = pid()
    ok, words = relaunch()
    pid_after = pid()
    if not ok:
        r.cases.append(("IP-phonesignin-10a", "NOT JUDGED", "the relaunch verb did not relaunch: %s" % words))
        r.cases.append(("IP-phonesignin-10", "NOT JUDGED", "no relaunch"))
        return
    try:
        phone.uistate()
        closed = False
    except Exception:      # noqa: BLE001 - a connection to an app that ended answers nothing
        closed = True
    try:
        phone.close()
    except Exception:      # noqa: BLE001
        pass
    new, end, last = None, time.time() + w["relaunch"], ""
    while new is None and time.time() < end:
        try:
            new = connect()
            new.uistate()
        except Exception as e:      # noqa: BLE001 - the new app's socket is not up yet
            new, last = None, "%s: %s" % (type(e).__name__, str(e)[:120])
            time.sleep(w["poll"])
    r.case("IP-phonesignin-10a", lambda: (closed and new is not None and pid_after is not None and pid_after != pid_before,
                                          "the connection opened before the relaunch is %s; a new one %s; app.pid before %s, after %s; the verb: %s" % (
                                              "closed" if closed else "STILL ANSWERING (the same app runs)", "answers" if new is not None else "never answered (%s)" % last,
                                              pid_before, pid_after, words)))
    if new is None:
        r.cases.append(("IP-phonesignin-10", "NOT JUDGED", "the relaunched app never answered on its socket: %s" % last))
        return
    r.ctl = new
    phonestart.leave_welcome(new)
    no_all = open_all(new)   # a new launch opens on Primary again (AppModel.swift:13)
    if no_all:
        r.cases.append(("IP-phonesignin-10", "NOT JUDGED", "after the relaunch: %s" % no_all))
        return
    subject = "%s %d" % (KC_SUBJECT, int(time.time() * 1000))
    kc_server_append(port, address, password, subject)
    server2 = kc_server_inbox(port, address, password)
    wait_for(lambda: subject in listed(new))
    got2 = listed(new)
    r.case("IP-phonesignin-10", lambda: (subject in got2 and len(got2) >= len(server2),
                                         "after the relaunch the server holds %d with %r put after it; the phone's All view lists %d, that mail %s: %s" % (
                                             len(server2), subject, len(got2), "listed" if subject in got2 else "NOT LISTED (no IMAP sign-in after the relaunch)", got2[:8])))


def kc_refusal_words(c):
    """The Keychain's refusal as the add card shows it, or None: the add's own error row (mac-add-account.error, AddAccountRows.swift) and the
    quick start's card row (iphone-welcome.add, its `refusal`)."""
    from lib import sharedserver as ss
    texts = [x.get("text", "") for x in ss.rows(c, "mac-add-account.error")] + [x.get("refusal", "") for x in ss.rows(c, "iphone-welcome.add")]
    hit = next((x for x in texts if x and KC_REFUSED.search(x)), None)
    return hit


def keychain_run():
    from lib.ctl import Ctl, CouldNotDrive
    from lib import sharedserver as ss
    r = Run(None, Clock)
    missing = [n for n in ("WHOOSH_SHARED_SERVER", "WHOOSH_IPHONE_SOCKET_DIR") if not os.environ.get(n, "").strip()]
    if missing:
        return report([("IP-phonesignin-9", "NOT JUDGED", "run as kind `s` (scripts/iphone-rig.sh --with-mac --shared-server): %s not set" % ", ".join(missing))])
    sock = os.environ["WHOOSH_IPHONE_SOCKET_DIR"]

    def connect():
        return Ctl(sock).connect()
    try:
        r.ctl = connect()
    except CouldNotDrive as e:
        return report([("IP-phonesignin-9", "NOT JUDGED", "no phone socket: %s" % e)])
    if os.environ.get("WHOOSH_CORE_DEVICE_KEYCHAIN") != "1":
        relaunch, why = None, "the phone was not launched with WHOOSH_CORE_DEVICE_KEYCHAIN=1 (the test copy keeps passwords in memory without it: rust_core.rs)"
    elif relaunch_command() is None:
        relaunch, why = None, "no relaunch verb: %s is not set and $D holds no relaunch.env (not inside a phone rig run)" % RELAUNCH_ENV
    else:
        relaunch, why = relaunch_phone, None
    fake = ss.mailfake()
    try:
        keychain_cases(r, connect, relaunch, why, kc_server_port(), fake.ADDRESS, fake.PASSWORD)
    except Exception as e:      # noqa: BLE001 - the count line always prints
        r.cases.append(("IP-phonesignin-check", "NOT JUDGED", "the check itself stopped: %s: %s" % (type(e).__name__, str(e)[:200])))
    finally:
        if r.ctl is not None:
            r.ctl.close()
    return report(r.cases)


class KcWorld:
    """What outlives the stand-in phone's process: its Keychain, its store, its welcome's step."""
    def __init__(self, port, address, mut):
        self.port, self.address, self.mut = port, address, set(mut)
        self.keychain, self.store, self.welcome = {}, [], "first"
        self.filed = {"Check message 6"}   # filed in another category by the sorting: in All, not in Primary (a check reading Primary is red on clean)


class KcPhone:
    """A stand-in phone on the real engine, written from the brief: the add-account ids of sharedserver.add_account, the inbox list's subjects,
    a sync that signs in to the server with the password from its Keychain (or, mutant password-in-memory, from the process)."""
    def __init__(self, world):
        self.w, self.alive, self.mem_pw, self.stage, self.focus, self.typed = world, True, None, None, None, {}
        self.tab = "primary"   # every launch opens on Primary
        self.error = ""

    def _live(self, verb):
        from lib.ctl import Unreadable
        if not self.alive:
            raise Unreadable("%s: socket closed" % verb)

    def password(self):
        return self.mem_pw if "password-in-memory" in self.w.mut else self.w.keychain.get("password")

    def click(self, ax):
        self._live("click")
        a = "mac-add-account."
        if ax == a + "done" and self.error:
            from lib.ctl import Unreadable
            raise Unreadable("click ('%s',): %s did nothing" % (ax, ax))
        if ax.startswith("iphone-inbox.tabs."):
            self.tab = ["primary", ALL_VIEW][int(ax.rsplit(".", 1)[1])]
            return {"ok": True}
        if ax in (a + "address", a + "password"):
            self.focus = ax
        elif ax == a + "continue":
            self.stage = "found"
        elif ax == a + "add":
            pw = self.typed.get(a + "password", "")
            try:
                kc_login(self.w.port, self.typed.get(a + "address", ""), pw).logout()
            except Exception:      # noqa: BLE001
                self.stage = "refused"
                return {"ok": True}
            if "keychain-refused" in self.w.mut:   # the unsigned simulator build: the card stays at summary with the Keychain's words
                self.stage, self.error = "summary", "the Keychain refused: A required entitlement is not present. (status -34018)"
                return {"ok": True}
            self.mem_pw = pw
            self.w.keychain["password"] = pw
            self.stage, self.w.welcome = "added", "done"
        return {"ok": True}

    def type(self, text):
        self._live("type")
        self.typed[self.focus] = text
        return {"ok": True}

    def rows(self, ax):
        from lib.ctl import Unreadable
        self._live("rows")
        if ax == "mac-add-account.state":
            return [{"stage": self.stage}] if self.stage else []
        if ax == "mac-add-account.error":
            return [{"text": self.error}] if self.error else []
        if ax == "iphone-welcome.add":
            return [{"refusal": self.error}]
        if ax == "iphone-mailboxes.accounts":
            return []
        if ax == "iphone-welcome.step":
            return [{"step": self.w.welcome, "scans": 0}]
        if ax == "iphone-inbox.tabs":
            return [{"ax": "iphone-inbox.tabs.%d" % i, "id": tid, "on": self.tab == tid} for i, tid in enumerate(["primary", ALL_VIEW])]
        if ax == "iphone-inbox.list":
            pw = self.password()
            if pw is not None:
                try:
                    self.w.store = kc_server_inbox(self.w.port, self.w.address, pw)
                except Exception:      # noqa: BLE001 - a refused sign-in keeps the stored rows
                    pass
            subs = list(self.w.store)[:-1] if "inbox-short" in self.w.mut else list(self.w.store)
            if self.tab != ALL_VIEW:
                subs = [s for s in subs if s not in self.w.filed]
            return [{"subject": s} for s in subs]
        raise Unreadable("no rows at %s" % ax)

    def uistate(self):
        self._live("uistate")
        return {"surface": "iphone-inbox"}

    def close(self):
        pass


def keychain_standin(mut=()):
    """One run of the relaunch cases on a stand-in phone against the real loopback mail fake (checks/realcore_mailfake.py, in this process, 127.0.0.1)."""
    from lib import sharedserver as ss
    fake = ss.mailfake()
    mail, imap, smtp = fake.start(0, 0, inbox=6, act=True, rich=True)
    try:
        world = KcWorld(imap.server_address[1], fake.ADDRESS, mut)
        holder, pids = [KcPhone(world)], [None]   # app.pid: none before the first relaunch (the first launch's pid is RIG_PID's)

        def relaunch():
            if "relaunch-noop" in world.mut:
                return True, "exit 0: (stand-in) the same app"
            holder[0].alive = False
            holder[0] = KcPhone(world)
            pids[0] = str(4000 + len(pids))
            return True, "exit 0: (stand-in) a new app"
        r = Run(holder[0], FakeClock())
        keychain_cases(r, lambda: holder[0], relaunch, None, imap.server_address[1], fake.ADDRESS, fake.PASSWORD,
                       waits={"lists": 2, "relaunch": 2, "poll": 0.05}, pid=lambda: pids[0])
        out = {}
        for cid, verdict, detail in r.cases:
            out.setdefault(cid, []).append(verdict)
        return out, r.cases
    finally:
        for s in (imap, smtp):
            s.shutdown()
            s.server_close()


def keychain_selftest():
    """Clean: IP-phonesignin-9, -10a, -10 green; each KMUT turns its own case red. Returns misses and a count."""
    misses = []
    clean, cases = keychain_standin()
    for cid, verdict, detail in cases:
        print("clean  %-28s %s  %s" % (cid, verdict, detail[:160]))
    want = ["IP-phonesignin-9", "IP-phonesignin-10a", "IP-phonesignin-10"]
    if any(clean.get(c) != ["PASS"] for c in want):
        misses.append("keychain-clean")
    table = [[p.strip() for p in line[len("# KMUT "):].split("|")] for line in open(os.path.abspath(__file__), encoding="utf-8") if line.startswith("# KMUT ")]
    for name, case, _how in table:
        res, _ = keychain_standin((name,))
        red = "FAIL" in res.get(case, [])
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            misses.append(name)
    # a Keychain that refuses (the unsigned simulator build): NOT JUDGED with the app's words on all three cases, never "the check itself stopped";
    # the broken copy (KC_REFUSAL_READ off) lets the refusal stop the check
    global KC_REFUSAL_READ
    res, cases = keychain_standin(("keychain-refused",))
    said = [c for c in cases if c[0] in want]
    kc_ok = len(said) == 3 and all(v == "NOT JUDGED" and "-34018" in d for _c, v, d in said)
    KC_REFUSAL_READ = False
    try:
        keychain_standin(("keychain-refused",))
        broken_red = False
    except Exception as e:      # noqa: BLE001 - the broken copy's run stops on the refusal, as merge 21's did
        broken_red = "did nothing" in str(e)
    finally:
        KC_REFUSAL_READ = True
    print("| keychain-refused | IP-phonesignin-9/-10a/-10 | %s; broken copy (no refusal read): %s |" % (
        "NOT JUDGED with the app's words" if kc_ok else "WRONG: %r" % (said,), "stops the check, as merge 21" if broken_red else "NOT SEEN STOPPING"))
    if not kc_ok:
        misses.append("keychain-refused")
    if not broken_red:
        misses.append("keychain-refused-broken-copy")
    # the relaunch verb's command and the pid it writes: inside a rig run ($D holds relaunch.env) the default; RIG_IPHONE_RELAUNCH wins; outside, none
    d = tempfile.mkdtemp(prefix="kc-rig-")
    try:
        outside = relaunch_command({"D": d})
        open(os.path.join(d, "relaunch.env"), "w").write("export R_UDID=x\n")
        inside = relaunch_command({"D": d})
        named = relaunch_command({"D": d, RELAUNCH_ENV: "sh other.sh"})
        before = app_pid({"D": d, "RIG_PID": "111"})
        open(os.path.join(d, "app.pid"), "w").write("4242\n")
        after = app_pid({"D": d, "RIG_PID": "111"})
    finally:
        shutil.rmtree(d, ignore_errors=True)
    verb_ok = (outside, inside, named, before, after) == (None, RELAUNCH_DEFAULT, "sh other.sh", None, "4242")
    print("| relaunch-command | default inside a rig run, the named one wins, none outside; app.pid read, never RIG_PID | %s |" % (
        "as said" if verb_ok else "WRONG: %r" % ((outside, inside, named, before, after),)))
    if not verb_ok:
        misses.append("relaunch-command")
    return misses, len(want) + len(table) + 3


def selftest():
    table = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            table.append([p.strip() for p in line[len("# MUT "):].split("|")])
    clean = standin_run()
    bad_clean = {c: v for c, v in clean.items() if any(x != "PASS" for x in v)}
    for cid, v in sorted(clean.items()):
        print("clean  %-28s %s" % (cid, ",".join(v)))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        folder = mutated_folder(name) if name in SRC_MUTANTS else SIGNIN
        try:
            res = standin_run((name,), folder)
        finally:
            if folder != SIGNIN:
                shutil.rmtree(os.path.dirname(folder), ignore_errors=True)
        red = "FAIL" in res.get(case, [])
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(name)
    # a read the app cannot answer is NOT JUDGED with its reason, never a traceback (round 14c: `core accounts` crashed the check)
    try:
        res = standin_run(("core-unanswered",))
        calm = res.get("IP-phonesignin-4") == ["NOT JUDGED"]
        why = "NOT JUDGED with its reason" if calm else "verdict %r" % res.get("IP-phonesignin-4")
    except Exception as e:      # noqa: BLE001
        calm, why = False, "the check crashed: %s" % type(e).__name__
    print("| core-unanswered | IP-phonesignin-4 | %s |" % ("NOT JUDGED with its reason, no traceback" if calm else "CRASH OR WRONG VERDICT: " + why))
    if not calm:
        missed.append("core-unanswered")
    # IP-phonesignin-src-9 with a named share (the owner's WelcomeMetrics.warnMix): 0.12 passes, another value fails
    named = card_patched(open(CARD, encoding="utf-8").read()).replace("WhooshPalette.warning.opacity(0.12)", "WhooshPalette.warning.opacity(WelcomeMetrics.warnMix)")
    nm_ok, nm_bad = warn_box_case(named, {"warnMix": 0.12})[0], warn_box_case(named, {"warnMix": 0.2})[0]
    nm = nm_ok is True and nm_bad is False
    print("| named-share | IP-phonesignin-src-9 | %s |" % ("a named 0.12 passes, a named 0.2 fails" if nm else "WRONG: %r" % ((nm_ok, nm_bad),)))
    if not nm:
        missed.append("named-share")
    # IP-phonesignin-src-6's awaiting rule: a key absent from the catalogue and whole in the additions passes; short in the additions it fails
    cat = {k: v for k, v in load_catalogue().items() if k not in PHONE_KEYS_ADDED}
    whole = {k: {l: "value %s" % l for l in LANGS} for k in PHONE_KEYS_ADDED}
    short = {k: {l: "value %s" % l for l in LANGS if l != "fr"} for k in PHONE_KEYS_ADDED}
    aw_ok, aw_bad, aw_none = words_case(SIGNIN, cat, whole)[0], words_case(SIGNIN, cat, short)[0], words_case(SIGNIN, cat, {})[0]
    aw = aw_ok is True and aw_bad is False and aw_none is False
    print("| awaiting-merge | IP-phonesignin-src-6 | %s |" % ("whole in the additions passes, short or in neither fails" if aw else "WRONG: %r" % ((aw_ok, aw_bad, aw_none),)))
    if not aw:
        missed.append("awaiting-merge")
    mac_missed, mac_n = mac_selftest()
    kc_missed, kc_n = keychain_selftest()
    print("clean: %d cases, %d not green %s; %d mutants, %d not seen red %s; Mac verdicts %d, %d missed %s; relaunch verdicts %d, %d missed %s" % (
        len(clean), len(bad_clean), sorted(bad_clean), len(table), len(missed), missed, mac_n, len(mac_missed), mac_missed, kc_n, len(kc_missed), kc_missed))
    n = len(clean) + len(table) + 3 + mac_n + kc_n   # + 3: the core-unanswered run, the named share, the awaiting-merge rule
    f = len(bad_clean) + len(missed) + len(mac_missed) + len(kc_missed)
    print("%d checks, %d failed, 0 not judged" % (n, f))
    return 0 if f == 0 and table else 1


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--selftest" in argv:
        sys.exit(selftest())
    if "--mac-inner" in argv:
        sys.exit(mac_inner(argv[argv.index("--mac-inner") + 1], "--all-accounts" in argv))
    if "--mac-real" in argv:
        bundle = argv[argv.index("--mac-real") + 1] if len(argv) > argv.index("--mac-real") + 1 else ""
        if not bundle.endswith(".app") or not os.path.isdir(bundle):
            print("--mac-real needs the Mac .app; 1 checks, 0 failed, 1 not judged"); sys.exit(2)
        sys.exit(mac_real(bundle, argv[argv.index("--mutant") + 1] if "--mutant" in argv else None, "--all-accounts" in argv))
    if "--keychain-relaunch" in argv:
        sys.exit(keychain_run())
    sys.exit(run_app())
