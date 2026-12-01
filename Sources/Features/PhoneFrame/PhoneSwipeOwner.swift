import Foundation
import Observation
#if os(iOS)
import UIKit
#endif

/// UNIT KS1-B (the lead's order of 29 Nov 18:1x; films s1 and s6 of build 88bc028ba; the owner). THE KEYS' OWNER AT A FINGER'S COMMIT. The side column and the foot's field read ONE word,
/// PhoneFrameKeys.footSurface, which is the router's top; the router moves only when the stack's path is written, at or after the pop's
/// completion, so the keys and the field changed after the page had rested (s6) and in a mix (s1). From the moment the person lets the page go
/// and the system's pop goes on (the finished lift), the frame draws the DESTINATION's keys and field, until the router names it.
/// Never left set: cleared at the router's arrival, a cancel, the completion, a press, the scene's leave, and one push's time after the
/// transition's duration (the lead's condition 2). A press in that window is kept and runs at the arrival (B2). Nothing is written per move.
/// Covered: the system's pop of the one stack (the phone, the closed Duo, the opened Duo's right half, the upright Duo's upper part). Not
/// covered: the in-place back of the search (PhoneInPlaceBack), the side pane's own swipe (DuoPanesView), a pop between two pages of one
/// screen (its word does not change). Phone code the Mac only compiles.
@MainActor @Observable
final class PhoneSwipeOwner {
    static let shared = PhoneSwipeOwner()
    /// The screen whose keys and field the frame draws now, held from a finished lift until the router names it; nil otherwise.
    private(set) var word: String?
    @ObservationIgnored private var from = ""
    @ObservationIgnored private var to: String?
    @ObservationIgnored private var mark = 0
    @ObservationIgnored private var watching = false
    /// UNIT KS1-B2: the one press kept while the hold stands (the last wins), run at the router's arrival.
    @ObservationIgnored private var kept: PhoneKey?
    private init() {}

    /// The pop began: the screen it leaves (the router's top now) and the one it goes to: the stacked path (a cover rides the page it covers)
    /// less its top, the in-place search kept only when the inbox stays. Read here, while the router surely names the top.
    func began() {
        let nav = PhoneRouter.shared.nav
        var next = nav
        next.path = Array(PhoneCover.stacked(nav.path).dropLast())
        next.searching = nav.searching && next.path.contains(.inbox)
        from = nav.surfaceName
        to = next.surfaceName != from ? next.surfaceName : nil
        watchScene()
    }

    /// The finger lifted. Finished, and the router still on the screen the pop leaves (its write may come first: the lead's f6 of join34): the
    /// destination's keys and field from now, bounded by the transition's duration and one push. Cancelled: nothing changes, anything held goes.
    func lifted(finished: Bool, seconds: Double) {
        PhoneSwipeCut.lifted(finished: finished, seconds: seconds)
        guard finished else { clear("cancelled"); return }
        guard let to, PhoneRouter.shared.nav.surfaceName == from else { return }
        mark &+= 1
        let m = mark
        word = to
        PhoneSwipeTrace.event("owner-held:" + to)
        DispatchQueue.main.asyncAfter(deadline: .now() + seconds + PhoneFrameMotion.pushSeconds) { if self.mark == m { self.clear("bound") } }
    }

    /// The router's settle named a screen (PhoneRouter.settle): the held word, reached, goes; a press kept meanwhile runs now, once, against the
    /// destination's path, on a later main turn (this is told inside the router's own settle: a key's act there would send into its send).
    func arrived(_ surface: String) {
        guard word == surface else { return }
        let k = kept; kept = nil
        clear("arrived")
        if let k { PhoneSwipeTrace.event("press-ran:" + k.id); DispatchQueue.main.async { k.press() } }
    }

    /// UNIT KS1-B2 (the lead's change of condition 3, 29 Nov 18:5x): a key pressed while the destination's keys stand and the router still names
    /// the old screen is KEPT (the last press wins) and runs at the arrival; its act now would run against the old screen's path. Keeping it
    /// ends nothing: the destination's keys stay.
    func keeps(_ key: PhoneKey) -> Bool {
        guard word != nil else { return false }
        kept = key
        PhoneSwipeTrace.event("press-kept:" + key.id)
        return true
    }

    func clear(_ why: String) {
        guard word != nil else { return }
        if let k = kept { PhoneSwipeTrace.event("press-dropped:" + k.id) }
        kept = nil
        word = nil
        mark &+= 1
        PhoneSwipeTrace.event("owner-cleared:" + why)
    }

    /// The scene leaving (the app to the background, the Duo's screen change): nothing is held across it. One observer, made at the first pop.
    private func watchScene() {
        #if os(iOS)
        guard !watching else { return }
        watching = true
        NotificationCenter.default.addObserver(forName: UIApplication.willResignActiveNotification, object: nil, queue: .main) { _ in
            MainActor.assumeIsolated { PhoneSwipeOwner.shared.clear("scene") }
        }
        #endif
    }
}

/// UNIT KS1-C (the lead's ruling of 29 Nov 18:1x, form (a): "a swipe must not take the send's meaning"). THE SWIPE'S CUT: a finger's committed pop
/// has already moved the page, so the keys and the foot change in one commit: no arrival run (PhoneKeyArrival), no sign cross-fade, the word with
/// its sign (PhoneFrameBars' wordFade), the foot bar with no movement (PhoneFootBar), as at a send (PhoneSendCut), in a window of its own:
/// from the finished lift to one push's time after the completion (PHONE_PUSH_MS), bounded by the transition's duration and one push; closed
/// at a cancel. A plain window like PhoneSendCut's: read in the passes it governs, never observed.
@MainActor
enum PhoneSwipeCut {
    private static var until = Date.distantPast
    static var now: Bool { Date() < until }

    /// The finger lifted (PhoneSwipeOwner.lifted): finished, the window opens to its bound; cancelled, it closes.
    static func lifted(finished: Bool, seconds: Double) {
        until = finished ? Date().addingTimeInterval(seconds + PhoneFrameMotion.pushSeconds) : .distantPast
    }

    /// The pop completed: the window ends one push's time later.
    static func ends() { if now { until = Date().addingTimeInterval(PhoneFrameMotion.pushSeconds) } }
}
