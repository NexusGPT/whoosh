import Observation
import SwiftUI

/// Which arrangement of the app a space holds (docs/DESIGN.md "iPhone Duo" rules 5, 6 and 8; docs/IPHONE-CONTRACT.md "Ids": an arrangement id is a
/// plain word). Chosen from the space the app gets and the content's own minimums, never from a known screen size: a list pane needs
/// PANE_LIST_MIN_PT, a mail pane PANE_MAIL_MIN_PT (docs/CONSTANTS.md). The Duo parts draw the arrangements; their `accepts` call this rule, so
/// the word the frame reports and the arrangement the root draws are one decision.
enum PhoneArrangementRule {
    static let stack = "stack"
    static let twoPanes = "two-panes"
    static let uprightSplit = "upright-split"
    /// The half fold (drawings M6 and M7 of iphone-duo-s1, the writing desk and the desk deck): the panes part's own arrangement, accepted on any
    /// half-folded space (its DuoFoldArrangement, rank 30, commit b55d9911a); the word is declared here with the other arrangement words.
    static let halfFold = "half-fold"

    static var listMin: CGFloat { CGFloat(WhooshConstants.PANE_LIST_MIN_PT) }
    static var mailMin: CGFloat { CGFloat(WhooshConstants.PANE_MAIL_MIN_PT) }

    /// The arrangement's panes draw their own feet, so the frame draws none across the screen: the upright split while it splits (O4: under the
    /// list half; the stack's top is the inbox or its mail, as DuoUprightView). NOT two panes (the owner, 21 Nov 10:5x, the lead's design): the
    /// stack's half carries THE CLOSED SCREEN'S FOOT, drawn by the frame in that half (PhoneFrame `footLead`); the list pane keeps its own.
    /// The half fold: no foot across the bottom, over the desk's table half (M6 and M7 draw none; the desk's keys are the part's own).
    static func panesDrawFeet(_ arrangement: String, top: PhoneRoute?) -> Bool {
        if arrangement == halfFold { return true }
        guard arrangement == uprightSplit else { return false }
        switch top { case .inbox?, .thread?: return true; default: return false }
    }

    /// Side by side when a list and a mail fit across; one above the other when they fit down and a mail fits across; else the one stack.
    static func arrangement(for space: CGSize) -> String {
        if space.width >= listMin + mailMin { return twoPanes }
        if space.height >= listMin + mailMin, space.width >= mailMin { return uprightSplit }
        return stack
    }

    /// The arrangement the root DRAWS for this space, the word the frame reports: the highest-ranked registered arrangement that accepts it
    /// (PhoneRegistry, as PhoneRootStack), else the size rule above. The size rule itself never reads the registry: the parts' `accepts` call it.
    @MainActor static func drawn(for space: CGSize) -> String {
        PhoneRegistry.arrangement(for: space)?.id ?? arrangement(for: space)
    }
}

/// The side column's edge (docs/lanes/duo-skill-read.md, statements 4 and 5, change 2): the edge the system reports for its vertical bar
/// (`toolbarVerticalEdge`, iOS 27.1); in a test copy only, the rig's input when the system reports none. Never inferred from a size, a device
/// or an orientation: with no reported edge the keys stay in the foot bar, whatever the space.
enum PhoneBarEdge {
    static func resolve(system: HorizontalEdge?, input: HorizontalEdge?) -> HorizontalEdge? {
        system ?? input
    }
}
