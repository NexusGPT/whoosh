import Foundation
import Observation

/// M2, A3: after Send the key you pressed takes it back. While the reply's send waits in its window (QuickReplyModel `.counting`), the column's
/// act key reads Undo, with a ring that empties over the window (UNDO_SEND_DEFAULT_S unless Settings set another), in the same place as Send.
/// A press in the first DuoColumnMetrics.undoGuardMs is ignored. The undo itself is the reply's own (ReplyPhoneState.undoSend), as its card's.
@MainActor @Observable
final class DuoUndoKey {
    static let shared = DuoUndoKey()
    /// Presses the guard ignored, and sends taken back by this key (the socket reads both).
    private(set) var ignored = 0
    private(set) var undone = 0

    private init() {}

    /// The window of a send in flight, if its phase says so.
    static func countdown(_ phase: QuickReplyModel.Phase) -> UndoCountdown? {
        if case .counting(_, let c) = phase { return c }
        return nil
    }

    /// The window still open at `now`, else nil.
    func live(at now: Date) -> UndoCountdown? {
        guard let c = Self.countdown(QuickReplyModel.shared.phase), !c.isExpired(at: now) else { return nil }
        return c
    }

    /// True while a press is too soon after Send to count.
    static func guarded(_ c: UndoCountdown, at now: Date) -> Bool {
        now.timeIntervalSince(c.startedAt) * 1000 < Double(DuoColumnMetrics.undoGuardMs)
    }

    /// The key's press: ignored inside the guard, else the reply's own undo.
    @discardableResult
    func press(_ m: AppModel, at now: Date = Date()) -> Bool {
        guard let c = live(at: now) else { return false }
        if Self.guarded(c, at: now) { ignored += 1; return false }
        guard ReplyPhoneState.shared.undoSend(m) else { return false }
        undone += 1
        return true
    }

    /// The Undo key in the act slot of `surface` (the same id, so the same place, as the act it stands in for).
    func key(surface: String) -> PhoneKey {
        PhoneKey(id: PhoneKeySet.id(surface, .act), slot: .act, symbol: "arrow.uturn.backward", word: "Undo", prominent: true,
                 ring: { now in DuoUndoKey.shared.live(at: now)?.fraction(at: now) }) { _ = DuoUndoKey.shared.press(AppModel.shared) }
    }

    /// `fixture reset`: the counts start again.
    func fixtureReset() { ignored = 0; undone = 0 }
}
