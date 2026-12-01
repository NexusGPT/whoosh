"""IP-root-3 (docs/TEST-PLAN.md, risk RI-14): every route of the registry opens its screen. Two halves. The SOURCE half reads the
registrations (Sources/Features/*/*Registration.swift, Sources/App/PhoneRegistry.swift, Sources/App/PhoneRoutes.swift) and needs no app:
each built-in surface registered once, no surface twice, each id in the grammar, each folder's registration called once. The DRIVEN half
walks each screen's door from a `fixture reset` on the running phone app and reads `uistate`: the surface is the screen's own, and the
root's mark for a surface no part drew (`iphone-root.unregistered.<surface>`) is absent."""
import glob
import os
import re

import firststart
import links
import onestack
import partreset

LINK_HOSTS = []   # the hosts the last source_cases read (links.registered): the driven half opens each
RESET_LIST = []   # R10's printed list (partreset.source_cases): part | hook or not | state objects | screens

ADD = re.compile(r'PhoneRegistry\.addScreen\(surface:\s*"([^"]*)",\s*overlay:\s*(nil|"[^"]*"),\s*door:\s*\[([^\]]*)\]')
SURFACE = re.compile(r"^iphone-[a-z0-9]+(-[a-z0-9]+)*$")
DOOR = re.compile(r"^iphone-[a-z0-9]+(-[a-z0-9]+)*(\.[A-Za-z0-9-]+)+$")


def read(path):
    with open(path, encoding="utf-8") as h:
        return h.read()


def registrations(root):
    """[(folder, surface, overlay or None, [door ids])] from every registration file, and the registration files by folder."""
    files = sorted(glob.glob(os.path.join(root, "Sources", "Features", "*", "*Registration.swift")))
    screens, folders = [], {}
    for f in sorted(glob.glob(os.path.join(root, "Sources", "App", "*Registration.swift"))):   # the root's own (round 5: links from outside)
        folders[os.path.basename(f)[:-len("Registration.swift")]] = f
    for f in files:
        folder = os.path.basename(os.path.dirname(f))
        if os.path.basename(f) == folder + "Registration.swift":
            folders[folder] = f
        for m in ADD.finditer(read(f)):
            overlay = None if m.group(2) == "nil" else m.group(2).strip('"')
            doors = [d.strip().strip('"') for d in m.group(3).split(",") if d.strip()]
            screens.append((folder, m.group(1), overlay, doors))
    return screens, folders


def built_in(root):
    t = read(os.path.join(root, "Sources", "App", "PhoneRoutes.swift"))
    m = re.search(r"builtInSurfaces:\s*Set<String>\s*=\s*\[([^\]]*)\]", t)
    return [s.strip().strip('"') for s in m.group(1).split(",")] if m else []


def called(root):
    t = read(os.path.join(root, "Sources", "App", "PhoneRegistry.swift"))
    return re.findall(r"^\s*(\w+)Registration\.register\(\)", t, re.M)


def source_cases(root):
    """[(case id, verdict, detail)] of the source half."""
    screens, folders = registrations(root)
    surfaces = [s[1] for s in screens]
    out = []
    builtins = built_in(root)
    miss = [b for b in builtins if surfaces.count(b) != 1]
    out.append(("R1", "FAIL" if (miss or not builtins) else "PASS",
                "built-in surfaces registered once: %s" % (", ".join(builtins) if not miss else "missing or twice: " + ", ".join(miss))))
    twice = sorted({s for s in surfaces if surfaces.count(s) > 1})
    out.append(("R2", "FAIL" if twice else "PASS", "no surface registered twice" if not twice else "twice: " + ", ".join(twice)))
    bad = ["surface %r of %s" % (s, f) for f, s, o, d in screens if not SURFACE.match(s)]
    bad += ["overlay %r of %s (%s): an overlay word is iphone-<surface>" % (o, s, f) for f, s, o, d in screens if o is not None and not SURFACE.match(o)]
    bad += ["%s door %r" % (s, x) for f, s, o, d in screens for x in (d or ["<empty>"]) if not DOOR.match(x)]
    out.append(("R3", "FAIL" if bad else "PASS", "every surface and door id in the grammar" if not bad else "; ".join(bad)))
    calls = called(root)
    lost = sorted(set(folders) - set(calls))
    ghost = sorted(set(calls) - set(folders))
    double = sorted({c for c in calls if calls.count(c) > 1})
    ok = not (lost or ghost or double)
    out.append(("R4", "PASS" if ok else "FAIL", "each folder's registration called once (%d)" % len(calls) if ok else
                "not called: %s; no file: %s; called twice: %s" % (lost, ghost, double)))
    LINK_HOSTS[:] = links.registered(root)
    reset_rows, RESET_LIST[:] = partreset.source_cases(root)   # R10, root round 16l: every part holding screen state observes `fixture reset`
    return out + reset_rows + onestack.source_cases(root, screens) + links.source_cases(root) + firststart.source_cases(root), screens


def undriven(screens):
    """The ids of every driven case, for a run with no socket."""
    return ["D:" + s[1] for s in screens] + onestack.DRIVEN + ["D:link:" + h for h in LINK_HOSTS]


def driven_cases(ctl, screens):
    """[(case id, verdict, detail)]: one per registered screen, walked from a reset. With the welcome up at the start, every driven case
    is NOT JUDGED with the reason and the remedy (round 4: a run with the welcome up read a word no person can reach)."""
    welcome = onestack.welcome_up(ctl)
    if welcome:
        return [(cid, "NOT JUDGED", onestack.REMEDY % welcome) for cid in undriven(screens)]
    out = []
    for folder, surface, overlay, doors in screens:
        cid = "D:" + surface
        try:
            ctl.send("fixture", "reset")
            for d in doors:
                ctl.click(d)
            got = ctl.uistate().get("surface")   # Ctl.uistate() already returns the `state` object (journeys/lib/ctl.py)
        except Exception as e:  # noqa: BLE001 - a refusal is this case's NOT JUDGED, with its words
            out.append((cid, "NOT JUDGED", "%s: %s" % (" > ".join(doors), e)))
            continue
        drawn = True
        try:
            ctl.measure("iphone-root.unregistered." + surface)
        except Exception:  # noqa: BLE001 - the mark is absent: the part drew the screen
            drawn = False
        ok = got == surface and not drawn
        out.append((cid, "PASS" if ok else "FAIL", "%s -> surface %s%s" % (" > ".join(doors), got, ", the root's unregistered mark is drawn" if drawn else "")))
    return out + onestack.driven_cases(ctl) + links.driven_cases(ctl, LINK_HOSTS)
