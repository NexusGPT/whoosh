"""The foot changes WITH the push, never before the page (the lead's design of 20 Nov 17:3x on the film a1-open-first-mail: at the push's first
frame the inbox still filled the screen but the foot already held the mail's keys; the page then slid for 0.39 s).

A film of the move, read frame by frame (ffmpeg; no window: `xcrun simctl io $RIG_UDID recordVideo`, as the lead's film tool):
  the page's band (15 % to 85 % of the height) gives the push's first moving frame and its last;
  the foot's band (the last 10 %) is compared with the film's LAST frame (the end picture):
  M1 foot-not-before-page   at the page's first moving frame the foot is NOT yet the end picture's foot (a cut reads equal at once)
  M3 capsule-after-page    the undo capsule (a dark band above the foot) never stands over a page still moving: in no frame before the page
                           has settled is its place darker than at the move's start (the film a5: it stood at full size mid-slide); judged
                           only when the end picture holds the capsule
  M2 foot-ends-with-page    when the page has settled the foot IS the end picture's foot (no foot left behind)
  M4 sign-with-its-word     a column key never shows one screen's sign with the other screen's word whole (judged on keys whose sign AND
                            word change; the boxes come from the app's own key frames, or --keys for a film already made)

  python3 checks/iphone/lib/footmotion.py                 inside scripts/iphone-rig.sh: films row 0's push (and the way back) and judges both
  python3 checks/iphone/lib/footmotion.py --film <mp4> [--keys "sx0,sy0,sx1,sy1/wx0,wy0,wx1,wy1;..."]
                                                          judges a film already made (the lead's motion-m1 films); --keys: each key's
                                                          sign box / word box in the film's pixels
  python3 checks/iphone/lib/footmotion.py --selftest      two drawn films: the foot eased with the page (green), the foot cut first (red on M1)
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
# MUTANTS: mutant | the case it turns red | the broken copy
# MUT foot-cut-first  | M1 foot-not-before-page | the foot takes the next screen's keys one frame before the page moves (the film a1 of 17:14)
# MUT capsule-mid-slide | M3 capsule-after-page     | the capsule drawn at full size while the page still slides (the film a5 of 17:14)
# MUT foot-left-behind | M2 foot-ends-with-page  | the foot changes only after the page has stopped
# MUT word-before-sign | M4 sign-with-its-word    | the key's word is the next screen's at once while its sign still fades (the Duo film a1 of 17:14)
import glob
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

PAGE_MOVES = 3.0     # mean grey step (0..255) between two frames of the page's band that counts as the page moving
FOOT_SAME = 0.6      # mean grey difference to the end picture's foot under which the foot IS the end foot
FOOT_NOT_YET = 1.0   # ... over which it is NOT yet the end foot
INK_DIFFERS = 60     # grey difference between the two screens' pictures that marks a point of a key's sign or word as changing
PAIR_WHOLE = 0.9     # a key's sign or word at least this far from the start picture to the end picture is the new screen's, whole
PAIR_OLD = 0.35      # ... at most this far: still the old screen's
KEY_CIRCLE_PT = 52   # a column key's circle (duo.css `.k>i`, PhoneMetrics.barButton): the sign's box; the word is under it
ROW0 = "iphone-inbox.list.row.0"
DONE = "iphone-thread.key.way-out"   # the open mail's Done: files the mail, the undo capsule follows


def frames(film, folder):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time", "-of", "csv=p=0", film],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise Unreadable("ffprobe: %s" % out.stderr.strip()[:160])
    pts = [float(x.strip(",")) for x in out.stdout.split() if x.strip(",")]
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", film, "-vsync", "0", os.path.join(folder, "f%04d.png")], capture_output=True, text=True)
    names = sorted(glob.glob(os.path.join(folder, "f*.png")))
    if not names:
        raise Unreadable("ffmpeg made no frame: %s" % r.stderr.strip()[:160])
    return pts[:len(names)] + [pts[-1] if pts else 0.0] * max(0, len(names) - len(pts)), names


def judge_film(film, keys=None, points_h=None):
    """M1 to M3 on the film; with `keys` (each key's sign box and word box: film pixels, or points of a screen `points_h` high), M4 too."""
    from PIL import Image
    folder = tempfile.mkdtemp(prefix="footmotion-")
    try:
        pts, names = frames(film, folder)
        ims = [Image.open(n).convert("L") for n in names]
    finally:
        shutil.rmtree(folder)
    if keys and points_h:
        k = ims[0].size[1] / float(points_h)
        keys = [tuple(tuple(int(round(v * k)) for v in box) for box in key) for key in keys]
    return judge_moves(pts, ims) + ([judge_pairs(pts, ims, keys)] if keys else [])


def app_keys(c):
    """The drawn keys of the screen on top as (sign box, word box) in global points: the key's frame (`measure`), its circle the top
    columnKeyCircle points, its word under it (PhoneFrameKeyButton: the circle, 4 points, the line)."""
    s = c.rows("iphone-frame.state")[0]
    out = []
    for kid in s.get("keys") or []:
        try:
            f = c.measure(kid)["frame"]
        except (Unreadable, KeyError, TypeError):
            continue
        x, y, w, h = (float(f[n]) for n in ("x", "y", "w", "h"))
        if h <= KEY_CIRCLE_PT + 6:
            continue                       # a foot key: no word under its circle
        out.append(((x, y, x + w, y + KEY_CIRCLE_PT), (x, y + KEY_CIRCLE_PT + 2, x + w, y + h)))
    return out, float(s.get("screen_h") or 0)


def progress(start, end, im, box):
    """How far a box of `im` has gone from the start picture to the end picture, read only on the points where the two pictures' ink differs
    (a projection: 0 the start, 1 the end); None when the box does not change."""
    import numpy as np
    x0, y0, x1, y1 = box
    a, b, c = (np.asarray(p.crop(box), dtype=float) for p in (start, end, im))
    m = np.abs(a - b) > INK_DIFFERS
    if m.sum() < 20:
        return None
    return float(((c - a) * (b - a))[m].sum() / ((b - a) ** 2)[m].sum())


def judge_pairs(pts, ims, keys):
    """M4: a key never shows one screen's sign with the other screen's word at full strength (the lead's reading of the Duo film a1, 20 Nov:
    the More key's word whole while its circle still held Compose's sign). Per key whose sign AND word change: in no frame is one of the two
    at the end picture (progress at least PAIR_WHOLE) while the other is still near the start (at most PAIR_OLD), or the reverse."""
    start, end = ims[0], ims[-1]
    bad, judged = [], 0
    for n, (sign, word) in enumerate(keys):
        if progress(start, end, end, sign) is None or progress(start, end, end, word) is None:
            continue
        judged += 1
        for i, im in enumerate(ims):
            ps, pw = progress(start, end, im, sign), progress(start, end, im, word)
            if (pw >= PAIR_WHOLE and ps <= PAIR_OLD) or (ps >= PAIR_WHOLE and pw <= PAIR_OLD):
                bad.append("key %d at %.3f s: sign %.2f of the way, word %.2f" % (n + 1, pts[i], ps, pw))
                break
    if not judged:
        return ("M4 sign-with-its-word", "NOT JUDGED", "no key changes both its sign and its word in this film (%d keys read)" % len(keys))
    return ("M4 sign-with-its-word", "FAIL" if bad else "PASS",
            "; ".join(bad) if bad else "%d keys change sign and word; in no frame is one whole while the other is still the old screen's" % judged)


def judge_moves(pts, ims):
    from PIL import ImageChops
    w, h = ims[0].size
    page, foot = (0, int(h * 0.15), w, int(h * 0.85)), (0, int(h * 0.9), w, h)

    def diff(a, b, box):
        hs = ImageChops.difference(a.crop(box), b.crop(box)).histogram()
        return sum(i * c for i, c in enumerate(hs)) / max(1, sum(hs))
    steps = [diff(ims[i], ims[i - 1], page) for i in range(1, len(ims))]
    moving = [i + 1 for i, s in enumerate(steps) if s > PAGE_MOVES]
    if not moving:
        return [("M1 foot-not-before-page", "NOT JUDGED", "the page never moves in this film"), ("M2 foot-ends-with-page", "NOT JUDGED", "the page never moves"),
                ("M3 capsule-after-page", "NOT JUDGED", "the page never moves")]
    # the push is the longest run of moving frames (a still frame or two inside it allowed); a lone flicker before it (the film's start) is not
    runs, cur = [], [moving[0]]
    for i in moving[1:]:
        if i - cur[-1] <= 3:
            cur.append(i)
        else:
            runs.append(cur)
            cur = [i]
    runs.append(cur)
    run = max(runs, key=lambda r: (r[-1] - r[0], len(r)))
    first, last = run[0], run[-1]
    # the page has SETTLED at the first frame after the run whose next two steps are still (the foot's glass shows the page under it: read at
    # the last moving frame it still carries the page's last shift)
    settle = next((i for i in range(last + 1, len(ims)) if all(s <= 1.0 for s in steps[i:i + 2])), len(ims) - 1)
    end = ims[-1]
    at_first, at_last = diff(ims[first], end, foot), diff(ims[settle], end, foot)
    before = diff(ims[0], end, foot)
    if before <= FOOT_NOT_YET:
        return [("M1 foot-not-before-page", "NOT JUDGED", "the two screens' feet are alike (%.2f): nothing to see" % before),
                ("M2 foot-ends-with-page", "NOT JUDGED", "the two screens' feet are alike")]
    when = lambda i: "%.3f s" % pts[i]
    cap = (int(w * 0.1), int(h * 0.80), int(w * 0.9), int(h * 0.88))

    def dark(im):
        hs = im.crop(cap).histogram()
        return sum(hs[:50]) / max(1, sum(hs))
    start_dark, end_dark = dark(ims[0]), dark(ims[-1])
    if end_dark - start_dark <= 0.3:
        m3 = ("M3 capsule-after-page", "NOT JUDGED", "no capsule in the end picture (dark share %.2f, at the start %.2f)" % (end_dark, start_dark))
    else:
        early = [i for i in range(first, settle) if dark(ims[i]) > start_dark + 0.3]
        m3 = ("M3 capsule-after-page", "FAIL" if early else "PASS",
              ("the capsule stands at %s, before the page settles at %s" % (when(early[0]), when(settle))) if early else
              "the capsule's place stays empty until the page settles at %s (dark share %.2f, at the end %.2f)" % (when(settle), start_dark, end_dark))
    return [("M1 foot-not-before-page", "PASS" if at_first > FOOT_NOT_YET else "FAIL",
             "the page starts moving at %s; the foot then differs from the end foot by %.2f (wanted over %.1f; before the move %.2f)" % (when(first), at_first, FOOT_NOT_YET, before)),
            ("M2 foot-ends-with-page", "PASS" if at_last <= FOOT_SAME else "FAIL",
             "the page moves until %s (%.0f ms) and has settled at %s; the foot then differs from the end foot by %.2f (wanted at most %.1f)" % (
                 when(last), (pts[last] - pts[first]) * 1000, when(settle), at_last, FOOT_SAME)), m3]


def report(res):
    for cid, v, d in res:
        print("%-26s %-10s %s" % (cid, v, d))
    f = sum(1 for r in res if r[1] == "FAIL")
    u = sum(1 for r in res if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(res), f, u))
    return 1 if (f or u or not res) else 0


# ---- the driven film ------------------------------------------------------------------------------------------------------------

def film_move(udid, act, path, before=0.6, after=1.2, start_wait=10.0):
    """Films one move: the recorder is started, the act waits until the recorder SAYS it records (its "Recording started" line, simctl's own
    words) and then `before` more, so the film holds still frames before the act (the build of 20:38: the open film's page moved at
    0.015 s, the film had begun after the tap's effect, and its "before" reading had no room)."""
    rec = subprocess.Popen(["xcrun", "simctl", "io", udid, "recordVideo", "--codec=h264", "--force", path],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    started = recording_started(rec, start_wait)
    if not started:
        rec.kill()
        raise Unreadable("the recorder said no 'Recording started' within %.0f s" % start_wait)
    time.sleep(before)
    act()
    time.sleep(after)
    rec.send_signal(signal.SIGINT)
    try:
        rec.wait(timeout=20)
    except subprocess.TimeoutExpired:
        rec.kill()
        raise Unreadable("the film did not end")
    if not os.path.exists(path):
        raise Unreadable("no film: %s" % (rec.stderr.read().decode()[:160] if rec.stderr else ""))
    return path


def recording_started(rec, limit):
    """True once the recorder's stderr says it records (read line by line, bounded by `limit` seconds)."""
    import select
    end = time.time() + limit
    while time.time() < end:
        ready, _, _ = select.select([rec.stderr], [], [], max(0.0, end - time.time()))
        if not ready:
            break
        line = rec.stderr.readline().decode(errors="replace")
        if not line:
            return False
        if "Recording started" in line:
            return True
    return False


def driven(udid):
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        return [("M1 foot-not-before-page", "NOT JUDGED", "no app socket: %s" % e), ("M2 foot-ends-with-page", "NOT JUDGED", "no app socket")]
    from lib.phonestart import leave_welcome
    leave_welcome(c)
    folder = tempfile.mkdtemp(prefix="footmotion-film-")
    out = []
    try:
        c.send("fixture", "reset")
        time.sleep(1.0)
        film = film_move(udid, lambda: c.click(ROW0), os.path.join(folder, "open.mp4"))
        keys, sh = app_keys(c)             # the open mail's keys, read after the push (a key keeps its place: one box per slot)
        out += [(cid + " (open)", v, d) for cid, v, d in judge_film(film, keys or None, sh or None)]
        time.sleep(0.5)
        # the way back by the open mail's own back (`iphone-thread.back`, as the lead's film a3; its way-out key is Done, which files the mail)
        film = film_move(udid, lambda: c.click("iphone-thread.back"), os.path.join(folder, "back.mp4"))
        keys, sh = app_keys(c)
        out += [(cid + " (back)", v, d) for cid, v, d in judge_film(film, keys or None, sh or None)]
        # a move that HAS a capsule and keys that change sign and word: Done on the open mail (the page leaves, the inbox's keys come back,
        # the undo capsule rises once the page has settled): M3 judges the capsule; M4 judges the keys where they carry words (the Duo's
        # column; the phone's foot keys draw none, so M4 reads NOT JUDGED there by its own words)
        time.sleep(0.5)
        c.click(ROW0)
        time.sleep(1.2)
        film = film_move(udid, lambda: c.click(DONE), os.path.join(folder, "done.mp4"), after=1.6)
        keys, sh = app_keys(c)
        out += [(cid + " (done)", v, d) for cid, v, d in judge_film(film, keys or None, sh or None)]
    except Unreadable as e:
        out.append(("M1 foot-not-before-page", "NOT JUDGED", "the film failed: %s" % e))
    finally:
        shutil.rmtree(folder)
        try:
            c.send("fixture", "reset")
        except Unreadable:
            pass
    return out


# ---- the self-test: two drawn films ---------------------------------------------------------------------------------------------

def drawn_film(path, mode):
    """24 frames at 60 per second: frames 0-5 rest, the page slides in over frames 6-17, then rest. The foot: dark (the first screen's keys)
    to light (the next screen's), eased with the page (`eased`), cut one frame before it (`cut`), or changed after it stopped (`late`)."""
    from PIL import Image, ImageDraw
    folder = tempfile.mkdtemp(prefix="footmotion-draw-")
    w, h, n = 120, 240, 24
    try:
        for i in range(n):
            im = Image.new("L", (w, h), 255)
            d = ImageDraw.Draw(im)
            share = min(1.0, max(0.0, (i - 5) / 12.0))
            x = int(w * (1 - share))
            for y in range(int(h * 0.15), int(h * 0.85), 6):
                d.line([(0, y), (w, y)], fill=80)                     # the first page's lines (80: the film's own grey noise never reads as the capsule's dark)
            d.rectangle([x, int(h * 0.15), w, int(h * 0.85)], fill=150)   # the arriving page
            if mode in ("eased", "capsule-mid-slide", "capsule-after", "word-before-sign"):
                f = share
            elif mode == "cut":
                f = 1.0 if i >= 5 else 0.0
            else:
                f = 1.0 if i >= 19 else 0.0
            d.rectangle([0, int(h * 0.9), w, h], fill=int(40 + 180 * f))
            # a column key above the page's band: its sign (a square, left then right) and its word (a bar, left then right), one screen's
            # pair fading into the next's with the page; `word-before-sign`: the word is the next screen's at once while the sign still fades
            fw = 1.0 if mode == "word-before-sign" and i >= 6 else share
            for (bx, alpha) in ((10, 1 - share), (60, share)):
                d.rectangle([bx, 4, bx + 30, 18], fill=int(255 - 215 * alpha))
            for (bx, alpha) in ((10, 1 - fw), (60, fw)):
                d.rectangle([bx, 24, bx + 40, 32], fill=int(255 - 215 * alpha))
            if mode == "capsule-mid-slide" and i >= 8 or mode == "capsule-after" and i >= 19:
                # the dark undo capsule, under the page's band, across the capsule's whole band (its dark share clear of the 0.3 margin)
                d.rectangle([int(w * 0.1), int(h * 0.851) + 1, int(w * 0.9) + 1, int(h * 0.88) + 1], fill=0)
            im.save(os.path.join(folder, "d%03d.png" % i))
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "60", "-i", os.path.join(folder, "d%03d.png"), "-pix_fmt", "yuv420p",
                            "-vf", "scale=120:240", path], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("ffmpeg: %s" % r.stderr[:200])
    finally:
        shutil.rmtree(folder)


DRAWN_KEY = [((0, 0, 120, 21), (0, 22, 120, 34))]   # the drawn film's key: its sign's box, its word's box (pixels)


def selftest():
    folder = tempfile.mkdtemp(prefix="footmotion-self-")
    bad = 0
    try:
        for mode, red in (("eased", None), ("cut", "M1 foot-not-before-page"), ("late", "M2 foot-ends-with-page"), ("capsule-after", None),
                          ("capsule-mid-slide", "M3 capsule-after-page"), ("word-before-sign", "M4 sign-with-its-word")):
            path = os.path.join(folder, mode + ".mp4")
            drawn_film(path, mode)
            res = judge_film(path, DRAWN_KEY)
            fails = [c for c, v, _ in res if v == "FAIL"]
            ok = (not fails and all(v in ("PASS", "NOT JUDGED") for _, v, _ in res)
                  and (mode != "capsule-after" or dict((c, v) for c, v, _ in res).get("M3 capsule-after-page") == "PASS")) if red is None else fails == [red]
            bad += 0 if ok else 1
            print("%-6s %s  %s" % (mode, "as expected" if ok else "NOT as expected", "; ".join("%s %s" % (c, v) for c, v, _ in res)))
    finally:
        shutil.rmtree(folder)
    print("selftest: %s" % ("the eased film green, the cut red on M1, the late foot red on M2, the capsule after the page green, mid-slide red on M3, "
                            "the word before its sign red on M4"
                            if not bad else "%d problem(s)" % bad))
    print("%d checks, %d failed, 0 not judged" % (6, bad))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--film" in argv:
        keys = None
        if "--keys" in argv:
            keys = [tuple(tuple(int(v) for v in b.split(",")) for b in k.split("/")) for k in argv[argv.index("--keys") + 1].split(";") if k]
        return report(judge_film(argv[argv.index("--film") + 1], keys))
    udid = os.environ.get("RIG_UDID", "")
    if not udid:
        return report([("M1 foot-not-before-page", "NOT JUDGED", "RIG_UDID is not set: run inside scripts/iphone-rig.sh"),
                       ("M2 foot-ends-with-page", "NOT JUDGED", "RIG_UDID is not set")])
    return report(driven(udid))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
