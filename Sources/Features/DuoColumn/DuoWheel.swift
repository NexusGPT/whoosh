import CoreGraphics
import Observation

/// M8: the arrows are a wheel. On the open mail the column carries the pair (Previous message, Next message). A tap opens the next or the
/// previous mail. A slide along the pair runs through the inbox's list one mail per key height (PhoneMetrics.keyTarget, the column's own
/// pitch) WITHOUT opening: a card names the mail under the thumb (DuoWheelCard); lifting the thumb opens it (ThreadPhoneState.open, from the
/// phone's store). A slide that comes back to where it started opens nothing.
@MainActor @Observable
final class DuoWheel {
    static let shared = DuoWheel()
    /// The open mail's row when the slide began, and the row under the thumb now (both nil at rest: no card).
    private(set) var start: Int?
    private(set) var passing: Int?
    /// Mails moved since launch (the socket reads it).
    private(set) var moved = 0

    private init() {}

    /// The cap the pair shares in the column.
    static let cap = "mail-move"

    /// Whole steps in a slide of `dy` points (down is positive: the next mail).
    static func steps(_ dy: CGFloat, pitch: CGFloat = PhoneMetrics.keyTarget) -> Int {
        guard pitch > 0 else { return 0 }
        return Int((dy / pitch).rounded(.towardZero))
    }

    /// The row a slide of `steps` from `start` reaches, kept inside the list of `count` rows.
    static func target(start: Int, steps: Int, count: Int) -> Int { min(max(start + steps, 0), max(count - 1, 0)) }

    /// The slide's change (the frame: the key's drag hands its height; nil when the thumb lifts).
    func slide(_ dy: CGFloat?, _ m: AppModel) {
        let rows = InboxPhoneState.shared.rows(m)
        guard let dy else { lift(m); return }
        if start == nil {
            guard let id = ThreadPhoneState.shared.target(m), let i = rows.firstIndex(where: { $0.messageId == id }) else { return }
            start = i
        }
        if let s = start { passing = Self.target(start: s, steps: Self.steps(dy), count: rows.count) }
    }

    /// The thumb lifts: the mail under it opens; the card goes.
    private func lift(_ m: AppModel) {
        defer { start = nil; passing = nil }
        guard let s = start, let p = passing, p != s else { return }
        if ThreadPhoneState.shared.open(row: p, in: m) { moved += p - s }
    }

    /// A tap: one mail, opened at once, by the open mail's own door (previous or next).
    @discardableResult
    func step(_ by: Int, _ m: AppModel) -> Bool {
        guard DuoDoors.open(by < 0 ? DuoDoors.previous : DuoDoors.next, m) else { return false }
        moved += by
        return true
    }

    /// The pair, in the tools slot of the open mail's column, ONE cap (DuoWheel.cap; PhoneKey.cap, the frame's 6e7040258: drawing C2's rocker).
    /// Neither key draws its word (read out only; kept false so a pair drawn outside a cap still draws none); `place` ("1 of 23", the open
    /// mail's own words) is the LAST key's note, drawn once under the cap (PhoneKey.note, f8ac488f8).
    func keys(surface: String, place: String? = nil) -> [PhoneKey] {
        [PhoneKey(id: surface + ".key.wheel.up", slot: .tools, symbol: "chevron.up", word: "Previous message", wordDrawn: false, cap: Self.cap,
                  wheel: { dy in DuoWheel.shared.slide(dy, AppModel.shared) }) { _ = DuoWheel.shared.step(-1, AppModel.shared) },
         PhoneKey(id: surface + ".key.wheel.down", slot: .tools, symbol: "chevron.down", word: "Next message", wordDrawn: false, note: place, cap: Self.cap,
                  wheel: { dy in DuoWheel.shared.slide(dy, AppModel.shared) }) { _ = DuoWheel.shared.step(1, AppModel.shared) }]
    }

    func fixtureReset() { start = nil; passing = nil; moved = 0 }
}
