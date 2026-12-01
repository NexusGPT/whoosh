"""The runner's own case for round 10c (lib/addsheet.py, R10): green on the fixed sheet, red on the sheet that wrote `mac-main` on the phone, and red
when only the Mac side is fixed (the phone branch writes the Mac's word)."""
import shutil
import tempfile

import addsheet
from selfmodel import write

GO_FIXED = ("        func go(_ body: @escaping @MainActor () -> Bool) -> (AppModel) -> Bool {\n            { m in\n                #if os(iOS)\n"
            "                if m.surface != A { wordBeforeSheet = m.surface }\n                #endif\n                m.surface = A; return body()\n")
GO_BEFORE = "        func go(_ body: @escaping @MainActor () -> Bool) -> (AppModel) -> Bool { { m in m.surface = A; return body() } }\n"
CLOSE_FIXED = ("    public func close() {\n        startOver(); added = []\n        #if os(iOS)\n"
               "        if AppModel.shared.surface == AddAccountWords.surface { AppModel.shared.surface = AddAccountFeature.wordBeforeSheet ?? SurfaceSlot.macMain.id }\n"
               "        #else\n        if AppModel.shared.surface == AddAccountWords.surface { AppModel.shared.surface = SurfaceSlot.macMain.id }\n        #endif\n        onClose?()\n")
CLOSE_BEFORE = ("    public func close() {\n        startOver(); added = []\n"
                "        if AppModel.shared.surface == AddAccountWords.surface { AppModel.shared.surface = SurfaceSlot.macMain.id }\n        onClose?()\n")
CLOSE_PHONE_MAC = CLOSE_FIXED.replace("AddAccountFeature.wordBeforeSheet ?? SurfaceSlot.macMain.id", "SurfaceSlot.macMain.id")


def _r10(close, go):
    t = tempfile.mkdtemp(prefix="iphone-run-add-")
    try:
        write(t, addsheet.ACTIONS, close)
        write(t, addsheet.FEATURE, go)
        return addsheet.source_cases(t)[0]
    finally:
        shutil.rmtree(t)


def cases():
    def s24_sheet_keeps_the_word():
        fixed, before, phone_mac = _r10(CLOSE_FIXED, GO_FIXED), _r10(CLOSE_BEFORE, GO_BEFORE), _r10(CLOSE_PHONE_MAC, GO_FIXED)
        ok = fixed[1] == "PASS" and before[1] == "FAIL" and phone_mac[1] == "FAIL"
        return ("PASS" if ok else "FAIL"), "R10 green on the fixed sheet, red before round 10c and red with mac-main on the phone side: %s / %s / %s" % (
            fixed[1], before[2][:90], phone_mac[2][:90])

    return [("S24", s24_sheet_keeps_the_word)]


MUTANTS = {"mac-side-read-as-phone": ("S24", (addsheet, "phone_lines", lambda text: text.splitlines())),
           "close-not-read": ("S24", (addsheet, "source_cases", lambda root: [("R10", "PASS", "not read")]))}
