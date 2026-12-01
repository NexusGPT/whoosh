"""Every key of the closed Duo's column is the same 52 glass circle, menu keys included (duo.css `.k>i{width:52px;height:52px}`).

The real closed Duo (15:48) drew the inbox's Filter, and in selection the More key, as a glass of about 68 round its own word: a key that opens a
menu took the system's menu container. The socket cannot see that glass (the key's frame and the circle's own box were unchanged), so this check
reads the PIXELS: the device's own picture (`xcrun simctl io $RIG_UDID screenshot`, no window), and for each key the widest run of non-ground
pixels across the rows of its circle (the key's measured frame, top 52 points), around the frame's centre.

  K1 inbox-keys        the inbox at rest: Mailboxes, Filter (a menu), Select, Compose
  K2 selection-keys    Select pressed: the selection's keys, More (a menu) included
  K3 open-mail-keys    the first mail open: Back, Done, the rocker (one cap), Snooze, More
A key passes at most 55 points wide (52 drawn, its hairline and antialiasing); NOT JUDGED off the closed Duo's column (the frame's `mode`).

  python3 checks/iphone/lib/keycircles.py                    inside scripts/iphone-rig.sh (RIG_UDID, WHOOSH_SOCKET_DIR), on the closed Duo
  python3 checks/iphone/lib/keycircles.py --selftest         a stand-in phone and drawn pictures: clean green, each MUTANT red on its case
  python3 checks/iphone/lib/keycircles.py --picture <png> <key centre x pt> <frame top pt>...   one stored picture, its keys named by hand
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
# MUTANTS: mutant | the case it turns red | the broken copy
# MUT filter-glass    | K1 inbox-keys      | the menu key's label holds its word: the glass is 68 round the circle and the word (the 15:48 picture)
# MUT more-glass      | K2 selection-keys  | the selection's More, a menu key, drawn the same way
# MUT pair-wide       | K3 open-mail-keys  | the rocker's cap drawn wider than a key (the cap's glass round its note)
# MUT duo-no-display  | K0 duo-picture-display | the Duo's picture taken with no display (the device answers 'Invalid argument': nothing judged)
import os
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

FRAME = "iphone-frame.state"
CIRCLE = 52.0
MAX_W = 55.0
SURFACE = "iphone-inbox"
SELECT = SURFACE + ".key.tools.1"
WAIT_S = 10.0


# ---- pictures ---------------------------------------------------------------------------------------------------------------------

def gray_rows(path):
    """(width, height, rows of grey values 0..255). Pillow when present; else the stdlib decoder (8-bit RGB or RGBA, no interlace)."""
    try:
        from PIL import Image
        im = Image.open(path).convert("L")
        w, h = im.size
        data = im.tobytes()
        return w, h, [data[y * w:(y + 1) * w] for y in range(h)]
    except ImportError:
        pass
    data = open(path, "rb").read()
    pos, idat, w, h, ct = 8, b"", 0, 0, 0
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, ct, _, _, il = struct.unpack(">IIBBBBB", body[:13])
            if depth != 8 or ct not in (2, 6) or il:
                raise ValueError("not an 8-bit RGB or RGBA PNG without interlace")
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    bpp = 4 if ct == 6 else 3
    raw, stride, out, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        out.append(bytes((line[i] * 299 + line[i + 1] * 587 + line[i + 2] * 114) // 1000 for i in range(0, stride, bpp)))
        prev = line
    return w, h, out


def write_gray_png(path, w, h, rows):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    def chunk(k, d):
        return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def run_width(rows, w, cx, y, run=6, tol=1):
    """Pixels from the first to the last non-ground pixel around cx on row y; ground = the row's pixel at the screen's far edge; the run
    stops after `run` ground pixels in a row (the gaps inside a sign are shorter)."""
    line = rows[y]
    ground = line[w - 3]
    def edge(step):
        x, n = cx, 0
        while 0 < x < w - 1:
            x += step
            n = n + 1 if abs(line[x] - ground) <= tol else 0
            if n >= run:
                return x - step * run
        return x
    return edge(1) - edge(-1) + 1


def circle_width(pic, scale, frame):
    """The widest run, in points, over the rows of the key's circle (the frame's top CIRCLE points), around the frame's centre."""
    w, h, rows = pic
    cx = int((frame["x"] + frame["w"] / 2) * scale)
    top, bottom = int(frame["y"] * scale) + 1, int((frame["y"] + min(CIRCLE, frame["h"])) * scale) - 1
    if not (0 < cx < w and 0 <= top < bottom < h):
        return None
    return max(run_width(rows, w, cx, y) for y in range(top, bottom, max(1, int(scale)))) / scale


# ---- the driven sets --------------------------------------------------------------------------------------------------------------

def settle(c, read, secs=WAIT_S):
    """Until two reads 0.6 s apart agree (the stack's settle time is 450 ms)."""
    end, last = time.time() + secs, None
    while time.time() < end:
        now = read()
        if now == last:
            return now
        last = now
        time.sleep(0.6)
    return last


# a launch whose box is shrunk in an iPhone window (the stand-in): its pictures are not the Duo's (lead, 20 Nov), never read as a pass
NOT_DUO = "NOT A DUO PICTURE: the box is shrunk inside an iPhone window"


def judge_set(c, shoot, name):
    s = settle(c, lambda: c.rows(FRAME)[0])
    if s.get("mode") != "column":
        raise Unreadable("not judged: the frame draws %r (the column needs the closed Duo with the system's column)" % s.get("mode"))
    frames = {}
    for k in s["keys"]:
        try:
            frames[k] = c.measure(k)["frame"]
        except Unreadable:
            pass
    if not frames:
        raise Unreadable("not judged: no key of %s answers `measure`" % s["keys"])
    screen_w = float(s.get("column_x", 0)) + float(s.get("column_w", 0))
    path = shoot(name)
    pic = gray_rows(path)
    scale = round(pic[0] / screen_w) if screen_w else 0
    if not scale:
        raise Unreadable("not judged: the frame serves no column box to scale the picture by")
    got = {k.rsplit(".key.", 1)[-1]: circle_width(pic, scale, f) for k, f in frames.items()}
    wide = {k: round(v, 1) for k, v in got.items() if v is None or v > MAX_W}
    missing = [k for k in s["keys"] if k not in frames]
    shrunk = "" if float(s.get("scale") or 1) >= 1 else "%s (scale %.2f): " % (NOT_DUO, float(s["scale"]))
    return not wide and not missing and not shrunk, "%s%s: circles %s pt%s%s" % (
        shrunk, s["surface"], {k: round(v, 1) for k, v in got.items() if v is not None}, "; wider than %g: %s" % (MAX_W, wide) if wide else "",
        "; not measured: %s" % missing if missing else "")


def cases(c, shoot):
    out = []
    def case(cid, fn):
        try:
            ok, d = fn()
            out.append((cid, "PASS" if ok else "FAIL", d))
        except Unreadable as e:
            out.append((cid, "NOT JUDGED", str(e)))
    def inbox():
        c.send("fixture", "reset")
        return judge_set(c, shoot, "keycircles-inbox")
    def selection():
        c.click(SELECT)
        return judge_set(c, shoot, "keycircles-selection")
    def mail():
        c.send("fixture", "reset")
        settle(c, lambda: c.uistate().get("surface"))
        c.click(SURFACE + ".list.row.0")
        return judge_set(c, shoot, "keycircles-open-mail")
    case("K1 inbox-keys", inbox)
    case("K2 selection-keys", selection)
    case("K3 open-mail-keys", mail)
    try:
        c.send("fixture", "reset")
    except Unreadable:
        pass
    return out


def report(res):
    for cid, v, d in res:
        print("%-22s %-10s %s" % (cid, v, d))
    f = sum(1 for r in res if r[1] == "FAIL")
    u = sum(1 for r in res if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(res), f, u))
    return 1 if (f or u or not res) else 0


def shot_argv(udid, path, env=None):
    """The picture command: on a two-screen device (the Duo; the wrapper scripts/iphone-duo-rig.sh exports DUO_DISPLAY: 1 for the default pose) `screenshot` with no display
    answers 'Invalid argument' (the 20:38 device run: K1 to K3 NOT JUDGED, code=22), so the display the wrapper names is passed."""
    env = os.environ if env is None else env
    argv = ["xcrun", "simctl", "io", udid, "screenshot"]
    if env.get("DUO_DISPLAY"):
        argv.append("--display=%s" % env["DUO_DISPLAY"])
    return argv + [path]


def device_shooter(udid, folder):
    def shoot(name):
        path = os.path.join(folder, name + ".png")
        r = subprocess.run(shot_argv(udid, path), capture_output=True, text=True, timeout=60)
        if r.returncode != 0 or not os.path.exists(path):
            raise Unreadable("not judged: the device picture failed: %s" % (r.stderr or r.stdout).strip()[:160])
        return path
    return shoot


# ---- the stand-in -----------------------------------------------------------------------------------------------------------------

class StandIn:
    """The closed Duo at scale 1: a 466 x 678 screen, the column's keys 52 circles at x 390..442, words under them."""
    W, H, CX = 466, 678, 416

    def __init__(self, mut):
        self.mut, self.surface, self.selecting = set(mut), SURFACE, False

    def sets(self):
        if self.surface == "iphone-thread":
            return [("key.way-out", None), ("key.act", None), ("key.tools.0", "pair"), ("key.tools.1", "pair"), ("key.tools.2", None), ("key.field-key", None)]
        if self.selecting:
            return [("key.way-out", None), ("key.act", None), ("key.tools.0", None), ("key.tools.1", None), ("key.tools.2", "menu"), ("key.field-key", None)]
        return [("key.way-out", None), ("key.tools.0", "menu"), ("key.tools.1", None), ("key.field-key", None)]

    def frames(self):
        out, y = {}, 174
        for k, kind in self.sets():
            h = 44 if kind == "pair" else 68
            out[self.surface + "." + k] = ({"x": self.CX - 34, "y": 584 if k.endswith("field-key") else y, "w": 68, "h": h}, kind)
            y += h if kind == "pair" else h + 10
        return out

    def send(self, verb, *args):
        if verb == "fixture":
            self.surface, self.selecting = SURFACE, False
        return {"ok": True}

    def click(self, ax):
        if ax == SELECT:
            self.selecting = True
        elif ax == SURFACE + ".list.row.0":
            self.surface = "iphone-thread"
        return {"ok": True}

    def uistate(self):
        return {"surface": self.surface}

    def rows(self, ax):
        return [{"mode": "column", "surface": self.surface, "keys": list(self.frames()), "column_x": 382.0, "column_w": 84.0,
                 "scale": 0.86 if "shrunk-box" in self.mut else 1.0}]

    def measure(self, ax):
        f = self.frames().get(ax)
        if not f:
            raise Unreadable("no measurement at %s" % ax)
        return {"frame": f[0]}

    def picture(self, path):
        rows = [bytearray([255] * self.W) for _ in range(self.H)]
        def disc(cx, cy, r, v):
            for y in range(max(0, int(cy - r)), min(self.H, int(cy + r) + 1)):
                for x in range(max(0, int(cx - r)), min(self.W, int(cx + r) + 1)):
                    d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                    if d <= r:
                        rows[y][x] = 176 if d > r - 1 else v
        def word(cx, y):
            for yy in range(int(y), int(y) + 10):
                for xx in range(cx - 20, cx + 20, 3):
                    rows[yy][xx] = 29
        for k, (f, kind) in self.frames().items():
            cx = int(f["x"] + f["w"] / 2)
            menu_wide = kind == "menu" and (("filter-glass" in self.mut and not self.selecting) or ("more-glass" in self.mut and self.selecting))
            if menu_wide:
                disc(cx, f["y"] + 34, 34, 249)
            elif kind == "pair" and "pair-wide" in self.mut:
                disc(cx, f["y"] + 22, 31, 249)
            elif kind == "pair":
                for y in range(int(f["y"]), int(f["y"] + f["h"])):
                    for x in range(cx - 26, cx + 26):
                        rows[y][x] = 176 if x in (cx - 26, cx + 25) else 249
            else:
                disc(cx, f["y"] + 26, 26, 249)
            rows[int(f["y"] + 26)][cx - 6:cx + 6] = bytes([29] * 12)   # the sign
            if kind != "pair":
                word(cx, f["y"] + 56)
        write_gray_png(path, self.W, self.H, rows)


def selftest():
    folder = tempfile.mkdtemp(prefix="keycircles")
    bad = 0
    def run(mut):
        s = StandIn(mut)
        def shoot(name):
            path = os.path.join(folder, name + "-" + "-".join(sorted(mut)) + ".png")
            s.picture(path)
            return path
        return cases(s, shoot)
    base = run(set())
    for cid, v, d in base:
        print("  base %-20s %-10s %s" % (cid, v, d))
        bad += 0 if v == "PASS" else 1
    print("| mutant | case | seen red |")
    print("|---|---|---|")
    for mut, cid in (("filter-glass", "K1 inbox-keys"), ("more-glass", "K2 selection-keys"), ("pair-wide", "K3 open-mail-keys")):
        red = [r[0] for r in run({mut}) if r[1] == "FAIL"]
        ok = red == [cid]
        bad += 0 if ok else 1
        print("| %s | %s | %s |" % (mut, cid, "RED on this case only" if ok else "NOT as expected (red: %s)" % red))
    # a shrunk launch (the stand-in's box in an iPhone window) is never a pass: every set says NOT A DUO PICTURE
    sh = run({"shrunk-box"})
    ok = all(v == "FAIL" and d.startswith(NOT_DUO) for _, v, d in sh)
    bad += 0 if ok else 1
    print("| shrunk-box | K1 K2 K3 | %s |" % ("RED on each, with the words" if ok else "NOT as expected: %s" % [(c, v) for c, v, _ in sh]))
    # K0: the picture command names the Duo's display when the wrapper gives one, and only then (a copy shooting with none is red)
    def k0(fn):
        duo, phone = fn("U", "p.png", {"DUO_DISPLAY": "1"}), fn("U", "p.png", {})
        return "--display=1" in duo and not any(a.startswith("--display") for a in phone)
    clean_k0 = k0(shot_argv)
    red_k0 = not k0(lambda u, p, e: ["xcrun", "simctl", "io", u, "screenshot", p])
    bad += 0 if clean_k0 else 1
    bad += 0 if red_k0 else 1
    print("  base %-20s %-10s %s" % ("K0 duo-picture-display", "PASS" if clean_k0 else "FAIL", "the display passed on a Duo, none on a phone"))
    print("| duo-no-display | K0 duo-picture-display | %s |" % ("RED on this case" if red_k0 else "NOT RED"))
    for n in os.listdir(folder):
        os.unlink(os.path.join(folder, n))
    os.rmdir(folder)
    print("selftest: %s" % ("every case green on the clean stand-in, each mutant red on its case" if not bad else "%d problem(s)" % bad))
    print("%d checks, %d failed, 0 not judged" % (len(base) + 6, bad))
    return 1 if bad else 0


def picture(argv):
    """One stored picture: the key centre x and each key's frame top, in points (the picture's scale read as its width / 466 rounded)."""
    path, cx, tops = argv[0], float(argv[1]), [float(t) for t in argv[2:]]
    pic = gray_rows(path)
    scale = round(pic[0] / 466.0)
    for t in tops:
        v = circle_width(pic, scale, {"x": cx - 34, "y": t, "w": 68, "h": 68})
        print("key at top %g: %s pt%s" % (t, None if v is None else round(v, 1), "" if v is not None and v <= MAX_W else "  WIDER THAN %g" % MAX_W))
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--picture" in argv:
        return picture(argv[argv.index("--picture") + 1:])
    udid = os.environ.get("RIG_UDID", "")
    if not udid:
        return report([(cid, "NOT JUDGED", "RIG_UDID is not set: run inside scripts/iphone-rig.sh") for cid in ("K1 inbox-keys", "K2 selection-keys", "K3 open-mail-keys")])
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        return report([(cid, "NOT JUDGED", "no app socket: %s" % e) for cid in ("K1 inbox-keys", "K2 selection-keys", "K3 open-mail-keys")])
    from lib.phonestart import leave_welcome
    leave_welcome(c)
    folder = tempfile.mkdtemp(prefix="keycircles")
    return report(cases(c, device_shooter(udid, folder)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
