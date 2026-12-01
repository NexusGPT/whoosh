import SwiftUI

/// The tool line above the keyboard (frame 40 `.crow`): a flat line with a hairline above, paperclip, camera and microphone as plain glyphs, then send in the selection colour.
/// The microphone: idle it is a glyph; downloading it counts up the speech model, listening it shows the words as they come, then the text lands in the body.
/// "Write a draft" is the `.ai` pill; over an AI draft the line is frame 35's: "Discard draft", "Write again" (ComposerPhoneAI, on the Mac composer's writer).
struct ComposerPhoneBar: View {
    let state: ComposerPhoneState
    @Bindable var speech: PhoneSpeech
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Bindable private var ai = ComposerPhoneAI.shared

    var body: some View {
        _ = speech.revision                                  // the controller's changes redraw the line
        return HStack(spacing: PhoneMetrics.composerBarGap) {   // `.crow` (kit.css:62): a flat line on the ground, a hairline above, gap 14
            if ai.shown { draftKeys } else { plainKeys }
            Spacer(minLength: 0)
            ComposerPhoneSendKey(state: state)
        }
        .padding(.horizontal, PhoneMetrics.composerBarGap)
        .frame(height: PhoneMetrics.composerBarHeight)
        .background(PhoneGround.list)
        .safeAreaInset(edge: .top, spacing: 0) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }      // `.crow`: a hairline above (inset 0 1px 0 --line)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: speech.mic)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: ai.shown)
    }

    /// Frame 35's `.crow`: "Discard draft" in the danger colour, "Write again" in the accent, both at 15 (the reply's words).
    @ViewBuilder private var draftKeys: some View {
        HStack(spacing: PhoneMetrics.composerDraftKeysGap) {
        Button { PhoneTouchRecord.acted(); _ = ai.discard(AppModel.shared) } label: {
            Text(ReplyPhoneWords.discardDraft).phoneText(PhoneType.aiLink).foregroundStyle(WhooshSystemHue.danger)
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.aiDiscard)
        Button { PhoneTouchRecord.acted(); _ = ai.write(AppModel.shared) } label: {
            Text(ReplyPhoneWords.writeAgain).phoneText(PhoneType.aiLink).foregroundStyle(WhooshPalette.accent).opacity(ai.busy ? 0.6 : 1)
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.aiWrite)
        }
    }

    /// Frame 40's `.crow`: the three plain glyphs, then "Write a draft" (the `.ai` pill: tint ground, accent words and sign).
    @ViewBuilder private var plainKeys: some View {
            Button { _ = state.add.toggle() } label: { glyph("paperclip") }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Attach a file")).accessibilityIdentifier(ComposerPhoneIds.attach)
            Button { _ = state.add.show(.camera) } label: { glyph("camera") }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Take a photo")).accessibilityIdentifier(ComposerPhoneIds.camera)
            Button { speech.tap() } label: { micGlyph.frame(width: PhoneMetrics.composerGlyph).contentShape(Rectangle().inset(by: -WhooshSpacing.s10)) }
                .buttonStyle(PressStyle()).accessibilityLabel(label)
                .accessibilityValue(speech.mic == .downloading ? "\(speech.percent)%" : "")
                .accessibilityIdentifier(ComposerPhoneIds.dictate)
            status                                              // what the microphone says while it works
            Button { PhoneTouchRecord.acted(); _ = ai.write(AppModel.shared) } label: {
                HStack(spacing: PhoneMetrics.composerAiGap) {
                    PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneMetrics.composerAiSign)      // the board's outlined four-point star, drawn once in the frame (PhoneDrawnSign.swift)
                    Text(ReplyPhoneWords.write).phoneText(PhoneType.aiPill).lineLimit(1)
                }
                .foregroundStyle(WhooshPalette.accent).opacity(ai.busy ? 0.6 : 1)      // `.ai` (check-compose.html): plain accent words and sign, no ground
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.aiWrite)
    }

    @ViewBuilder private var status: some View {
        switch speech.mic {
        case .idle, .text:
            if !speech.line.isEmpty { Text(speech.line).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(2) }
        case .downloading:
            Text(Words.text("Speech model")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
            if case .downloading(let p) = speech.model, p != nil {
                Text("\(speech.percent)%").phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).contentTransition(.numericText())
            }
        case .listening:
            Text(speech.liveWords.isEmpty ? Words.text("Listening") : speech.liveWords).phoneText(PhoneType.body)
                .foregroundStyle(WhooshPalette.label).lineLimit(1).truncationMode(.head)
        case .cleaning:
            Text(Words.text("Writing")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.secondaryLabel)
        }
    }

    @ViewBuilder private var micGlyph: some View {
        switch speech.mic {
        case .downloading:
            ZStack {
                Circle().stroke(WhooshPalette.separator, lineWidth: PhoneMetrics.tileStroke)
                Circle().trim(from: 0, to: speech.progress).stroke(WhooshPalette.selection, style: StrokeStyle(lineWidth: PhoneMetrics.tileStroke, lineCap: .round))
                    .rotationEffect(.degrees(-90))
            }
            .frame(width: WhooshSpacing.s24, height: WhooshSpacing.s24)
        case .listening:
            Image(systemName: "waveform").font(.system(size: PhoneType.headline.size, weight: .semibold)).foregroundStyle(WhooshPalette.selection)
                .symbolEffect(.variableColor.iterative, isActive: !reduceMotion)
        case .cleaning:
            ProgressView()
        case .idle, .text:
            Image(systemName: "mic").font(.system(size: PhoneMetrics.composerGlyphFont, weight: .medium)).foregroundStyle(WhooshPalette.label)
        }
    }

    private var label: String {
        switch speech.mic {
        case .idle, .text: Words.text("Dictate")
        case .downloading: Words.text("Downloading the speech model")
        case .listening: Words.text("Stop dictation")
        case .cleaning: Words.text("Writing")
        }
    }

    private func glyph(_ symbol: String) -> some View {
        Image(systemName: symbol).font(.system(size: PhoneMetrics.composerGlyphFont, weight: .medium)).foregroundStyle(WhooshPalette.label)      // `.crow .ic`: a plain glyph in the bar's glyph colour
            .frame(width: PhoneMetrics.composerGlyph).contentShape(Rectangle().inset(by: -WhooshSpacing.s10))
    }
}

/// Send, the drawing's round arrow at the foot row's right end. A tap sends; a long press opens the times (screen 43).
/// It is one control with two acts, so it is a view with a tap and a long press (a Button would take the press for its own tap), and a
/// screen reader gets both as actions. Accent while the message can go, the quiet glass while it cannot.
struct ComposerPhoneSendKey: View {
    let state: ComposerPhoneState
    private let m = AppModel.shared

    var body: some View {
        let can = state.model.canSend
        Image(systemName: "arrow.up").font(.system(size: PhoneMetrics.composerSendArrow, weight: .semibold))
            .foregroundStyle(can ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(WhooshPalette.tertiaryLabel))
            .frame(width: PhoneMetrics.composerSendSide, height: PhoneMetrics.composerSendSide)
            .background(Circle().fill(can ? AnyShapeStyle(WhooshPalette.selection) : AnyShapeStyle(WhooshPalette.fill)))      // `.s1 .snd`: the selection colour
            .contentShape(Circle().inset(by: -WhooshSpacing.s4))
            .onTapGesture { PhoneTouchRecord.acted(); _ = state.send(m) }
            .onLongPressGesture { PhoneTouchRecord.acted(); _ = state.options.show() }
            .accessibilityElement(children: .ignore)
            .accessibilityAddTraits(.isButton)
            .accessibilityLabel(Words.text("Send"))
            .accessibilityAction(.default) { _ = state.send(m) }
            .accessibilityAction(named: Text(Words.text("Send later"))) { _ = state.options.show() }
            .accessibilityIdentifier(ComposerPhoneIds.send)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setKeyFrame(ComposerPhoneIds.send, $0) }      // the send wave starts at this key; it is gone when the wave fires, so the frame keeps its last box
    }
}
