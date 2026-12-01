import Observation
import SwiftUI
#if os(macOS)
import AppKit
#endif

/// The opened Duo's movements (the lead's design of 21 Nov, on the owner's words of 02:27). Plain SwiftUI: an offset, a blur and an opacity on a pane, one spring from the canon (PhoneFrameMotion.swap: the smooth spring over
/// MOTION_MAX_MS, docs/MOTION.md rule 4). No timer, no shader, no snapshot. The state is drawn on the frame it changes; the movement only follows
/// it, and nothing waits for it to end. At rest every effect is exactly zero (no blur, opacity 1). Reduce Motion: no movement (nil).
enum DuoPanesMotion {
    /// How far a pane that arrives (or leaves) stands toward the fold at its start, in points (docs/CONSTANTS.md DUO_PANE_SHIFT_PT).
    static let shift = CGFloat(WhooshConstants.DUO_PANE_SHIFT_PT)
    /// The blur of a pane that arrives (or leaves) at its start, clearing to zero as it settles (docs/CONSTANTS.md DUO_PANE_BLUR_PT).
    static let blur = CGFloat(WhooshConstants.DUO_PANE_BLUR_PT)

    /// The one spring of every pane movement: the frame's swap (.smooth over MOTION_MAX_MS), nil under Reduce Motion.
    static func animation(_ reduceMotion: Bool) -> Animation? { reduceMotion ? nil : PhoneFrameMotion.swap }
    /// The system's Reduce Motion, for an act outside a view (Hide list's toggle), read as ReaderMessageHeader.keyAnimation reads it.
    #if os(macOS)
    @MainActor static var systemReducesMotion: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceMotion }
    #else
    @MainActor static var systemReducesMotion: Bool { UIAccessibility.isReduceMotionEnabled }
    #endif
    /// The time a movement takes, in ms, as the state row serves it (`motion_ms`).
    static var ms: Int { WhooshConstants.MOTION_MAX_MS }
    /// The hairline between the panes draws last on the opening: a fade over READER_CROSSFADE_MS that starts READER_CROSSFADE_MS in (both
    /// canon numbers; it ends inside MOTION_MAX_MS).
    static var hairline: Animation { .easeOut(duration: WhooshMotion.readerCrossFade).delay(WhooshMotion.readerCrossFade) }
    /// The ground drawn edge to edge behind both panes: the list's screen ground (the frame's ground token, PhoneFrameGrounds), the paper the
    /// left pane stands on.
    /// Main actor: the frame's grounds and the part's surface names live there (the lead, 21 Nov: the compile of 799b797c4 stopped here:
    /// "call to main actor-isolated static method 'ground(for:)' in a synchronous nonisolated context"). Only views read it.
    @MainActor static var ground: Color { PhoneFrameGrounds.ground(for: DuoPanesActs.inboxSurface).color }

    /// The kinds of movement the state row names (`motion`).
    enum Kind: String { case open, close, replyIn = "reply-in", replyOut = "reply-out", none }

    /// B1, B3: the mail entering the left pane comes from the right half, `distance` away (the list's width and the gap: one pane over), and
    /// goes back there. The left pane is the screen's half; the right pane's mail is that half less the side column, so the mail's lines are
    /// laid out again at the left pane's width (named in the dossier). Reduce Motion: no movement.
    /// Main actor (as `listAside` and `closing`): built from views only; a ViewModifier's initializer may be main-actor isolated in Swift 6.
    @MainActor static func mailTravel(_ distance: CGFloat, _ reduceMotion: Bool) -> AnyTransition {
        reduceMotion ? .identity : .offset(x: distance)
    }
    /// B1, B3, P1: the list steps aside under the travelling mail toward the left edge, shifted, blurred and cleared, and returns the same way: the KEPT list's veil
    @MainActor static func listAside(_ reduceMotion: Bool) -> DuoPanesVeil {
        reduceMotion ? .rest : DuoPanesVeil(dx: -DuoPanesMotion.shift, blur: DuoPanesMotion.blur, shown: false)
    }

    /// A4, closing: the side pane's removal (PhoneSidePane.leaving; the root plays it while it still draws the side pane, the stack stays). It
    /// sets `duoPanesClosing`; the side pane reads it and goes toward the fold, blurred and clearing.
    @MainActor static var closing: AnyTransition { .modifier(active: DuoPanesClosing(on: true), identity: DuoPanesClosing(on: false)) }
}

/// A pane on its way: shifted by `dx`, blurred by `blur`, shown or cleared. At rest (0, 0, shown) it draws exactly as no modifier.
struct DuoPanesVeil: ViewModifier {
    var dx: CGFloat = 0
    var blur: CGFloat = 0
    var shown = true

    func body(content: Content) -> some View {
        content.offset(x: dx).blur(radius: blur).opacity(shown ? 1 : 0)
    }

    static let rest = DuoPanesVeil()
    /// The side pane standing toward the fold (its fold edge is at its right: +), blurred and cleared: where the list arrives from (A2) and
    /// leaves to (A4). The stack's half is the root's (PhoneSideStack veils it on the opening with the list on top).
    static let atTheFold = DuoPanesVeil(dx: DuoPanesMotion.shift, blur: DuoPanesMotion.blur, shown: false)
}

/// The closing transition's carrier: it only tells the panes they are leaving.
struct DuoPanesClosing: ViewModifier {
    let on: Bool
    func body(content: Content) -> some View { content.environment(\.duoPanesClosing, on) }
}

private struct DuoPanesClosingKey: EnvironmentKey {
    static let defaultValue = false
}

extension EnvironmentValues {
    /// True while the two panes leave (the root's removal transition, DuoPanesMotion.closing).
    var duoPanesClosing: Bool {
        get { self[DuoPanesClosingKey.self] }
        set { self[DuoPanesClosingKey.self] = newValue }
    }
}

/// The record of the opening and the closing (`motion` "open", "close"), written from the FRAME'S ARRANGEMENT itself, never from this part's
/// view life: the 2da45e552 runs read "reply-out" after a close and an open made by the test tool, so neither the side pane's appear nor the
/// closing's environment reached the record (a removal turned back, or a removed view not updated: unverified which). One observation of
/// `PhoneFrameState.context` (no timer, no polling), re-armed after each change; the record is written on the main actor's next turn after the
/// arrangement changes, when the root starts the movement. Reduce Motion: "none".
@MainActor
enum DuoPanesWatch {
    private static var armed = false
    private static var last: String?

    /// Once, from the part's registration.
    static func start() {
        guard !armed else { return }
        armed = true
        last = PhoneFrameState.shared.context.arrangement
        arm()
    }

    private static func arm() {
        withObservationTracking { _ = PhoneFrameState.shared.context.arrangement } onChange: {
            Task { @MainActor in changed(); arm() }
        }
    }

    private static func changed() {
        DuoPanesState.shared.note("DuoPanesWatch.changed")   // the watch's re-arm after a change of the frame's context
        let now = PhoneFrameState.shared.context.arrangement
        defer { last = now }
        guard now != last else { return }
        let two = PhoneArrangementRule.twoPanes
        // `drawn` follows the arrangement too (c9fd49eb4: after the test tool's close and open the side pane's appear did not run, `drawn`
        // stayed false and the Mailboxes door refused)
        DuoPanesState.shared.drawn = now == two
        if now == two { DuoPanesState.shared.started(.open, reduceMotion: DuoPanesMotion.systemReducesMotion) }
        else if last == two {
            DuoPanesState.shared.started(.close, reduceMotion: DuoPanesMotion.systemReducesMotion)
            DuoPanesState.shared.sideMailboxes = false; DuoPanesOpener.closeLeftOverlays()   // the panes are not drawn: the list pane's Mailboxes goes with them, and its menu and confirm unless the list is on top (unit LV1)
        }
    }
}
