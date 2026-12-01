import SwiftUI

/// The reply, a FULL screen (owner, 18 Nov 2026; screens 33 to 36). It is a screen of the
/// root's one stack (docs/IPHONE-CONTRACT.md section 0), pushed over the open mail: no sheet, no detent, no stack of its own. Paper ground, the header
/// as rows, the text, the mail answered folded to one line, and the row above the keyboard. On the closed iPhone Duo the frame draws Cancel, Send and
/// the tools in its column (ReplyPhoneKeys), so this screen draws none of them there.
public struct ReplyPhoneScreen: View {
    let argument: String
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.phonePane) private var pane   // the half the reply stands in: the frame's capsule shows in the half where the send was made
    private let m = AppModel.shared
    @State private var token = UUID()   // this screen's identity in ReplyPhoneState.mountedScreens
    private let state = ReplyPhoneState.shared
    @Bindable private var q = QuickReplyModel.shared
    @Bindable private var speech = PhoneSpeech.shared
    @FocusState private var focus: ReplyPhoneFocus?

    public init(argument: String) { self.argument = argument; ReplyPhoneMarks.mark("init") }

    /// The frame draws the keys in the system's column: ONE condition, the one the key set is registered under (ReplyPhoneKeys.inColumn), so each key id has one drawing
    /// (the screen's own tool row exists only when the frame's column does not).
    private var inColumn: Bool { ReplyPhoneKeys.inColumn }

    /// The route of this screen is the top of the stack and the reply is not open: the reply opens now. `onAppear` runs once per view, and the system keeps the same
    /// destination alive when the same route is pushed again (open, way out, open again at once): the screen was then up with no open reply. This follows the route.
    private var needsOpen: Bool {
        if case .part(let key)? = PhoneRouter.shared.nav.top, key.surface == ReplyPhoneIds.surface { return !q.isOpen }
        return false
    }

    public var body: some View {
        let _ = PhoneBodies.ran(.reply)   // unit R2.2: this body's runs in the turn
        let _ = ReplyPhoneMarks.mark("body")
        let _ = speech.revision
        VStack(spacing: 0) {
            if state.dictating {
                ReplyPhoneDictation(speech: speech, text: q.draft, showsKeys: !inColumn, to: q.header.to.first.map { $0.name.isEmpty ? $0.address : $0.name } ?? "", thread: state.thread, state: state, onCancel: { _ = state.cancel(m) }, onDone: { PhonePanes.shared.noteAct(pane); _ = state.send(m) })
            } else {
                editing
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)   // top, not centred: opening the header grows the content and must not move the title
        .background(PhoneGround.list.ignoresSafeArea())
        .onGeometryChange(for: CGSize.self) { $0.size } action: { state.drawnHeight = $0.height }
        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).minX } action: { state.screenX = $0 }
        .onGeometryChange(for: CGSize.self) { $0.frame(in: .global).size } action: { state.spaceHeight = $0.height }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.dictating)
        .onAppear {
            ReplyPhoneMarks.mark("appear")
            state.begin(argument, m); ReplyPhoneFocusAsks.opened(state.openMark); if ReplyPhoneOpenLog.takeSkipped() { ReplyPhoneFocusAsks.began(); ReplyPhoneAfterFrame.run { askBody(state.openMark, ReplyPhoneFocusAsks.limit) } }      // R2.2: the tap began this open (its mark moved before this page's first body, so the mark's onChange below never sees it): its focus asks start here. R1r1.1: the open's marks first; 1 ms (measured): the reply is open at once, so a typed character goes to the model's draft whatever the focus
            ReplyPhoneMarks.mark("begun")
            state.mountedScreens.insert(token)
            // The focus is asked AFTER the first frame is drawn, never in this turn: asking it loads the system keyboard on the main thread (0.35 to 0.5 s the first time of a session), and
            // nothing can be drawn until that ends. The keyboard still rises with the card, one frame later. The editor binds the model's draft, so no character is lost before the focus.
            ReplyPhoneAfterFrame.run { focus = .body; ReplyPhoneMarks.mark("focus") }
        }
        .onDisappear { state.mountedScreens.remove(token); if state.mountedScreens.isEmpty { state.screenX = .greatestFiniteMagnitude; ReplyPhoneMarks.clear(); ReplyPhoneFoot.scrolled = false } }
        .onChange(of: needsOpen) { _, needs in if needs { state.openIfTop(m); ReplyPhoneFocusAsks.opened(state.openMark); focus = .body } }
        .onChange(of: focus) { old, f in follow(f); state.focusedField = f.map { "\($0)" } ?? ""; noteFocus(old, f) }
        // a send or a Cancel gives the keyboard up in the same turn (the Mac reply does); F3.1: only the release of THIS open (an earlier open's,
        // landing after this one began, never takes its focus)
        .onChange(of: state.focusRelease) { _, _ in guard state.releaseMark == state.openMark else { return }; ReplyPhoneFocusAsks.takenBy = "release"; ReplyPhoneFocusAsks.asking = false; focus = nil }
        // F3.1: each new open asks the body's focus after a drawn frame, then on later main turns until it holds it (askBody)
        .onChange(of: state.openMark) { _, mark in ReplyPhoneFocusAsks.began(); ReplyPhoneAfterFrame.run { askBody(mark, ReplyPhoneFocusAsks.limit) } }
        .onChange(of: q.header.focus) { _, f in if f == .cc { focus = .cc } else if f == .subject { focus = .subject } }
        .onChange(of: q.ai.focus) { _, f in if f == .instruction { focus = .instruction } else if f == .change { focus = .change } }
        .onChange(of: q.focusSerial) { _, _ in focus = .body }
        .accessibilityElement(children: .contain)
        .whooshAx(ReplyPhoneIds.screen)
    }

    private var editing: some View {
        VStack(spacing: 0) {
            if inColumn {
                // A pane of the Duo (the frame draws the keys in its column): no top line and no back link, the title takes the pane's top with "Draft kept" at its
                // right end (d.mjs `replyC` = dhead("Reply", "", "<small>Draft kept</small>"); duo.css `.replym`). Cancel is the column's.
                // The head stays with the header open (the device picture 20:4x: with it gone "Draft kept" went too): the pane's head is the title and its note at every state.
                ReplyPhonePaneHead { head in
                    if state.canSend { Text(ReplyPhoneWords.draftKept).phoneText(head.small).foregroundStyle(WhooshPalette.secondaryLabel).whooshAx(ReplyPhoneIds.note) }
                }
            } else {
                ReplyPhoneTop(showsKey: true, kept: state.canSend, onCancel: { _ = state.cancel(m) })
                // Drawing 34 (g2.mjs:40 `.replace('<div class="ttl"><h3>Reply</h3></div>', "")`): with the header open the rows start under the top line, the title is not drawn.
                if !q.header.open {
                    Text(ReplyPhoneWords.title).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label)
                        .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter)
                        .padding(.top, WhooshSpacing.s2).padding(.bottom, WhooshSpacing.s10)   // the drawn short head: the title's top 2 lower and the To line 2 further under it (R14)
                        .accessibilityAddTraits(.isHeader)
                        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).minY } action: { state.titleY = $0 }
                }
            }
            // The rows under the title scroll: with the keyboard up the space is small, and an opened header made the content taller than it, so the stack
            // overflowed and was centred (the title moved by half the overflow, 8.5 pt measured). A scroll view takes the overflow and the title stays put.
            GeometryReader { geo in
                ScrollViewReader { proxy in
                    ScrollView {
                        ReplyPhoneContentLayout(viewH: geo.size.height) {
                            ReplyPhoneHeader(q: q, header: q.header, focus: $focus, argument: argument)
                            ReplyPhoneEditor(q: q, ai: q.ai, focus: $focus)
                            ReplyPhoneQuoted(thread: state.thread, state: state).id("reply-quote")
                        }
                    }
                    .onScrollGeometryChange(for: Bool.self) { $0.contentOffset.y > 0.5 } action: { _, now in ReplyPhoneFoot.scrolled = now || ReplyPhoneFoot.scrolled }
                    .onReceive(NotificationCenter.default.publisher(for: ReplyPhoneFoot.scrollToQuote)) { _ in proxy.scrollTo("reply-quote", anchor: .bottom) }
                    .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { ReplyPhoneFoot.viewFoot = $0 }
                    .scrollBounceBehavior(.basedOnSize)
                    .scrollIndicators(.hidden)
                }
            }
        }
        .safeAreaInset(edge: .bottom, spacing: WhooshSpacing.s8) {
            VStack(spacing: WhooshSpacing.s4) {
              if !speech.failure.isEmpty, !state.dictating {
                // The speech model's download was refused: the sentence (the reason and what to do) sits above the mic, in the app's language, until a tap tries again.
                Text(speech.failure).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.factNo)
                    .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter).whooshAx(ReplyPhoneIds.speechLine)
              }
              if !inColumn {
                ReplyPhoneToolsRow(speech: speech, canSend: state.canSend, writing: q.ai.isWriting, again: q.ai.draft != nil,
                                   onAttach: { _ = state.attach(m) }, onCamera: { _ = state.takePhoto(m) }, onMic: { state.micTap() }, onWrite: { _ = state.writeDraft(m) }, onDiscard: { _ = state.discardAI(m) }, onSend: { PhonePanes.shared.noteAct(pane); _ = state.send(m) })
                    .padding(.bottom, WhooshSpacing.s4 - WhooshMetrics.separator)   // the line stands 25 above the keyboard, as the new message's (it stood 30)
              }
            }
            .background(PhoneGround.list.ignoresSafeArea(edges: .bottom))   // the block stands on the page's own ground, painted to the screen's lower edge: no strip of what is behind the page shows under the tools line
        }
        // the lead's ruling D2-R2: on the opened Duo with the keyboard up the three tools stand as one capsule at the pane's foot, trailing side,
        // above the keyboard; they move between the column and here in the frame's swap movement, none under Reduce Motion
        .overlay(alignment: .bottomTrailing) { paneTools }
        .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: ReplyPhoneKeys.paneTools).onChange(of: ReplyPhoneKeys.paneTools, initial: true) { _, on in PhoneFootTrace.event(on ? "tools-pane" : "tools-column") }   // PF2: the probe's moment, test copies only
    }

    /// The tools' capsule in the reply's pane while the column does not hold them (ReplyPhoneKeys.paneTools), all three or none.
    /// UNIT D3, F1 (the lead's s105 and s106 pictures, build 9f94f84b2: the capsule laid 345 to 397 over the keyboard's top at 405, its glass
    /// and outline drawn only to 380, the side pane's hairline cut at the same line): the whole app is cut 24 above the keyboard, the height
    /// of the frame's own foot box that PhoneOwnFoot still lays on the keyboard's top with nothing visible in it (duoFieldHeight less
    /// duoFootDrop; read from the code and the pictures, not yet from `foot_y`). The capsule stands the frame's raised gap (duoFieldRaisedBottom, the 8 the raised foot
    /// keeps above the keyboard) above whatever of that box rises over the keyboard, so it is drawn whole; with no such box it is 8 above
    /// the keyboard itself.
    @ViewBuilder private var paneTools: some View {
        let tools = ReplyPhoneKeys.paneToolKeys
        if inColumn, tools.count == 3 {
            ReplyPhonePaneTools(tools: tools)
                .padding(.trailing, PhoneMetrics.gutter).padding(.bottom, PhoneMetrics.duoFieldRaisedBottom + frameFootOverKeyboard)
                .transition(reduceMotion ? .identity : .move(edge: .trailing).combined(with: .opacity))
        }
    }

    /// How far the frame's own foot box rises above the keyboard's top, in the page's points (global points over the space's scale); 0 with
    /// the keyboard down or no foot box. Read from the frame's served state (`foot_y`, `foot_h`, `keyboard_top`), never typed.
    private var frameFootOverKeyboard: CGFloat {
        let s = PhoneFrameState.shared
        guard s.keyboardHeight > 0, s.footBox.height > 0, s.footBox.minY < s.keyboardTop else { return 0 }
        return (s.keyboardTop - s.footBox.minY) / max(s.scale, 0.01)
    }

    /// F3.1: the body's focus asked for the open `mark` until the body holds it, at most `left` more times, each on a later main turn (one hop of
    /// the main queue, no timer). It stops when the body holds it, when another field does (the person's), when this open is no longer the
    /// open one, or when the person acted (`ReplyPhoneFocusAsks.asking` cleared by a release, a field, a leave).
    private func askBody(_ mark: Int, _ left: Int) {
        guard mark == state.openMark, ReplyPhoneFocusAsks.asking, q.isOpen, left > 0 else { return }
        if focus == .body { ReplyPhoneFocusAsks.asking = false; return }
        if focus != nil { ReplyPhoneFocusAsks.asking = false; return }
        ReplyPhoneFocusAsks.asks += 1
        if ReplyPhoneFocusAsks.asks > 1 { ReplyPhoneFocusAsks.reasks += 1 }
        focus = .body
        DispatchQueue.main.async { askBody(mark, left - 1) }
    }

    /// F3.1 and F3.3: what moved the focus. The body holding it ends the asking; another field is the person's ("field"); the body's focus going
    /// with no release of this open is the keyboard put down or the screen left ("leave").
    private func noteFocus(_ old: ReplyPhoneFocus?, _ f: ReplyPhoneFocus?) {
        switch f {
        case .body?: ReplyPhoneFocusAsks.asking = false; if ReplyPhoneFocusAsks.heldMs < 0 { ReplyPhoneFocusAsks.heldMs = ReplyPhoneFocusAsks.ms() }
        case nil: if old == .body, ReplyPhoneFocusAsks.takenBy != "release" { ReplyPhoneFocusAsks.takenBy = "leave"; ReplyPhoneFocusAsks.asking = false; left(to: "") }
        default: if old == .body { left(to: f.map { "\($0)" } ?? "") }; ReplyPhoneFocusAsks.takenBy = "field"; ReplyPhoneFocusAsks.asking = false
        }
    }

    /// UNIT R1.1, R1.2, round 1: the leave's facts; a leave to no field with no release of this open, no finger (the window's touch record) and no key (the draft) since the open asks the body again, ONCE per open
    private func left(to: String) {
        let a = ReplyPhoneFocusAsks.self; a.noteLeave(to: to, draft: q.draft)
        guard to.isEmpty, !a.leftTouched, !a.leftKeyed, state.releaseMark != state.openMark, q.isOpen, a.leaveReasks < 1 else { return }
        a.leaveReasks += 1; a.reasks += 1; a.asking = true; let mark = state.openMark
        DispatchQueue.main.async { askBody(mark, ReplyPhoneFocusAsks.limit) }
    }

    /// The field that holds the keyboard now is the one the socket's `type` and the model name: the header rows and the AI fields follow it.
    private func follow(_ f: ReplyPhoneFocus?) {
        switch f {
        case .cc: if q.header.focus != .cc { q.header.focus = .cc }
        case .subject: if q.header.focus != .subject { q.header.focus = .subject }
        case .instruction: if q.ai.focus != .instruction { q.ai.focus = .instruction }
        case .change: if q.ai.focus != .change { q.ai.focus = .change }
        case .body, nil:
            if q.header.focus != .none { q.header.focus = .none }
            if q.ai.focus != .reply { q.ai.focus = .reply }
        }
    }
}
