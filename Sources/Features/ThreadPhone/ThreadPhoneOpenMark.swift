import Foundation
import QuartzCore
import Observation

/// Unit O2.1 (the lead's order of 27 Nov 2026; the reading O1: the tap that opened a mail waited, in its own main turn, for the mark read's
/// store write behind every job queued on the writer, then refreshed the list, the counts and the accounts): the open's mark read runs OFF the
/// main thread, as the file shelf's ask does (ThreadPhoneFileShelf.ask), and the tap's turn refreshes nothing. The list and the counts follow
/// by the core's own events (CoreChanges), as after any change the core announces. What `AppModel.perform` did besides is kept, on the main
/// thread when the run has ended: the test engine's fault (`fixture fail-next open-thread`) and a refused run set `lastFailure` as `perform`
/// sets it, a run that went through clears it (unless a newer act failed since), and the search hears the act (`acted`).
/// One serial queue: the runs land in the order they were asked, and Mark unread waits for an open's mark read still running (`flush`), so
/// a mail the owner marked unread is never marked read again by its own open landing late.
@MainActor
enum ThreadOpenMark {
    nonisolated private static let queue = DispatchQueue(label: "whoosh.thread.open-mark", qos: .userInitiated)

    /// O2.7, served on `rows iphone-thread.open`: when the open's mark read was asked and when it landed, in ms since the open (-1: not yet).
    private(set) static var askedMs: Double = -1
    private(set) static var landedMs: Double = -1
    /// How many mark reads were asked since launch, and how many are still running.
    private(set) static var asks = 0
    private(set) static var running = 0
    /// The open's moment: taken by the doors that open a mail (`opened`), else by the ask itself.
    private static var openedAt: CFTimeInterval = 0
    private static var fresh = false

    /// A door opens a mail (a row's tap, a search result): the open's facts count from here.
    static func opened() {
        openedAt = CACurrentMediaTime(); fresh = true; askedMs = -1; landedMs = -1
    }

    private static func since(_ t: CFTimeInterval) -> Double { (CACurrentMediaTime() - t) * 1000 }

    /// The open's mark read of `threadId`, asked now and run off the main thread; nothing waits for it.
    static func ask(_ threadId: String, _ m: AppModel) {
        if !fresh { openedAt = CACurrentMediaTime(); landedMs = -1 }   // an open by another door (a notification): the facts count from the ask
        fresh = false
        let command = Command.openThread(threadId: threadId)
        asks &+= 1
        ThreadOpenRead.shared.set(threadId)
        askedMs = since(openedAt)
        // `fixture fail-next open-thread <reason>`: the test engine's refusal, taken as AppModel.perform takes it (nothing is run)
        if m.host.kind == .fixture, let reason = FixtureFaults.take(FixtureFaults.op(of: command)) {
            m.lastFailure = ActionFailed(accountName: "Whoosh", reasonWords: reason, retryable: true)
            ThreadOpenRead.shared.set(nil)   // refused: the mail stays unread, its dot as before
            landedMs = since(openedAt)
            return
        }
        let core = m.core, failures = m.failures, at = openedAt
        running += 1
        queue.async {
            PhoneRigDelay.wait()   // the test-only delay of an act (docs/IPHONE-CONTRACT.md section 6), as `perform` waits it: off the main thread now
            var refused: ActionFailed?
            do { _ = try core.run(command: command) }
            catch CoreError.Action(let f) { refused = f }
            catch { refused = ActionFailed(accountName: "Whoosh", reasonWords: "\(error)", retryable: false) }
            let failure = refused
            DispatchQueue.main.async { MainActor.assumeIsolated { landed(command, threadId, failure, failures, at) } }
        }
    }

    /// The run ended: what `perform` did after the core's answer, on the main thread. No refresh: the core's events bring the list and counts.
    private static func landed(_ command: Command, _ threadId: String, _ failure: ActionFailed?, _ failuresAtAsk: Int, _ at: CFTimeInterval) {
        running -= 1
        let m = AppModel.shared
        if let failure {
            m.lastFailure = failure
            if ThreadOpenRead.shared.asked == threadId { ThreadOpenRead.shared.set(nil) }   // refused: the mail is still unread
        } else if m.failures == failuresAtAsk, m.lastFailure != nil {
            m.lastFailure = nil   // as `perform` clears it on a run that went through, unless a newer act failed meanwhile
        }
        SearchMacModel.shared.acted(command)
        if at == openedAt { landedMs = since(at) }
    }

    /// Waits for every mark read asked before (Mark unread, so the open's read never lands after it); at once when none is running.
    static func flush() {
        guard running > 0 else { return }
        queue.sync {}
    }
}

/// The thread whose open asked its mark read, until the run is refused or the owner marks the mail unread: the open mail's sender line draws
/// it read from the tap on, as it did when the tap's own turn refreshed the rows before the first frame (unit O2.1: the first frame unchanged).
/// The list and the counts follow one refresh later, by the core's events.
@MainActor @Observable
final class ThreadOpenRead {
    static let shared = ThreadOpenRead()
    private(set) var asked: String?
    func set(_ threadId: String?) { if asked != threadId { asked = threadId } }
}
