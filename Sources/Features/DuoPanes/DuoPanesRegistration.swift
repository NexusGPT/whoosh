import SwiftUI

/// The duo-panes part's registration (docs/IPHONE-CONTRACT.md "Registering without a root edit"). Written by the root cut; from then on this file
/// is the duo-panes part's own: it adds its screens, arrangements and settings pages here, and never edits a root file to add one.
/// `register()` runs once, from PhoneRegistry.registerAll, on the main actor; it must not read PhoneRouter.shared (the router calls it).
@MainActor
enum DuoPanesRegistration {
    static func register() {
        // The opened Duo (O1, O2): the list and the mail side by side, whenever the frame's one rule says two panes fit across the space the app
        // gets (PhoneArrangementRule; no Duo size here). Rank 20: above a split arrangement that accepts the same space, if one is registered.
        // THE ONE-STACK FORM (root's contract, PhoneSideStack.swift): the side pane beside the root's one stack; only the side pane leaves on
        // the closing (DuoPanesMotion.closing, passed in DuoPanesSidePane.pane).
        PhoneRegistry.addArrangement(id: PhoneArrangementRule.twoPanes, rank: 20, accepts: { DuoPanesLayout.accepts($0) }, side: { space in
            DuoPanesSidePane.pane(space)
        })
        // NO HALF FOLD OF ITS OWN (ruling D1.1, the lead, 24 Nov, on the owner's words): a partly
        // open Duo takes the arrangement its space takes fully open (the two panes above, the upright split on a tall space), so the screen
        // that filled the closed Duo stays in its half from the first angle to the last; no desk, no deck, no drawn keys of the fold's.
        DuoPanesReset.register()
        DuoPanesWatch.start()   // the opening's and the closing's record, from the frame's arrangement
        // Mailboxes in the list pane (the frame's seam on PhonePanes; the router calls it: the Mailboxes key, a mailbox opened)
        PhonePanes.sideMailboxes = { DuoPanesActs.sideMailboxes($0) }
        PhonePanes.sideSurface = { DuoPanesActs.sideSurface() }
        // the list pane shown (the frame's hook, root/frame bd70dccb3; the lead's ruling of 23 Nov, way 5): read from the very value the pane
        // draws from, so the frame's answer (PhonePanes.twoDrawn: the search's open, the in-place rule) and the pane never differ; no copy
        PhonePanes.listShown = { !DuoPanesState.shared.listHidden }
        // the reader's half empty (R1 to R3, 24 Nov): the frame draws no foot and no column beside the empty reader, on the two panes and upright
        PhonePanes.readerEmpty = { DuoPanesActs.readerEmpty(AppModel.shared) }
        PhonePanes.searchHalf = { DuoPanesActs.searchHalf(AppModel.shared) }   // D2-S: the half that draws the search
        // the column's Hide list key runs this part's act (the duo-column part's seam, lane/duo-column 157e31d97: drawn only once it is set)
        DuoPanesHook.hideList = { DuoPanesActs.toggleList() }
        PhonePanes.holds = { key, replay in DuoPaneDrag.shared.hold(key, replay) || DuoUprightRise.shared.hold(key, replay) }   // unit D1a: the frame's box writes held while the drag moves a pane
        DuoPanesHook.listHidden = { DuoPanesState.shared.listHidden }   // the key's word: "Show list" while hidden (lane/duo-column 316685542)
    }
}
