#!/usr/bin/env python3
"""J3 (the lead, 30 Nov 05:0x): journeys/lib/fixture.py's write_arrival leaves no folder in the temp folder once its use ends (the program's exit
at the latest). Each case runs a child Python with its own empty TMPDIR, loading the REAL journeys/lib/fixture.py text from its real path, and
counts the `whoosh-arrival-*` entries the child leaves there.
  FT1 a program that writes three arrivals and exits normally leaves none (each file was there and readable while the program ran)
  FT2 a program that fails (an exception after its writes) leaves none
  FT3 a program killed by SIGKILL (run.py's time limit) may leave its folder; the next program's first write removes it
  FT4 a folder of a program still running is never removed by another program's write
    python3 checks/iphone/lib/fixturetemp.py              the four cases on the repo's fixture.py
    python3 checks/iphone/lib/fixturetemp.py --selftest   the four cases, then each broken copy below must turn its case red
Broken copies (the fixture.py text changed in the child, never on disk):
  no-cleanup          FT1   write_arrival makes a folder per call and never removes it (the text before J3)
  no-sweep            FT3   the folder of a killed program is never removed
  sweeps-the-living   FT4   the sweep removes every program's folder, a running one's too
Ends with 'N checks, F failed, 0 not judged'; exit 1 when F is above 0. No window, no device, no network."""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))   # checks/iphone/lib -> the repo
FIXTURE = os.path.join(ROOT, "journeys", "lib", "fixture.py")
PREFIX = "whoosh-arrival-"

# The child: loads fixture.py's text (with one change for a broken copy) under its real path, so ROOT and the design fixture resolve as in use.
CHILD = r'''
import json, os, sys, time, types
path, old, new, mode = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
src = open(path, encoding="utf-8").read()
if old:
    if old not in src:
        print("BROKEN COPY TEXT NOT FOUND"); sys.exit(3)
    src = src.replace(old, new)
mod = types.ModuleType("fixture"); mod.__file__ = path
exec(compile(src, path, "exec"), mod.__dict__)
made = [mod.write_arrival("ft-%d" % k, {"id": "ft-%d" % k, "account": "acc-01"}) for k in range(3)]
ok = all(os.path.exists(p) and json.load(open(p, encoding="utf-8"))["arrivals"]["ft-%d" % k]["id"] == "ft-%d" % k for k, p in enumerate(made))
print("WROTE %s %s" % (ok, " ".join(made))); sys.stdout.flush()
if mode == "fail":
    raise RuntimeError("a failing program after its writes")
if mode == "hold":
    time.sleep(float(sys.argv[5]))
    print("STILL %s" % all(os.path.exists(p) for p in made)); sys.stdout.flush()
'''


def left(tmp):
    return sorted(n for n in os.listdir(tmp) if n.startswith(PREFIX))


def child(tmp, mode, old="", new="", hold=0.0, wait=True):
    env = dict(os.environ, TMPDIR=tmp)
    args = [sys.executable, "-B", "-c", CHILD, FIXTURE, old, new, mode] + ([str(hold)] if mode == "hold" else [])
    p = subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if not wait:
        return p
    out, _ = p.communicate(timeout=120)
    return p.returncode, out


def wrote(out):
    return any(ln.startswith("WROTE True") for ln in (out or "").splitlines())


def cases(mutant=("", "")):
    """[(id, passed, detail)] for the four cases, each in its own empty TMPDIR (removed after)."""
    old, new = mutant
    rows = []
    base = tempfile.mkdtemp(prefix="fixturetemp-check-")
    try:
        t = os.path.join(base, "ft1"); os.makedirs(t)
        code, out = child(t, "exit", old, new)
        rows.append(("FT1 exit-leaves-none", code == 0 and wrote(out) and not left(t), "exit %s, wrote %s, left %s" % (code, wrote(out), left(t))))

        t = os.path.join(base, "ft2"); os.makedirs(t)
        code, out = child(t, "fail", old, new)
        rows.append(("FT2 failure-leaves-none", code != 0 and wrote(out) and not left(t), "exit %s, wrote %s, left %s" % (code, wrote(out), left(t))))

        t = os.path.join(base, "ft3"); os.makedirs(t)
        p = child(t, "hold", old, new, hold=60, wait=False)
        line = p.stdout.readline()
        p.send_signal(signal.SIGKILL); p.wait(timeout=30)
        killed_left = left(t)
        code, out = child(t, "exit", old, new)
        rows.append(("FT3 killed-swept-at-next-use", wrote(line) and bool(killed_left) and code == 0 and not left(t),
                     "the killed program wrote %s and left %s; after the next program: %s" % (wrote(line), killed_left, left(t))))

        t = os.path.join(base, "ft4"); os.makedirs(t)
        p = child(t, "hold", old, new, hold=4, wait=False)
        line = p.stdout.readline()
        code, out = child(t, "exit", old, new)
        rest, _ = p.communicate(timeout=60)
        still = "STILL True" in rest
        rows.append(("FT4 a-running-program-keeps-its-files", wrote(line) and code == 0 and still and p.returncode == 0 and not left(t),
                     "the other program's files still there %s; left at the end %s" % (still, left(t))))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return rows


MUTANTS = {
    "no-cleanup": ("FT1 exit-leaves-none", 'path = os.path.join(tempfile.mkdtemp(dir=_arrival_root()), "arrivals.json")',
                   'path = os.path.join(tempfile.mkdtemp(prefix="whoosh-arrival-"), "arrivals.json")'),
    "no-sweep": ("FT3 killed-swept-at-next-use", "        _sweep(base)\n", ""),
    "sweeps-the-living": ("FT4 a-running-program-keeps-its-files", "if m and not _alive(int(m.group(1))):", "if m:"),
}


def main(argv):
    rows = cases()
    for cid, ok, why in rows:
        print("%-5s %s: %s" % ("PASS" if ok else "FAIL", cid, why))
    failed = sum(1 for r in rows if not r[1])
    n = len(rows)
    if "--selftest" in argv:
        for name, (want, old, new) in MUTANTS.items():
            got = {c: (ok, why) for c, ok, why in cases((old, new))}
            red = want in got and not got[want][0]
            n += 1; failed += 0 if red else 1
            print("%-5s broken copy %s turns %s red (%s)%s" % ("PASS" if red else "FAIL", name, want, got.get(want, (None, "no such case"))[1][:160],
                                                                "" if red else "  NOT RED"))
    print("%d checks, %d failed, 0 not judged" % (n, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
