import Observation
import SwiftUI

/// The opened Duo's two panes, side by side (docs/surfaces/duo-opened-sideways.md; drawing iphone-duo-s1 O1 to O3): what they hold and where
/// they stand. The view writes the two boxes when they move; the socket reads them (`rows iphone-duo.panes`), and the fold's band (the duo-fold
/// part) reads `list` and `mail` to stand between them. Nothing lays anything out from this state.
@MainActor @Observable
final class DuoPanesState {
    static let shared = DuoPanesState()
    /// The two panes are drawn now (the root chose the arrangement `two-panes` for the space it got).
    var drawn = false
    /// The space the arrangement was given, in points.
    var space: CGSize = .zero
    /// The list pane's box, in global points.
    var list: CGRect = .zero
    /// The mail pane's box: the root's one stack's half (PhoneFrameState.stackBox, served by the root as `stack_*`), in global points.
    var mail: CGRect { PhoneFrameState.shared.stackBox }
    /// The mail the right pane last held: the pane opens it again when it would otherwise show the list a second time (M1: the mail stays).
    var kept: String?
    /// The mail the search's live preview opened on the right (O3); nil once the person opened another one, or with the search closed.
    var previewing: String?
    /// The first result the person moved away from by opening another result (16:2x run: the preview took the second result back and opened the
    /// first again). While the search's first result is still this one, the preview stays off; new words (another first result) end the hold.
    var heldFor: String?
    /// The passage last handed to the mail on the right, and that mail (D7): the preview hands a result's passage again only when it changed.
    @ObservationIgnored var handed: (messageId: String, passage: ReaderPassage?)?
    /// The panes' own acts and body passes, counted by name only while the test door `iphone-duo.test.settle` has asked for them (one Bool
    /// test otherwise): served as `counts`, so a timed tap can say which of the panes' work ran in its window (the lead's C, 23 Nov).
    /// THE MAIL OPEN BEFORE THE SEARCH BEGAN (the lead's ruling, 23 Nov, device s11): what the right half shows whenever no result stands
    /// while the search is up; a mail the person opens by a tap during the search takes its place. Recorded when the search becomes active,
    /// cleared when it ends.
    @ObservationIgnored var beforeSearch: String?
    @ObservationIgnored var counting = false
    /// The reader's empty states drawn now (DuoPanesEmptyReader, each by its own token, in on its appearance and out on its leaving): served
    /// as `empty_readers` in `rows iphone-duo.drawn`, so a case reads how many are ON SCREEN, not what a rule would say. A set, not a count
    /// (the frame's handover, trap: SwiftUI's onDisappear can fire for a copy that never fired onAppear). Not observed: nothing is laid out from it.
    @ObservationIgnored var emptyReaders: Set<UUID> = []
    @ObservationIgnored var counts: [String: Int] = [:]
    func note(_ name: String) { if counting { counts[name, default: 0] += 1 } }
    /// "Hide list" (drawing O1's first column key, A4: "Back becomes Hide list"): the list pane leaves and the mail takes the whole width;
    /// the same key brings it back. Served as `list_state` ("shown" or "hidden").
    var listHidden = DuoPaneDrag.kept() == "full"   // D1a: the rest the person left (DuoPaneDrag), across launches
    /// The movement last started (served as `motion` and `motion_ms`, what a film of the phone is read against): "open", "close", "reply-in",
    /// "reply-out", or "none" (none yet, or Reduce Motion: no movement), and its time in ms. Written when the movement starts, never at its end.
    var motion = DuoPanesMotion.Kind.none.rawValue
    var motionMs = 0
    /// MAILBOXES IN THE LIST PANE (the lead's ruling, 21 Nov, on the owner's back swipe and "if a screen takes the closed
    /// screen, then it needs to take half the screen in open duo"): the list pane shows Mailboxes in the list's place, the open mail stays at the
    /// right. Set by the router through PhonePanes.sideMailboxes or by the pane's edge swipe; cleared when the panes are not drawn, on Hide list,
    /// on the fixture reset and when the pane takes the mail (Reply) or the search. Served as `side_surface`.
    var sideMailboxes = false
    /// The edge swipe back to Mailboxes, counted (what the lead's finger film is read against): started, cancelled (the list returned),
    /// finished (Mailboxes shown).
    var sideBackStarted = 0
    var sideBackCancelled = 0
    var sideBackFinished = 0
    /// D5.5 (unit D5): the finger's pop of the mail beside the list, served read only (`pop_travel`, `pop_moves`, `pop_finished`,
    /// `pop_cancelled`): the travel handed now (0 at rest, 1 the pane's width), how many moves were handed since launch, and how the pops
    /// ended. Never observed: a count changes nothing drawn.
    /// The travel handed now (0 at rest, 1 the pane's width); the list pane reads it into its one offset (DuoPanesView, D5.1).
    var popTravel: CGFloat = 0
    @ObservationIgnored var popMoves = 0
    @ObservationIgnored var popFinished = 0
    @ObservationIgnored var popCancelled = 0
    /// D5.9 (unit D5 round 2): where the travel of the last move came from (`translation`: the pop recognizer's own at that event; `percent`: the
    /// transition's progress, the fallback when the recognizer is no pan), and the end's time as handed, in ms (0 before the first end).
    @ObservationIgnored var popSource = ""
    @ObservationIgnored var popEndMs = 0
    /// D5.2: the movement of the travel's next change (the transition's own remaining time and curve at the pop's end); nil: at once (a move).
    @ObservationIgnored var popAnimation: Animation?
    /// A finger's pop of the mail beside the list runs, and its travel is handed (D5.1).
    @ObservationIgnored private(set) var popRunning = false

    /// D5.1: a finger's pop began (PhoneBackSwipe). Its travel is handed only on the two panes, only when the page popped is the mail whose
    /// level above (PhonePanes.levelAbove) is the list standing in the left half; never under Reduce Motion (the list moves when the pop ends,
    /// as before).
    func popBegan(_ m: AppModel, reduceMotion: Bool) {
        popAnimation = nil
        popRunning = !reduceMotion && drawn && PhonePanes.twoDrawn && DuoPanesActs.left(m) == "list"
            && PhoneRouter.shared.nav.top?.isThread == true && PhonePanes.levelAbove(ThreadPhoneState.overlayId) == InboxPhoneActs.surface
    }

    /// No pop ran after all (the system refused it): nothing is handed.
    func popAbandoned() { popRunning = false }

    /// D5.1, D5.3: a move of the pop (its own `percentComplete`, 0 to 1): one number written, an equal one writes nothing.
    func popMoved(_ fraction: CGFloat) {
        guard popRunning else { return }
        let v = min(1, max(0, fraction))
        guard v != popTravel else { return }
        popAnimation = nil
        popTravel = v
        popMoves &+= 1
    }

    /// D5.2: the pop's end. Finished: the travel goes on to 1; cancelled: back to 0; in `animation`, the transition's own remaining time.
    func popEnded(finished: Bool, animation: Animation?) {
        guard popRunning else { return }
        popRunning = false
        if finished { popFinished &+= 1 } else { popCancelled &+= 1 }
        popAnimation = animation
        popTravel = finished ? 1 : 0
    }

    /// The router's change has come (the left half shows Mailboxes): the travel rests at 0, at once, unseen (the list stands at the pane's width
    /// by the router's own rule then).
    func popRested() {
        guard !popRunning, popTravel != 0 else { return }
        popAnimation = nil
        popTravel = 0
    }
    /// The last answer of the Mailboxes door (PhonePanes.sideMailboxes), served as `side_answer`: what was asked and why it was taken or
    /// refused ("show: taken", "show: not drawn", "list: not shown"...), so a run says whether the frame called the hook and what it answered.
    var sideAnswer = ""
    /// Bumped by the fixture reset, so the side pane settles a swipe it holds (its offset is the view's own state).
    var resets = 0

    private init() {}

    func started(_ kind: DuoPanesMotion.Kind, reduceMotion: Bool) {
        motion = reduceMotion ? DuoPanesMotion.Kind.none.rawValue : kind.rawValue
        motionMs = reduceMotion ? 0 : DuoPanesMotion.ms
    }

    /// The list pane's CLIP (its content's box, the foot outside it), in global points: served as `list_clip_*`, so a check reads that no key
    /// of the list's foot straddles the clip's edge (the real opened Duo's pictures: the bar cut at the pane's bottom).
    var listClip: CGRect = .zero
    func setSpace(_ s: CGSize) { if space != s { space = s } }
    /// The app's own box the panes are laid in (DuoPanesLayout.app), served as `app_w` beside `space_w`.
    var app: CGSize = .zero
    func setApp(_ s: CGSize) { if app != s { app = s } }
}

/// THE HALVES RULE (the owner, 20 Nov 17:1x). The opened Duo is two EQUAL halves of the screen,
/// split at its middle (the app's space plus the column beside it, over 2), never a share read from a pane's minimum. The leading half holds the
/// list pane (or, while the reply is up, the mail it answers: O2); the trailing half holds the phone's one stack, the screen on top, with the
/// side column INSIDE that half (duo.css `.dpl` and `.dpr`, the mail pane ending at the column). So the screen that fills the closed Duo beside
/// its column (the open mail, the reply) fills the trailing half beside the same column, in the same places. The list never under
/// PANE_LIST_MIN_PT; PANE_MAIL_MIN_PT chooses the arrangement (PhoneArrangementRule) only. One hairline between, taken from the trailing half.
enum DuoPanesLayout {
    static var hairline: CGFloat { WhooshMetrics.separator / 2 }
    /// THE CLOSED SCREEN'S CONTENT WIDTH beside its column (the owner, 21 Nov; the lead's design: the stack's half of the
    /// opened Duo is the closed screen, point for point). Measured by the lead on the Duo (build 5080e2973: 382 closed, 391 opened). The device's
    /// closed screen cannot be read while the phone is open, so it is a device number. Awaiting its ledger row (DUO_CLOSED_CONTENT_PT).
    static let closedContent: CGFloat = 382   // awaiting its ledger row

    /// The width between the panes: the band when one is injected; beside the Duo's column, the room that leaves the stack's half exactly the
    /// closed screen's content width (the halves' 9.5 points of difference stand beside the fold, never in the mail); else one hairline.
    static func gap(_ band: DuoFoldBand?, app: CGFloat = 0, list: CGFloat = 0, column: CGFloat = 0) -> CGFloat {
        if let b = band { return b.width }
        guard column > 0 else { return hairline }
        return max(hairline, app - list - closedContent)
    }

    /// With the fold's band injected (the duo-fold part's DuoFoldInputs), the panes stand either side of it and the gap IS the band (O5):
    /// nothing stands in it. Taken from the fold part's patch (lane/duo-fold _captures/duofold/outside-owns-panes-band.patch).
    static func widths(_ space: CGSize, band: DuoFoldBand? = nil, column: CGFloat = 0) -> (list: CGFloat, mail: CGFloat) {
        if let b = band, b.along != .vertical, b.to <= space.width, b.from > 0 {
            let mail: CGFloat = space.width - b.to
            return (b.from, mail)
        }
        let half: CGFloat = (space.width + column) / 2   // the screen's middle, unrounded: two equal halves
        let list: CGFloat = min(max(PhoneArrangementRule.listMin, half), space.width - hairline)
        let mail: CGFloat = max(0, space.width - list - hairline)
        return (list, mail)
    }

    /// D1.3 on the opened layout at a partly open hinge (the lead, 24 Nov): how much of the list pane's trailing edge the hinge's band covers, in
    /// points along x (the band in the space's points, the list from the space's leading edge). 0 with no band, a band across the height (the
    /// upright split keeps its own cut) or a band beyond the list.
    static func foldClear(_ band: DuoFoldBand?, list: CGFloat) -> CGFloat {
        guard let b = band, b.along != .vertical, list > 0 else { return 0 }
        return min(list, max(0, list - b.from))
    }

    /// The column beside the panes: its width when the frame reports an edge (the system's column, or the frame's keys there), else none.
    static func column(_ ctx: PhoneFrameContext) -> CGFloat { ctx.columnEdge == nil ? 0 : PhoneMetrics.columnWidth }

    /// THE APP'S OWN BOX, the panes' room: the space the root hands, never wider than the frame's measured app box (its `content`, in the
    /// space's points). The lead's reading of the first opened Duo picture (build 20:38, O1-thread-open.png, letter A): the mail's lines ran
    /// under the side column, cut at its edge: laid out in a space that still held the column's 84. The halves rule adds the column back.
    @MainActor static func app(_ space: CGSize) -> CGSize {
        let s = PhoneFrameState.shared
        let measured = s.content.width / max(s.scale, 0.01)
        return CGSize(width: s.content.width > 0 ? min(space.width, measured) : space.width, height: space.height)
    }

    /// The arrangement accepts a space when the frame's one rule says two panes fit across it.
    static func accepts(_ space: CGSize) -> Bool { PhoneArrangementRule.arrangement(for: space) == PhoneArrangementRule.twoPanes }
}
