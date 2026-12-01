#if os(iOS)
import Foundation
import CoreGraphics

/// UNIT DL2 commit 1 (the lead's order of 30 Nov; DL1: the opened Duo's layout that never ends, `DuoPanesLineOpen.place` written again and
/// again in the stack samples). TEST COPIES ONLY (PhoneSideStandIn.testCopy: WHOOSH_SOCKET_DIR set; false in a Release iPhone build): the
/// writes of `place` since launch, the last two values, the two lists' boxes, the offset's form in use and the frame's scale, served on
/// `rows iphone-duo.panes`. THE LINE THAT SURVIVES A HANG: at the 200th write since launch, then at every 5,000th, one line on the app's
/// standard error, written at once by the writing thread (FileHandle: no queue, no buffer), which the test tool keeps in its app log
/// ($RIG_ROOT/wrig-app.log, scripts/iphone-rig.sh `--stderr=$APPLOG`) while the main thread stays busy. Numbers and code words only.
@MainActor
enum DuoPlaceWatch {
    static let on = PhoneSideStandIn.testCopy
    private(set) static var writes = 0
    private static var last = CGSize.zero, before = CGSize.zero
    private static var list = CGRect.null, mail = CGRect.null
    private static var form = "", scale: CGFloat = 1, travel: CGFloat = 0

    /// `place` is about to take `new` (it held `old`); `form` is the offset's form the old value gave ("place" or "pane").
    static func wrote(_ new: CGSize, old: CGSize, list l: CGRect?, mail r: CGRect?, form f: String, travel t: CGFloat) {
        guard on else { return }
        writes &+= 1
        last = new; before = old; list = l ?? .null; mail = r ?? .null; form = f; travel = t; scale = PhoneFrameState.shared.scale
        if writes == 200 || (writes > 200 && (writes - 200) % 5000 == 0) { say() }
    }

    private static func n(_ v: CGFloat) -> String { String(format: "%.2f", Double(v)) }
    private static func at(_ b: CGRect) -> String { b.isNull ? "-1,-1" : "\(n(b.minX)),\(n(b.minY))" }

    private static func say() {
        let line = "duo: place writes=\(writes) last=\(n(last.width)),\(n(last.height)) before=\(n(before.width)),\(n(before.height)) list=\(at(list)) mail=\(at(mail)) form=\(form) scale=\(n(scale)) travel=\(n(travel))\n"
        FileHandle.standardError.write(Data(line.utf8))
    }

    /// The panes' row (DuoPanesFeature.row), test copies only.
    static var fields: [String: Any] {
        guard on else { return [:] }
        return ["place_writes": writes, "place_last_w": Double(last.width), "place_last_h": Double(last.height),
                "place_before_w": Double(before.width), "place_before_h": Double(before.height),
                "place_list_x": list.isNull ? -1.0 : Double(list.minX), "place_list_y": list.isNull ? -1.0 : Double(list.minY),
                "place_mail_x": mail.isNull ? -1.0 : Double(mail.minX), "place_mail_y": mail.isNull ? -1.0 : Double(mail.minY),
                "place_form": form, "place_scale": Double(scale), "place_travel": Double(travel)]
    }
}
#endif
