import SwiftUI

/// The reply's text and what hangs on it: the AI draft's mark, the instruction field, the change field and the discard (screen 35), and the
/// sentence of a refusal. The text is `QuickReplyModel.draft`; the AI's state is `QuickReplyAIState` (acts in ReplyPhoneActs).
struct ReplyPhoneEditor: View {
    @Bindable var q: QuickReplyModel
    @Bindable var ai: QuickReplyAIState
    var focus: FocusState<ReplyPhoneFocus?>.Binding
    private let m = AppModel.shared
    private let state = ReplyPhoneState.shared

    var body: some View {
        let _ = ReplyPhoneMarks.mark("editor")
        VStack(alignment: .leading, spacing: 0) {
            if ai.shown { aiNote }
            if case .asking = ai.phase { instruction }
            ZStack(alignment: .topLeading) {
                TextEditor(text: $q.draft)
                    .focused(focus, equals: .body)
                    .scrollContentBackground(.hidden)
                    .phoneText(PhoneType.replyBody).foregroundStyle(WhooshPalette.label)
                    .padding(.horizontal, PhoneMetrics.gutter - WhooshSpacing.s4).padding(.top, WhooshSpacing.s6)   // `.cbody` padding 14 16
                    .disabled(PhoneTouchRecord.shut("reply-sending", q.outboxId != nil))
                    .accessibilityLabel(QuickReplyCopy.replyTo(q.header.to.first?.name ?? ""))
                    .whooshAx(ReplyPhoneIds.body)
                if q.draft.isEmpty {
                    Text(q.context.placeholder).phoneText(PhoneType.replyBody).foregroundStyle(WhooshPalette.tertiaryLabel)
                        .phoneReplyBodyWords()   // the frame's hook, on the text itself (before the paddings): it keeps where this first line stands and hides it while the card moves
                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneCover.setTarget(.words, $0, style: PhoneType.replyBody, ink: WhooshPalette.tertiaryLabel) }   // where the field's words land (GLOBAL box, the text's own)
                        .onDisappear { PhoneCover.setTarget(.words, nil) }
                        .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s14).allowsHitTesting(false)
                        .opacity(PhoneCover.wordsArrived ? 1 : 0)      // the placeholder shows only once the moving words have arrived (it keeps its place, so its box is always served)
                }
            }
            .frame(minHeight: PhoneMetrics.accountRow + WhooshSpacing.s32 + WhooshSpacing.s12, maxHeight: .infinity)   // 100: the quoted line stands 94 under the words' first line (drawing 33)
            if ai.shown, ai.changeFieldShown { change }
            if ai.isWriting { writing }
            failure
        }
        .onChange(of: q.draft) { _, _ in q.aiTextChanged(m) }
    }

    // MARK: the AI draft

    /// The mark: "AI draft" with the passages the draft used; the owner's first edit takes the mark away (the draft is theirs then).
    private var aiNote: some View {
        HStack(spacing: WhooshSpacing.s6) {
            PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneType.subhead.size).foregroundStyle(WhooshPalette.selection)
            Text(ReplyPhoneWords.aiDraft).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.selection)   // `.ainote` 12.5 pt
            Spacer(minLength: 0)
            if let n = ai.draft?.excerptIds.count, n > 0 {
                Text(ReplyPhoneWords.passages(n)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
            }
            if ReplyPhoneKeys.inColumn {      // the closed Duo draws no tool line: the discard stays here
                Button { PhoneTouchRecord.acted(); _ = state.discardAI(m) } label: {
                    Text(ReplyPhoneWords.discardDraft).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.factNo)
                        .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(.plain).whooshAx(ReplyPhoneIds.aiDiscard)
            }
        }
        .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s12)
        .accessibilityElement(children: .contain).whooshAx(ReplyPhoneIds.ai)
    }

    private var instruction: some View {
        HStack(spacing: WhooshSpacing.s8) {
            TextField(ReplyPhoneWords.instruction, text: $ai.instruction).focused(focus, equals: .instruction)
                .phoneText(PhoneType.body).submitLabel(.go).onSubmit { _ = state.writeFromInstruction(m) }
                .whooshAx(ReplyPhoneIds.aiInstruction)
            Button { PhoneTouchRecord.acted(); _ = state.writeFromInstruction(m) } label: {
                Text(ReplyPhoneWords.write).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.selection)
                    .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(.plain).whooshAx(ReplyPhoneIds.aiWrite)
        }
        .padding(.horizontal, PhoneMetrics.gutter)
        .frame(minHeight: PhoneMetrics.roundButton)
        .background(PhoneGround.trackFill)
    }

    /// One field under the draft asks for a change; Return, or the arrow beside it, rewrites the draft in place.
    private var change: some View {
        HStack(spacing: WhooshSpacing.s8) {
            TextField(ReplyPhoneWords.change, text: $ai.change).focused(focus, equals: .change)
                .phoneText(PhoneType.subhead).submitLabel(.go).onSubmit { _ = state.requestChange(m) }
                .whooshAx(ReplyPhoneIds.aiChange)
            Button { _ = state.requestChange(m) } label: {
                Image(systemName: "arrow.up.circle.fill").font(.system(size: PhoneType.title3.size))
                    .foregroundStyle(ai.change.isEmpty ? AnyShapeStyle(WhooshPalette.tertiaryLabel) : AnyShapeStyle(WhooshPalette.accent))
                    .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).accessibilityLabel(ComposerWords.rewrite).whooshAx(ReplyPhoneIds.aiChangeSend)
        }
        .padding(.leading, PhoneMetrics.gutter).padding(.trailing, WhooshSpacing.s4).frame(minHeight: PhoneMetrics.segmentHeight + WhooshSpacing.s8)   // `.chg` height 40
        .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous))   // drawing 35: a rounded field
        .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s4)
    }

    private var writing: some View {
        HStack(spacing: WhooshSpacing.s8) {
            ProgressView()
            Text(ReplyPhoneWords.writing).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
        }
        .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.roundButton)
    }

    // MARK: a refusal

    /// A refused AI command or send, in the app's language; the engine's own words stay behind Details (SPEC A144).
    @ViewBuilder private var failure: some View {
        if let words = q.failureWords ?? ai.failureWords {
            VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
                HStack(alignment: .top, spacing: WhooshSpacing.s8) {
                    Circle().fill(WhooshPalette.warning).frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot)
                        .padding(.top, WhooshSpacing.s6)
                    Text(words).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.label)
                    Spacer(minLength: 0)
                }
                if let more = q.failureDetails {
                    Button { PhoneTouchRecord.acted(); state.toggleDetails("line") } label: {
                        Text(ReplyPhoneWords.details).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.selection)
                            .frame(minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).accessibilityValue(state.detailsOpen.contains("line") ? "open" : "").whooshAx(ReplyPhoneIds.lineDetails)
                    if state.detailsOpen.contains("line") { Text(more).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel) }
                }
            }
            .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s8)
            .whooshAx(ReplyPhoneIds.line)
        }
    }
}

/// The mail answered, folded to one line that opens (screen 33): the sender, when, and the start of the mail. A tap shows the whole preview.
struct ReplyPhoneQuoted: View {
    let thread: ReaderThread?
    @Bindable var state: ReplyPhoneState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        if let t = thread {
            let _ = ReplyPhoneMarks.mark("quoted")
            VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
                Button { PhoneTouchRecord.acted(); withAnimation(reduceMotion ? nil : WhooshMotion.unfold) { state.quotedOpen.toggle() } } label: {
                    HStack(spacing: WhooshSpacing.s6) {
                        Image(systemName: "chevron.right").font(.system(size: PhoneType.footnote.size, weight: .semibold))
                            .foregroundStyle(WhooshPalette.secondaryLabel)
                        Text(t.open.from).phoneText(PhoneType.replyFold, emphasized: true).foregroundStyle(WhooshPalette.label).lineLimit(1)
                        if !state.quotedOpen {
                            Text("\(t.open.time) · \(t.open.preview)").phoneText(PhoneType.replyFold).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                        }
                        Spacer(minLength: 0)
                    }
                    .padding(.vertical, WhooshSpacing.s10).contentShape(Rectangle())   // the drawn card is 40 pt (kit `.qfold` 11 + 17 + 11), not a 44 pt row
                }
                .buttonStyle(.plain)
                .accessibilityLabel(state.quotedOpen ? ReplyPhoneWords.hideQuoted : ReplyPhoneWords.showQuoted)
                .accessibilityValue(state.quotedOpen ? "open" : "")
                .whooshAx(ReplyPhoneIds.quotedToggle)
                if state.quotedOpen {
                    Text("\(t.open.time) · \(t.open.preview)").phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
            .padding(.horizontal, WhooshSpacing.s12)
            .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: WhooshRadius.hint, style: .continuous))   // drawing 33 `.qfold` (brand.css:81, radius 12): a card on the quiet fill, under the words
            .padding(.horizontal, PhoneMetrics.gutter)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { ReplyPhoneFoot.quoteTop = $0.minY; ReplyPhoneFoot.quoteBottom = $0.maxY }
            .whooshAx(ReplyPhoneIds.quoted)
        }
    }
}
