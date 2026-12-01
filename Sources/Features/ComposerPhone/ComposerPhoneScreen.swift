import SwiftUI
#if canImport(UIKit)
import UIKit
#endif
import UniformTypeIdentifiers

/// The iPhone composer (layout mail-26, style glass-light): Apple Mail 26's compose sheet for this role inside the inbox's frame.
/// Paper ground; glass only on what floats (Cancel, Send, the bar above the keyboard, the undo capsule). Loading, empty and error each
/// have their line: a refusal reads under the header (the core's own words), the speech model's state sits in the dictate pill.
/// The message is `ComposerModel.shared` (drafts are saved first, then sent, through the core); this view only draws it.
public struct ComposerPhoneScreen: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private let m = AppModel.shared
    private let state = ComposerPhoneState.shared
    @Bindable private var cm = ComposerModel.shared
    @FocusState private var focused: ComposerPhoneState.Field?
    @Bindable private var ai = ComposerPhoneAI.shared
    private var undoSource: ComposerPhoneUndoSource { .shared }

    // Private number: how often the open send asks the core whether its undo window has closed (the Mac composer asks at the same pace).
    private static let reconcileMs = 200

    #if os(iOS)
    public init() { PhoneActLog.made() }   // unit P1.2: made=
    #else
    public init() {}
    #endif

    /// The frame draws the keys in the Duo's column (unit D4): ONE condition, the one the key set is answered under, so each key id has one drawing.
    private var inColumn: Bool { ComposerPhoneKeys.inColumn }

    public var body: some View {
        let _ = PhoneBodies.ran(.composer)   // unit R2.2: this body's runs in the turn
        VStack(spacing: 0) {
            ComposerPhoneTop(state: state, inColumn: inColumn, onCancel: { state.close(m) })      // a page: the top line starts at the page's own top, as the reply's; on the Duo the title and "Draft kept" (Cancel is the column's)
            fields
            if !suggesting {                                   // frame 41: while people are listed only From, To and the list stand
                line
                ComposerPhoneTiles(model: cm)
                if ai.asking { ComposerPhoneAIInstruction(ai: ai, focus: $focused) }
                ScrollView {                                   // the drawing's flow (frames 35 and 40): the note, the text, the change field, the signature, the quote, one after the other
                    VStack(alignment: .leading, spacing: 0) {
                        if ai.shown { ComposerPhoneAINote().padding(.top, WhooshSpacing.s8) }
                        editor
                        signature
                        if ai.changeShown { ComposerPhoneAIChange(ai: ai, focus: $focused) }      // after the whole message: the draft and its signature
                        ComposerPhoneQuote(state: state, model: cm)
                    }
                }
                .scrollDismissesKeyboard(.interactively)
            } else { Spacer(minLength: 0) }
        }
        .background(PhoneGround.list.ignoresSafeArea())
        .safeAreaInset(edge: .bottom, spacing: WhooshSpacing.s8) { floating }
        .background { presenters }
        .overlay { ComposerPhoneCard(state: state) }      // From, Add and Send later: one card in this view, shown by the model's flags
        .onAppear { arrive() }
        .background(ComposerPhoneInWindow { inWindow() })
        .onChange(of: state.wanted) { old, new in      // a card of the page is up: the keyboard goes down so the card stands at the screen's foot; the focus comes back when it closes
            if new != nil, old == nil { focused = nil; Self.hideKeyboard() }
            else if new == nil, old != nil { state.focusNonce += 1 }
        }
        .onChange(of: focused) { _, f in
            state.realFocus = f?.rawValue ?? ""
            if f != nil || state.focus == nil { state.focus = f }
        }
        .onChange(of: state.focus) { _, f in if let f, f != .body { focused = f } }
        .onChange(of: ai.asking) { _, asking in      // the instruction field is built by this very update: a focus given in the same turn is dropped, so it is asked again one turn later
            if asking { Task { @MainActor in focused = .instruction; state.realFocus = ComposerPhoneState.Field.instruction.rawValue } }
        }
        .onChange(of: state.focusNonce) { _, _ in if let f = state.focus, f != .body { focused = f; state.realFocus = f.rawValue } }   // a sheet is gone: the last explicit request stands
        .task(id: cm.outboxId) { await watchWindow() }
        .task(id: state.isSent || state.isScheduled) { await closeAfterDone() }
    }

    /// The screen is up: the draft opens (a reply or a new message) and the cursor goes to the field the open asked for, To for a new message.
    private static func hideKeyboard() {
        #if canImport(UIKit)
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
        #endif
    }

    private func arrive() {
        state.appeared(m)
        Task { @MainActor in if let f = state.focus, f != .body { focused = f } }
    }

    /// The page is in a window (the push has put its view there): the first focus is asked now, the one moment a field can take it. A request made before the page is in a window
    /// is dropped by the system (focus none on every line of the run on c102811fb, after the frame's one-stack form). An event of the view, not a time.
    private func inWindow() {
        if let f = state.focus, f != .body, focused == nil { focused = f }
    }

    /// The pickers (library, camera, scan, Files) hang off clear layers; the three cards of the screen are ComposerPhoneCard (in this view).
    private var presenters: some View {
        ZStack {
            Color.clear.phoneSheet(item: Binding(get: { state.add.capture == .library ? state.add.capture : nil }, set: { if $0 == nil { state.add.capture = nil } })) { kind in
                PhoneCapturePicker(kind: kind) { state.add.picked($0) }
            }
            #if os(iOS)
            Color.clear.phoneFullScreenCover(item: Binding(get: { state.add.capture == .library ? nil : state.add.capture }, set: { if $0 == nil { state.add.capture = nil } })) { kind in
                PhoneCapturePicker(kind: kind) { state.add.picked($0) }
            }
            #endif
            Color.clear.fileImporter(isPresented: Binding(get: { state.attaching }, set: { state.attaching = $0 }), allowedContentTypes: [.item], allowsMultipleSelection: true) { r in
                guard case .success(let urls) = r else { return }
                for u in urls {
                    let scoped = u.startAccessingSecurityScopedResource()
                    _ = cm.attach(u)
                    if scoped { u.stopAccessingSecurityScopedResource() }
                }
            }
        }
        .allowsHitTesting(false)
    }

    /// Frame 41: letters typed in To and people listed under them.
    private var suggesting: Bool { !cm.toInput.isEmpty && !cm.completions.isEmpty }

    // MARK: header grid

    private var fields: some View {
        VStack(spacing: 0) {
            ComposerPhoneFrom(state: state)
            ComposerPhoneRecipients(kind: .to, model: cm, focus: $focused).overlay(alignment: .trailing) { ccButton }
            ComposerPhoneCompletions(model: cm)
            if cm.showCc { ComposerPhoneRecipients(kind: .cc, model: cm, focus: $focused).transition(.opacity) }
            if cm.showBcc { ComposerPhoneRecipients(kind: .bcc, model: cm, focus: $focused).transition(.opacity) }
            if !suggesting { ComposerPhoneRow(label: ComposerWords.subject) {
                TextField("", text: $cm.subject).focused($focused, equals: .subject).phoneText(PhoneType.callout)
                    .submitLabel(.next).accessibilityLabel(ComposerWords.subject).accessibilityIdentifier(ComposerPhoneIds.subject)
            } }
        }
        .disabled(PhoneTouchRecord.shut("composer-sending", cm.isCounting))
        .animation(reduceMotion ? nil : WhooshMotion.unfold, value: cm.showCc)
        .accessibilityIdentifier(ComposerPhoneIds.header)
    }

    private var ccButton: some View {
        Button {
            PhoneTouchRecord.acted(); let on = !(cm.showCc || cm.showBcc)
            cm.showCc = on; cm.showBcc = on
        } label: {
            Text(ComposerWords.cc + " " + ComposerWords.bcc).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                .padding(.horizontal, WhooshSpacing.s8).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .buttonStyle(.plain).padding(.trailing, WhooshSpacing.s4)
        .accessibilityLabel(cm.showCc || cm.showBcc ? Words.text("Hide Cc and Bcc") : Words.text("Show Cc and Bcc"))
        .accessibilityIdentifier(ComposerPhoneIds.ccToggle)
    }

    /// The core's own words for a refusal or a hint ("Add a recipient and some text first."), under the header.
    @ViewBuilder private var line: some View {
        if !cm.line.isEmpty, !state.isScheduled, !cm.attachments.contains(where: { cm.line == ComposerWords.attached($0.name) }) {      // "Attached <name>" is not drawn while that file's tile stands under it: the tile says it          // the capsule above the bar already says "Scheduled for ..." (the model puts the same words in `line`)
            Text(cm.line).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s8)
                .accessibilityIdentifier(ComposerPhoneIds.line)
        }
    }

    // MARK: body

    private var editor: some View {
        ZStack(alignment: .topLeading) {
            RichTextEditor(session: cm.session, fitsContent: true)
                .padding(.horizontal, -PhoneMetrics.composerTextPad)       // the text view's own side gap (16 + the system's 5 before the first letter) is taken back: the words start on the fields' edge
                .padding(.top, PhoneMetrics.composerBodyTop - WhooshSpacing.s12)   // kit.css `.cbody` padding 14, less the text view's own top inset of 12
                .accessibilityElement(children: .contain)      // a container of our own: the editor sets its own id on the text view, which took ours (the walk found no `iphone-composer.body`)
                .whooshAx(ComposerPhoneIds.body)      // the measure verb reads frames only from views marked whooshAx (FrameProbe.swift), not from accessibility ids
                .opacity(cm.isCounting ? 0.5 : 1).allowsHitTesting(PhoneTouchRecord.open("composer-sending", !cm.isCounting))
            if cm.session.document.isEmpty {
                Text(ComposerPhoneWords.bodyPlaceholder).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.tertiaryLabel)
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.top, PhoneMetrics.composerBodyTop).allowsHitTesting(false)
            }
        }
        .frame(maxWidth: .infinity, minHeight: PhoneMetrics.accountRow * 2, alignment: .topLeading)      // the text stands at the top of its box (centred, a short text left a blank band above it)
    }

    /// The From account's signature under the text, grey, as the Mac's composer draws it (ComposerView): `cm.signature` follows the From account at once, so a change
    /// of account changes it. It is not part of the editor's text: the send assembles it once after the text (`ComposerModel.outgoing`), as on the Mac.
    @ViewBuilder private var signature: some View {
        if !cm.signature.isEmpty {
            cm.signatureText.phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s8)
                .whooshAx(ComposerPhoneIds.signature)
        }
    }

    // MARK: floating

    private var floating: some View {
        VStack(spacing: WhooshSpacing.s12) {
            if !inColumn, cm.isCounting || state.isSent || state.isScheduled {      // rule K9: on the Duo the column's act key carries the window (Undo, its ring, Done)
                PhoneCapsule(source: undoSource, sheet: ComposerPhoneIds.undo)      // the frame's one capsule (its window and its finished form), drawn by this sheet, never registered with the frame
                    .transition(reduceMotion ? .opacity : .offset(y: WhooshMotion.undoRise).combined(with: .opacity))
            }
            if inColumn {
                ComposerPhoneDuoFoot(speech: PhoneSpeech.shared, tools: ComposerPhoneKeys.paneToolKeys, note: undoSource.undoNote?.sentence ?? undoSource.undoDone)      // rules K3 and K4: the frame draws the keys; the page keeps the microphone's words and the opened Duo's capsule
            } else if !state.isSent && !state.isScheduled && !suggesting { ComposerPhoneBar(state: state, speech: PhoneSpeech.shared).disabled(PhoneTouchRecord.shut("composer-sending", cm.isCounting)) }
        }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: cm.isCounting)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.isSent || state.isScheduled)
    }

    // MARK: the send window

    /// The core is the truth about the entry: while the window is open this asks whether it closed, then the model says "Sent".
    private func watchWindow() async {
        while !Task.isCancelled, cm.outboxId != nil {
            try? await Task.sleep(for: .milliseconds(Self.reconcileMs))
            if !state.holdDone { cm.reconcile(m) }          // the test hold keeps the send window open
        }
    }

    /// "Sent" (or "Scheduled for ...") stays for the Mac composer's beat (READER_CROSSFADE_MS x 10), then the screen goes back to where it came from.
    /// A scheduled message is spent like a sent one: the draft is cleared, so the next new message starts clean.
    private func closeAfterDone() async {
        guard state.isSent || state.isScheduled, !state.holdDone else { return }
        try? await Task.sleep(for: .milliseconds(WhooshConstants.READER_CROSSFADE_MS * 10))
        guard state.isSent || state.isScheduled, !state.holdDone else { return }
        if state.isScheduled { cm.discardDraft() }
        PhoneSpeech.shared.reset(); state.close(m)
    }
}
