#!/usr/bin/env python3
"""Arriving mail and the search model's memory, on the REAL core (item "Release the search model between arriving mails", 17 Nov 2026).

Measured on the owner's installed copy: the index complete, one "N chunks embedded in this pass" line per arriving mail, a footprint of
1.5 GB after 13 hours: a mailbox that gets a mail more often than every EMBED_IDLE_UNLOAD_S never lets the model unload. The engine's
rule (core/crates/engine/src/indexer.rs `batch_arrivals`): mail that reaches an idle indexer waits for its meaning step until
EMBED_ARRIVAL_MIN_MAILS mails wait, or the oldest waited EMBED_ARRIVAL_WAIT_S, or a meaning search asks.

This check starts the local mail fake (checks/realcore_mailfake.py), launches the hidden rig copy with the REAL core and the real model,
adds the local account through the sheet, waits for the first indexing and for the model to unload, then delivers one mail every
--every seconds for --minutes minutes and samples, every SAMPLE_S, the copy's graphics memory (where the model's weights sit) and the
engine's own pass lines. Then it searches by meaning once.

  WHOOSH_EMBED_WEIGHTS=<model folder> python3 checks/arrivals-model.py <bundle> [--minutes 15] [--every 60] [--unload-s N] [--mutant]
  python3 checks/arrivals-model.py --selftest

Cases (each judged, or NOT JUDGED with its reason when the run did not reach it):
  the-mails-arrived                     the list holds every delivered mail (else nothing below is judged)
  no-meaning-pass-while-mail-arrives    0 lines "chunks embedded in this pass" between the first delivery and the search
  the-model-stays-out-of-memory         graphics memory under MODEL_OUT_MB in at least MODEL_OUT_SHARE of the samples of that window
  a-search-takes-the-waiting-mail       after one meaning search a pass line appears and the engine says "0 mails and rows wait"

  --mutant     the rig's own default, every mail at once (WHOOSH_EMBED_ARRIVAL_WAIT_S not given to the copy): the first two timing
               cases must go red. It is the app as it was before the rule.
  --unload-s   WHOOSH_EMBED_IDLE_UNLOAD_S in the copy (a test-only switch, named in the output): a shorter run while writing this file.
The rule's numbers are the ledger's (docs/CONSTANTS.md EMBED_ARRIVAL_WAIT_S), given to the copy as WHOOSH_EMBED_ARRIVAL_WAIT_S: a rig copy
keeps "every mail at once" without it, as the proofs written before the rule expect (crawl.rs `arrival_rule`).
The last line is `N checks, M failed, K not judged`. Exit 1 on a red case or when nothing was judged.
The launch is scripts/launch-one.sh: the rig copy, hidden (exit 75 from it = BUSY: wait and retry, never kill)."""
import glob
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))

SAMPLE_S = 10                 # one memory sample every this many seconds
MODEL_OUT_MB = 50             # graphics memory under this = the model's weights are not in memory (measured: 1 to 4 MB out, 529 to 655 MB in)
MODEL_OUT_SHARE = 0.8         # the share of the window's samples that must read "out"
INBOX_AT_START = 5
FIRST_INDEX_WAIT_S = 240      # the first indexing of the 5 mails: the model loads once
SEARCH_WAIT_S = 180           # after the meaning search: the pass that takes the waiting mail
PASS = " chunks embedded in this pass; "
# The copy's battery and heat reading, scripted (BackgroundWork.rigPower): the engine holds its indexing on battery under 50 %, and a proof must not
# depend on whether this Mac is plugged in (17 Nov 2026: 28 % on battery, nothing was indexed). A build from before the switch ignores it.
RIG_POWER = "WHOOSH_RIG_POWER=100,charging,nominal"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def const(name):
    from lib.fixture import const as c  # noqa: E402
    return c(name)


def engine_lines():
    """Every line the copy's engine wrote so far: its core.log files and the copy's own output under the run folder ($D)."""
    d = os.environ.get("D") or os.environ.get("WHOOSH_SOCKET_DIR") or ""
    out = []
    for p in sorted(set(glob.glob(os.path.join(d, "**", "core.log"), recursive=True) + glob.glob(os.path.join(d, "app.out")))):
        try:
            out += open(p, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            pass
    return out


def passes(lines):
    """The pass lines, each once per source line (core.log and the copy's output may both hold it): (chunks, waiting)."""
    got = []
    for l in lines:
        if PASS in l and l.rstrip().endswith(" mails and rows wait"):
            try:
                head, tail = l.split(PASS, 1)
                got.append((int(head.split()[-1]), int(tail.split()[0])))
            except (ValueError, IndexError):
                pass
    return got


# ---------------------------------------------------------------- the inner drive (runs inside launch-one, with the socket)
def inner(count, every, flag):
    rc = _load("realcore_check_for_arrivals", "checks/realcore-check.py")
    t31 = _load("thirty_one_for_arrivals", "perf/thirty-one.py")
    from lib.ctl import Ctl, Unreadable  # noqa: E402
    import realcore_mailfake as fake  # noqa: E402
    A, a = rc.A, {}
    c = Ctl().connect()
    c.click(A + ".open")
    c.click(A + ".address"); c.type(rc.CHECK_ADDRESS)
    c.click(A + ".password"); c.type(fake.PASSWORD)
    c.click(A + ".continue")
    t0 = time.time()
    while time.time() - t0 < rc.DETECT_WAIT_S:
        st = c.rows(A + ".state")
        if st and st[0].get("stage") not in ("detecting", "entry"):
            break
        time.sleep(0.3)
    c.click(A + ".add")
    t0 = time.time()
    while time.time() - t0 < rc.DETECT_WAIT_S:
        st = c.rows(A + ".state")
        a["stage"] = st[0].get("stage") if st else None
        if a["stage"] in ("added", "summary"):
            break
        time.sleep(0.3)
    try:
        c.click(A + ".done")
    except Exception as e:      # noqa: BLE001
        a["done"] = str(e)
    # A first launch shows the first-start steps over the inbox and they swallow the mail keys and the search key until they end (realcore-check.py,
    # main55). 17 Nov 2026: this drive did not end them, so its searches were never asked and "a search takes the waiting mail" could not be seen.
    presses = 0
    for _ in range(12):
        try:
            st = c.rows("mac-first-start.state")
        except Exception:       # noqa: BLE001
            break
        if not (st and st[0].get("active")):
            break
        try:
            c.key("Enter"); presses += 1
        except Exception:       # noqa: BLE001
            break
        time.sleep(0.5)
    try:
        st = c.rows("mac-first-start.state")
        a["first_start"] = {"presses": presses, "active": bool(st and st[0].get("active"))}
    except Exception as e:      # noqa: BLE001
        a["first_start"] = {"presses": presses, "active": None, "error": str(e)[:120]}
    time.sleep(1.0)

    def rows():
        try:
            return len(c.rows("mac-main.list"))
        except Exception:       # noqa: BLE001
            return -1

    def graphics():
        try:
            return t31._real_graphics_mb()
        except Exception:       # noqa: BLE001
            return None

    def progress():
        """The engine's own figures, summed over the folders: {messages, bodies, indexed} (`core state reply/progress`), None while not served."""
        try:
            p = rc.crawl_progress(c)
        except Exception:       # noqa: BLE001
            return None
        return None if p is None else {k: p[k] for k in ("messages", "bodies", "indexed")}

    def search(words):
        """One search in the real field, as realcore-check.py asks it (the open door, the words, Return, the engine's final stage for this query).
        None when the engine answered it; else the words of what went wrong. Each search is kept in a["searches"]."""
        try:
            st = rc.run_search(c, words)
        except Exception as e:      # noqa: BLE001
            a.setdefault("searches", []).append({"words": words, "error": str(e)[:200]})
            return str(e)
        a.setdefault("searches", []).append({"words": words, "stage": st.get("stage"), "count": st.get("count"), "seconds": st.get("seconds")})
        return None if st.get("stage") in rc.FINAL_STAGES else "the search ended at stage %r" % st.get("stage")

    # the first indexing: every body the account came with is stored, then in the meaning index. The few mails of a new account reach an idle
    # indexer, so under the rule they wait too: one meaning search takes them (as the first search of a person would), and the model loads once.
    t0, p0, asked = time.time(), None, False
    while time.time() - t0 < FIRST_INDEX_WAIT_S:
        p0 = progress()
        if rows() >= INBOX_AT_START and p0 and p0["bodies"] >= INBOX_AT_START:
            if p0["indexed"] >= p0["bodies"]:
                break
            if not asked:
                a["first_search_error"], asked = search("check message"), True
        time.sleep(2)
    try:
        c.key("Escape")
    except Unreadable:
        pass
    a["first_index_s"], a["first_passes"], a["rows_at_start"], a["progress_at_start"] = round(time.time() - t0, 1), passes(engine_lines()), rows(), p0
    lines = engine_lines()
    a["engine_lines"], a["indexer_lines"] = len(lines), [l[-110:] for l in lines if "indexer:" in l][-4:]
    try:
        a["background"] = (c.rows("mac-main.background") or [{}])[0]
    except Exception as e:      # noqa: BLE001
        a["background"] = {"error": str(e)}
    a["graphics_after_first_index"] = graphics()
    # the model unloads EMBED_IDLE_UNLOAD_S after that pass: the window starts once its weights are out of memory
    unload_s = int(os.environ.get("ARRIVALS_UNLOAD_S") or const("EMBED_IDLE_UNLOAD_S"))
    t0, g = time.time(), graphics()
    while time.time() - t0 < unload_s + 90 and (g is None or g >= MODEL_OUT_MB):
        time.sleep(5); g = graphics()
    a["unload_wait_s"], a["graphics_before_window"] = round(time.time() - t0, 1), g
    before = len(passes(engine_lines()))
    open(flag, "w").write("go\n")                       # the outer run starts delivering now
    samples, t0 = [], time.time()
    window = count * every + every // 2
    while time.time() - t0 < window:
        samples.append({"t": round(time.time() - t0), "graphics_mb": graphics(), "passes": len(passes(engine_lines())) - before, "rows": rows(), "progress": progress()})
        time.sleep(max(0.0, SAMPLE_S - ((time.time() - t0) % SAMPLE_S)))
    a["samples"], a["rows_after"] = samples, rows()
    a["passes_in_window"] = len(passes(engine_lines())) - before
    a["progress_at_end"] = progress()
    # one meaning search: the waiting mail is taken now (Indexer::ask_now), and the engine then says nothing waits
    mark = len(passes(engine_lines()))
    a["search_error"] = search("check message body")
    t0, after, pz = time.time(), [], None
    while time.time() - t0 < SEARCH_WAIT_S:
        after, pz = passes(engine_lines())[mark:], progress()
        if pz and pz["indexed"] >= pz["bodies"] and pz["bodies"] >= (a.get("progress_at_end") or {}).get("bodies", 0):
            break
        time.sleep(2)
    a["passes_after_search"], a["search_wait_s"], a["graphics_after_search"], a["progress_after_search"] = after, round(time.time() - t0, 1), graphics(), pz
    print("ANSWER " + json.dumps(a))
    return 0


# ---------------------------------------------------------------- the verdicts
def judge(a, count, mutant=False):
    """[(case, True pass | False fail | None not judged, words)] from the inner run's answer."""
    out = []
    arrived = a.get("rows_after", -1) - a.get("rows_at_start", 0) if a.get("rows_at_start", -1) >= 0 else None
    ok = arrived is not None and arrived >= count and a.get("rows_at_start", 0) >= INBOX_AT_START
    out.append(("the-mails-arrived", True if ok else None,
                "%s of %d delivered mails are in the list (%s rows before, %s after); first indexing %s, account stage %r" % (
                    arrived, count, a.get("rows_at_start"), a.get("rows_after"), a.get("first_passes"), a.get("stage"))))
    if not ok:
        return out + [(n, None, "not judged: the mails did not arrive") for n in
                      ("no-meaning-pass-while-mail-arrives", "the-model-stays-out-of-memory", "a-search-takes-the-waiting-mail")]
    rest = ("no-meaning-pass-while-mail-arrives", "the-model-stays-out-of-memory", "a-search-takes-the-waiting-mail")
    p0, p1, p2 = a.get("progress_at_start"), a.get("progress_at_end"), a.get("progress_after_search")
    if not p0 or p0.get("indexed", 0) < INBOX_AT_START or p0.get("indexed", 0) < p0.get("bodies", 0):
        why = ("not judged: the first indexing did not end in %s s (the engine's figures %s; pass lines %s; its indexer lines %s; it says of its model: %s): "
               "a copy that does not use the model cannot show the model waiting" % (
                   a.get("first_index_s"), p0, a.get("first_passes"), a.get("indexer_lines"), a.get("background")))
        return out + [(n, None, why) for n in rest]
    g0 = a.get("graphics_before_window")
    if g0 is None or g0 >= MODEL_OUT_MB:
        return out + [(n, None, "not judged: the model was still in memory when the window began (graphics %s MB after %s s)" % (g0, a.get("unload_wait_s"))) for n in rest]
    if not p1 or p1.get("bodies", 0) - p0["bodies"] < count:
        return out + [(n, None, "not judged: the bodies of the arrived mails were not stored in the window (figures at its start %s, at its end %s): nothing waited for the model" % (p0, p1)) for n in rest]
    embedded = p1["indexed"] - p0["indexed"]
    out.append(("no-meaning-pass-while-mail-arrives", embedded == 0,
                "%d of the %d arrived mails joined the meaning index while mail arrived (0 = each waited for its step); figures at the start %s, at the end %s; pass lines in the window %s" % (
                    embedded, count, p0, p1, a.get("passes_in_window"))))
    read = [x["graphics_mb"] for x in a.get("samples", []) if x.get("graphics_mb") is not None]
    if len(read) < max(3, len(a.get("samples", [])) // 2):
        out.append(("the-model-stays-out-of-memory", None, "not judged: %d of %d samples read the graphics memory" % (len(read), len(a.get("samples", [])))))
    else:
        share = sum(1 for g in read if g < MODEL_OUT_MB) / float(len(read))
        out.append(("the-model-stays-out-of-memory", share >= MODEL_OUT_SHARE,
                    "graphics memory under %d MB in %d of %d samples (%.0f %%, at least %.0f %% wanted); highest %.0f MB" % (
                        MODEL_OUT_MB, sum(1 for g in read if g < MODEL_OUT_MB), len(read), share * 100, MODEL_OUT_SHARE * 100, max(read))))
    if mutant:
        out.append(("a-search-takes-the-waiting-mail", None, "not judged on the broken copy: every mail was taken when it arrived, none waited for the search"))
    else:
        took = bool(p2) and p2["indexed"] >= p2["bodies"] and p2["indexed"] - p0["indexed"] >= count
        out.append(("a-search-takes-the-waiting-mail", took, "after the search the engine's figures are %s (at the window's start %s) in %s s; %d mails waited; pass lines %s" % (
            p2, p0, a.get("search_wait_s"), count, a.get("passes_after_search"))))
    return out


def finish(rows):
    for name, ok, words in rows:
        print("%-8s %s: %s" % ({True: "PASS", False: "FAIL", None: "NOT JUDGED"}[ok], name, words))
    failed, unj = sum(1 for _, ok, _ in rows if ok is False), sum(1 for _, ok, _ in rows if ok is None)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, unj))
    return 1 if failed or unj == len(rows) or (rows and rows[0][1] is None) else 0


# ---------------------------------------------------------------- the outer run
def run(bundle, minutes, every, unload_s, mutant):
    import realcore_mailfake as fake
    count = max(1, minutes * 60 // every)
    weights = os.environ.get("WHOOSH_EMBED_WEIGHTS")
    if not weights or not os.path.isdir(weights):
        print("arrivals-model: no model folder (WHOOSH_EMBED_WEIGHTS): the copy would have no model to keep out of memory")
        print("1 checks, 0 failed, 1 not judged"); return 1
    try:
        mail, imap, smtp = fake.start(0, 0, inbox=INBOX_AT_START)
    except OSError as e:
        print("the local servers did not start: %s" % e); print("1 checks, 0 failed, 1 not judged"); return 1
    ports = "%d:%d" % (imap.server_address[1], smtp.server_address[1])
    wait_s = const("EMBED_ARRIVAL_WAIT_S")
    extra = ["WHOOSH_RIG_HIDDEN=1", "WHOOSH_CORE_PLAIN_LOOPBACK=1", "WHOOSH_CORE_CHECK_SERVERS=" + ports,
             "WHOOSH_EMBED_WEIGHTS=" + os.path.realpath(weights),   # in the copy's own environment, the real folder (a link read model_failed: realcore-check.py weights_refusal)
             RIG_POWER]
    if not mutant:
        extra.append("WHOOSH_EMBED_ARRIVAL_WAIT_S=%d" % wait_s)
    if unload_s:
        extra.append("WHOOSH_EMBED_IDLE_UNLOAD_S=%d" % unload_s)
        print("arrivals-model: TEST-ONLY: WHOOSH_EMBED_IDLE_UNLOAD_S=%d in the copy (ledger EMBED_IDLE_UNLOAD_S %s)" % (unload_s, const("EMBED_IDLE_UNLOAD_S")))
    print("arrivals-model: %d mails, one every %d s; the rule in the copy: %s; machine load %.1f" % (
        count, every, "every mail at once (BROKEN COPY: the app before the rule)" if mutant else "wait %d s or %d mails or a search (the ledger's)" % (wait_s, const("EMBED_ARRIVAL_MIN_MAILS")),
        os.getloadavg()[0]))
    flag = os.path.join(os.environ.get("TMPDIR", "/tmp"), "arrivals-model-%d.go" % os.getpid())
    if os.path.exists(flag):
        os.remove(flag)
    delivered = []

    def deliver():
        while not os.path.exists(flag):
            if done.wait(1.0):
                return
        for i in range(count):
            delivered.append(fake.deliver(mail, fake.raw_message(1000 + i, "INBOX")))
            if done.wait(every):
                return
    done = threading.Event()
    th = threading.Thread(target=deliver, daemon=True)
    th.start()
    env = dict(os.environ, WHOOSH_RIG_HIDDEN="1", LAUNCH_ENV=" ".join(extra), ARRIVALS_UNLOAD_S=str(unload_s or const("EMBED_IDLE_UNLOAD_S")))
    env.pop("WHOOSH_FIXTURE_CORE", None)
    cmd = ["sh", os.path.join(ROOT, "scripts", "launch-one.sh"), bundle, "--", "--rig-hidden",
           "sh", "-c", 'WHOOSH_SOCKET_DIR="$D" python3 "$0" --inner %d %d "%s"' % (count, every, flag), os.path.abspath(__file__)]
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    done.set(); th.join(5)
    imap.shutdown(); smtp.shutdown()
    if os.path.exists(flag):
        os.remove(flag)
    out = r.stdout + r.stderr
    line = next((l for l in out.splitlines() if l.startswith("ANSWER ")), None)
    print("arrivals-model: launcher exit %d; the fake delivered %d mails; %s" % (r.returncode, len(delivered), next((l for l in out.splitlines() if l.startswith("instances:")), "")))
    if line is None:
        print(out.rstrip()[-3000:])
        if r.returncode == 75:
            print("BUSY: another drive holds the rig lock; wait and retry, never kill")
        print("1 checks, 0 failed, 1 not judged"); return 1
    a = json.loads(line[len("ANSWER "):])
    raw = os.environ.get("ARRIVALS_RAW")
    if raw:                                             # the whole answer of the inner drive, for a run that must be read again
        with open(raw, "w", encoding="utf-8") as f:
            json.dump(a, f, indent=1)
    s = a.get("samples", [])
    bg = a.get("background") or {}
    print("arrivals-model: the copy's power reading at the first indexing: battery %s %%, charging %s, heat serious %s; its crawl %s (%s); searches answered: first %r, last %r; passes after the last search %s" % (
        bg.get("battery_percent"), bg.get("charging"), bg.get("thermal_serious"), bg.get("crawl"), bg.get("reason"), a.get("first_search_error"), a.get("search_error"), a.get("passes_after_search")))
    print("arrivals-model: the first-start steps: %s; the searches as the engine answered them: %s" % (a.get("first_start"), a.get("searches")))
    print("arrivals-model: first indexing %s s, passes %s; unload wait %s s (graphics %s MB); %d samples; graphics after the search %s MB" % (
        a.get("first_index_s"), a.get("first_passes"), a.get("unload_wait_s"), a.get("graphics_before_window"), len(s), a.get("graphics_after_search")))
    fig = lambda x: "?" if not x.get("progress") else "%s/%s" % (x["progress"]["bodies"], x["progress"]["indexed"])
    print("arrivals-model: samples (t s: graphics MB, bodies stored/indexed): " + ", ".join("%s: %s, %s" % (x["t"], "?" if x["graphics_mb"] is None else "%.0f" % x["graphics_mb"], fig(x)) for x in s))
    print("arrivals-model: the engine's figures at the window's start %s, at its end %s, after the search %s" % (a.get("progress_at_start"), a.get("progress_at_end"), a.get("progress_after_search")))
    return finish(judge(a, count, mutant))


def selftest():
    count = 15
    P = lambda m, b, i: {"messages": m, "bodies": b, "indexed": i}
    base = {"stage": "added", "rows_at_start": 5, "rows_after": 20, "first_passes": [[5, 0]], "graphics_before_window": 3.0, "unload_wait_s": 300,
            "progress_at_start": P(5, 5, 5), "progress_at_end": P(20, 20, 5), "progress_after_search": P(20, 20, 20),
            "passes_in_window": 0, "samples": [{"t": i * 10, "graphics_mb": 3.0, "passes": 0, "rows": 5 + i // 6} for i in range(90)],
            "passes_after_search": [[15, 0]], "search_wait_s": 12}
    def v(a, mutant=False):
        return {n: ok for n, ok, _ in judge(a, count, mutant)}
    every_mail = dict(base, passes_in_window=15, progress_at_end=P(20, 20, 20), samples=[{"t": i * 10, "graphics_mb": 640.0, "passes": i // 6, "rows": 5 + i // 6} for i in range(90)], passes_after_search=[])
    cases = [("the rule at work: every case passes", all(x is True for x in v(base).values())),
             ("every mail at once (the app before the rule): the pass case and the memory case are red", (lambda r: r["no-meaning-pass-while-mail-arrives"] is False and r["the-model-stays-out-of-memory"] is False)(v(every_mail, True))),
             ("on the broken copy the search case is not judged", v(every_mail, True)["a-search-takes-the-waiting-mail"] is None),
             ("mails that did not arrive judge nothing", all(x is None for x in v(dict(base, rows_after=9)).values())),
             ("a copy whose first indexing did not end judges nothing after the arrival (17 Nov: a copy that embedded nothing passed three cases)", (lambda r: r["the-mails-arrived"] is True and all(r[k] is None for k in r if k != "the-mails-arrived"))(v(dict(base, progress_at_start=P(5, 5, 0))))),
             ("arrived mails whose bodies were not stored judge nothing (nothing waited for the model)", (lambda r: all(r[k] is None for k in r if k != "the-mails-arrived"))(v(dict(base, progress_at_end=P(20, 5, 5))))),
             ("a model still in memory when the window begins judges nothing after the arrival", (lambda r: r["the-mails-arrived"] is True and r["the-model-stays-out-of-memory"] is None)(v(dict(base, graphics_before_window=640.0)))),
             ("one mail embedded in the window is red", v(dict(base, progress_at_end=P(20, 20, 6)))["no-meaning-pass-while-mail-arrives"] is False),
             ("the model in memory in a quarter of the samples is red", v(dict(base, samples=[{"t": i, "graphics_mb": 640.0 if i % 4 == 0 else 3.0, "passes": 0, "rows": 20} for i in range(40)]))["the-model-stays-out-of-memory"] is False),
             ("unreadable memory samples are not judged, never a pass", v(dict(base, samples=[{"t": i, "graphics_mb": None, "passes": 0, "rows": 20} for i in range(40)]))["the-model-stays-out-of-memory"] is None),
             ("a search that takes nothing is red", v(dict(base, progress_after_search=P(20, 20, 5)))["a-search-takes-the-waiting-mail"] is False),
             ("a search after which mail still waits is red", v(dict(base, progress_after_search=P(20, 20, 8)))["a-search-takes-the-waiting-mail"] is False),
             ("the pass lines are read once each, with their two numbers", passes(["x indexer: 3 chunks embedded in this pass; 0 mails and rows wait", "noise", "indexer: 1 chunks embedded in this pass; 7 mails and rows wait"]) == [(3, 0), (1, 7)]),
             ("finish: a red case exits 1", finish([("a", True, ""), ("b", False, "")]) == 1),
             ("finish: nothing judged exits 1", finish([("a", None, "")]) == 1),
             ("finish: all green exits 0", finish([("a", True, ""), ("b", True, "")]) == 0)]
    bad = 0
    for name, ok in cases:
        print("%-4s %s" % ("ok" if ok else "BAD", name)); bad += not ok
    print("%d checks, %d failed, 0 not judged" % (len(cases), bad))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--inner" in argv:
        i = argv.index("--inner")
        return inner(int(argv[i + 1]), int(argv[i + 2]), argv[i + 3])
    def arg(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    bundle = next((x for x in argv if x.endswith(".app")), None) or os.environ.get("WHOOSH_BUNDLE")
    if not bundle:
        print(__doc__); return 2
    return run(bundle, int(arg("--minutes", "15")), int(arg("--every", "60")), int(arg("--unload-s", "0")) or None, "--mutant" in argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
