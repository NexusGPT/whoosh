"""IP-root-2 (docs/TEST-PLAN.md, risk RI-37): every phone check file of the repo is loaded by a check-list line, so a new phone check can
never sit outside the round. The candidates are the tracked files matching PATTERNS; a file is loaded when a `.check` command names it.
A file kept out on purpose is in lib/waived.txt with its reason (printed on every run, never silent)."""
import fnmatch
import os
import subprocess

PATTERNS = ["checks/*phone*", "checks/duo*", "checks/seams/iphone-*", "perf/*-iphone.py"]
OWN = "checks/iphone/"          # the runner and the check lists themselves


def tracked(root):
    """`git ls-files checks journeys perf` at root: (paths, problem)."""
    r = subprocess.run(["git", "-C", root, "ls-files", "checks", "journeys", "perf"], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return [], "git ls-files failed (exit %d): %s" % (r.returncode, (r.stderr or r.stdout).strip())
    return r.stdout.split(), ""


def candidates(paths):
    return sorted(p for p in paths if not p.startswith(OWN) and p.endswith(".py") and any(fnmatch.fnmatch(p, pat) for pat in PATTERNS))


def waived(root):
    """{path: reason} from lib/waived.txt: `path | reason with its source` per line."""
    out = {}
    p = os.path.join(root, "checks", "iphone", "lib", "waived.txt")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as h:
            for raw in h:
                s = raw.strip()
                if s and not s.startswith("#") and "|" in s:
                    path, why = (x.strip() for x in s.split("|", 1))
                    out[path] = why
    return out


def loaded(entries):
    """Every repo path a check-list command names (any word ending in .py, and journeys/Jn.py for `journeys/run.py Jn`)."""
    out = set()
    for e in entries:
        for w in e.command.split():
            w = w.strip('"\'')
            if w.endswith(".py"):
                out.add(w)
        s = e.script()
        if s:
            out.add(s)
    return out


def scan(paths, entries, waivers):
    """[(path, verdict, detail)]: verdict PASS (loaded), WAIVED (kept out, reason given) or FAIL (not loaded)."""
    names = loaded(entries)
    rows = []
    for p in candidates(paths):
        if p in names:
            rows.append((p, "PASS", "loaded"))
        elif p in waivers:
            rows.append((p, "WAIVED", waivers[p]))
        else:
            rows.append((p, "FAIL", "no checks/iphone/*.check line runs it"))
    return rows
