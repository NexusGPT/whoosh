"""R10 (source, root part round 10c): on the phone the Add account sheet's close puts back the screen word it found, never the Mac's `mac-main`.

On the real engine the shared drive adds the phone's account through the sheet's doors (`mac-add-account.*`); each door writes the sheet's word
(Sources/Features/AddAccount/AddAccountFeature.swift `go`) and `close()` (AddAccountActions.swift) wrote `mac-main`. The phone's welcome takes its typed code
only under its own word (WelcomePhoneFeature.swift hasFocus), so the code found no taker and the welcome stayed on `scanning` with 0 scans.
Read on the lines a phone build compiles (outside `#if os(macOS)` and the `#else` of `#if os(iOS)`):
  close(): no write whose value starts with `SurfaceSlot.macMain.id` or "mac-main"; one write from `AddAccountFeature.wordBeforeSheet`
  go():    `wordBeforeSheet = m.surface` before `m.surface = A`."""
import os
import re

ACTIONS = "Sources/Features/AddAccount/AddAccountActions.swift"
FEATURE = "Sources/Features/AddAccount/AddAccountFeature.swift"
MAC_WRITE = re.compile(r"\.surface\s*=\s*(SurfaceSlot\.macMain\.id|\"mac-main\")")
RESTORE = re.compile(r"\.surface\s*=\s*AddAccountFeature\.wordBeforeSheet\b")
RECORD = re.compile(r"\bwordBeforeSheet\s*=\s*m\.surface\b")
SHEET_WRITE = re.compile(r"\bm\.surface\s*=\s*A\b")


def phone_lines(text):
    """The lines of `text` a phone build compiles: everything but the macOS side of `#if os(...)` blocks (one level, as these files use)."""
    out, side = [], None
    for line in text.splitlines():
        t = line.strip()
        if t.startswith("#if os(iOS)"):
            side = "ios"
        elif t.startswith("#if os(macOS)"):
            side = "mac"
        elif t.startswith("#else") and side:
            side = "mac" if side == "ios" else "ios"
        elif t.startswith("#endif"):
            side = None
        elif side != "mac":
            out.append(line)
    return out


def body(text, head, end):
    """The text from the line holding `head` to the first line after it holding `end` (both included), or ''."""
    i = text.find(head)
    if i < 0:
        return ""
    j = text.find(end, i)
    return text[i:j + len(end)] if j >= 0 else text[i:]


def source_cases(root):
    def read(rel):
        p = os.path.join(root, rel)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    actions, feature = read(ACTIONS), read(FEATURE)
    if not actions:
        return [("R10", "PASS", "no Add account sheet in this tree")]
    close = phone_lines(body(actions, "public func close()", "onClose?()"))
    go = phone_lines(body(feature, "func go(", "return body()"))
    miss = ["close() writes the Mac's word on the phone: %s" % ln.strip() for ln in close if MAC_WRITE.search(ln)]
    miss += [] if any(RESTORE.search(ln) for ln in close) else ["close() does not put back AddAccountFeature.wordBeforeSheet on the phone"]
    rec = [i for i, ln in enumerate(go) if RECORD.search(ln)]
    sheet = [i for i, ln in enumerate(go) if SHEET_WRITE.search(ln)]
    miss += [] if rec and sheet and rec[0] < sheet[0] else ["go() does not keep the word before writing the sheet's word on the phone"]
    return [("R10", "FAIL" if miss else "PASS", "; ".join(miss) if miss else
             "on the phone the sheet's close puts back the word its first door found (%s close(), %s go)" % (ACTIONS, FEATURE))]
