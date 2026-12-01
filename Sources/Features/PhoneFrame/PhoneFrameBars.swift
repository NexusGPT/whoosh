import SwiftUI

/// One key as the frame draws it: a glass circle (the board's `.k > i`, 52 pt) inside a tap area of at least PhoneMetrics.keyWidth by keyTarget
/// (in the closed Duo's column exactly columnKeyWidth wide), its word under it in the column, read out in both. A key keeps its place; when the screen swaps its sign or word, the swap runs inside
/// MOTION_MAX_MS.
struct PhoneFrameKeyButton: View {
    let key: PhoneKey
    var showsWord = false
    /// A foot key's circle where a drawing sets its own (the opened Duo's list pane, duo.css `.dpl .bar .bb`, 54); nil: the frame's rule.
    var side: CGFloat? = nil
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    @State private var instance = PhoneFrameState.keyInstance()   // this drawing's own box in `key_frames`, never another's of the same id
    @Environment(\.phoneColumnWords) private var columnWords   // the word-drop rule (PhoneColumnLine.swift)
    @Environment(\.phonePane) private var pane   // a key names the pane its act was taken in (PhonePanes.noteAct: the undo capsule's half)
    @State private var held = false   // a long press just ran its act: the lift's tap is not the key's act (keys with `longPress` only)

    var body: some View {
        Group {
            if key.menu.isEmpty, let wheel = key.wheel {
                Button(action: act) { face }.buttonStyle(PressStyle())
                    .simultaneousGesture(DragGesture(minimumDistance: PhoneMetrics.keyTarget / 2)
                        .onChanged { wheel($0.translation.height) }
                        .onEnded { _ in wheel(nil) })
            } else if key.menu.isEmpty, let hold = key.longPress {
                // ONLY a key that has a long press takes one (Send later on the new message's Send): the press that held skips the tap at its lift
                Button(action: { if held { held = false } else { act() } }) { face }.buttonStyle(PressStyle())
                    .simultaneousGesture(LongPressGesture().onChanged { _ in held = false }.onEnded { _ in held = true; PhonePanes.shared.noteAct(pane); hold.action() })
                    .accessibilityAction(named: Text(Words.text(hold.word))) { PhonePanes.shared.noteAct(pane); hold.action() }
            } else if key.menu.isEmpty {
                Button(action: act) { face }.buttonStyle(PressStyle())
            } else {
                // the Menu holds the CIRCLE alone, its word stays outside: the system lifts a menu label's glass to the label's whole box (the
                // real Duo, 15:48: Filter drawn as a 68 pt glass round its word, Mailboxes and Select 52 with the word under)
                keyStack {
                    Menu {
                        ForEach(key.menu) { item in Button(Words.text(item.word), systemImage: item.symbol) { PhonePanes.shared.noteAct(pane); item.action() } }
                    } label: { circleFace }
                    .menuStyle(.button).buttonStyle(PressStyle())
                    .accessibilityLabel(Words.text(key.word))   // the menu is its own element: named, or it stood nameless under Filter
                }
            }
        }
        // A KEY'S FORM CHANGES AT ONCE (the lead, 23 Nov, the reply after a cancelled swipe: the list's Filter, a menu, stood bare where Send
        // stood): a button, a wheel and a menu are three views, and an animated swap between them left the leaving one drawn and the coming
        // one unseen; only the sign and the word inside one form cross-fade
        .transaction(value: form) { $0.animation = nil }
        // the screen's push (the key's id carries the screen's word): the sign cross-fades in the push's own time and curve, inside the same
        // circle; a sign change on the same screen keeps the swap's shorter time (the inner modifier wins for the change it names)
        .animation(reduceMotion || PhoneSendCut.now || PhoneSwipeCut.now ? nil : DuoLineOpenStack.keysFade ?? PhoneFrameMotion.push, value: key.id)
        .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: key.symbol)
        .accessibilityLabel(Words.text(key.word))
        .accessibilityValue(key.note ?? "")   // the pair's line ("1 of 23") is read after the word
        .whooshAx(key.id)
        // the key's own box for the state row (`key_frames`); the last modifier of the chain: nothing after it moves what it measures (FL84)
        .phoneKeyBox(key.id, instance: instance)
    }

    /// The key's form: a wheel, a plain button, a menu (three views; a change between them is never animated).
    private var form: Int { !key.menu.isEmpty ? 2 : key.wheel != nil ? 1 : 0 }

    /// The key's act, after it names its pane.
    private func act() { PhonePanes.shared.noteAct(pane); key.press() }

    private var face: some View { keyStack { circleFace } }

    /// The key's place: its circle (or the menu holding it), the word or note under it in the column, one width, the tap area.
    private func keyStack<C: View>(@ViewBuilder _ top: () -> C) -> some View {
        VStack(spacing: WhooshSpacing.s4) {
            top()
            // the key's note in place of its word (C2's "1 of 23" under the up and down pair); a word for VoiceOver only is not drawn.
            // THE PAIR (the Duo film a1, 20 Nov: the More key's word whole while its circle still held Compose's sign): the line under the key
            // changes on the key's identity with the same fade as its sign (`pairFade`), the two screens' lines overlaid in one place.
            // The line's place exists ONLY when a line is drawn: an empty place still took the stack's 4 of spacing, and every foot key stood 64
            // tall with its circle 4 above the drawn bottom (the hidden run on the build of 20:38: heights 64, 60, 64 against the drawn 60)
            if showsWord, columnWords, key.note != nil || key.wordDrawn {
                ZStack {
                    Group {
                        if showsWord, columnWords, let note = key.note { underLine(note) } else if showsWord, columnWords, key.wordDrawn { underLine(Words.text(key.word)) }
                    }
                    .id(key.id).transition(Self.wordFade)
                }
            }
        }
        // a column key (with its word) is ONE width, so every circle stands on one axis whatever its word; a foot key keeps its tap width
        .frame(width: showsWord ? PhoneMetrics.columnKeyWidth : nil)
        // a drawing's own circle (`side`, the opened Duo's list pane): the circle CENTRED in its tap area, so it stands on the field's line in a
        // bar as tall as the circle (the lead, hinge-x23 of 3d5488936: the pane's circles 6 above its field, the row 60 for a 54 bar)
        .frame(minWidth: PhoneMetrics.keyWidth, minHeight: PhoneMetrics.keyTarget, alignment: side == nil ? .top : .center)
        .contentShape(Rectangle())
    }

    private var signInk: AnyShapeStyle {
        key.prominent ? AnyShapeStyle(WhooshPalette.onAccent) : key.tone == .accent ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.label)
    }

    /// The sign's drawn box: a Duo column key's 23, a foot key's 25 (PhoneSign).
    private var signBox: CGFloat { showsWord ? PhoneSign.columnBox : PhoneSign.footBox }

    /// The key's glass circle with its sign.
    private var circleFace: some View {
        // the sign changes on the key's identity with the word's fade (`pairFade`): one screen's sign never stands whole beside the other
        // screen's word; a sign change on the same screen keeps the symbol's own replace
        ZStack {
            if PhoneSigns.isDrawn(key.symbol) {   // the board's own sign (the spark of Write a draft): no system symbol by that name (FL90)
                PhoneDrawnSign(name: key.symbol, size: signBox).foregroundStyle(signInk).phoneKeySignPlace().id(key.id).transition(Self.pairFade)
            } else {
            Image(systemName: key.symbol)
                .phoneSign(signBox, fit: key.symbol).phoneKeySignPlace()   // the sign rule (PhoneSign); its box on the key's one report (K1)
                .foregroundStyle(key.prominent ? AnyShapeStyle(WhooshPalette.onAccent)
                                 : key.tone == .accent ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.label))
                .contentTransition(.symbolEffect(.replace))
                .id(key.id).transition(Self.pairFade)
            }
        }
            .frame(width: circle, height: circle)
            // duo.css `.k.p>i{background:var(--sel);color:#fff;box-shadow:0 4px 12px rgba(0,100,225,.30)}`: the filled key and its blue shadow
            .background { if key.prominent { Circle().fill(WhooshPalette.selection).shadow(color: WhooshPalette.selection.color(scheme).opacity(PhoneMetrics.keyLiftShade),
                                                                                         radius: swiftUIShadowRadius(cssBlur: PhoneMetrics.keyLiftBlur), y: WhooshSpacing.s4) } }
            .overlay { if let ring = key.ring { PhoneKeyRing(share: ring) } }   // the closed Duo's Undo key (the duo-column part, board M2)
            .phoneKeyGlass(foot: !showsWord, in: Circle())
    }

    /// The one fade a key's sign and its word share when the key changes screen (run in the push's time by the `.animation` on `key.id`).
    static let pairFade = AnyTransition.opacity
    /// The line under a key (the owner's rule: no text over text; the lead, m13: "Back" over "Cancel" for 10 frames): the old word leaves in
    /// the first third of the push, the new one arrives in its last third; the signs keep their cross-fade (pairFade).
    /// At a SEND (PhoneSendCut) the word changes with its sign in one commit, no fade (the lead, wave-w9 of d9e2aecd6: the signs switched and
    /// "Cancel" and "Send" still stood under them for three pictures: this transition carries its own animation, so the cut transaction left it).
    static var wordFade: AnyTransition {
        if PhoneSendCut.now || PhoneSwipeCut.now { return .identity }
        if let fade = DuoLineOpenStack.keysFade { return AnyTransition.opacity.animation(fade) }   // M2: the word with its sign
        let third = PhoneFrameMotion.pushSeconds / 3
        return .asymmetric(insertion: AnyTransition.opacity.animation(.easeOut(duration: third).delay(2 * third)),
                           removal: AnyTransition.opacity.animation(.easeIn(duration: third)))
    }

    /// A foot key's circle is the drawn foot's (look S1 `.bb`, 60); a column key's the Duo's (duo.css `.k>i`, 52).
    private var circle: CGFloat { side ?? (showsWord ? PhoneMetrics.barButton : PhoneMetrics.footKey) }

    /// The line under a column key (PhoneColumnLine, the one rule for a key's word, its note and a cap's note).
    private func underLine(_ words: String) -> some View { PhoneColumnLine(words: words, id: key.id) }
}

/// A key's ring (the closed Duo's Undo, board M2 and A3): full when the key's meaning starts, empty when it runs out, clockwise from the top,
/// as the undo capsule's ring (PhoneUndoRing). It ticks only while the key carries it.
struct PhoneKeyRing: View {
    let share: @MainActor (Date) -> Double?
    /// The key's meaning has run out: the timeline stops (the stack read at rest, 23 Nov: it ticked 30 times a second with nothing moving).
    @State private var ended = false

    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30, paused: ended)) { ctx in
            let _ = PhoneTimelineTicks.tick()
            Circle().trim(from: 0, to: share(ctx.date) ?? 0).rotation(.degrees(-90))
                .stroke(WhooshPalette.onAccent, style: StrokeStyle(lineWidth: PhoneMetrics.undoRingLine, lineCap: .round))
                .padding(PhoneMetrics.undoRingLine)
        }
        // the share names no end of its own: read four times a second while it runs, and the timeline stops at its first empty read
        .task { while !Task.isCancelled, (share(Date()) ?? 0) > 0 { try? await Task.sleep(for: .milliseconds(250)) }; ended = true }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

enum PhoneFrameMotion {
    /// A key's sign or word swap, and the keys moving between the foot and the column: one curve, MOTION_MAX_MS long.
    static var swap: Animation { .smooth(duration: Double(WhooshConstants.MOTION_MAX_MS) / 1000) }
    /// The stack's push, which the foot and the column follow (the lead's design of 17:3x): the page's own time on the test iPhone, measured by
    /// checks/iphone/lib/footmotion.py on the films of lead-tools/audit/motion-m1 (build 4173ce625): 383 ms opening the first mail (a1), 333 ms
    /// the second (a4), 303 ms back to the inbox (a3); fast then slowing: a smooth curve of their middle, 0.36 s. The system names no figure; in
    /// the ledger as PHONE_PUSH_MS. Longer than MOTION_MAX_MS by the owner's ask that the foot change WITH the page (the system's
    /// push sets the time, not ours).
    static let pushSeconds = Double(WhooshConstants.PHONE_PUSH_MS) / 1000
    static var push: Animation { .smooth(duration: pushSeconds) }
    /// A key that exists on one of the two screens only: it fades with a small scale (0.9 to 1). The arrival's scale is a finite keyframe run
    /// that ends at 1 (PhoneKeyArrival.swift), never a state; only a copy truly leaving (PhoneKeyEpochs) takes the transition's scale.
    static var keyComesOrGoes: AnyTransition { .asymmetric(insertion: .opacity, removal: .scale(scale: PhoneMetrics.keyArriveScale).combined(with: .opacity)) }; static var columnKeyComesOrGoes: AnyTransition { .asymmetric(insertion: .opacity, removal: .identity) }   // SP2b (the lead's ruling, 1 Dec): a COLUMN key that leaves goes at once, the line open's fade too (the 23 Nov rule); an arriving key fades in
}

extension PhoneMetrics {
    /// The scale a key of one screen only starts from (or leaves to) on a push (the lead's design of 17:3x).
    static let keyArriveScale = CGFloat(WhooshConstants.PHONE_KEY_ARRIVE_SCALE)
}

/// The prominent key's lift (duo.css `.k.p>i{box-shadow:0 4px 12px rgba(0,100,225,.30)}`): 4 down, 12 of blur, the selection's own blue at 30 %.
extension PhoneMetrics {
    static let keyLiftBlur: CGFloat = 12
    static let keyLiftShade = 0.30
}
