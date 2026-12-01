import Foundation
import Observation

/// UNIT S8 (the lead's order of 28 Nov; the owner; the gate's duopanes-o1/row-tap-commits-in-budget
/// read 134 to 195 ms for 50 on 18 builds: the tap's handler opened the mail in the tap's own turn, so the first frame after the finger was
/// the whole open). THE TAP ANSWERS FIRST: a tap on a list line writes the line being opened here, the line draws the current mark in the
/// tap's own pass (InboxPhoneOpenRow.isCurrent, read by the line's own view InboxPhoneCurrentRow), and the open is handed on, the same call
/// as before. The inbox's body never reads this value.
@MainActor @Observable
final class InboxPhoneOpenAsk {
    static let shared = InboxPhoneOpenAsk()
    /// S8.1: the line being opened (its mail's id), nil at rest.
    private(set) var pending: String?
    @ObservationIgnored private var gen = 0
    @ObservationIgnored private var tapAt: CFAbsoluteTime = 0
    /// S8.5: ms from the tap's arrival here to the start of the handed-on open (the mark's frame is committed then); -1 before any.
    @ObservationIgnored private(set) var answerMs: Double = -1
    /// S8.12d: the way the last open was handed on, "commit" or "queue"; empty before any.
    @ObservationIgnored private(set) var hand = ""

    /// S8.12d: a test copy launched with `--rig-open-hand-queue` (and its socket, as PhoneRigDelay's input) hands the open on as unit S8's
    /// first build did, one main-queue block from the tap, so one build measures both. A Release iPhone build reads no test input.
    static let handQueue: Bool = {
        #if os(macOS) || DEBUG
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return false }
        return info.arguments.contains("--rig-open-hand-queue")
        #else
        return false
        #endif
    }()

    /// S8.1, S8.12a: the line answers in this pass; the open is handed to the app's after-commit helper (a main-queue block due in this
    /// turn runs BEFORE the commit, MessageBodyHost.swift:72-76), so it runs once the frame that shows the mark is committed.
    @discardableResult
    static func tap(row index: Int, in m: AppModel) -> Bool {
        let rows = InboxPhoneState.shared.rows(m)
        guard rows.indices.contains(index) else { return false }
        let s = shared, id = rows[index].messageId
        s.gen &+= 1; s.tapAt = CFAbsoluteTimeGetCurrent(); s.pending = id
        let g = s.gen
        if handQueue {
            s.hand = "queue"
            DispatchQueue.main.async { s.open(g, row: index, id: id, in: m) }
        } else {
            s.hand = "commit"
            SearchAfterCommit.run { s.open(g, row: index, id: id, in: m) }
            DispatchQueue.main.async {}   // as MessageBodyHost.swift:78: one more turn of the loop when the tap runs inside the idle point's own pass
        }
        return true
    }

    /// S8.2, S8.12c: the handed-on open, on the row that still holds the mail tapped; the value is cleared here, the open stood or refused.
    /// A newer tap's number drops an older one (the last tap wins); a second tap on the same line is a new number and opens it.
    private func open(_ g: Int, row index: Int, id: String, in m: AppModel) {
        guard g == gen else { return }
        answerMs = ((CFAbsoluteTimeGetCurrent() - tapAt) * 1000).rounded()
        let now = InboxPhoneState.shared.rows(m)
        let i: Int? = now.indices.contains(index) && now[index].messageId == id ? index : now.firstIndex(where: { $0.messageId == id })
        if let i { DuoPanesLineOpen.shared.opens(reduceMotion: DuoPanesMotion.systemReducesMotion) { _ = PhoneRouter.shared.openThread(row: i) } }   // M1: the line opens on the two panes
        pending = nil   // the open's own mark stands now (the mail is the target), or the open was refused: the line goes back to rest
    }
}
