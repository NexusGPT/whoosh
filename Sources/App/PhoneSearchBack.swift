import SwiftUI

/// UNIT SB1 (the lead's design, 26 Nov; the owner): the search's in-place back FOLLOWS THE FINGER. PhoneInPlaceBack's drag writes the layer's offset on each change toward the back; the
/// release keeps today's rule (a quarter of the half travelled or thrown): past it the router's Back at once and the layer goes on to its box's
/// far edge, else it returns; a touch taken away returns it. The offset `x` is read by ONE body, PhoneSearchBackLayer's (the search's drawn
/// layer); the counts are plain and served on `rows iphone-search.back`. A move touches nothing else (no keyboard, no list, no frame).
@MainActor @Observable
final class PhoneSearchBack {
    static let shared = PhoneSearchBack()

    /// The search layer's offset now, in points (toward the back: rightward on a left-to-right screen, leftward on a right-to-left one).
    var x: CGFloat = 0
    /// Since the launch: drags that moved the layer, backs completed, drags returned (short, or the touch taken away), changes that moved it.
    /// (one declaration each: the ObservationIgnored macro applies to a single variable, the compiler's red of round 2)
    @ObservationIgnored private(set) var started = 0
    @ObservationIgnored private(set) var finished = 0
    @ObservationIgnored private(set) var cancelled = 0
    @ObservationIgnored private(set) var moves = 0
    /// The last drag's largest offset (absolute), and whether a finger is moving the layer now.
    @ObservationIgnored private(set) var lastMaxX: CGFloat = 0
    @ObservationIgnored private(set) var moving = false
    /// SB1.6: the translation toward the back at the last drag's first change (the layer's offset then reads 0).
    @ObservationIgnored private(set) var firstDx: CGFloat = 0

    /// A change of the drag toward the back: the layer goes to the finger's travel since the first change (`first`, kept by the drag), with no
    /// animation.
    func follow(_ to: CGFloat, first: CGFloat) {
        if !moving { moving = true; started &+= 1; lastMaxX = 0; firstDx = first }
        moves &+= 1
        lastMaxX = max(lastMaxX, abs(to))
        var still = Transaction()
        still.disablesAnimations = true
        withTransaction(still) { x = to }
    }

    /// The release past the line (the Back already sent): the layer goes on to its box's far edge, in one movement.
    func finish(far: CGFloat, _ animation: Animation?) {
        guard moving else { return }
        moving = false; finished &+= 1
        withAnimation(animation) { x = far }
    }

    /// The release short of the line, or a touch taken away (a second finger, the hinge, the app leaving): the layer returns to its place.
    /// Only a layer that moves returns: after a finished back (moving false, the layer at the far edge) a second drag handler's end (the
    /// root's and the side pane's both watch the opened Duo's list half) never brings it back.
    func settle(_ animation: Animation?) {
        guard moving else { return }
        cancelled &+= 1
        moving = false
        withAnimation(animation) { x = 0 }
    }

    /// A touch taken away while the layer moves (no end seen: a second finger, the hinge, the app leaving): it returns, counted as cancelled.
    /// After a release (moving false) this does nothing, so a finished back keeps going to the far edge.
    func takenAway(_ animation: Animation?) {
        guard moving else { return }
        settle(animation)
    }

    /// The search drawn anew, or gone: its layer stands in place (no movement).
    func reset() {
        moving = false
        var still = Transaction()
        still.disablesAnimations = true
        withTransaction(still) { x = 0 }
    }

    static var row: ControlRow {
        let s = shared
        return ["ax": "iphone-search.back", "started": s.started, "finished": s.finished, "cancelled": s.cancelled, "moves": s.moves,
                "last_max_x": Double(s.lastMaxX), "moving": s.moving, "x": Double(s.x), "first_dx": Double(s.firstDx)]
    }
}

/// The search's drawn layer (InboxPhoneScreen's overlay): the ONE body that reads PhoneSearchBack's offset, so a move draws this layer again,
/// never the list's screen, the frame or the results.
struct PhoneSearchBackLayer<Content: View>: View {
    let content: Content
    private let back = PhoneSearchBack.shared

    init(@ViewBuilder content: () -> Content) { self.content = content() }

    var body: some View {
        content
            .offset(x: back.x)
            .onAppear { back.reset() }
            .onDisappear { back.reset() }
    }
}
