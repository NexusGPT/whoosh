"""Is a loaded check trusted (docs/TESTING.md:13, docs/TEST-PLAN.md:6 and :27)? Decided by RUNNING its `--selftest` and reading what it answers,
never by a word in its file (round 4: account-identity and account-mark answer --selftest through checks/seams/seamlib.py, and settingsphone
turns its mutants red without the word MUTANTS in its file; the old word test called all three never seen red).

Trusted = the self-test exits 0, its output names at least one mutant (or broken copy) it ran, and no line says a mutant stayed green.
What is missing is said: no answer, a non-zero exit, no mutant named, or the marker of a mutant that was not seen red."""
import os
import re
import subprocess
import sys

NAMED = re.compile(r"\bmutants?\b|\bbroken cop(y|ies)\b", re.I)
# the checks' own words for a mutant that did not go red (inboxphone, searchphone, seamlib, J4, J7, settingsphone, palettephone)
emit = print   # where a failing self-test's whole output goes (the log); a mutant silences it
NOT_RED = re.compile(r"NOT RED|NOT seen red|MISSED|STAYED GREEN|NO MUTANT|STRAY MUTANT|\| NO \|")


def read_result(code, out):
    """(verdict, why) from a self-test's exit code and output."""
    lines = [ln for ln in (out or "").splitlines() if ln.strip()]
    last = lines[-1] if lines else "(no output)"
    if code != 0:
        return "FAIL", "exit %d | %s" % (code, last)
    stayed = [ln.strip() for ln in lines if NOT_RED.search(ln)]
    if stayed:
        return "FAIL", "exit 0 but a mutant was not seen red: %s" % stayed[0][:160]
    if not any(NAMED.search(ln) for ln in lines):
        return "FAIL", "exit 0 but its output names no mutant, so no red-first run is shown | %s" % last
    return "PASS", "exit 0 | %s" % last


# Round 10: a check-list line whose command is this runner (the lead's `root-first-start|s|python3 checks/iphone/run.py --first-start`) is judged by the
# runner's OWN cases: its --selftest is this very run again, which never ended (over 300 s, lead-tools/audit/reds/root-round10, fault B).
RUNNER = "checks/iphone/run.py"


def flag_for(script):
    """The self-test flag a check file answers: `--selftest-runner` for the runner itself (its own cases, the first-start ones included), else `--selftest`."""
    return "--selftest-runner" if os.path.normpath(script) == os.path.normpath(RUNNER) else "--selftest"


def seen_red(root, script, timeout_s):
    """(verdict, detail) for one check file, run as `python3 <script> <flag_for(script)>` in root under a time limit."""
    flag = flag_for(script)
    try:
        r = subprocess.run([sys.executable, script, flag], cwd=root, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return "FAIL", "%s %s: over %d s" % (script, flag, timeout_s)
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    verdict, why = read_result(r.returncode, out)
    if verdict == "FAIL":   # round 9: the whole self-test output of a failing check goes to the log, so its failing case is known
        emit("== %s %s: its whole output (exit %d) ==" % (script, flag, r.returncode))
        for line in out.strip().splitlines():
            emit("   | " + line)
        emit("== end of %s %s ==" % (script, flag))
    return verdict, "%s %s: %s" % (script, flag, why)
