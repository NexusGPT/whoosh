import SwiftUI
#if os(iOS)
import UIKit
#endif

/// THE REPLY RIDES UP ON THE KEYBOARD AND UNFOLDS (the owner, 21 Nov 02:27;
/// the lead's design, round 2, after the film m8 of round 1). The reply stays in the router's path (its surface, its probe and the frame's keys are
/// unchanged) but is not pushed: the root draws it in a COVER LAYER over the stack's half (PhoneCoverMove draws the card).
///   1. one clock, the KEYBOARD's: the card's progress is read from the keyboard's own inset in the same update the system moves it, so the card
///      moves with the keyboard's own duration and curve; its bottom edge is the keyboard's top once the keyboard reaches the field, its top
///      edge grows from the field's top to the half's top; no number of ours times it (a spring only when no keyboard comes);
///   2. the field's words travel to the page's first line (one text); the page's content fades in from 20 % to 70 % of the move;
///   3. the card is over the stack and its bars (an overlay on the stack's host), the page's content rides with the card's top edge, never cut by it;
///   4. corners: the field's capsule to the screen's; 5. Cancel and Send: the exact reverse, the content leaving from 100 % to 60 %, the tools
///      line inside the card's mask, the frame's foot drawn again when the card is back in the field (`coverMoving`);
///   6. every field is a source (the phone's foot, the closed Duo's foot row, the opened Duo's card); 7. behind: scale and dim on the same clock;
///      Reduce Motion: a fade; nothing waits: the route changes at once.
enum PhoneCover {
    /// The registered pages drawn in the cover layer, not pushed.
    static let pages: Set<String> = ["iphone-reply"]

    static func isCover(_ route: PhoneRoute?) -> Bool {
        if case .part(let key)? = route { return pages.contains(key.surface) }
        return false
    }

    /// The cover's page as drawn (global points), for the state row only.
    @MainActor static var pageBox: CGRect = .zero
    /// The progress last drawn (PhoneCoverMove), for the state row only; 0 once the card is gone.
    @MainActor static var drawnP: CGFloat = 0
    /// The height the page UNDER the cover is held at while the cover is on top (its box's height when the cover opened), 0 with no cover; for
    /// the state row only (`cover_page_held_h`).
    @MainActor static var heldH: CGFloat = 0
    /// The page under the cover as laid out (global points, before the behind scale), for the state row only (`cover_behind_y`, `cover_behind_h`).
    @MainActor static var behindBox: CGRect = .zero

    /// The router's path as the NavigationStack holds it: a cover on top is not pushed.
    static func stacked(_ path: [PhoneRoute]) -> [PhoneRoute] { isCover(path.last) ? Array(path.dropLast()) : path }
}

/// The move's numbers, awaiting their ledger rows (the lead adds them after his film reading).
enum PhoneCoverMetrics {
    static let growSeconds = 0.35          // REPLY_GROW_MS: only when no keyboard comes (a hardware keyboard): one spring without bounce
    static let behindScale: CGFloat = 0.96 // REPLY_BEHIND_SCALE
    static let behindDim = 0.12            // REPLY_BEHIND_DIM
    static let contentFrom: CGFloat = 0.2  // the page's content fades in from 20 % of the move…
    static let contentTo: CGFloat = 0.7    // …to 70 %
    static let leaveTo: CGFloat = 0.6      // the way back: the content leaves between 100 % and 60 % of the move
    static let fadeSeconds = 0.15          // REPLY_FADE_MS, Reduce Motion
    static let screenCorner: CGFloat = 56  // the drawn phone's screen corner (board iphone-screens-s1 index.html:22 `.ph{border-radius:56px}`)
    /// The dim is the window scrim's ink (WhooshPalette.windowScrim, 30 %) at the share that gives REPLY_BEHIND_DIM.
    static var scrimShare: Double { behindDim / 0.30 }
}

/// The cover's state over the stack: which page it draws, whether it is going back, and the keyboard's place. `route`: the cover on top now.
struct PhoneCoverHost: ViewModifier {
    let route: PhoneRoute?
    @State private var drawn: PhoneRoute?
    @State private var closing = false
    @State private var fallback: CGFloat = 0     // the progress when no keyboard carries the card
    @State private var keyboardShown = false
    @State private var faded: Double = 1
    @State private var ticket = 0                // the move in flight: a late timer of an older move does nothing
    @State private var restH: CGFloat = 0        // the page's box height while no cover is drawn: the height it keeps under a cover
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func body(content: Content) -> some View {
        GeometryReader { g in
            // THE KEYBOARD, two ways (the lead, film m9: on the Duo the page never opened): it either gives this page a bottom inset, or the
            // system shrinks the page's own box above it (the stack's half avoids the keyboard: stack_h 590 to 320 on the closed Duo); the notice
            // (shown, hidden) carries the card on the keyboard's own duration either way.
            // the card's end is the field's bottom on every frame, the keyboard covering what is under its top (PhoneCoverMove); never this
            // box less its bottom inset (the lead, films m14 of 50225c280: that inset held the page's other bars, the card ended at the body)
            let s = PhoneFrameState.shared
            // the layer's place in global points with its size in its OWN points (the lead, the half-folded pose of 1fce27de8: in a scaled
            // space the global size is the scaled one, and the card was drawn a scale's share of the half, pushed off its corner)
            let box = CGRect(origin: g.frame(in: .global).origin, size: g.size)
            // ONE DRIVER BOTH WAYS, the card's own spring (the lead, film motion-q8 of c9fd49eb4: the first changed picture showed the card
            // within 10 of its place, no rise seen): the keyboard's rise no longer sets the card to 1 in the keyboard's own transaction, whose
            // clock started inside the opening's busy turn; the spring starts on the turn after the card's first picture. The way back follows
            // the keyboard's notice alone (K1: a foot's inset changing on Cancel is not the keyboard)
            let target: CGFloat = drawn == nil ? 0 : (s.coverHeld ?? (reduceMotion ? 1 : fallback))
            content
                // THE PAGE UNDER THE CARD KEEPS ITS HEIGHT (the lead, film q13 of c3283f4c7, the closed Duo: the system shrinks the stack's own box
                // above the keyboard, 590 to 320, no inset to ignore; the open mail's page laid out again and its web view showed blank): while a
                // card is drawn the page is laid out at the height its box had when the cover opened, from its top; what passes the box's bottom
                // stands under the keyboard, as on the phone (where the box below ignores the keyboard's inset, as before). No cover: the box's own.
                .frame(height: drawn != nil && restH > 0 ? restH : nil, alignment: .top)
                // NO second frame round it (the lead, film q15 of 71749cbfd: with the reply up the mail stood about 100 higher, its title cut): a
                // frame of the box's shrunk height inside the keyboard's ignored region placed the held page by that frame, not by its top; the
                // reader lays its child at its top-leading corner, so the held page keeps its top
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { b in
                    PhoneCover.behindBox = b   // served `cover_behind_y/h`
                    if drawn != nil, restH > 0, abs(b.height / max(s.scale, 0.01) - restH) < 1 { PhoneFootTrace.once("behind-held-laid") }
                }
                // THE PAGE BEHIND KEEPS ITS ROOM (the lead, motion-q10 of 1fce27de8: the opened message blurred and faded from the bottom up
                // before the card covered it, the page's bottom room growing with the keyboard): while a card is drawn the page under it ignores
                // the keyboard's region; this reader and the card keep reading the keyboard (the card's end, the reply's own room)
                .ignoresSafeArea(drawn != nil ? .keyboard : [], edges: .bottom)
                .modifier(PhoneCoverMove(p: target, route: drawn, closing: closing, box: box, scale: s.scale, stack: s.stackBox,
                                         fade: faded))
        }
        // the reader does NOT ignore the keyboard (the lead, m13: the reply's and the new message's tools lines, anchored with a bottom inset,
        // stood behind the keyboard on every page the host wraps): it ends on the keyboard as the pages do, and reads it by its own shrink
        .onChange(of: route, initial: true) { _, now in change(to: now) }
        // the box's height while no card is drawn (read before the card opens, frozen while it stands): the height the page is held at
        .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { h in if drawn == nil { restH = h } }
        // the host leaving with its card still drawn (its page gone with the route) never runs `finish`: the row's card fields go with it (the
        // lead, wave-w10: cover_p 1 at rest after a send on three of five)
        .onDisappear { if drawn != nil { PhoneCover.drawnP = 0; PhoneCover.pageBox = .zero; PhoneCover.heldH = 0; PhoneFrameState.shared.setCoverCard(.zero) } }
        .phoneKeyboardNotes(show: shown, hide: hidden)
    }

    private func change(to now: PhoneRoute?) {
        ticket += 1
        let t = ticket, s = PhoneFrameState.shared
        if let now {
            if drawn == nil { s.coverOpened(); PhoneActClock.openingStarted() }   // one card more, and the press's time (cover_cards, cover_first_ms)
            // inserted with no animation of the transaction that brought the route (a push's): the page is laid out at its place (R-O1)
            var still = Transaction()
            still.disablesAnimations = true
            withTransaction(still) { drawn = now; closing = false; fallback = 0 }
            PhoneCover.heldH = restH   // the page under the cover held at its height of now (served `cover_page_held_h`)
            PhoneFootTrace.once("host-change")
            s.setCoverClosing(false); s.setCoverMoving(true)
            if reduceMotion {
                faded = 0
                withAnimation(.easeOut(duration: PhoneCoverMetrics.fadeSeconds)) { faded = 1 } completion: { if t == ticket { s.setCoverMoving(false) } }
                return
            }
            // R-O2 (the lead, films q4: 170 to 200 ms of a half-changed foot before the card): the card starts on the frame after the press, in
            // ONE spring of its own, never waiting for the keyboard's start; the keyboard rises behind it (the card runs on under the keyboard,
            // PhoneCoverMove). One driver only (R-O1: two drivers, the keyboard's and a spring, crossed on one frame and the card was seen twice)
            DispatchQueue.main.async {
                guard t == ticket, !closing else { return }
                withAnimation(.spring(duration: PhoneCoverMetrics.growSeconds, bounce: 0)) { fallback = 1 } completion: { if t == ticket { s.setCoverMoving(false) } }
            }
        } else if drawn != nil {
            // A SEND closes in one commit (PhoneSendCut): the card, the dim and the foot's absence end now, the wave covering the change; the
            // keyboard leaves by itself under it. Cancel keeps the movement below.
            if PhoneSendCut.now, !reduceMotion {
                var cut = Transaction()
                cut.disablesAnimations = true
                withTransaction(cut) { finish(t) }
                PhoneCoverKeyboard.resign()
                return
            }
            closing = true
            s.setCoverClosing(true); s.setCoverMoving(true)
            if reduceMotion {
                withAnimation(.easeOut(duration: PhoneCoverMetrics.fadeSeconds)) { faded = 0 } completion: { finish(t) }
            } else if keyboardShown, PhoneFrameState.shared.keyboardHeight > 0 {
                fallback = 1          // the card stays at 1 until the keyboard's own way down carries it back (hidden)
                PhoneCoverKeyboard.resign()
                // the keyboard's notice may never come (it went down before, or another view kept it): the way back then runs on its own
                // spring, so the page under it never stays at the behind scale with no cover on top (the lead, local57: 18 read as 17.3)
                DispatchQueue.main.asyncAfter(deadline: .now() + PhoneCoverMetrics.growSeconds * 2) {
                    guard t == ticket, closing, drawn != nil else { return }
                    withAnimation(.spring(duration: PhoneCoverMetrics.growSeconds, bounce: 0)) { fallback = 0 } completion: { finish(t) }
                    footBack(t, after: PhoneCoverMetrics.growSeconds)
                }
            } else {
                withAnimation(.spring(duration: PhoneCoverMetrics.growSeconds, bounce: 0)) { fallback = 0 } completion: { finish(t) }
                footBack(t, after: PhoneCoverMetrics.growSeconds)
            }
        }
    }

    /// The keyboard came: the card is already on its way (R-O2), it does not wait for this notice.
    private func shown(_ seconds: Double) { keyboardShown = true }

    /// The way back, on the keyboard's own way down (its notice's duration).
    private func hidden(_ seconds: Double) {
        keyboardShown = false
        guard closing else { return }
        let t = ticket
        withAnimation(Self.keyboard(seconds)) { fallback = 0 } completion: { finish(t) }
        footBack(t, after: seconds)
    }

    /// R-C1 (the lead, films q4: the mail stood 4 to 5 frames without its foot after Cancel): the foot comes back at the way back's own
    /// duration, in the card's last frames, not at the spring's settling (its completion comes later than its duration).
    private func footBack(_ t: Int, after seconds: Double) {
        DispatchQueue.main.asyncAfter(deadline: .now() + seconds) {
            guard t == ticket else { return }
            PhoneFrameState.shared.setCoverClosing(false); PhoneFrameState.shared.setCoverMoving(false)
        }
    }

    /// The keyboard's movement as the notice gives it: its duration, no bounce (none when it gives none).
    private static func keyboard(_ seconds: Double) -> Animation? { seconds > 0 ? .spring(duration: seconds, bounce: 0) : nil }

    private func finish(_ t: Int) {
        guard t == ticket else { return }
        if drawn != nil { PhoneFrameState.shared.coverClosed() }
        drawn = nil; closing = false; fallback = 0; faded = 1
        PhoneFrameState.shared.setCoverClosing(false); PhoneFrameState.shared.setCoverMoving(false); PhoneFrameState.shared.setCoverCard(.zero)
        PhoneCover.pageBox = .zero; PhoneCover.drawnP = 0; PhoneCover.heldH = 0
    }
}

/// The keyboard's own notices (its duration), and the one way to send it down; nothing on the Mac.
enum PhoneCoverKeyboard {
    @MainActor static func resign() {
        #if os(iOS)
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
        #endif
    }
}

extension View {
    func phoneKeyboardNotes(show: @escaping @MainActor (Double) -> Void, hide: @escaping @MainActor (Double) -> Void) -> some View {
        #if os(iOS)
        onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillShowNotification)) { note in
            show(note.userInfo?[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double ?? 0)
        }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification)) { note in
            hide(note.userInfo?[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double ?? 0)
        }
        #else
        self
        #endif
    }
}
