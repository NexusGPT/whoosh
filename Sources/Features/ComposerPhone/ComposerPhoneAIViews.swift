import SwiftUI

/// Frame 35's parts on the new message: the note over the draft, the instruction field, the change field. The state is `ComposerPhoneAI` (the Mac composer's writer).
struct ComposerPhoneAINote: View {
    var body: some View {
        // `.ainote` (kit.css:56): the sign and "AI draft" in the accent. The reply's "N passages used" is the engine's count; the composer's writer gives none, so none is drawn.
        HStack(spacing: PhoneMetrics.composerNoteGap) {
            PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneMetrics.composerNoteSign)
            Text(ReplyPhoneWords.aiDraft).phoneText(PhoneType.aiNote)
            Spacer(minLength: 0)
            if ComposerPhoneKeys.inColumn {      // the Duo draws no tool line: "Discard draft" stays here, where the reply keeps it (ReplyPhoneEditor.swift:54-59)
                Button { PhoneTouchRecord.acted(); _ = ComposerPhoneAI.shared.discard(AppModel.shared) } label: {
                    Text(ReplyPhoneWords.discardDraft).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.factNo)
                        .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.aiDiscard)
            }
        }
        .foregroundStyle(WhooshPalette.accent)
        .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, PhoneMetrics.composerNoteBelow)
        .accessibilityElement(children: .contain).accessibilityIdentifier(ComposerPhoneIds.ai)
    }
}

/// The instruction field, above the body: what the draft should say, as the Mac's (ComposerPanels.swift AIDraftField).
struct ComposerPhoneAIInstruction: View {
    @Bindable var ai: ComposerPhoneAI
    var focus: FocusState<ComposerPhoneState.Field?>.Binding
    private let m = AppModel.shared

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneMetrics.composerAiSign).foregroundStyle(WhooshPalette.accent)
            TextField(ComposerWords.aiFieldPlaceholder, text: $ai.instruction).focused(focus, equals: .instruction)
                .phoneText(PhoneType.callout).submitLabel(.go).onSubmit { _ = ai.writeFromInstruction(m) }
                .accessibilityIdentifier(ComposerPhoneIds.aiInstruction)
            Button { PhoneTouchRecord.acted(); _ = ai.writeFromInstruction(m) } label: {
                Text(ReplyPhoneWords.write).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.accent)
                    .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.aiInstructionWrite)
        }
        .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.composerRowMin)
    }
}

/// The change field under the draft (`.chg`, kit.css:57): a chip-filled capsule, its words in the placeholder ink, an arrow at its end; Return or the arrow writes again.
struct ComposerPhoneAIChange: View {
    @Bindable var ai: ComposerPhoneAI
    var focus: FocusState<ComposerPhoneState.Field?>.Binding
    private let m = AppModel.shared

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            TextField(ReplyPhoneWords.change, text: $ai.change).focused(focus, equals: .change)
                .phoneText(PhoneType.aiChange).submitLabel(.go).onSubmit { _ = ai.requestChange(m) }
                .whooshAx(ComposerPhoneIds.aiChange)
            Button { _ = ai.requestChange(m) } label: {
                Image(systemName: "arrow.up").font(.system(size: PhoneMetrics.composerChangeArrow, weight: .semibold))
                    .foregroundStyle(ai.change.isEmpty ? AnyShapeStyle(WhooshPalette.tertiaryLabel) : AnyShapeStyle(WhooshPalette.accent))
                    .contentShape(Rectangle().inset(by: -WhooshSpacing.s12))
            }
            .buttonStyle(PressStyle()).accessibilityLabel(ComposerWords.rewrite).accessibilityIdentifier(ComposerPhoneIds.aiChangeSend)
        }
        .padding(.leading, PhoneMetrics.composerChangeLead).padding(.trailing, PhoneMetrics.composerChangeTrail)
        .frame(height: PhoneMetrics.composerChangeHeight)
        .background(WhooshPalette.fill, in: RoundedRectangle(cornerRadius: PhoneMetrics.composerChangeRadius, style: .continuous))
        .padding(.horizontal, PhoneMetrics.gutter).padding(.top, PhoneMetrics.composerChangeAbove).padding(.bottom, PhoneMetrics.composerChangeBelow)
    }
}
