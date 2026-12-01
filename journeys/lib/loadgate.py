"""The one machine-load rule of every speed and memory check (lead's decision, 2026-11-13; docs/CONSTANTS.md PERF_LOAD_MAX).

Below or at PERF_LOAD_MAX a timing is judged as always. ABOVE it the check still runs and measures:
  - a timing inside its budget is a PASS, and the line says the load it was measured at (a busier machine only makes timings worse,
    so the pass holds);
  - a timing over its budget is NOT JUDGED, with the number printed (the load may be the cause).
Memory and the app's own CPU (its CPU seconds over a window) do not depend on other processes' load: they are judged at any load and
never pass through `gate`. No budget changes here.
UNIT G1 (the lead's order of 27 Nov 2026): THE EXCUSE IS CHECKED. A timing over its budget is NOT JUDGED for the load only when the main
thread's own processor time of the measured act (`main_cpu`, the act's `main.cpu.*` phases summed: `main_cpu_ms`) is WITHIN the budget:
then the wait was the Mac's. When the main thread's own time alone is over the budget, the timing is judged (OVER, a FAIL) whatever the
load, and the line says both numbers. A caller that measures no main-thread time passes none and keeps the rule above. The load's figure
stays in the line as a fact.

    from lib.loadgate import load_limit, load_now, gate, under_load, note
"""
import os

if __name__ == "__main__":   # G1.4: the gate's own selftest is run as a file: `python3 journeys/lib/loadgate.py --selftest`
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.fixture import const


def load_limit():
    """PERF_LOAD_MAX from docs/CONSTANTS.md; env PERF_LOAD_MAX overrides. None when the ledger holds no number."""
    if os.environ.get("PERF_LOAD_MAX"):
        return float(os.environ["PERF_LOAD_MAX"])
    try:
        return float(const("PERF_LOAD_MAX"))
    except (KeyError, ValueError, TypeError):
        return None


def load_now():
    """The 1-minute load average, read at the call (a selftest may replace os.getloadavg)."""
    return os.getloadavg()[0]


def busy(load=None, limit="ledger"):
    """True when the machine load is above PERF_LOAD_MAX (no number in the ledger: never busy)."""
    lim = load_limit() if limit == "ledger" else limit
    ld = load_now() if load is None else load
    return lim is not None and ld > lim


def main_cpu_ms(phases):
    """G1: the main thread's own processor time of one act, from the probe's phases (`measure mac-main.interaction.phases`, InteractionProbe:
    `main.cpu.arrival.queue`, `main.cpu.dispatch`, `main.cpu.update`; -1 means not read): their sum, None when none was read."""
    if not isinstance(phases, dict):
        return None
    vals = [float(v) for k, v in phases.items() if str(k).startswith("main.cpu.") and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0]
    return sum(vals) if vals else None


def excused(budget, main_cpu, strict=True):
    """G1: may the load excuse a timing over `budget`? Not when the main thread's own time `main_cpu` is itself over the budget; a caller
    that measured no main-thread time (None) keeps the rule before G1 (the load excuses)."""
    if main_cpu is None:
        return True
    return main_cpu < budget if strict else main_cpu <= budget


def gate(over, load=None, limit="ledger", main_cpu=None, budget=None, strict=True):
    """The verdict of ONE timing: `over` is the check's own comparison (True over budget, False inside it, None not measured).
    Returns True (OVER), False (PASS) or None (NOT JUDGED): over budget above PERF_LOAD_MAX is NOT JUDGED, unless the main thread's own
    time `main_cpu` (ms, G1) is over `budget` too: then OVER; everything else unchanged."""
    if over is None:
        return None
    if over and busy(load, limit):
        m = main_cpu() if callable(main_cpu) else main_cpu
        if budget is not None and not excused(budget, m, strict):
            return True
        return None
    return over


def note(load=None, limit="ledger"):
    """The words a line adds when it was measured above PERF_LOAD_MAX ('' below it)."""
    lim = load_limit() if limit == "ledger" else limit
    ld = load_now() if load is None else load
    if lim is None or ld <= lim:
        return ""
    return " (measured at machine load %.1f, above PERF_LOAD_MAX %s: a pass holds, an over is NOT JUDGED)" % (ld, lim)


# The words every load-gated NOT JUDGED starts with, so the journeys' harness can tell "the app was driven, a timing was measured on a
# loaded Mac" from "no app to drive" (perf-archive round 9: main112's J1 read COULD-NOT-DRIVE for two timings over budget at load 16.4).
LOAD_MARK = "[load-gate]"


class NotJudged(Exception):
    """Raised by `under_load` for a timing over its budget above PERF_LOAD_MAX; callers pass lib.ctl's Unreadable instead."""


def under_load(value, budget, strict=True, unreadable=NotJudged, main_cpu=None):
    """For the journeys and parity cases that compare one timing themselves: returns `value` when it is judged (any value at or below
    PERF_LOAD_MAX; a value inside `budget` above it, after printing the load; G1: a value over it whose act's main-thread time `main_cpu`
    (ms, or a callable read only here) is over the budget too, after printing both), else raises `unreadable` (NOT JUDGED) with the number.
    `strict`: inside means value < budget; False: value <= budget."""
    if not busy():
        return value
    inside = value < budget if strict else value <= budget
    if inside:
        print("load-gate: %.1f ms inside its budget %s%s" % (value, budget, note()))
        return value
    m = main_cpu() if callable(main_cpu) else main_cpu
    own = "not measured" if m is None else "%.1f ms" % m
    if not excused(budget, m, strict):
        print("load-gate: %.1f ms over its budget %s and the main thread's own processor time %s is over it too: judged at machine load %.1f (PERF_LOAD_MAX %s)" % (
            value, budget, own, load_now(), load_limit()))
        return value
    raise unreadable("%s machine load %.1f is above PERF_LOAD_MAX %s and the timing %.1f ms is over its budget %s, the main thread's own processor time %s: NOT JUDGED" % (
        LOAD_MARK, load_now(), load_limit(), value, budget, own))


def wrapper_cases(fn, budget, unreadable, label):
    """Two cases for a check's own timing wrapper `fn(value, budget)` (J1, J2, par-searchmac): on a loaded Mac a timing inside its
    budget comes back, one over it raises `unreadable` (NOT JUDGED)."""
    lim = load_limit()
    if lim is None:
        return [("%s: PERF_LOAD_MAX has a number in docs/CONSTANTS.md" % label, False)]
    hi = lim + 4.0
    saved = os.getloadavg
    try:
        os.getloadavg = lambda: (hi, hi, hi)
        ok_pass = fn(budget - 1, budget) == budget - 1
        try:
            fn(budget + 1, budget)
            ok_nj = False
        except unreadable:
            ok_nj = True
    finally:
        os.getloadavg = saved
    return [("%s: a timing inside its budget on a loaded Mac (load %.1f) is a PASS" % (label, hi), ok_pass),
            ("%s: a timing over its budget on a loaded Mac is NOT JUDGED" % label, ok_nj)]


def selftest_cases(budget=50.0):
    """The cases every check's selftest adds: [(name, ok)]."""
    lim = load_limit()
    if lim is None:
        return [("load-gate: PERF_LOAD_MAX has a number in docs/CONSTANTS.md", False)]
    hi, lo = lim + 4.0, max(0.0, lim - 4.0)
    out = [("load-gate: inside the budget above PERF_LOAD_MAX is a PASS", gate(False, hi) is False),
           ("load-gate: over the budget above PERF_LOAD_MAX is NOT JUDGED", gate(True, hi) is None),
           ("load-gate: over the budget at or below PERF_LOAD_MAX is OVER", gate(True, lo) is True and gate(True, lim) is True),
           ("load-gate: the line names the load it was measured at", ("machine load %.1f" % hi) in note(hi) and note(lo) == "")]
    saved = os.getloadavg
    try:
        os.getloadavg = lambda: (hi, hi, hi)
        ok_pass = under_load(budget - 1, budget) == budget - 1
        try:
            under_load(budget + 1, budget)
            ok_nj = False
        except NotJudged:
            ok_nj = True
    finally:
        os.getloadavg = saved
    out += [("load-gate: under_load keeps a timing inside its budget on a loaded Mac", ok_pass),
            ("load-gate: under_load makes a timing over its budget on a loaded Mac NOT JUDGED", ok_nj)]
    out += g1_cases(budget)
    return out


def g1_cases(budget=50.0):
    """G1.4: three made measures under a high load, through `gate` and through `under_load`: over the budget with the main thread's own
    time over it must FAIL; over the budget with the main thread's own time within it must be NOT JUDGED; within the budget must PASS. And
    one with no main-thread time keeps the rule before G1 (NOT JUDGED)."""
    lim = load_limit()
    if lim is None:
        return [("G1: PERF_LOAD_MAX has a number in docs/CONSTANTS.md", False)]
    hi = lim + 4.0
    over_v, own_over, own_within = budget + 300.0, budget + 250.0, budget - 40.0
    out = [("G1: gate: over its budget, the main thread's own time over it too, under a high load: OVER (a FAIL)",
            gate(True, hi, main_cpu=own_over, budget=budget) is True),
           ("G1: gate: over its budget, the main thread's own time within it, under a high load: NOT JUDGED",
            gate(True, hi, main_cpu=own_within, budget=budget) is None),
           ("G1: gate: within its budget under a high load: PASS", gate(False, hi, main_cpu=own_over, budget=budget) is False),
           ("G1: gate: over its budget with no main-thread time measured, under a high load: NOT JUDGED (the rule before G1)",
            gate(True, hi, main_cpu=None, budget=budget) is None),
           ("G1: main_cpu_ms sums the main.cpu phases and skips the unread (-1)",
            main_cpu_ms({"update": 368.8, "main.cpu.update": 296.8, "main.cpu.dispatch": 9.0, "main.cpu.arrival.queue": -1}) == 305.8
            and main_cpu_ms({"update": 3.0}) is None)]
    saved = os.getloadavg
    try:
        os.getloadavg = lambda: (hi, hi, hi)
        try:
            fail_ok = under_load(over_v, budget, main_cpu=lambda: own_over) == over_v
        except NotJudged:
            fail_ok = False   # NOT JUDGED where a FAIL is wanted
        try:
            under_load(over_v, budget, main_cpu=own_within)
            nj_ok = False
        except NotJudged as e:
            nj_ok = ("%.1f ms" % own_within) in str(e)
        pass_ok = under_load(budget - 1, budget, main_cpu=own_over) == budget - 1
    finally:
        os.getloadavg = saved
    out += [("G1: under_load: over its budget, the main thread's own time over it too, under a high load: judged (the value comes back)", fail_ok),
            ("G1: under_load: over its budget, the main thread's own time within it: NOT JUDGED, the line names that time", nj_ok),
            ("G1: under_load: within its budget under a high load: PASS", pass_ok)]
    return out


# G1.4 the broken copy (red): the excuse not checked, `excused` answering True always; the first made measure turns back to NOT JUDGED.
MUTANTS = {"g1-excuse-unchecked": ("    if main_cpu is None:\n        return True\n    return main_cpu < budget if strict else main_cpu <= budget", "    return True")}


def selftest():
    """The gate's own selftest: every case of `selftest_cases` on this file, then each broken copy must turn a G1 case red."""
    import types
    cases = selftest_cases()
    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print("%-4s %s" % ("ok" if ok else "BAD", n))
    src = open(__file__, encoding="utf-8").read()
    for name, (old, new) in MUTANTS.items():
        if src.count(old) != 1:
            print("BAD  broken copy %s: its text is not in this file once" % name)
            bad.append(name)
            continue
        mod = types.ModuleType("loadgate_" + name.replace("-", "_"))
        mod.__file__ = __file__
        exec(compile(src.replace(old, new), __file__, "exec"), mod.__dict__)
        red = [n for n, ok in mod.g1_cases() if not ok]
        print("%-4s broken copy %s turns red: %s" % ("ok" if red else "BAD", name, red or "nothing"))
        if not red:
            bad.append(name)
    print("loadgate selftest: %d cases, %d broken copies, %d bad" % (len(cases), len(MUTANTS), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    import sys
    sys.exit(selftest() if "--selftest" in sys.argv else 0)
