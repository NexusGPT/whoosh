"""The runner's own cases for the app's links (lib/links.py, round 5): R7 red on a host registered twice and on a host outside the grammar,
and the driven link cases on the stand-in phone (lib/selfstack.FakePhone): green when it answers each link, red when one host is not handled."""
import contextlib
import io
import os
import shutil
import tempfile

import judge
import links
from selfstack import FakePhone


class LinkPhone(FakePhone):
    handles = ("message", "search", "share")   # the links this stand-in app answers (a mutant drops one)
    delivers = True                            # False: the system never hands the link to the app (round 9's question)

    def open_url(self, url):
        """A link opened on the stand-in, as `simctl openurl` opens it on the phone: the registered host decides the screen, and the app writes
        what it received as PhoneLinkLog does (a test copy)."""
        if not self.delivers:
            return
        host = url.split("://", 1)[1].split("/", 1)[0]
        if host in self.handles:
            self.screen = {"message": "thread", "search": "search", "share": "composer"}[host]
        d = os.path.join(links._home(), "links")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "received.log"), "a", encoding="utf-8") as h:
            h.write("%s registered=%s answered=%s\n" % (url, host in self.handles, host in self.handles))


@contextlib.contextmanager
def _home():
    home = tempfile.mkdtemp(prefix="iphone-run-links-")
    keep = os.environ.get("WHOOSH_IPHONE_SOCKET_DIR")
    os.environ["WHOOSH_IPHONE_SOCKET_DIR"] = home
    try:
        yield home
    finally:
        shutil.rmtree(home)
        if keep is None:
            os.environ.pop("WHOOSH_IPHONE_SOCKET_DIR", None)
        else:
            os.environ["WHOOSH_IPHONE_SOCKET_DIR"] = keep


def cases(c6):
    def s14_link_twice_is_red():
        v, d = c6(extra={"Sources/Features/InboxPhone/LinkRegistration.swift": 'PhoneRegistry.addLink(host: "search") { _ in C() }\n'})
        return ("PASS" if v == "FAIL" and "R7" in d else "FAIL"), "a host registered twice reads red: %s" % d

    def s15_link_outside_grammar_is_red():
        v, d = c6(extra={"Sources/Features/InboxPhone/LinkRegistration.swift": 'PhoneRegistry.addLink(host: "Share_Now") { _ in C() }\n'})
        return ("PASS" if v == "FAIL" and "R7" in d else "FAIL"), "a host outside the grammar reads red: %s" % d

    def s16_links_open_their_screens():
        with _home():
            phone = LinkPhone()
            rows = links.driven_cases(phone, ["message", "search", "share"], opener=phone.open_url)
        bad = [r for r in rows if r[1] != "PASS"]
        return ("PASS" if not bad else "FAIL"), "message, search, share each open their screen: %s" % (bad or [r[0] for r in rows])

    def s19_a_red_link_names_its_side():
        keep = links.onestack.WAIT_S
        links.onestack.WAIT_S = 0.3
        try:
            with _home():
                lost = LinkPhone()
                lost.delivers = False
                r1 = links.driven_cases(lost, ["search"], opener=lost.open_url)[0]
            with _home():
                deaf = LinkPhone()
                deaf.handles = ("message", "share")
                r2 = links.driven_cases(deaf, ["search"], opener=deaf.open_url)[0]
        finally:
            links.onestack.WAIT_S = keep
        ok = r1[1] == r2[1] == "FAIL" and "never received" in r1[2] and "registered=False" in r2[2]
        return ("PASS" if ok else "FAIL"), "a red link names its side (never received / received, not handled): %s | %s" % (r1[2][-70:], r2[2][-60:])

    def s20_overlay_outside_grammar_is_named():
        v, d = c6(extra={"Sources/Features/InboxPhone/LiveRegistration.swift":
                         'PhoneRegistry.addScreen(surface: "iphone-live-activity", overlay: "live-activity", door: ["iphone-live-activity.preview.open"]) { _ in L() }\n'})
        return ("PASS" if v == "FAIL" and "overlay 'live-activity'" in d else "FAIL"), "an overlay outside the grammar is named as an overlay: %s" % d[-140:]

    def s21_a_failing_selftest_leaves_its_whole_output():
        t = tempfile.mkdtemp(prefix="iphone-run-judge-")
        try:
            with open(os.path.join(t, "stayed.py"), "w", encoding="utf-8") as h:
                h.write("print('| m1 | the case A | NOT RED (red: none) |')\nprint('selftest: 1 problem(s)')\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                v = judge.seen_red(t, "stayed.py", 30)[0]
        finally:
            shutil.rmtree(t)
        ok = v == "FAIL" and "   | | m1 | the case A | NOT RED" in buf.getvalue()
        return ("PASS" if ok else "FAIL"), "a failing check's whole self-test output is in the log: %s" % ("the case line is there" if ok else repr(buf.getvalue()[-120:]))

    return [("S14", s14_link_twice_is_red), ("S15", s15_link_outside_grammar_is_red), ("S16", s16_links_open_their_screens),
            ("S19", s19_a_red_link_names_its_side), ("S20", s20_overlay_outside_grammar_is_named), ("S21", s21_a_failing_selftest_leaves_its_whole_output)]


_read = links.registered
MUTANTS = {"search-link-not-handled": ("S16", (LinkPhone, "handles", ("message", "share"))),
           "twice-not-seen": ("S14", (links, "registered", lambda root: sorted(set(_read(root))))),
           "side-not-named": ("S19", (links, "side", lambda url: "")),
           "output-not-kept": ("S21", (judge, "emit", lambda *a, **k: None))}
