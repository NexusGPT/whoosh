import Foundation
import Observation

/// What the swipe row keeps outside a drag: the pose a test door holds a row in, and how many swipes have carried the coach line.
/// A real drag never touches `rowId`; the door (`iphone-inbox.list.row.<i>.swipe.<slot>.peek`) sets it so a picture and a probe can read the
/// strip under the shifted row without a finger (the socket has no drag on iOS).
@MainActor @Observable
final class SwipePeek {
    static let shared = SwipePeek()
    static let coachKey = "swipes.coach.seen"

    /// The row held in a pose, by its ax id, and the slot whose zone the pose shows.
    private(set) var rowId: String?
    private(set) var slot: SwipeSlot?
    /// Swipes committed so far while the coach line was on (never above SwipeMetrics.coachSwipes).
    private(set) var coachSeen = UserDefaults.standard.integer(forKey: SwipePeek.coachKey)

    private init() {}

    var coaching: Bool { coachSeen < SwipeMetrics.coachSwipes }

    func hold(_ id: String, _ slot: SwipeSlot) { rowId = id; self.slot = slot }
    func release() { rowId = nil; slot = nil }

    /// `fixture reset`: no row held in a pose. The coach count is left alone: it is the person's own saved count (UserDefaults), and the check
    /// that needs it from zero sets it with `iphone-swipe-row.coach.reset`.
    func fixtureReset() { release() }

    /// One swipe ran (by finger, by door or by its accessibility action): the coach line counts it.
    func committed() {
        release()
        guard coaching else { return }
        coachSeen += 1
        UserDefaults.standard.set(coachSeen, forKey: Self.coachKey)
    }

    func resetCoach() {
        coachSeen = 0
        UserDefaults.standard.set(0, forKey: Self.coachKey)
    }
}
