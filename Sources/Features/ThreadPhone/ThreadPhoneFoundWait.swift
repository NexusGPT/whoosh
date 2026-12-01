import Foundation

/// UNIT F1 (the lead's order of 29 Nov; the owner; threadphone-check IP-openmail-found/first-mark-in-view
/// failed 8 of 43 device runs, 23 to 28 Nov: the marks drawn, the app at rest, found_move '' and found_mark_top -1, which is what
/// ThreadFound.forget wrote when another mail on the page was opened by id after the marks, ThreadPhoneState.swift:143, with the body's task
/// key unchanged after it). THE FOUND WORD'S MOVE ALWAYS ENDS WITH A WORD: ONE attempt per passage, armed once its marks are drawn and run by
/// whichever of its inputs comes last (the first try, the paragraph's box report, the page's shown report, a forget). An attempt that cannot
/// finish names its wait in found_move ("waiting ..."), served apart as `found_wait`. No timer.
@MainActor
enum ThreadFoundWait {
    private static var armed: (key: String, run: @MainActor () -> Void)?

    /// The passage's move, armed once its marks are drawn; a newer passage's arm takes its place.
    static func arm(_ key: String, _ run: @escaping @MainActor () -> Void) { armed = (key, run) }
    static func disarm() { armed = nil }

    /// Runs the armed attempt while it is still this passage's; a newer passage's attempt stands otherwise, with its own word.
    static func run(_ key: String) { if let a = armed, a.key == key { a.run() } }

    /// After a forget (another mail on the page, or a withdrawn passage): the passage that stands, its marks drawn, tries its move once more on
    /// the main queue's next turn, after the forget's own writes (the new mail's scroll to its top included). Bounded: one ask per forget.
    static func again() {
        DispatchQueue.main.async {
            guard let k = currentKey(), ThreadFound.drawnFor == k else { return }
            run(k)
        }
    }

    /// The key of the passage that stands for the mail on the page (ThreadFound.key); nil without one.
    static func currentKey() -> String? {
        guard let t = ThreadPhoneState.shared.thread(AppModel.shared), let p = ThreadFound.passage(t) else { return nil }
        return ThreadFound.key(p, t)
    }

    /// F1.6: the forget() calls that found this passage's marks already drawn, since the mail's open (served `found_forgot`, the lead's device runs).
    private static var forgot = 0
    private static var forgotMail = ""
    static func noteForget() {
        let id = ThreadPhoneState.shared.messageId ?? ""
        if id != forgotMail { forgotMail = id; forgot = 0 }
        if let k = currentKey(), ThreadFound.drawnFor == k { forgot += 1 }
    }
    static var forgotNow: Int { (ThreadPhoneState.shared.messageId ?? "") == forgotMail ? forgot : 0 }

    /// The wait the move stands in (served `found_wait`); '' when none.
    static var name: String { ThreadFound.lastMove.hasPrefix("waiting") ? ThreadFound.lastMove : "" }
}
