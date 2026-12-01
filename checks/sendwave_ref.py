"""The design's reference maths for the cyber send wave, COPIED from docs/design/boards/sendwave-cyber-r1/wave_ref.py (the lead's design, 20 Nov 2026: `hash1`, `sample`, `frame`
and the RINGS stand-ins, unchanged), so a check can render the field on the app's own rest picture and compare. Only the numbers differ in where they come from: `preset()` reads the
SENDWAVE_CYBER_* rows of docs/CONSTANTS.md, never a typed value. Used by checks/sendwavephone-check.py (IP-sendwave-matches-design)."""
import math
import os
import re

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _led(name):
    for line in open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8"):
        m = re.match(r"\|\s*%s\s*\|\s*([0-9.]+)" % re.escape(name), line)
        if m:
            return float(m.group(1))
    raise RuntimeError("%s not found in docs/CONSTANTS.md" % name)


def preset():
    """The preset `cyber` as wave_ref.py's PRESETS entry, every number from the ledger."""
    return dict(amp=(_led("SENDWAVE_CYBER_AMP_SHARE"), _led("SENDWAVE_CYBER_AMP_MIN_PT"), _led("SENDWAVE_CYBER_AMP_MAX_PT")), ring=_led("SENDWAVE_CYBER_RING"),
                bulge=_led("SENDWAVE_CYBER_BULGE"), chroma=_led("SENDWAVE_CYBER_CHROMA"), slices=_led("SENDWAVE_CYBER_SLIP_PT"), tint=_led("SENDWAVE_CYBER_TINT"),
                rim=_led("SENDWAVE_CYBER_RIM"), band=_led("SENDWAVE_CYBER_BAND"), dots=_led("SENDWAVE_CYBER_DOTS"))


RINGS = [(0.29, 0.56, 1.00), (0.55, 0.42, 1.00), (0.96, 0.42, 0.78), (1.00, 0.66, 0.36)]   # stand-ins for the scheme's four hues (SendWaveScheme in the app)


def hash1(a):
    return np.modf(np.sin(a * 127.1) * 43758.5453)[0] % 1.0


def sample(img, px, py):
    """Bilinear sample of img (H, W, 3 float) at pixel coordinates, mirrored at the edges."""
    h, w = img.shape[:2]
    px = np.abs(px); px = (w - 1) - np.abs((w - 1) - px); px = np.clip(px, 0, w - 1)
    py = np.abs(py); py = (h - 1) - np.abs((h - 1) - py); py = np.clip(py, 0, h - 1)
    x0 = np.floor(px).astype(int); y0 = np.floor(py).astype(int)
    x1 = np.minimum(x0 + 1, w - 1); y1 = np.minimum(y0 + 1, h - 1)
    fx = (px - x0)[..., None]; fy = (py - y0)[..., None]
    return (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy


def frame(img, t, origin, size_pt, dark, P, reach_override=None, live=None):
    """One frame of THE REVEAL (lead design 21 Nov 2026, after the films of the real sends; replaces wave_ref.py's full field: the same push, fringe, slices, hues, rim and dots, but only in the band
    at the front). `img` is the picture of the screen at the press (float H, W, 3), `live` the live screen under it (default: the same picture: the test door changes nothing on screen).
    Behind the front the picture is transparent (the live screen shows); ahead of the band it is at rest; nothing moves outside the band; nothing fades: at t = 1 the layer is empty."""
    h, w = img.shape[:2]
    live = img if live is None else live
    k = w / size_pt[0]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float64)
    pos = np.stack([xs / k, ys / k], -1)
    d = pos - np.array(origin)
    dist = np.hypot(d[..., 0], d[..., 1])
    dirv = d / np.maximum(dist, 1e-3)[..., None]
    corners = [(0, 0), (size_pt[0], 0), (0, size_pt[1]), size_pt]
    reach = max(math.hypot(c[0] - origin[0], c[1] - origin[1]) for c in corners)
    if reach_override:
        reach = float(reach_override)
    amp = min(max(P["amp"][0] * reach, P["amp"][1]), P["amp"][2])
    wd = max(P["band"] * reach, 1.0)
    travel = reach + 2.5 * wd
    spread = t                                    # an even pace (the earlier ease-out quad crossed most of the screen in two frames)
    front = spread * travel
    x = (dist - front) / wd
    def smooth(a, b, v):
        u = np.clip((v - a) / (b - a), 0, 1)
        return u * u * (3 - 2 * u)
    win = 1 - smooth(1.5, 2.5, np.abs(x))
    crest = 2.33 * x * np.exp(-x * x) * win
    bandg = np.exp(-x * x * 0.7) * win
    push = amp * crest
    if P.get("behind_shift"):                                      # a broken copy: the picture stays displaced behind the band
        push = push + P["behind_shift"] * (x < -1.0)
    off = -dirv * push[..., None]
    if P["slices"] > 0:
        sly = pos[..., 1] / 8.0; sli = np.floor(sly); slf = sly - sli; st = math.floor(t * 720 / 55.0)
        g = ((hash1(sli * 13.7 + st * 71.3) * (1 - slf * slf * (3 - 2 * slf)) + hash1((sli + 1) * 13.7 + st * 71.3) * (slf * slf * (3 - 2 * slf))) - 0.5) * 2.0      # smooth in y (the app's shader, wave-w7)
        off[..., 0] += g * P["slices"] * bandg * smooth(0.6, 0.9, np.abs(g))
    ch = (P["chroma"] * np.abs(crest) * amp * 0.35)[..., None] * dirv
    pg = pos + off
    r = sample(img, (pg + ch)[..., 0] * k, (pg + ch)[..., 1] * k)[..., 0]
    gch = sample(img, pg[..., 0] * k, pg[..., 1] * k)[..., 1]
    bl = sample(img, (pg - ch)[..., 0] * k, (pg - ch)[..., 1] * k)[..., 2]
    col = np.stack([r, gch, bl], -1)
    alpha = smooth(-0.7, 0.0, x)
    if P.get("picture_behind"):                                    # a broken copy: the old picture stays inside the ring (the first film)
        alpha = np.ones_like(alpha)
    sidx = np.clip((0.4 - x) / 1.2, 0, 1) * 3.0
    hi = np.minimum(np.floor(sidx).astype(int), 2)
    fr = (sidx - hi)[..., None]
    rg = np.array(RINGS)
    hue = rg[hi] * (1 - fr) + rg[hi + 1] * fr
    at = (np.exp(-x * x) * P["tint"] * win * alpha)[..., None]
    pr = col * alpha[..., None]
    if dark:
        pr = 1 - (1 - pr) * (1 - hue * at)
    else:
        pr = pr * (1 - at * (1 - hue))
    dots = 0.0
    if P["dots"] > 0:
        gx = np.abs(np.modf(pos[..., 0] / 7.0)[0] - 0.5); gy = np.abs(np.modf(pos[..., 1] / 7.0)[0] - 0.5)
        dots = (np.hypot(gx, gy) < 0.20) * bandg * P["dots"]
    rim = np.exp(-(((dist - front + 0.35 * wd) / 1.6) ** 2)) * P["rim"]
    light = np.clip(dots + rim, 0, 1)[..., None]
    pr = pr * (1 - light) + hue * light
    out_a = np.clip(alpha[..., None] + light * (1 - alpha[..., None]), 0, 1)
    out = pr + live * (1 - out_a)                                   # the picture (premultiplied) over the live screen
    return np.clip(out, 0, 1), dict(reach=reach, amp=amp, front=front, band=wd, travel=travel, max_push=float(np.abs(push).max()))
