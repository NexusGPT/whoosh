import SwiftUI

/// The duo-upright part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"): the arrangement `upright-split` (screen O4, Duo
/// rule 6), chosen when the space holds a mail across and both panes down (`PhoneArrangementRule`, the one rule the frame reports too).
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum DuoUprightRegistration {
    static func register() {
        // No clearing at `fixture reset` (16:2x run, four reds at once: the reset cleared the boxes while both halves stayed drawn and unmoved, and
        // `onGeometryChange` writes only on a change, so `split` read false for good). The boxes are what is drawn: a half that leaves clears them
        // (DuoUprightView `.onDisappear`).
        // fixture-reset: none, DuoUprightFrames holds the two halves' drawn boxes (a measure of what is on screen, no screen state); a half that leaves clears them
        // the ONE-STACK form (PhoneSideStack): the list half is the side pane at the bottom, the root's one stack the mail half
        PhoneRegistry.addArrangement(id: PhoneArrangementRule.uprightSplit, rank: DuoUprightMetrics.rank,
                                     accepts: { PhoneArrangementRule.arrangement(for: $0) == PhoneArrangementRule.uprightSplit },
                                     side: { DuoUprightSide.pane($0) })
    }
}
