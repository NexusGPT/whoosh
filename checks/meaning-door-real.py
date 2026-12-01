#!/usr/bin/env python3
"""The search model's Download door, to its end, on the REAL core (item "Build the download door of the meaning model", 17 Nov 2026).

The fixture-core cases (checks/settingsaimac-check.py J5.9/meaning-*) prove the row: progress, failure and Retry, Cancel, a relaunch.
They download five small files into a copy whose engine is a stand-in. This check proves what they cannot: the real file list
(MlxModelSpec.embeddingGemma2: seven files, 1.5 GB, a SHA-256 each) downloaded by the row's own button, the engine given the model
with no relaunch, and the meaning index and the Sources page leaving zero.

It starts the local mail fake (checks/realcore_mailfake.py) and a loopback file server over the model folder named by
WHOOSH_EMBED_WEIGHTS, launches the hidden rig copy with the REAL core and NO model (the copy gets only WHOOSH_RIG_EMBED_BASE, a loopback
address: MeaningModelRig refuses any other), adds the local account through the sheet, clicks `mac-settings-ai.meaning.download` and reads.

  WHOOSH_EMBED_WEIGHTS=<model folder> python3 checks/meaning-door-real.py <bundle> [--shots <folder>]
  python3 checks/meaning-door-real.py --selftest

Cases (each judged, or NOT JUDGED with its reason when the run did not reach it):
  the-copy-starts-without-the-model          row "notDownloaded", engine word not "handed", every body stored, 0 mails in the meaning index
  the-download-shows-moving-figures          "downloading" on the first read after the click, then at least MOVES rising figures
  the-download-ends-ready-with-every-byte    row "ready" with the file list's total; the folder holds each file at its size, no part, no marker
  the-engine-gets-the-model-with-no-relaunch engine word "handed" within HANDED_WAIT_S of "ready"; the copy's pid is the one it started with
  the-meaning-index-leaves-zero              every stored body is in the meaning index, and the engine wrote a pass line
  sources-leaves-zero-percent                Settings, Replies, Sources: the account's Inbox reads "up to date" (it read a percentage before)
  sources-lists-the-account-and-its-folders  the same page's rows hold one account line and its Inbox, switched on (and its Sent, on, when the server has one):
                                             the owner's of 10 Nov (the page said "No mail account yet" with one working account)

The last line is `N checks, M failed, K not judged`. Exit 1 on a red case or when nothing was judged.
The launch is scripts/launch-one.sh: the rig copy, hidden (exit 75 from it = BUSY: wait and retry, never kill).
Nothing here reaches a network: the mail servers and the file server listen on 127.0.0.1 only, and the model folder is only read."""
import glob
import http.server
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
sys.path.insert(0, os.path.join(ROOT, "checks"))

INBOX_AT_START = 5
STORE_WAIT_S = 180            # the account's five bodies stored
NO_MODEL_HOLD_S = 6           # with no model nothing may reach the meaning index in this time
DOWNLOAD_WAIT_S = 300         # 1.5 GB from this Mac, hashed as it arrives
HANDED_WAIT_S = 30            # "ready" to the engine's "handed"
INDEX_WAIT_S = 300            # the model loads once, then five mails
MOVES = 3                     # distinct rising figures a slow enough download must show
PIECE = 4 << 20               # the file server's piece
PIECE_SLEEP_S = 0.03          # between the pieces of a file over BIG: 1.5 GB lasts about 11 s more, several of the row's 250 ms ticks
BIG = 100 << 20
MR = "mac-settings-ai.meaning"
SOURCES = "mac-settings-replies.sources"
OPEN_AI = "mac-palette.result.ai-settings"
AI_PANE_ROW = "mac-settings-window.pane-row.ai"   # the sidebar row of the page that holds the search model's row (its button, its bar, its Cancel)
FILES = ["config.json", "tokenizer_config.json", "preprocessor_config.json", "processor_config.json", "tokenizer.model", "tokenizer.json", "model.safetensors"]
PASS_LINE = " chunks embedded in this pass; "


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- the loopback file server (127.0.0.1 only, reads one folder)
def serve(folder):
    """GET and HEAD of the model's own files, with Range (the app resumes a part). Any other path is a 404. Returns (server, log)."""
    log = {"GET": 0, "HEAD": 0, "paths": set(), "bytes": 0}

    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _answer(self, head):
            name = self.path.split("?", 1)[0].lstrip("/")
            log["HEAD" if head else "GET"] += 1
            log["paths"].add(name)
            path = os.path.join(folder, name)
            if name not in FILES or not os.path.isfile(path):
                self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
            size, start = os.path.getsize(path), 0
            rng = self.headers.get("Range") or ""
            if rng.startswith("bytes=") and rng[6:].split("-")[0].isdigit():
                start = min(int(rng[6:].split("-")[0]), size)
            self.send_response(206 if start else 200)
            if start:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, size - 1, size))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size - start))
            self.end_headers()
            if head:
                return
            try:
                with open(path, "rb") as f:
                    f.seek(start)
                    while True:
                        piece = f.read(PIECE)
                        if not piece:
                            break
                        self.wfile.write(piece)
                        log["bytes"] += len(piece)
                        if size > BIG:
                            time.sleep(PIECE_SLEEP_S)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_HEAD(self):
            self._answer(True)

        def do_GET(self):
            self._answer(False)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, log


def engine_lines():
    d = os.environ.get("D") or os.environ.get("WHOOSH_SOCKET_DIR") or ""
    out = []
    for p in sorted(set(glob.glob(os.path.join(d, "**", "core.log"), recursive=True) + glob.glob(os.path.join(d, "app.out")))):
        try:
            out += open(p, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            pass
    return out


def model_folder():
    d = os.environ.get("D") or os.environ.get("WHOOSH_SOCKET_DIR") or ""
    hits = glob.glob(os.path.join(d, "models", "embeddinggemma-2", "*"))
    return hits[0] if hits else os.path.join(d, "models", "embeddinggemma-2")


def folder_listing():
    base, out = model_folder(), {}
    for b, _d, files in os.walk(base):
        for f in files:
            p = os.path.join(b, f)
            out[os.path.relpath(p, base)] = os.path.getsize(p)
    return out


def rig_pid():
    d = os.environ.get("D") or os.environ.get("WHOOSH_SOCKET_DIR") or ""
    try:
        return int(open(os.path.join(d, "rig.pid")).read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


# ---------------------------------------------------------------- the inner drive (runs inside launch-one, with the socket)
def inner(shots):
    rc = _load("realcore_check_for_door", "checks/realcore-check.py")
    from lib.ctl import Ctl, Unreadable  # noqa: E402
    import realcore_mailfake as fake  # noqa: E402
    A, a = rc.A, {}
    c = Ctl().connect()
    a["pid_start"] = rig_pid()

    def safe(fn, default=None):
        try:
            return fn()
        except Exception as e:      # noqa: BLE001
            return default if default is not None else {"error": str(e)[:200]}

    def meaning():
        r = (c.rows(MR) or [{}])[0]
        return {k: r.get(k) for k in ("state", "received", "total", "bytes", "button", "cancel", "words")}

    def background():
        r = (c.rows("mac-main.background") or [{}])[0]
        return {k: r.get(k) for k in ("embedder", "model", "handovers", "crawl")}

    def progress():
        p = safe(lambda: rc.crawl_progress(c), {})
        return None if not p or "bodies" not in p else {k: p[k] for k in ("messages", "bodies", "indexed")}

    def sources():
        return [{k: r.get(k) for k in ("name", "enabled", "count", "progress")} for r in safe(lambda: c.rows(SOURCES), []) if isinstance(r, dict) and r.get("kind") == "mail_folder"]

    def picture(name):
        """The Settings window on its AI and agents page, as it stands, kept under `name`. main210: `shot mac-settings-ai` drew the Decisions page
        (that surface id maps to the Decisions pane), three times the same picture. Now the page is selected by its sidebar row and the OPEN
        window is photographed (`shot <name> window:<id>` moves nothing); the window's id is read from the app's own list of open windows."""
        if not shots:
            return None
        a.setdefault("picture_steps", {})[name] = safe(lambda: (c.click(AI_PANE_ROW), "ok")[1], "refused")
        if not a.get("settings_window"):
            try:
                c.send("shot", name, "window:?")
            except Unreadable as e:
                found = re.findall(r"(mac-settings[\w.-]*)\|", str(e))
                a["settings_window"], a["open_windows"] = (found[0] if found else None), str(e)[-240:]
        if not a.get("settings_window"):
            return "no Settings window is open: %s" % a.get("open_windows")
        time.sleep(0.4)                                 # the page's own insert animation (WhooshMotion.rowInsert) ends before the picture
        got = safe(lambda: c.send("shot", name, "window:" + a["settings_window"]))
        path = got.get("path") if isinstance(got, dict) else None
        if path and os.path.isfile(path):
            os.makedirs(shots, exist_ok=True)
            shutil.copy(path, os.path.join(shots, name + ".png"))
            return os.path.join(shots, name + ".png")
        return str(got)[:160]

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
    safe(lambda: c.click(A + ".done"))

    # every body stored, and no model: nothing reaches the meaning index
    t0, p = time.time(), None
    while time.time() - t0 < STORE_WAIT_S:
        p = progress()
        if p and p["bodies"] >= INBOX_AT_START:
            break
        time.sleep(1)
    a["store_s"] = round(time.time() - t0, 1)
    a["start"] = {"row": safe(meaning), "background": safe(background), "progress": p, "sources": sources(), "folder": folder_listing()}
    time.sleep(NO_MODEL_HOLD_S)
    a["start_after_hold"] = progress()

    # the row's own button
    a["open_ai"] = safe(lambda: (c.click(OPEN_AI), "ok")[1])
    a["picture_missing"] = picture("meaning-door-1-missing")
    t0 = time.time()
    try:
        c.click(MR + ".download")
        a["click"] = "ok"
    except Unreadable as e:
        a["click"] = "refused: %s" % e
    reads, r, shot_done = [], {}, False
    while time.time() - t0 < DOWNLOAD_WAIT_S:
        r = safe(meaning)
        reads.append((round(time.time() - t0, 2), r.get("state"), r.get("received")))
        if r.get("state") == "downloading" and not shot_done and (r.get("received") or 0) > BIG:
            a["picture_downloading"], shot_done = picture("meaning-door-2-downloading"), True
        if r.get("state") in ("ready", "failed"):
            break
        time.sleep(0.25)
    a["download_s"], a["end_row"] = round(time.time() - t0, 1), r
    figs = [x for _t, s, x in reads if s == "downloading" and isinstance(x, (int, float))]
    a["first_read"], a["reads"], a["figures"] = reads[0] if reads else None, len(reads), sorted(set(figs))[:3] + sorted(set(figs))[-3:]
    a["distinct_figures"], a["rising"] = len(set(figs)), figs == sorted(figs)
    a["folder_after"] = folder_listing()

    # the engine gets the model with no relaunch
    t1, bg = time.time(), {}
    while time.time() - t1 < HANDED_WAIT_S:
        bg = safe(background)
        if bg.get("embedder") == "handed":
            break
        time.sleep(0.5)
    a["handed_s"], a["background_after"] = round(time.time() - t1, 1), bg

    # the meaning index leaves zero, and the Sources page with it
    t2, pz, first = time.time(), None, None
    while time.time() - t2 < INDEX_WAIT_S:
        pz = progress()
        if pz and pz["indexed"] > 0 and first is None:
            first = round(time.time() - t2, 1)
        if pz and pz["bodies"] >= INBOX_AT_START and pz["indexed"] >= pz["bodies"]:
            break
        time.sleep(1)
    a["index_s"], a["first_indexed_s"], a["progress_end"] = round(time.time() - t2, 1), first, pz
    time.sleep(1.5)                                     # the page's own re-read after the engine's event (RepliesEvents.reloadSoon)
    a["sources_end"] = sources()
    a["sources_all"] = [{k: r.get(k) for k in ("kind", "name", "enabled", "line", "count", "progress")} for r in safe(lambda: c.rows(SOURCES), []) if isinstance(r, dict)]
    a["picture_ready"] = picture("meaning-door-3-ready")
    lines = engine_lines()
    a["pass_lines"] = sum(1 for l in lines if PASS_LINE in l)
    a["pid_end"], a["row_end"] = rig_pid(), safe(meaning)
    print("ANSWER " + json.dumps(a))
    return 0


# ---------------------------------------------------------------- the verdicts
def judge(a, sizes):
    """sizes: {file: bytes} of the folder that was served (the file list the copy asked for)."""
    total, out = sum(sizes.values()), []
    st = a.get("start") or {}
    row0, bg0, p0, hold = st.get("row") or {}, st.get("background") or {}, st.get("progress") or {}, a.get("start_after_hold") or {}
    known = (row0.get("state") == "notDownloaded" and bg0.get("embedder") != "handed" and p0.get("bodies", 0) >= INBOX_AT_START
             and hold.get("indexed") == 0 and not st.get("folder"))
    out.append(("the-copy-starts-without-the-model", "PASS" if known else "FAIL",
                "row %r, engine word %r, engine figures %r then %r after %d s, model folder %r" % (row0.get("state"), bg0.get("embedder"), p0, hold, NO_MODEL_HOLD_S, sorted(st.get("folder") or {}))))
    if not known:
        why = "the copy did not start without the model: nothing below proves a download"
        return out + [(n, "NOT JUDGED", why) for n in ("the-download-shows-moving-figures", "the-download-ends-ready-with-every-byte",
                                                       "the-engine-gets-the-model-with-no-relaunch", "the-meaning-index-leaves-zero", "sources-leaves-zero-percent",
                                                       "sources-lists-the-account-and-its-folders")]
    first = a.get("first_read") or [None, None, None]
    moving = a.get("click") == "ok" and first[1] == "downloading" and a.get("distinct_figures", 0) >= MOVES and a.get("rising") is True
    out.append(("the-download-shows-moving-figures", "PASS" if moving else "FAIL",
                "the click was answered %r; first read %r; %s distinct figures over %s reads, rising %s (first and last: %r)" % (
                    a.get("click"), first, a.get("distinct_figures"), a.get("reads"), a.get("rising"), a.get("figures"))))
    end, folder = a.get("end_row") or {}, a.get("folder_after") or {}
    whole = {f: folder.get(f) for f in sizes}
    extra = sorted(f for f in folder if f.endswith(".part") or os.path.basename(f) == ".download-in-flight")
    ready = end.get("state") == "ready" and end.get("bytes") == total and whole == sizes and not extra
    out.append(("the-download-ends-ready-with-every-byte", "PASS" if ready else "FAIL",
                "row %r with %r bytes after %s s (the file list is %d bytes); files not at their size %r; parts or marker left %r; row words %r" % (
                    end.get("state"), end.get("bytes"), a.get("download_s"), total, sorted(f for f in sizes if whole[f] != sizes[f]), extra, (end.get("words") or "")[:120])))
    if not ready:
        why = "the download did not end ready: the engine was given nothing"
        return out + [(n, "NOT JUDGED", why) for n in ("the-engine-gets-the-model-with-no-relaunch", "the-meaning-index-leaves-zero", "sources-leaves-zero-percent",
                                                       "sources-lists-the-account-and-its-folders")]
    bg = a.get("background_after") or {}
    handed = bg.get("embedder") == "handed" and a.get("pid_start") is not None and a.get("pid_start") == a.get("pid_end")
    out.append(("the-engine-gets-the-model-with-no-relaunch", "PASS" if handed else "FAIL",
                "engine word %r %s s after ready (limit %d s); the copy's pid %r at the start, %r at the end" % (bg.get("embedder"), a.get("handed_s"), HANDED_WAIT_S, a.get("pid_start"), a.get("pid_end"))))
    pz = a.get("progress_end") or {}
    indexed = pz.get("bodies", 0) >= INBOX_AT_START and pz.get("indexed", -1) >= pz.get("bodies", 0) and a.get("pass_lines", 0) >= 1
    out.append(("the-meaning-index-leaves-zero", "PASS" if indexed else "FAIL",
                "engine figures %r after %s s (first mail indexed after %r s); %s pass line(s) in the engine's log" % (pz, a.get("index_s"), a.get("first_indexed_s"), a.get("pass_lines"))))
    inbox = lambda rows: next((r for r in rows or [] if str(r.get("name", "")).lower() == "inbox"), None)
    s0, s1 = inbox(st.get("sources")), inbox(a.get("sources_end"))
    if s0 is None or s1 is None:
        out.append(("sources-leaves-zero-percent", "NOT JUDGED", "the Sources rows hold no Inbox folder (start %r, end %r)" % (st.get("sources"), a.get("sources_end"))))
    else:
        left = s1.get("progress") == "up to date" and s0.get("progress") != "up to date"
        out.append(("sources-leaves-zero-percent", "PASS" if left else "FAIL", "the Inbox line read %r before the download and %r after the index" % (s0.get("progress"), s1.get("progress"))))
    rows = a.get("sources_all") or []
    accounts = [r for r in rows if r.get("kind") == "account"]
    folders = {str(r.get("name", "")).lower(): r.get("enabled") for r in rows if r.get("kind") == "mail_folder"}
    listed = len(accounts) == 1 and folders.get("inbox") is True and folders.get("sent", True) is True
    out.append(("sources-lists-the-account-and-its-folders", "PASS" if listed else "FAIL",
                "%d account line(s) %r; mail folders and their switches %r" % (len(accounts), [r.get("line") for r in accounts], folders)))
    return out


def finish(rows):
    for name, verdict, detail in rows:
        print("%s %s: %s" % (verdict, name, detail))
    failed, nj = sum(v == "FAIL" for _n, v, _d in rows), sum(v == "NOT JUDGED" for _n, v, _d in rows)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, nj))
    return 1 if failed or nj == len(rows) else 0


def run(bundle, shots):
    import realcore_mailfake as fake
    weights = os.environ.get("WHOOSH_EMBED_WEIGHTS")
    if not weights or not all(os.path.isfile(os.path.join(weights, f)) for f in FILES):
        print("meaning-door-real: no model folder with the seven files (WHOOSH_EMBED_WEIGHTS): there is nothing to serve")
        print("1 checks, 0 failed, 1 not judged"); return 1
    weights = os.path.realpath(weights)
    sizes = {f: os.path.getsize(os.path.join(weights, f)) for f in FILES}
    try:
        mail, imap, smtp = fake.start(0, 0, inbox=INBOX_AT_START)
        srv, log = serve(weights)
    except OSError as e:
        print("the local servers did not start: %s" % e); print("1 checks, 0 failed, 1 not judged"); return 1
    ports = "%d:%d" % (imap.server_address[1], smtp.server_address[1])
    base = "http://127.0.0.1:%d/" % srv.server_address[1]
    # WHOOSH_RIG_POWER: the copy's battery and heat reading, scripted (BackgroundWork.rigPower): on battery under 50 % the engine holds its indexing,
    # and "the meaning index leaves zero" must not depend on whether this Mac is plugged in. A build from before the switch ignores it.
    extra = ["WHOOSH_RIG_HIDDEN=1", "WHOOSH_CORE_PLAIN_LOOPBACK=1", "WHOOSH_CORE_CHECK_SERVERS=" + ports, "WHOOSH_RIG_EMBED_BASE=" + base,
             "WHOOSH_RIG_POWER=100,charging,nominal"]
    print("meaning-door-real: the copy has no model; the file server at %s holds %d files, %d bytes; machine load %.1f" % (base, len(sizes), sum(sizes.values()), os.getloadavg()[0]))
    env = dict(os.environ, WHOOSH_RIG_HIDDEN="1", LAUNCH_ENV=" ".join(extra))
    for k in ("WHOOSH_FIXTURE_CORE", "WHOOSH_RIG_EMBED_PORT", "WHOOSH_EMBED_WEIGHTS"):      # the copy must not find the model anywhere but through its button
        env.pop(k, None)
    cmd = ["sh", os.path.join(ROOT, "scripts", "launch-one.sh"), bundle, "--", "--rig-hidden",
           "sh", "-c", 'WHOOSH_SOCKET_DIR="$D" python3 "$0" --inner "%s"' % (shots or ""), os.path.abspath(__file__)]
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    imap.shutdown(); smtp.shutdown(); srv.shutdown()
    out = r.stdout + r.stderr
    line = next((l for l in out.splitlines() if l.startswith("ANSWER ")), None)
    print("meaning-door-real: launcher exit %d; the file server was asked %d GET and %d HEAD for %s and sent %d bytes; %s" % (
        r.returncode, log["GET"], log["HEAD"], sorted(log["paths"]), log["bytes"], next((l for l in out.splitlines() if l.startswith("instances:")), "")))
    if line is None:
        print(out.rstrip()[-3000:])
        if r.returncode == 75:
            print("BUSY: another drive holds the rig lock; wait and retry, never kill")
        print("1 checks, 0 failed, 1 not judged"); return 1
    a = json.loads(line[len("ANSWER "):])
    print("meaning-door-real: bodies stored after %s s; download %s s; handed %s s after ready; index %s s; pictures %r" % (
        a.get("store_s"), a.get("download_s"), a.get("handed_s"), a.get("index_s"), [a.get(k) for k in ("picture_missing", "picture_downloading", "picture_ready")]))
    return finish(judge(a, sizes))


def selftest():
    """The verdicts on made-up answers: a good run passes every case; each broken answer turns its own case red (or stops the judging where it must)."""
    sizes = {"config.json": 10, "model.safetensors": 990}
    good = {"click": "ok", "pid_start": 7, "pid_end": 7, "first_read": [0.1, "downloading", 0], "reads": 40, "distinct_figures": 9, "rising": True, "figures": [0, 400, 990],
            "start": {"row": {"state": "notDownloaded"}, "background": {"embedder": "missing"}, "progress": {"messages": 5, "bodies": 5, "indexed": 0},
                      "sources": [{"name": "Inbox", "progress": "0%"}], "folder": {}},
            "start_after_hold": {"messages": 5, "bodies": 5, "indexed": 0},
            "end_row": {"state": "ready", "bytes": 1000}, "folder_after": {"config.json": 10, "model.safetensors": 990, "ready.json": 80},
            "background_after": {"embedder": "handed"}, "handed_s": 0.6, "progress_end": {"messages": 5, "bodies": 5, "indexed": 5}, "pass_lines": 1,
            "sources_end": [{"name": "Inbox", "progress": "up to date"}],
            "sources_all": [{"kind": "account", "line": "2 folders"}, {"kind": "mail_folder", "name": "Inbox", "enabled": True}, {"kind": "mail_folder", "name": "Sent", "enabled": True}]}

    def broken(**change):
        b = json.loads(json.dumps(good))
        for k, v in change.items():
            if isinstance(v, dict) and isinstance(b.get(k), dict):
                b[k].update(v)
            else:
                b[k] = v
        return b
    cases = [
        ("a good run", good, {}),
        ("the model was already there", broken(start={"row": {"state": "ready"}}), {"the-copy-starts-without-the-model": "FAIL", "the-download-shows-moving-figures": "NOT JUDGED"}),
        ("mail indexed with no model", broken(start_after_hold={"indexed": 2}), {"the-copy-starts-without-the-model": "FAIL"}),
        ("the click showed nothing", broken(first_read=[0.1, "notDownloaded", None]), {"the-download-shows-moving-figures": "FAIL"}),
        ("one figure only", broken(distinct_figures=1), {"the-download-shows-moving-figures": "FAIL"}),
        ("the download failed", broken(end_row={"state": "failed"}), {"the-download-ends-ready-with-every-byte": "FAIL", "the-engine-gets-the-model-with-no-relaunch": "NOT JUDGED"}),
        ("a file is short", broken(folder_after={"model.safetensors": 500}), {"the-download-ends-ready-with-every-byte": "FAIL"}),
        ("a part is left", broken(folder_after={"model.safetensors.part": 3}), {"the-download-ends-ready-with-every-byte": "FAIL"}),
        ("the engine was not given the model", broken(background_after={"embedder": "missing"}), {"the-engine-gets-the-model-with-no-relaunch": "FAIL"}),
        ("the copy was relaunched", broken(pid_end=8), {"the-engine-gets-the-model-with-no-relaunch": "FAIL"}),
        ("the index stays at zero", broken(progress_end={"indexed": 0}), {"the-meaning-index-leaves-zero": "FAIL"}),
        ("no pass line", broken(pass_lines=0), {"the-meaning-index-leaves-zero": "FAIL"}),
        ("Sources stays on a percentage", broken(sources_end=[{"name": "Inbox", "progress": "0%"}]), {"sources-leaves-zero-percent": "FAIL"}),
        ("Sources has no Inbox", broken(sources_end=[]), {"sources-leaves-zero-percent": "NOT JUDGED"}),
        ("Sources lists no account", broken(sources_all=[]), {"sources-lists-the-account-and-its-folders": "FAIL"}),
        ("the Inbox is switched off", broken(sources_all=[{"kind": "account", "line": "1 folder"}, {"kind": "mail_folder", "name": "Inbox", "enabled": False}]), {"sources-lists-the-account-and-its-folders": "FAIL"}),
        ("the Sent folder is switched off", broken(sources_all=[{"kind": "account", "line": "2 folders"}, {"kind": "mail_folder", "name": "Inbox", "enabled": True}, {"kind": "mail_folder", "name": "Sent", "enabled": False}]), {"sources-lists-the-account-and-its-folders": "FAIL"}),
    ]
    bad = 0
    for label, answer, expect in cases:
        got = {n: v for n, v, _d in judge(answer, sizes)}
        want = {n: "PASS" for n in got}
        want.update(expect)
        if "the-copy-starts-without-the-model" in expect and expect["the-copy-starts-without-the-model"] == "FAIL":
            want.update({n: "NOT JUDGED" for n in got if n != "the-copy-starts-without-the-model"})
        if expect.get("the-download-ends-ready-with-every-byte") == "FAIL":
            want.update({n: "NOT JUDGED" for n in ("the-engine-gets-the-model-with-no-relaunch", "the-meaning-index-leaves-zero", "sources-leaves-zero-percent", "sources-lists-the-account-and-its-folders")})
        ok = got == want
        bad += 0 if ok else 1
        print("%s  %s%s" % ("ok " if ok else "BAD", label, "" if ok else ": got %r, wanted %r" % (got, want)))
    print("selftest: %d cases, %d wrong" % (len(cases), bad))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--inner" in argv:
        return inner(argv[argv.index("--inner") + 1] or None)
    shots = argv[argv.index("--shots") + 1] if "--shots" in argv else None
    bundle = next((x for x in argv if x.endswith(".app")), None) or os.environ.get("WHOOSH_BUNDLE")
    if not bundle or not os.path.isdir(bundle):
        print(__doc__); return 2
    return run(bundle, shots and os.path.abspath(shots))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
