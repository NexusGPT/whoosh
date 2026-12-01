#!/usr/bin/env python3
"""Notices (iPhone): notices by weight, the account emblem or the app icon, Copy for a code, reply from a notice, the icon's badge
(docs/IPHONE-JOURNEYS.md P6 steps 1 to 6; screens 66 to 68 and the badge of 74; SPEC A188; test rows IP-notices-1, IP-notices-2, IP-notices-3).

Drives the RUNNING iPhone test copy over the control socket ($WHOOSH_SOCKET_DIR) through journeys/lib. A simulator's lock screen cannot be read, so the
app serves the notices it WOULD post as rows (`iphone-notices.recorded`), and this check reads those rows: the level, the acts, the picture, the code.
Expected values come from the design (docs/design/boards/iphone-screens-s1/g5.mjs screens 55, 66, 67, 68, g4.mjs screen 55), docs/design/fixtures/mac-main-sample.json and
journeys/lib/fixture.py, never from the app's reply.
Test ids: IP-notices-1 = steps notices-1 (weights, picture, Copy, acts), IP-notices-2 = notices-2 (reply from the notice), IP-notices-3 = notices-3 (the badge);
notices-4 reads the sources (no app needed).
Run:  WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/noticesphone-check.py
Self-test: python3 checks/noticesphone-check.py --selftest   (a stand-in socket: every case passes on it and goes RED on its declared mutant; no app, no build)
Prints the cases, the MUTANTS table, then 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.

Not judged, never green, when it cannot be judged:
 - the welcome is up (a test copy starts on it): every case says so and names the remedy (RIG_LEAVE_WELCOME=1; the check also leaves it by the flow's own controls first);
 - the emblem picture: it needs the Communication Notifications capability (SPEC A188). The instrument is the app's own act, not a file: the app builds the
   communication notice with `UNNotificationContent.updating(from:)` (nothing is posted) and serves what happened on `iphone-notices.picture.<n>`: `attached`, or
   `refused` with the error's own words, domain and code. The case is PASS when it attached, FAIL with those words when it threw, and NOT JUDGED only when the
   act was never tried (no `picture` row after the VIP notice), saying so. The emblem the app PLANS is judged in its own case.
The preview page (notices-5): the app draws its notice views in a page (`iphone-notices.preview`, door `iphone-notices.preview.open`, one scene per drawing
66, 66 b, 67, 68: `iphone-notices.preview.scene.<lock-emblem|lock-app-icon|weights|reply>`) and serves the words each view draws as rows; the check reads them.
A step waits for the word it wants up to WHOOSH_NOTICES_WAIT_S seconds (default 5, the walks' IPHONE_WALK_WAIT_S), reading every 0.1 s; it never stops on two equal reads
(the word follows a tap by 0.1 s or more under load, docs/lanes/root.md Round 3, red 1).
"""
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, Journey, declared_mutants, print_cases, print_model_cases   # noqa: E402
from lib.ctl import Unreadable                                                                    # noqa: E402
from lib.fixture import MSG, ACCOUNT, ALL_VIEW                                                    # noqa: E402
from lib.phonestart import leave_welcome                                                          # noqa: E402

ID = "noticesphone"
TITLE = "Notices (iPhone): weights, emblem or app icon, Copy for a code, reply from a notice, the icon's badge"
TARGET = "LOCAL"
VISIBLE_OUTCOME = "the phone's notices carry their weight, their picture and their acts; a promotion posts none; a code carries Copy; the reply writes one outbox entry from the mail's own account; the badge counts mail to answer"
PLATFORM = "iphone"

R = "iphone-notices"
CAPABILITY = "Communication Notifications"
CEILING_S = float(os.environ.get("WHOOSH_NOTICES_WAIT_S", "5"))
STEP_S = 0.1
REMEDY = "RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/noticesphone-check.py"

# kind word (the engine's notchKindWord) -> (the fixture mail that stands for it, the weight and the level the DESIGN gives it: screen 55's start values)
KINDS = {"vip": ("msg-01", "breaks-through", "time-sensitive"), "needs_reply": ("msg-07", "breaks-through", "time-sensitive"),
         "primary": ("msg-08", "quiet-banner", "active"), "updates": ("msg-04", "badge-only", "passive"),
         "promotions": ("msg-13", "nothing", None), "sign_in_codes": ("msg-09", "breaks-through", "time-sensitive")}
DONE = "Mark done"                                 # the phone's one word for the act: the Mac's key hint (MacFootHints.swift:22); drawings 66 and 68 say "Done", a kept departure of one word
MAIL_ACTS = ["Reply", DONE, "Snooze"]              # screen 66: Reply, Done, Snooze
CODE_ACTS = ["Copy"]                               # screen 67: the code notice's Copy
REPLY_WORDS = "12,000 units works for us"          # screen 68's reply field
VIP = MSG[KINDS["vip"][0]]                         # Linea Supply on acc-04
CODE_MAIL = MSG[KINDS["sign_in_codes"][0]]         # GitHub on acc-06, code 482913
CODE = str(CODE_MAIL["login_code"])
CODE_SHOWN = CODE[:3] + " " + CODE[3:]             # screen 67: "482 913"
WAITING = ALL_VIEW["waiting"]                      # the fixture's count of mail to answer, summed over the tabs the All view sums
UNREAD = ALL_VIEW["unread"]


def mail_body(m):
    """The notice's body for a mail: the mail's own first words (fixture preview, cut by the engine; the app adds no cut)."""
    return m["preview"]


SOPHIE = MSG[KINDS["primary"][0]]                  # Sophie Chammah, Photos from Sunday (screens 66 and 67)
UPDATES_SHOWN = "4 updates"                        # screen 67's group row
UPDATES_NOTE = "list only, no banner"
OPEN_ACT = "Open in Whoosh"                        # screen 68's third act
PREVIEW = "%s.preview" % R


def wait_for(read, want):
    """Reads every STEP_S until want(value) holds, up to CEILING_S; returns the last value read (the caller compares it)."""
    end = time.time() + CEILING_S
    v = read()
    while not want(v) and time.time() < end:
        time.sleep(STEP_S)
        v = read()
    return v


# ------------------------------------------------------------------ the sources, read as files (a mutant of the self-test edits the text)
_MUT = set()
SOURCE_EDITS = {      # label -> (path, regex, replacement): the broken copy of that file
    "notices-4/ids-agree-between-app-and-extension": ("apps/ios/NotificationService/NotificationCategories.swift", r'"snooze"', '"later"'),
    "notices-4/weight-words-agree": ("apps/ios/NotificationService/NoticeStyle.swift", r'"badge-only"', '"badge"'),
    "notices-4/no-navigation-stack": ("Sources/Features/NoticesPhone/NoticeRig.swift", r"enum NoticeRig \{", "enum NoticeRig {\n    static var s = NavigationStack(root: 1)"),
    "notices-4/no-literal-text": ("Sources/Features/NoticesPhone/NoticeRows.swift", r"enum NoticeRows \{", 'enum NoticeRows {\n    static var t = Text("Hello")'),
    "notices-4/no-file-test-for-the-capability": ("Sources/Features/NoticesPhone/NoticeSettings.swift", r"enum NoticeCapability \{",
                                                  'enum NoticeCapability {\n    static var held: Bool { Bundle.main.path(forResource: "embedded", ofType: "mobileprovision") != nil }'),
    "notices-4/one-emblem-drawer": ("Sources/Features/NoticesPhone/NoticePreviewView.swift", r"struct NoticeAvatar: View \{",
                                    "struct NoticeAvatar: View {\n    var own: some View { EmblemMark(glyph: EmblemLibrary.resolve(nil), colourHex: \"\", size: .points(1)) }"),
    "notices-4/done-act-takes-the-macs-word": ("Sources/Features/NoticesPhone/NoticeIDs.swift", r'Words\.text\("Mark done"\)', 'Words.text("Done")'),
    "notices-4/push-and-app-notice-agree": ("apps/ios/NotificationService/ServiceRunner.swift", r"content\.body = resolved\.preview", "content.body = resolved.subject"),
    "notices-4/test-door-only-in-a-test-copy": ("Sources/Features/NoticesPhone/NoticeAuth.swift", r"guard enabled else \{ return false \}", "guard true else { return false }"),
    "notices-4/extension-plist-has-the-install-keys": ("apps/ios/NotificationService/Info.plist", r"<key>CFBundleName</key><string>\$\(PRODUCT_NAME\)</string>", ""),
    "notices-4/act-words-stay-on-one-line": ("Sources/Features/NoticesPhone/NoticePreviewView.swift", r"\.lineLimit\(1\)\.fixedSize", ".fixedSize"),
    "notices-4/reply-field-is-a-capsule-with-a-rim": ("Sources/Features/NoticesPhone/NoticePreviewView.swift", r"\.overlay\(Capsule\(\)\.strokeBorder", ".overlay(Circle().strokeBorder"),
    "notices-4/no-colour-typed-by-hand": ("Sources/Features/NoticesPhone/NoticeWeight.swift", r"enum NoticeWeight", "let ink = Color(red: 1, green: 0, blue: 0)\nenum NoticeWeight"),
}


def source(path, label=None):
    text = open(os.path.join(ROOT, path), encoding="utf-8").read()
    if label in _MUT:
        p, rx, rep = SOURCE_EDITS[label]
        if p == path:
            text = re.sub(rx, rep, text, count=1)
    return text


def literals(text):
    """`static let name = "word"` pairs of a Swift file."""
    return dict(re.findall(r'static let (\w+) = "([^"]*)"', text))


def ids_pair(label):
    app = literals(source("Sources/Features/NoticesPhone/NoticeIDs.swift", label))
    ext = literals(source("apps/ios/NotificationService/NotificationCategories.swift", label))
    names = ["category", "codeCategory", "reply", "done", "snooze", "copy", "accountKey", "codeKey", "threadKey",
             "sendFailedCategory", "retry", "outboxKey", "openKey"]   # unit N1d: the failed send's category, its act and the tap's keys
    return [(n, app.get(n)) for n in names], [(n, ext.get(n)) for n in names]


def notice_parts(label):
    """What each path puts in the notice's three parts, as the words of the mail: (title, subtitle, body). The app's plan (NoticePlanner.make) and the push
    extension (ServiceRunner.apply) are separate targets and cannot share one builder, so the two are read side by side."""
    names = {"senderName": "sender", "sender": "sender", "subject": "subject", "preview": "preview"}
    plan = source("Sources/Features/NoticesPhone/NoticePlan.swift", label)
    content = source("Sources/Features/NoticesPhone/NoticeContent.swift", label)
    ext = source("apps/ios/NotificationService/ServiceRunner.swift", label)
    app = (re.search(r"title: info\.(\w+)", plan), re.search(r"subtitle: code == nil \? info\.(\w+)", plan), re.search(r"body: code\.map \{ spaced\(\$0\) \} \?\? (\w+)", plan))
    pushed = (re.search(r"content\.title = resolved\.(\w+)", ext), re.search(r"content\.subtitle = resolved\.(\w+)", ext), re.search(r"content\.body = resolved\.(\w+)", ext))
    hands = [bool(re.search(r"c\.%s = %s\b" % (p, p), content)) for p in ("title", "subtitle", "body")]
    pick = lambda ms: [names.get(m.group(1), m.group(1)) if m else None for m in ms]
    return pick(app) + hands, pick(pushed) + [True, True, True]


INSTALL_KEYS = ["CFBundleName", "CFBundleIdentifier", "CFBundleExecutable", "CFBundlePackageType", "CFBundleShortVersionString", "CFBundleVersion",
                "CFBundleInfoDictionaryVersion", "NSExtension", "NSExtensionPointIdentifier", "NSExtensionPrincipalClass"]


def plist_keys_missing(label):
    """The keys the simulator's install needs of an extension (it refused the app for a missing CFBundleName), read from the extension's Info.plist with a non-empty value."""
    text = source("apps/ios/NotificationService/Info.plist", label)
    return [k for k in INSTALL_KEYS if not re.search(r"<key>%s</key>\s*(<string>[^<]+</string>|<dict>)" % k, text)]


def test_door(label):
    """The provisional-permission door is a test copy's: its file opens with the debug guard, the ask is gated on the test copy, the feature registers the door only
    under that test (and the debug guard), and `.provisional` is asked in one place."""
    auth = source("Sources/Features/NoticesPhone/NoticeAuth.swift", label)
    feat = source("Sources/Features/NoticesPhone/NoticesPhoneFeature.swift", label)
    return (auth.startswith("#if os(macOS) || DEBUG"), "guard enabled else { return false }" in auth and "WelcomeTestCopy.on" in auth,
            "if NoticeAuth.enabled" in feat and "test-provisional" in feat, count(r"options: \[\.provisional", label))


def weight_words(label):
    """The weight words of the app's enum and of the extension's table: the extension's words must all be words of the app, and its level mapping names them."""
    app = set(re.findall(r'case \w+ = "([a-z-]+)"', source("Sources/Features/NoticesPhone/NoticeWeight.swift", label)))
    ext_text = source("apps/ios/NotificationService/NoticeStyle.swift", label)
    ext = set(re.findall(r'"(breaks-through|quiet-banner|badge-only|nothing|badge)"', ext_text))
    return sorted(app), sorted(ext)


def swift_sources(label, folder="Sources/Features/NoticesPhone"):
    out = []
    for name in sorted(os.listdir(os.path.join(ROOT, folder))):
        if name.endswith(".swift"):
            out.append((name, source(os.path.join(folder, name), label)))
    return out


def count(rx, label):
    return sum(len(re.findall(rx, t)) for _, t in swift_sources(label))


# ------------------------------------------------------------------ the drive
def drive(j):
    ctl = j.ctl
    state = {"welcome": False}
    if ctl is not None:
        surface = leave_welcome(ctl)
        state["welcome"] = bool(surface) and str(surface).startswith("iphone-welcome")

    def G(thunk):
        """A case reads the app only when the welcome is not up; with it up every case is NOT JUDGED and names the remedy."""
        def run():
            if state["welcome"]:
                raise Unreadable("the welcome screen is up, so no notice can be driven (a test copy starts on it); remedy: %s" % REMEDY)
            return thunk()
        return run

    def settle(region, want):
        """Between two acts: waits (up to the ceiling) for the app's word before the next click; never judges, never raises."""
        if ctl is None or state["welcome"]:
            return
        try:
            wait_for(lambda: ctl.rows("%s.%s" % (R, region)), want)
        except Unreadable:
            pass

    def fresh(s):
        s.raw("fixture", "reset")

    def arrive(s, kind):
        s.click("%s.stage.arrive.%s" % (R, kind))

    def rows(s, region, want=None):
        read = lambda: s.ctl.rows("%s.%s" % (R, region))
        return wait_for(read, want) if want else read()

    def notice(s, index=0):
        rs = rows(s, "recorded", lambda v: len(v) > index)
        if len(rs) <= index:
            raise KeyError("no notice recorded at %d" % index)
        return rs[index]

    some = lambda v: len(v) > 0

    # --- IP-notices-3 first: the badge, on the sample mail as it stands after a reset (no mail has been filed or delivered yet)
    s = j.step("notices-3", "IP-notices-3 the icon's badge (screen 74)")
    fresh(s)
    s.click("%s.stage.badge.refresh" % R)
    badge = lambda: wait_for(lambda: s.ctl.rows("%s.badge" % R), some)[0]
    s.expect("badge-counts-mail-to-answer", G(lambda: (badge()["count"], badge()["basis"])), (WAITING, "needs-reply"))
    s.click("%s.stage.badge.unread" % R)
    s.click("%s.stage.badge.refresh" % R)
    s.expect("badge-counts-unread-when-set", G(lambda: wait_for(lambda: (badge()["count"], badge()["basis"]), lambda v: v[1] == "unread")), (UNREAD, "unread"))

    # --- IP-notices-1: a mail of each kind arrives; the notice carries its weight, its picture, its acts
    s = j.step("notices-1", "IP-notices-1 notices by weight, the emblem or the app icon, Copy for a code")
    fresh(s)
    arrive(s, "vip")
    s.expect("vip-posts-one-notice", G(lambda: len(rows(s, "recorded", some))), 1)
    s.expect("vip-sender-and-subject", G(lambda: (notice(s)["sender"], notice(s)["subtitle"])), (VIP["sender"], VIP["subject"]))
    s.expect("vip-body-is-the-mails-own-text", G(lambda: notice(s)["body"]), mail_body(VIP))
    s.expect("vip-is-time-sensitive", G(lambda: (notice(s)["weight"], notice(s)["level"])), (KINDS["vip"][1], KINDS["vip"][2]))
    s.expect("vip-acts-reply-done-snooze", G(lambda: notice(s)["actions"]), MAIL_ACTS)
    s.expect("vip-picture-is-the-account-emblem", G(lambda: (notice(s)["image"], notice(s).get("image_account"))), ("account-emblem", VIP["account"]))

    def picture_attached():
        tries = rows(s, "picture", some)
        mine = [p for p in tries if p.get("id") == KINDS["vip"][0]]
        if not mine:
            raise Unreadable("NOT JUDGED: the app did not try to attach the emblem picture to the VIP notice (no iphone-notices.picture row; %d tries on other mail), "
                             "so the %s capability was not exercised; the act runs only where the emblem can be drawn (an iOS build with the account's mark)" % (len(tries), CAPABILITY))
        p = mine[0]
        return (p.get("result"), p.get("error", ""))
    s.expect("emblem-picture-attached-by-the-app", G(picture_attached), ("attached", ""))

    fresh(s)
    s.click("%s.stage.icon.app-icon" % R)
    arrive(s, "vip")
    s.expect("app-icon-setting-draws-the-app-icon", G(lambda: (notice(s)["image"], notice(s).get("image_account"))), ("app-icon", None))
    s.expect("app-icon-setting-keeps-the-weight", G(lambda: notice(s)["level"]), KINDS["vip"][2])

    fresh(s)
    arrive(s, "promotions")
    arrive(s, "primary")                    # the fence: the router decides in order, so once Primary is recorded the promotion has been decided
    s.expect("promotion-records-no-notice", G(lambda: (rows(s, "recorded", some), [r["kind"] for r in rows(s, "recorded")])[1]), ["primary"])
    s.expect("primary-is-a-quiet-banner", G(lambda: (notice(s)["weight"], notice(s)["level"])), (KINDS["primary"][1], KINDS["primary"][2]))

    fresh(s)
    arrive(s, "updates")
    s.expect("updates-are-badge-only", G(lambda: (notice(s)["weight"], notice(s)["level"])), (KINDS["updates"][1], KINDS["updates"][2]))

    fresh(s)
    arrive(s, "sign_in_codes")
    s.expect("code-notice-carries-copy", G(lambda: notice(s)["actions"]), CODE_ACTS)
    s.expect("code-notice-shows-the-code", G(lambda: (notice(s)["subtitle"], notice(s)["body"])), ("", CODE_SHOWN))
    s.expect("code-notice-breaks-through", G(lambda: notice(s)["level"]), KINDS["sign_in_codes"][2])
    s.click("%s.recorded.0.action.copy" % R)
    s.expect("copy-puts-the-code-on-the-pasteboard", G(lambda: [r["code"] for r in rows(s, "copied", some)]), [CODE])

    fresh(s)
    arrive(s, "vip")
    settle("recorded", some)
    s.click("%s.recorded.0.action.done" % R)
    s.expect("done-archives-the-mail-in-the-core", G(lambda: wait_for(lambda: s.ctl.core("message/%s/archived" % VIP["id"]), lambda v: v is True)), True)
    s.expect("done-removes-the-notice", G(lambda: len(rows(s, "recorded", lambda v: len(v) == 0))), 0)
    fresh(s)
    arrive(s, "vip")
    settle("recorded", some)
    s.click("%s.recorded.0.action.snooze" % R)
    s.expect("snooze-snoozes-the-mail-in-the-core", G(lambda: wait_for(lambda: s.ctl.core("message/%s/snoozed" % VIP["id"]), lambda v: v is True)), True)

    # --- IP-notices-2: Reply from the notice, with typed words
    s = j.step("notices-2", "IP-notices-2 reply from the notice (screen 68)")
    fresh(s)
    arrive(s, "vip")
    settle("recorded", some)
    s.click("%s.recorded.0.action.reply" % R)
    settle("reply", some)
    s.type(REPLY_WORDS)
    s.expect("reply-field-holds-the-typed-words", G(lambda: [r["text"] for r in rows(s, "reply", lambda v: bool(v) and v[0]["text"] == REPLY_WORDS)]), [REPLY_WORDS])
    s.click("%s.reply.send" % R)
    out = lambda: rows(s, "outbox", some)
    s.expect("reply-writes-one-outbox-entry", G(lambda: len(out())), 1)
    s.expect("entry-is-from-the-mail-s-own-account", G(lambda: (out()[0]["from_account"], out()[0]["from_address"])), (VIP["account"], ACCOUNT[VIP["account"]]["address"]))
    s.expect("entry-carries-the-typed-words", G(lambda: out()[0]["body"]), REPLY_WORDS)
    s.expect("entry-is-cancellable-in-the-undo-window", G(lambda: out()[0]["state"]), "undoable")
    s.click("%s.outbox.0.cancel" % R)
    # the outbox lists live entries only (FixtureCore.outbox(): sent and cancelled leave it), so a cancelled entry is read twice: gone from the list, and
    # "cancelled" in the engine's own entry (state path outbox_entry/<i>/state, the first entry after a reset)
    s.expect("cancel-ends-the-entry", G(lambda: wait_for(lambda: (len(rows(s, "outbox")), s.ctl.core("outbox_entry/0/state")), lambda v: v[0] == 0)), (0, "cancelled"))

    # --- IP-notices-5: the preview page draws the notice views of the drawings; the rows hold the words each view draws
    s = j.step("notices-5", "IP-notices-5 the preview page: screens 66, 66 b, 67, 68 drawn by the app")
    s.click("%s.open" % PREVIEW)

    def scene(word, want_n):
        s.click("%s.scene.%s" % (PREVIEW, word))
        return wait_for(lambda: s.ctl.rows(PREVIEW), lambda v: len(v) >= want_n and all(r.get("scene") == word for r in v))

    def facts(rs, *keys):
        return [tuple(r.get(k) for k in keys) for r in rs]

    # drawing 66: only the VIP notice is opened, with Reply, Done, Snooze under it; the second notice is drawn closed (no acts); drawing 67 draws no acts on its notice either
    lock = lambda image, account: [("notice", VIP["sender"], VIP["subject"], mail_body(VIP), image, account(VIP), MAIL_ACTS),
                                   ("notice", SOPHIE["sender"], SOPHIE["subject"], mail_body(SOPHIE), image, account(SOPHIE), [])]
    s.expect("preview-emblem-scene-words", G(lambda: facts(scene("lock-emblem", 2), "kind", "title", "subtitle", "body", "image", "image_account", "acts")),
             lock("account-emblem", lambda m: m["account"]))
    s.expect("preview-app-icon-scene-draws-the-app-icon", G(lambda: facts(scene("lock-app-icon", 2), "kind", "title", "subtitle", "body", "image", "image_account", "acts")),
             lock("app-icon", lambda m: None))
    s.expect("preview-weights-scene-words", G(lambda: facts(scene("weights", 3), "kind", "title", "subtitle", "body", "acts")),
             [("notice", SOPHIE["sender"], SOPHIE["subject"], mail_body(SOPHIE), []), ("group", UPDATES_SHOWN, None, UPDATES_NOTE, []), ("code", CODE_MAIL["sender"], "", CODE_SHOWN, CODE_ACTS)])
    s.expect("preview-weights-scene-draws-no-mail-acts", G(lambda: [a for (a,) in facts(scene("weights", 3), "acts") if set(a) & set(MAIL_ACTS)]), [])
    s.expect("preview-code-card-carries-copy", G(lambda: facts(scene("weights", 3), "acts")[2]), (CODE_ACTS,))
    s.expect("preview-reply-scene-words", G(lambda: facts(scene("reply", 2), "kind", "title", "acts", "typed")),
             [("notice", VIP["sender"], [DONE, "Snooze", OPEN_ACT], None), ("reply-field", VIP["sender"], [], REPLY_WORDS)])
    s.expect("preview-notice-shows-the-mails-own-text", G(lambda: [facts(scene(w, 1), "body")[0][0] for w in ("lock-emblem", "reply")]), [mail_body(VIP), mail_body(VIP)])
    s.expect("preview-emblem-notice-carries-the-app-badge", G(lambda: (facts(scene("lock-emblem", 2), "app_badge"), facts(scene("lock-app-icon", 2), "app_badge"))),
             ([(True,), (True,)], [(False,), (False,)]))
    s.expect("preview-closed-notice-shows-no-body", G(lambda: facts(scene("lock-emblem", 2), "body_shown")), [(True,), (False,)])
    s.click("%s.back" % PREVIEW)
    s.expect("preview-back-leaves-the-page", G(lambda: len(wait_for(lambda: s.ctl.rows(PREVIEW), lambda v: len(v) == 0))), 0)

    # --- the sources (no app needed)
    s = j.step("notices-4", "the sources: one set of ids, one navigation stack, no text or colour of its own")
    s.expect("ids-agree-between-app-and-extension", lambda: ids_pair("notices-4/ids-agree-between-app-and-extension")[1], ids_pair(None)[0])
    s.expect("weight-words-agree", lambda: weight_words("notices-4/weight-words-agree")[1], weight_words(None)[0])
    s.expect("push-and-app-notice-agree", lambda: notice_parts("notices-4/push-and-app-notice-agree")[1], notice_parts(None)[0])
    s.expect("one-emblem-drawer", lambda: count(r"EmblemMark\(", "notices-4/one-emblem-drawer"), 1)
    s.expect("done-act-takes-the-macs-word", lambda: count(r'Words\.text\("Mark done"\)', "notices-4/done-act-takes-the-macs-word"), 1)
    s.expect("test-door-only-in-a-test-copy", lambda: test_door("notices-4/test-door-only-in-a-test-copy"), (True, True, True, 1))
    s.expect("extension-plist-has-the-install-keys", lambda: plist_keys_missing("notices-4/extension-plist-has-the-install-keys"), [])
    s.expect("act-words-stay-on-one-line", lambda: count(r"\.lineLimit\(1\)\.fixedSize\(horizontal: true", "notices-4/act-words-stay-on-one-line"), 1)
    s.expect("reply-field-is-a-capsule-with-a-rim", lambda: (count(r"\.background\(WhooshPalette\.panel, in: Capsule\(\)\)", "notices-4/reply-field-is-a-capsule-with-a-rim"),
                                                           count(r"\.overlay\(Capsule\(\)\.strokeBorder", "notices-4/reply-field-is-a-capsule-with-a-rim")), (1, 1))
    s.expect("no-navigation-stack", lambda: count(r"NavigationStack\(", "notices-4/no-navigation-stack"), 0)
    s.expect("no-literal-text", lambda: count(r'\bText\(\s*"', "notices-4/no-literal-text"), 0)
    s.expect("no-colour-typed-by-hand", lambda: count(r"\bColor\(|UIColor\(|NSColor\(|#[0-9A-Fa-f]{6}\b", "notices-4/no-colour-typed-by-hand"), 0)
    s.expect("no-file-test-for-the-capability", lambda: count(r"mobileprovision", "notices-4/no-file-test-for-the-capability"), 0)


# MUTANTS: per check, the mutation of the app that must turn it red. The self-test below builds each one on the stand-in phone.
# notices-3/badge-counts-mail-to-answer | the badge counts unread instead of mail to answer
# notices-3/badge-counts-unread-when-set | the setting is ignored: the badge always counts mail to answer
# notices-1/vip-posts-one-notice | a VIP mail posts two notices (or none)
# notices-1/vip-body-is-the-mails-own-text | the notice body is the subject again, not the mail's own words
# notices-1/vip-sender-and-subject | the notice shows the neighbour mail's sender
# notices-1/vip-is-time-sensitive | a VIP notice is an ordinary banner
# notices-1/vip-acts-reply-done-snooze | the notice lacks Snooze
# notices-1/vip-picture-is-the-account-emblem | the notice carries the first account's emblem
# notices-1/emblem-picture-attached-by-the-app | the app's own updating(from:) throws, so the notice has no picture
# notices-1/app-icon-setting-draws-the-app-icon | the setting App icon still draws the emblem
# notices-1/app-icon-setting-keeps-the-weight | choosing the app icon turns the notice quiet
# notices-1/promotion-records-no-notice | promotions notify
# notices-1/primary-is-a-quiet-banner | a Primary mail breaks through
# notices-1/updates-are-badge-only | an update posts a banner
# notices-1/code-notice-carries-copy | a sign-in code notice carries the mail's acts, not Copy
# notices-1/code-notice-shows-the-code | the code notice shows the subject, not the code
# notices-1/code-notice-breaks-through | a sign-in code is a quiet banner
# notices-1/copy-puts-the-code-on-the-pasteboard | Copy copies nothing
# notices-1/done-archives-the-mail-in-the-core | Done leaves the mail unarchived
# notices-1/done-removes-the-notice | Done leaves the notice up
# notices-1/snooze-snoozes-the-mail-in-the-core | Snooze leaves the mail unsnoozed
# notices-2/reply-field-holds-the-typed-words | Reply opens no field, or the typed words go nowhere
# notices-2/reply-writes-one-outbox-entry | the reply writes no entry
# notices-2/entry-is-from-the-mail-s-own-account | the reply is sent from the first account
# notices-2/entry-carries-the-typed-words | the entry carries other words
# notices-2/entry-is-cancellable-in-the-undo-window | the entry is sent at once, with no undo window
# notices-2/cancel-ends-the-entry | Cancel leaves the entry waiting
# notices-5/preview-emblem-scene-words | the Lock Screen picture drops Snooze from the acts
# notices-5/preview-app-icon-scene-draws-the-app-icon | the App icon picture still draws the emblems
# notices-5/preview-weights-scene-words | the group row loses its count
# notices-5/preview-weights-scene-draws-no-mail-acts | the quiet banner of picture 67 is drawn with Reply, Done, Snooze under it
# notices-5/preview-emblem-notice-carries-the-app-badge | the emblem notice is drawn without the app icon at its corner
# notices-5/preview-closed-notice-shows-no-body | the closed notice of the stack is drawn with its body lines
# notices-5/preview-notice-shows-the-mails-own-text | the preview's body line is the subject, not the mail's own words
# notices-5/preview-code-card-carries-copy | the code card has no Copy
# notices-5/preview-reply-scene-words | the reply field shows no typed words
# notices-5/preview-back-leaves-the-page | the page still answers after Back
# notices-4/push-and-app-notice-agree | a pushed notice puts the subject in the body where the app's notice puts the mail's own words
# notices-4/test-door-only-in-a-test-copy | the permission door asks without the test-copy guard
# notices-4/extension-plist-has-the-install-keys | the extension plist has no CFBundleName, which the simulator refuses to install
# notices-4/act-words-stay-on-one-line | the act key lets its word wrap on two lines
# notices-4/reply-field-is-a-capsule-with-a-rim | the typed line has no capsule ground and rim
# notices-4/one-emblem-drawer | the preview draws an emblem of its own beside the notice's
# notices-4/done-act-takes-the-macs-word | the notice says Done where the Mac and the phone's keys say Mark done
# notices-4/ids-agree-between-app-and-extension | the extension names an act with another word than the app
# notices-4/weight-words-agree | the extension's weight word is not one of the app's
# notices-4/no-navigation-stack | the part opens a NavigationStack
# notices-4/no-literal-text | the part draws a text of its own
# notices-4/no-colour-typed-by-hand | the part types a colour
# notices-4/no-file-test-for-the-capability | the part tests for a provisioning profile file again


# ------------------------------------------------------------------ the self-test: a stand-in socket that serves the notices as the design says
# Written from the design (screens 55, 66 to 68, 74), the fixture and docs/IPHONE-JOURNEYS.md P6, never from the app's reply. One mutant per declared case.
class NoControl(Unreadable):
    """A click on a control the model does not have: the real socket answers ok:false."""


class NoticesModel:
    def __init__(self, mut=(), welcome=False, tried=True, lag=0):
        self.mut = set(mut)
        self.welcome, self.tried, self.lag = welcome, tried, lag
        self.reset()
        self.reads = 0

    def has(self, label):
        return label in self.mut

    def reset(self):
        self.preview, self.scene, self.notices, self.pictures, self.badge, self.copied, self.reply_open, self.reply_text = False, None, [], [], None, None, None, ""
        self.icon, self.basis, self.outbox, self.archived, self.snoozed = "account-emblem", "needs-reply", [], set(), set()

    # -- the socket's verbs
    def send(self, verb, *args):
        if verb == "fixture" and args and args[0] == "reset":
            self.reset()
            return {}
        raise Unreadable("%s %s: not modelled" % (verb, args))

    def key(self, chord):
        raise Unreadable("key %s: not modelled" % chord)

    def type(self, text):
        if self.reply_open is not None:
            self.reply_text += "" if self.has("notices-2/reply-field-holds-the-typed-words") else text
            return
        if self.welcome:
            return
        raise Unreadable("type %s: no field" % text)

    def close(self):
        pass

    def uistate(self):
        return {"surface": "iphone-welcome-accounts" if self.welcome else "iphone-inbox"}

    def core(self, path):
        parts = path.split("/")
        if parts[0] == "message" and parts[2] == "archived":
            return parts[1] in self.archived
        if parts[0] == "message" and parts[2] == "snoozed":
            return parts[1] in self.snoozed
        if parts[0] == "outbox_entry" and len(parts) == 3 and parts[2] == "state" and int(parts[1]) < len(self.outbox):
            return self.outbox[int(parts[1])]["state"]
        raise Unreadable("core %s: not modelled" % path)

    def _lagged(self, rows):
        """A word that follows its tap by `lag` reads: the first reads see nothing yet."""
        self.reads += 1
        return [] if self.reads <= self.lag else rows

    def rows(self, ax):
        region = ax[len(R) + 1:]
        if region == "recorded":
            return self._lagged([dict(n, ax="%s.recorded.%d" % (R, i)) for i, n in enumerate(self.notices)])
        if region == "badge":
            return [] if self.badge is None else [{"ax": ax, "count": self.badge, "basis": self.basis}]
        if region == "preview":
            return [dict(r, ax="%s.item.%d" % (PREVIEW, i)) for i, r in enumerate(self._preview())] if self.preview else []
        if region == "picture":
            return [dict(p, ax="%s.picture.%d" % (R, i)) for i, p in enumerate(self.pictures)]
        if region == "copied":
            return [] if self.copied is None else [{"ax": ax, "code": self.copied}]
        if region == "reply":
            return [] if self.reply_open is None else [{"ax": ax, "notice": self.reply_open, "text": self.reply_text}]
        if region == "outbox":
            live = [e for e in self.outbox if e["state"] not in ("sent", "cancelled")]     # the real list: sent and cancelled entries leave it
            return [dict(e, ax="%s.outbox.%d" % (R, i)) for i, e in enumerate(live)]
        raise Unreadable("rows %s: not modelled" % ax)

    def _preview(self):
        """The words each view of the page draws, as the drawings set them (screens 66, 66 b, 67, 68)."""
        sc = self.scene
        image, acct = ("app-icon", lambda m: None) if sc == "lock-app-icon" else ("account-emblem", lambda m: m["account"])
        if sc == "lock-app-icon" and self.has("notices-5/preview-app-icon-scene-draws-the-app-icon"):
            image, acct = "account-emblem", lambda m: m["account"]

        def body_of(m):
            return m["subject"] if self.has("notices-5/preview-notice-shows-the-mails-own-text") else mail_body(m)

        def card(m, acts, kind="notice", body=None):
            r = {"scene": sc, "kind": kind, "title": m["sender"], "subtitle": "" if kind == "code" else m["subject"], "body": body or body_of(m),
                 "image": image, "level": "time-sensitive", "acts": acts, "time": "now",
                 "app_badge": image != "app-icon" and not self.has("notices-5/preview-emblem-notice-carries-the-app-badge"),
                 "body_shown": (kind != "notice" or bool(acts) or sc == "reply") or self.has("notices-5/preview-closed-notice-shows-no-body")}
            if acct(m):
                r["image_account"] = acct(m)
            return r
        acts = list(MAIL_ACTS)
        if sc in ("lock-emblem", "lock-app-icon"):
            if self.has("notices-5/preview-emblem-scene-words"):
                acts = ["Reply", DONE]
            return [card(VIP, acts), card(SOPHIE, [])]
        if sc == "weights":
            code_acts = [] if self.has("notices-5/preview-code-card-carries-copy") else list(CODE_ACTS)
            shown = "updates" if self.has("notices-5/preview-weights-scene-words") else UPDATES_SHOWN
            return [card(SOPHIE, list(MAIL_ACTS) if self.has("notices-5/preview-weights-scene-draws-no-mail-acts") else []), {"scene": sc, "kind": "group", "title": shown, "body": UPDATES_NOTE, "acts": [], "time": "now"},
                    card(CODE_MAIL, code_acts, "code", CODE_SHOWN)]
        typed = "" if self.has("notices-5/preview-reply-scene-words") else REPLY_WORDS
        return [card(VIP, [DONE, "Snooze", OPEN_ACT]), {"scene": sc, "kind": "reply-field", "title": VIP["sender"], "subtitle": VIP["subject"], "body": body_of(VIP),
                                                          "image": image, "acts": [], "typed": typed, "time": "now"}]

    # -- the doors
    def _arrive(self, kind):
        self.reads = 0
        mail_id, weight, level = KINDS[kind]
        m = MSG[mail_id]
        if kind == "promotions" and not self.has("notices-1/promotion-records-no-notice"):
            return
        if kind == "promotions":
            weight, level = "quiet-banner", "active"
        if kind == "vip" and self.has("notices-1/vip-is-time-sensitive"):
            weight, level = "quiet-banner", "active"
        if kind == "primary" and self.has("notices-1/primary-is-a-quiet-banner"):
            weight, level = "breaks-through", "time-sensitive"
        if kind == "updates" and self.has("notices-1/updates-are-badge-only"):
            weight, level = "quiet-banner", "active"
        if kind == "sign_in_codes" and self.has("notices-1/code-notice-breaks-through"):
            weight, level = "quiet-banner", "active"
        if kind == "vip" and self.icon == "app-icon" and self.has("notices-1/app-icon-setting-keeps-the-weight"):
            weight, level = "quiet-banner", "active"
        sender, subject = m["sender"], m["subject"]
        if kind == "vip" and self.has("notices-1/vip-sender-and-subject"):
            sender = MSG[KINDS["primary"][0]]["sender"]
        acts, image, image_account = list(MAIL_ACTS), "account-emblem", m["account"]
        if self.icon == "app-icon" and not self.has("notices-1/app-icon-setting-draws-the-app-icon"):
            image, image_account = "app-icon", None
        if kind == "vip" and self.has("notices-1/vip-picture-is-the-account-emblem"):
            image_account = "acc-01"
        if kind == "vip" and self.has("notices-1/vip-acts-reply-done-snooze"):
            acts = ["Reply", DONE]
        if kind == "sign_in_codes":
            acts = ["Copy"]
            subject = CODE_SHOWN
            if self.has("notices-1/code-notice-carries-copy"):
                acts = list(MAIL_ACTS)
            if self.has("notices-1/code-notice-shows-the-code"):
                subject = m["subject"]
        note = {"id": mail_id, "kind": kind, "sender": sender, "subtitle": "" if kind == "sign_in_codes" else subject,
                "body": subject if kind == "sign_in_codes" else (m["subject"] if self.has("notices-1/vip-body-is-the-mails-own-text") else mail_body(m)), "account": ACCOUNT[m["account"]]["name"], "account_id": m["account"],
                "weight": weight, "level": level, "actions": acts, "action_ids": [a.lower() for a in acts], "image": image,
                "copy": CODE if kind == "sign_in_codes" else "", "sound": False}
        if image_account:
            note["image_account"] = image_account
        if image == "account-emblem" and self.tried:      # the app's own updating(from:), built and dropped; it throws when the build lacks the capability
            if self.has("notices-1/emblem-picture-attached-by-the-app"):
                self.pictures.append({"id": mail_id, "capability": CAPABILITY, "result": "refused", "error_domain": "UNErrorDomain", "error_code": 1,
                                      "error": "The operation couldn't be completed. (UNErrorDomain error 1.)"})
            else:
                self.pictures.append({"id": mail_id, "capability": CAPABILITY, "result": "attached"})
        self.notices.append(note)
        if kind == "vip" and self.has("notices-1/vip-posts-one-notice"):
            self.notices.append(dict(note))
        self.badge = WAITING if self.basis == "needs-reply" else UNREAD

    def _act(self, index, act):
        if index >= len(self.notices):
            raise NoControl("no notice %d" % index)
        n = self.notices[index]
        if act == "copy":
            self.copied = None if self.has("notices-1/copy-puts-the-code-on-the-pasteboard") else CODE
        elif act in ("done", "snooze"):
            wrong = "notices-1/done-archives-the-mail-in-the-core" if act == "done" else "notices-1/snooze-snoozes-the-mail-in-the-core"
            if not self.has(wrong):
                (self.archived if act == "done" else self.snoozed).add(n["id"])
            if not (act == "done" and self.has("notices-1/done-removes-the-notice")):
                del self.notices[index]
        elif act == "reply":
            self.reply_open, self.reply_text = index, ""
        else:
            raise NoControl("no act %s" % act)

    def click(self, ax):
        if self.welcome:
            if ax.startswith("iphone-welcome."):
                return
            raise NoControl("the welcome is up")
        r = ax[len(R) + 1:]
        if r.startswith("stage.arrive."):
            kind = r.rsplit(".", 1)[1]
            if kind not in KINDS:
                raise NoControl("no control %s" % ax)
            return self._arrive(kind)
        if r == "preview.open":
            self.preview, self.scene = True, "lock-emblem"
            return
        if r.startswith("preview.scene."):
            self.scene = r.rsplit(".", 1)[1]
            return
        if r == "preview.back":
            if not self.has("notices-5/preview-back-leaves-the-page"):
                self.preview = False
            return
        if r.startswith("stage.icon."):
            self.icon = r.rsplit(".", 1)[1]
            return
        if r.startswith("stage.badge.") and r != "stage.badge.refresh":
            if not self.has("notices-3/badge-counts-unread-when-set"):
                self.basis = r.rsplit(".", 1)[1]
            return
        if r == "stage.badge.refresh":
            unread = self.basis == "unread" and not self.has("notices-3/badge-counts-unread-when-set")
            if self.has("notices-3/badge-counts-mail-to-answer"):
                unread = True
            self.badge = UNREAD if unread else WAITING
            return
        m = re.match(r"recorded\.(\d+)\.action\.(\w+)$", r)
        if m:
            return self._act(int(m.group(1)), m.group(2))
        if r == "reply.send":
            if self.reply_open is None:
                raise NoControl("no reply field")
            if not self.has("notices-2/reply-writes-one-outbox-entry"):
                n = self.notices[self.reply_open]
                account = "acc-01" if self.has("notices-2/entry-is-from-the-mail-s-own-account") else n["account_id"]
                state = "sent" if self.has("notices-2/entry-is-cancellable-in-the-undo-window") else "undoable"
                body = "other words" if self.has("notices-2/entry-carries-the-typed-words") else self.reply_text
                self.outbox.append({"id": "outbox-1", "from_account": account, "from_address": ACCOUNT[account]["address"], "thread": "", "body": body, "state": state})
            self.reply_open = None
            return
        m = re.match(r"outbox\.(\d+)\.cancel$", r)
        if m:
            if int(m.group(1)) >= len(self.outbox):
                raise NoControl("no outbox entry %s" % m.group(1))
            if not self.has("notices-2/cancel-ends-the-entry"):
                self.outbox[int(m.group(1))]["state"] = "cancelled"
            return
        raise NoControl("no control %s" % ax)


def model_run(mutants=(), **kw):
    """The check on the stand-in: (labels failed, labels not judged, labels run, checks). Each mutant of a SOURCE case is applied to the file text."""
    _MUT.clear()
    _MUT.update(m for m in mutants if m in SOURCE_EDITS)
    try:
        j = Journey(ID, NoticesModel(mutants, **kw))
        drive(j)
    finally:
        _MUT.clear()
    cs = j.checks()
    return {c.label for c in cs if c.state == "fail"}, {c.label for c in cs if c.state == "unjudged"}, {c.label for c in cs}, cs


def extras(path):
    """Cases beside the mutants: the welcome up, a lagging word, a word that never comes, the capability a build lacks. Returns the number that are wrong."""
    global CEILING_S
    keep, wrong = CEILING_S, 0
    try:
        CEILING_S = 0.0
        f, u, run, cs = model_run((), welcome=True)
        live = {c.label for c in cs if c.state != "unjudged"}
        ok = (not f and live == {c.label for c in cs if c.label.startswith("notices-4/")}
              and all(("remedy" in c.detail and "welcome" in c.detail) for c in cs if c.state == "unjudged"))
        print("extra welcome up: %d cases not judged with the remedy, %d failed, the %d source cases judged -> %s" % (len(u), len(f), len(live), "ok" if ok else "BAD"))
        wrong += 0 if ok else 1
        f, u, run, cs = model_run((), tried=False)
        cap = [c for c in cs if c.label == "notices-1/emblem-picture-attached-by-the-app"][0]
        ok = (not f and cap.state == "unjudged" and CAPABILITY in cap.detail and "did not try" in cap.detail and "unsigned" not in cap.detail
              and u == {cap.label})
        print("extra act never tried: the emblem-picture case is %s, saying it was not tried and naming %r, %d failed -> %s" % (cap.state, CAPABILITY, len(f), "ok" if ok else "BAD"))
        wrong += 0 if ok else 1
        f, u, run, cs = model_run(("notices-1/emblem-picture-attached-by-the-app",))
        cap = [c for c in cs if c.label == "notices-1/emblem-picture-attached-by-the-app"][0]
        ok = f == {cap.label} and not u and "UNErrorDomain" in cap.detail
        print("extra act threw: the case FAILS (%d failed, %d not judged) carrying the app's own words -> %s" % (len(f), len(u), "ok" if ok else "BAD"))
        wrong += 0 if ok else 1
        CEILING_S = 2.0
        t0 = time.time()
        f, u, run, cs = model_run((), lag=4)
        ok = not f and not u
        print("extra lagging word (4 reads late): %d failed, %d not judged, %.1f s -> %s" % (len(f), len(u), time.time() - t0, "ok" if ok else "BAD"))
        wrong += 0 if ok else 1
        CEILING_S = 0.4
        f, u, run, cs = model_run((), lag=10 ** 6)
        ok = bool(f | u)
        print("extra a word that never comes: %d failed, %d not judged (the wait ends at its ceiling) -> %s" % (len(f), len(u), "ok" if ok else "BAD"))
        wrong += 0 if ok else 1
    finally:
        CEILING_S = keep
    return wrong


def selftest_run(path):
    """The clean model green on every case; every declared mutant red on its own case. Prints the clean cases, the table and the totals line."""
    global CEILING_S
    CEILING_S = 0.0
    labels = declared_mutants(path)
    base_f, base_u, base_run, base_cs = model_run(())
    rows, missed = [], []
    for label in labels:
        f, _, _, _ = model_run((label,))
        rows.append((label, label in f))
        if label not in f:
            missed.append(label)
    stray = sorted(base_run - set(labels))
    print_model_cases(base_cs)
    print("clean model: failed=%s unjudged=%s; labels without a mutant=%s" % (sorted(base_f), sorted(base_u), stray))
    print("| check | mutant (declared) | seen red |")
    print("|---|---|---|")
    for label, red in rows:
        print("| %s | the model carries this mutant | %s |" % (label, "RED on this case" if red else "NOT RED"))
    bad_extras = extras(path)
    bad = len(base_f) + len(base_u) + len(missed) + len(stray) + bad_extras
    print("%d mutants, %d not seen red; %d clean failures, %d clean not judged, %d cases without a mutant, %d extra cases wrong" % (
        len(rows), len(missed), len(base_f), len(base_u), len(stray), bad_extras))
    return 0 if bad == 0 else 1


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest_run(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    rows = [l[1:].strip().split(" | ", 1) for l in open(path, encoding="utf-8") if l.startswith("# notices-") and " | " in l]
    print_cases(r)
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| check | mutant |")
    print("|---|---|")
    for k, v in rows:
        print("| %s | %s |" % (k, v))
    for line in r["fail_list"]:
        sys.stderr.write("FAIL %s\n" % line)
    for line in r["no_mutant"]:
        sys.stderr.write("NO MUTANT %s\n" % line)
    for line in r["stray_mutant"]:
        sys.stderr.write("STRAY MUTANT %s\n" % line)
    if r["unjudged"] and r["notes"]:
        sys.stderr.write("%s\n" % r["notes"][0])
    sys.stderr.write("%s: %s\n" % (r["verdict"], r["evidence"]))
    print("%d checks, %d failed, %d not judged" % (r["checks"], r["failed"], r["unjudged"]))
    ok = r["failed"] == 0 and r["unjudged"] == 0 and r["checks"] > 0 and not r["no_mutant"] and not r["stray_mutant"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
