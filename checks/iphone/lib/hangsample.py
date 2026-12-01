"""ONE stack sample of the app at the first read that times out in a launch (lead, 20 Nov: the open mail's check lost 13 cases when every read
after the sent card's state timed out for about two minutes, `uistate` included; a hang of the main thread could not be proved, no stack).

The socket client (journeys/lib/ctl.py `Ctl.send`) calls `on_timeout(verb, args)` when a read times out; the first call of a launch runs
`sample <app pid> 3 -file <folder>/hang-<check>-<time>.txt` and answers the path, which the client puts in its error (the check's log line);
every later call of the same launch answers the same path and runs nothing. Once per launch, never in a loop:
  - the app's pid: `$WHOOSH_SOCKET_DIR/app.pid` (a relaunch writes its new pid there, scripts/iphone-rig.sh), else `$RIG_PID`; none: nothing
  - once per LAUNCH, across the checks (each check is its own process): a marker `hang-sampled-<pid>` made with O_EXCL in the socket folder,
    holding the sample's path; a new launch has a new pid and samples again
  - the folder: `$WHOOSH_HANG_DIR` when the caller names one (the check's log folder), else the socket folder; the check: `$WHOOSH_CHECK`,
    else the script's own name
The app runs sample mail only (the fixture core), so the sample holds nothing of the owner's. `sample` is the Mac's own tool; a simulated
app is a Mac process.

  python3 checks/iphone/lib/hangsample.py --selftest   a stand-in socket that never answers: three reads time out, `sample` is called once
"""
import os
import subprocess
import sys
import time

SAMPLE_S = 3

# THE CLIENT'S HOOK (journeys/lib/ctl.py is not this part's file: the lead's grant puts these lines there; until then the self-test runs a copy of
# the client with them, and H0 says whether the real client carries them)
CTL_OLD = """        except (OSError, ValueError) as e:
            raise Unreadable("%s %s: %s" % (verb, args, e))
"""
CTL_NEW = """        except (OSError, ValueError) as e:
            raise Unreadable("%s %s: %s" % (verb, args, e) + _hang(e, verb, args))
"""
CTL_FUNC = """

def _hang(e, verb, args):
    \"\"\"The first read of a launch that times out takes one stack sample of the app (checks/iphone/lib/hangsample.py); the words name it.\"\"\"
    if not isinstance(e, socket.timeout):
        return ""
    try:
        here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        sys.path.insert(0, os.path.join(here, "checks", "iphone", "lib"))
        import hangsample
        path = hangsample.on_timeout(verb, args)
    except Exception as err:   # the sample never costs the check its own error
        return " (no stack sample: %s)" % err
    return " (stack sample: %s)" % path if path else ""
"""


def _pid(env):
    d = env.get("WHOOSH_SOCKET_DIR", "")
    p = os.path.join(d, "app.pid") if d else ""
    if p and os.path.exists(p):
        words = open(p, encoding="utf-8").read().strip()
        if words.isdigit():
            return words
    rp = env.get("RIG_PID", "").strip()
    return rp if rp.isdigit() else ""


def on_timeout(verb, args, env=None, runner=None, now=None):
    """The path of this launch's one stack sample (taken now when it is the first timeout), or "" when no pid or folder is known."""
    env = os.environ if env is None else env
    runner = runner or (lambda argv: subprocess.run(argv, capture_output=True, text=True))
    pid, d = _pid(env), env.get("WHOOSH_SOCKET_DIR", "")
    if not pid or not d or not os.path.isdir(d):
        return ""
    marker = os.path.join(d, "hang-sampled-%s" % pid)
    try:
        fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return open(marker, encoding="utf-8").read().strip()
    folder = env.get("WHOOSH_HANG_DIR") or d
    check = env.get("WHOOSH_CHECK") or os.path.splitext(os.path.basename(sys.argv[0] or "check"))[0]
    path = os.path.join(folder, "hang-%s-%s.txt" % (check, time.strftime("%H%M%S", time.localtime(now or time.time()))))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(path)
    try:
        os.makedirs(folder, exist_ok=True)
        r = runner(["sample", pid, str(SAMPLE_S), "-file", path])
        if getattr(r, "returncode", 0) != 0:
            return "%s (sample exit %s: %s)" % (path, r.returncode, (getattr(r, "stderr", "") or "").strip()[:120])
    except OSError as e:
        return "%s (sample did not run: %s)" % (path, e)
    return path


# ---- the self-test: a stand-in app that never answers ---------------------------------------------------------------------------------------

def selftest():
    import socket
    import tempfile
    import threading
    HERE = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "journeys"))
    import importlib.util
    import shutil
    real = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "journeys", "lib", "ctl.py")
    text = open(real, encoding="utf-8").read()
    hooked = "hangsample" in text
    pkg = tempfile.mkdtemp(prefix="hs-client-")
    if not hooked:   # a copy of the client with the hook, laid where its own `__file__` finds checks/iphone/lib
        text = text.replace(CTL_OLD, CTL_NEW) + CTL_FUNC
        text = text.replace("import json\nimport os\nimport socket\n", "import json\nimport os\nimport socket\nimport sys\n")
    lib = os.path.join(pkg, "journeys", "lib")
    os.makedirs(lib)
    os.symlink(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "checks"), os.path.join(pkg, "checks"))
    open(os.path.join(lib, "__init__.py"), "w").close()
    shutil.copy(os.path.join(os.path.dirname(real), "shotwait.py"), lib)
    with open(os.path.join(lib, "ctl.py"), "w", encoding="utf-8") as f:
        f.write(text)
    spec = importlib.util.spec_from_file_location("hsclient.ctl", os.path.join(lib, "ctl.py"), submodule_search_locations=None)
    sys.modules["hsclient"] = type(sys)("hsclient")
    sys.modules["hsclient"].__path__ = [lib]
    sys.modules["hsclient.shotwait"] = importlib.util.module_from_spec(importlib.util.spec_from_file_location("hsclient.shotwait", os.path.join(lib, "shotwait.py")))
    sys.modules["hsclient.shotwait"].__spec__.loader.exec_module(sys.modules["hsclient.shotwait"])
    ctlmod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ctlmod)

    d = tempfile.mkdtemp(prefix="hs-", dir="/tmp")     # a unix socket path is limited to 104 bytes
    path = os.path.join(d, "whoosh.sock")
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(4)
    held = []
    def accept():   # accepts, never answers (ends quietly when the stand-in closes)
        try:
            for _ in range(4):
                held.append(srv.accept())
        except OSError:
            pass
    threading.Thread(target=accept, daemon=True).start()
    with open(os.path.join(d, "app.pid"), "w", encoding="utf-8") as f:
        f.write("4242")
    calls = []
    env = {"WHOOSH_SOCKET_DIR": d, "WHOOSH_CHECK": "openmail"}
    rows = []
    try:
        old_t, old_env = ctlmod.TIMEOUT_S, dict(os.environ)
        ctlmod.TIMEOUT_S = 0.3
        os.environ.update(env)
        import hangsample as me     # the module the client imports (one module object, so the stand-in runner is the one it calls)
        me_runner = me.on_timeout.__defaults__
        me.on_timeout.__defaults__ = (None, lambda argv: calls.append(argv) or type("R", (), {"returncode": 0})(), None)
        errors = []
        try:
            c = ctlmod.Ctl().connect()
            for verb in ("uistate", "rows", "uistate"):
                try:
                    c.send(verb, "iphone-thread.state") if verb == "rows" else c.send(verb)
                except ctlmod.Unreadable as e:
                    errors.append(str(e))
            # a second check of the same launch (a new client): no second sample
            c2 = ctlmod.Ctl().connect()
            try:
                c2.send("uistate")
            except ctlmod.Unreadable as e:
                errors.append(str(e))
            # a relaunch (a new pid): one sample again
            with open(os.path.join(d, "app.pid"), "w", encoding="utf-8") as f:
                f.write("4343")
            c3 = ctlmod.Ctl().connect()
            try:
                c3.send("uistate")
            except ctlmod.Unreadable as e:
                errors.append(str(e))
        finally:
            me.on_timeout.__defaults__ = me_runner
            ctlmod.TIMEOUT_S = old_t
            os.environ.clear()
            os.environ.update(old_env)
        want = os.path.join(d, "hang-openmail-")
        ok_copy = "_hang(e, verb, args)" in open(ctlmod.__file__, encoding="utf-8").read()
        rows.append(("H0 client-calls-it", "PASS" if hooked else "NOT JUDGED",
                     "journeys/lib/ctl.py calls hangsample.on_timeout on a timeout" if hooked else
                     "journeys/lib/ctl.py does not call it yet (not this part's file: the lead's grant); H1 to H3 run on a copy with the hook (%s)" % ok_copy))
        first = [a for a in calls if a[1] == "4242"]
        rows.append(("H1 once-per-launch", "PASS" if len(first) == 1 and first[0][0] == "sample" and first[0][2] == "3" and first[0][3] == "-file"
                     and first[0][4].startswith(want) else "FAIL", "sample calls for pid 4242: %s (5 reads timed out, 2 clients)" % first))
        rows.append(("H2 path-in-the-error", "PASS" if len(errors) == 5 and all(want in e for e in errors) else "FAIL",
                     "%d timeouts, each naming the sample: %s" % (len(errors), [e[-60:] for e in errors])))
        again = [a for a in calls if a[1] == "4343"]
        rows.append(("H3 new-launch-samples-again", "PASS" if len(again) == 1 else "FAIL", "sample calls for the relaunched pid 4343: %d" % len(again)))
        none = on_timeout("uistate", (), env={"WHOOSH_SOCKET_DIR": ""}, runner=lambda a: calls.append(a))
        rows.append(("H4 no-pid-no-sample", "PASS" if none == "" and len(calls) == 2 else "FAIL", "outside a rig: %r, calls %d" % (none, len(calls))))
    finally:
        srv.close()
        for conn, _ in held:
            conn.close()
        shutil.rmtree(d)
        shutil.rmtree(pkg)
    for cid, v, detail in rows:
        print("%-28s %-6s %s" % (cid, v, detail))
    f = sum(1 for r in rows if r[1] == "FAIL")
    u = sum(1 for r in rows if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(rows), f, u))
    return 1 if f or u else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print(__doc__)
    sys.exit(2)
