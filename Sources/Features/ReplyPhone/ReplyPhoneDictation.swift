import SwiftUI

/// The dictation state (screen 36): "Listening" in red, the words so far, the wave, and the stop control. Cancel and
/// Done stand at the top on the phone; on the closed Duo the frame draws them in its column (`showsKeys` false). A download of the speech model
/// shows its progress in the same place. The microphone permission is asked by the first tap that started this session, never earlier.
struct ReplyPhoneDictation: View {
    @Bindable var speech: PhoneSpeech
    let text: String
    let showsKeys: Bool
    /// What the drawing keeps on screen while dictating (36): the To line and the mail answered, folded.
    let to: String
    let thread: ReaderThread?
    let state: ReplyPhoneState
    var onCancel: () -> Void
    var onDone: () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        _ = speech.revision
        return ScrollView { VStack(spacing: 0) {
            if showsKeys {
                top
                Text(ReplyPhoneWords.title).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label)
                    .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s2).padding(.bottom, WhooshSpacing.s10)   // the reply at rest's own title place (R14)
            } else {
                // The closed Duo: the column holds Cancel and Done, so there is no top line and no back key; the title keeps the place it has at rest (the pane's
                // head: title at the left, the note at the right, as the reply at rest) and "Listening" stands at its right end.
                ReplyPhonePaneHead { head in
                    Text(Words.text(speech.mic == .downloading ? "Downloading the speech model" : "Listening")).phoneText(head.small)
                        .foregroundStyle(speech.mic == .downloading ? AnyShapeStyle(WhooshPalette.secondaryLabel) : AnyShapeStyle(WhooshSystemHue.danger)).whooshAx(ReplyPhoneIds.dictateState)
                }
            }
            ReplyPhoneRow(label: ReplyPhoneWords.to) {
                HStack(spacing: WhooshSpacing.s6) {
                    ReplyPhoneChip(name: to)
                    Spacer(minLength: 0)
                    Text(ReplyPhoneWords.moreFields).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                    Image(systemName: "chevron.down").font(.system(size: PhoneType.footnote.size, weight: .semibold)).foregroundStyle(WhooshPalette.tertiaryLabel)
                }
            }
            transcript.frame(minHeight: ReplyPhoneKeys.halfFold ? WhooshSpacing.s32 + WhooshSpacing.s20 : PhoneMetrics.accountRow * 3, alignment: .topLeading)   // the drawn text box is 150 pt before the mail answered (kit `.cbody`); in the half fold the page above the fold is 455 pt, so the box shrinks to its words and every element stands whole
            ReplyPhoneQuoted(thread: thread, state: state)
            wave.padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s6).padding(.top, WhooshSpacing.s20)   // drawing 36: the wave sits right under the mail, not at the foot
            caption.padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s6).padding(.top, WhooshSpacing.s8)   // under the wave, 34 from its top, on its own left edge (drawing 36)
            Spacer(minLength: Self.stopKeyHeight + footRoom)      // room under the rows for the key laid over the foot
        } }
        // Rows taller than the space (the closed Duo, a keyboard up) scroll: a plain stack that is taller than its space is CENTRED by its frame, which moved the whole page, title
        // included, up by half the overflow (10.3 pt on the device while it listened; the editing page has scrolled since 18 Nov for the same reason).
        .scrollBounceBehavior(.basedOnSize).scrollIndicators(.hidden)
        // The stop key is laid over the foot of the page, not in the column of rows: when the rows are taller than the space (the closed Duo, a keyboard up) the key still stands whole
        // inside the page and the rows scroll under it. On the closed Duo it stands above the frame's bar (54 high, 30 up from the screen's bottom) with the drawn gap.
        .overlay(alignment: .bottom) {
            stop.padding(.bottom, footRoom)
        }
        .accessibilityElement(children: .contain)
        .whooshAx(ReplyPhoneIds.dictate)
        .onAppear { ReplyPhoneState.shared.dictationAppeared = true; ReplyPhoneState.shared.dictationHead = showsKeys ? "top-line" : "pane" }
        .onDisappear { ReplyPhoneState.shared.dictationAppeared = false }
    }

    /// Frame 36: Cancel at the left, "Listening" (or the model's download) as the quiet note, Done at the right, all on the frame's top line.
    private var top: some View {
        PhoneTopLine(surface: ReplyPhoneIds.surface,
                     left: showsKeys ? PhoneTopAct(id: ReplyPhoneIds.cancel, word: "Cancel", action: { onCancel() }) : nil,
                     acts: showsKeys ? [PhoneTopAct(id: ReplyPhoneIds.send, word: "Done", action: { onDone() })] : [],
                     note: PhoneTopNote(id: ReplyPhoneIds.dictateState, words: speech.mic == .downloading ? "Downloading the speech model" : "Listening",
                                           live: speech.mic != .downloading))   // red while it listens (frame 36); a download is no live recording
    }

    /// What was written and, in grey, what is being heard.
    private var transcript: some View {
        (Text(text) + Text(text.isEmpty || speech.liveWords.isEmpty ? "" : " ") + Text(speech.liveWords).foregroundStyle(WhooshPalette.secondaryLabel))
            .phoneText(PhoneType.replyBody).foregroundStyle(WhooshPalette.label)
            .frame(maxWidth: .infinity, alignment: .topLeading).padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s12)
    }

    /// The wave: bars that move while the microphone listens, still otherwise (and still under Reduce Motion).
    private var wave: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30, paused: reduceMotion || speech.mic != .listening)) { ctx in
            HStack(alignment: .center, spacing: WhooshSpacing.s4) {
                ForEach(0..<Self.bars, id: \.self) { i in
                    Capsule().fill(WhooshPalette.selection)
                        .frame(width: WhooshSpacing.s4, height: Self.height(i, at: ctx.date.timeIntervalSinceReferenceDate, live: speech.mic == .listening))
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading).frame(height: WhooshSpacing.s32 + WhooshSpacing.s2)   // drawing 36: the wave stands at the left, under the mail
        }
        .accessibilityHidden(true)
    }

    private var caption: some View {
        Group {
            if speech.mic == .downloading, case .downloading(let p) = speech.model, let p {
                Text("\(Int((p * 100).rounded()))%").contentTransition(.numericText())
            } else if !speech.line.isEmpty {
                Text(speech.line)
            } else if speech.mic == .listening {
                Text(ReplyPhoneWords.speechLine)      // drawing 36 (the dictate row serves it as `speech_note`): whose speech, in which language
            }
        }
        .phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).frame(maxWidth: .infinity, alignment: .leading)
        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { ReplyPhoneState.shared.captionBottom = $0 }
    }

    private var stop: some View {
        Button(action: onDone) {
            Circle().fill(WhooshSystemHue.danger).frame(width: WhooshSpacing.s32 * 2, height: WhooshSpacing.s32 * 2)   // the drawn stop key is 64 pt (kit `.stop`)
                .overlay { RoundedRectangle(cornerRadius: WhooshSpacing.s4, style: .continuous).fill(Color.white).frame(width: WhooshSpacing.s20, height: WhooshSpacing.s20) }
        }
        .buttonStyle(PressStyle()).accessibilityLabel(ReplyPhoneWords.stopDictation).whooshAx(ReplyPhoneIds.dictateStop)
        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { ReplyPhoneState.shared.stopBottom = $0 }
    }

    /// The drawn bars, one height each (g2.mjs frame 36: `wave = [10, 18, 28, 16, 30, 22, 12, 26, 32, 18, 10, 24, 30, 14, 20, 28, 12, 8]`, kit.css `.wave i` 4 wide), so the still wave is the drawing's.
    private static let drawn: [CGFloat] = [10, 18, 28, 16, 30, 22, 12, 26, 32, 18, 10, 24, 30, 14, 20, 28, 12, 8]
    /// Under the stop key: the phone and the half fold (the keys stand under the fold, not under this page) leave the drawn 10; the closed Duo leaves the frame's bar (54 + 30 + 12).
    private var footRoom: CGFloat {
        showsKeys || ReplyPhoneKeys.halfFold ? WhooshSpacing.s10 : PhoneMetrics.duoFieldHeight + PhoneMetrics.duoFootDrop + WhooshSpacing.s12
    }
    private static let stopKeyHeight: CGFloat = WhooshSpacing.s32 * 2      // the drawn stop key is 64 pt (kit `.stop`)
    private static let bars = drawn.count
    private static func height(_ i: Int, at t: Double, live: Bool) -> CGFloat {
        let base = drawn[i]
        guard live else { return base }
        // The row holds the tallest drawn bar (34: s32 + s2, the board's `.wave` height). Every bar moves by 55 to 100 % of its drawn height; a picture of the moving wave catches one instant
        // (lead's ruling, 22 Nov: the still drawing is at full height, the motion matters more than a still measure).
        return base * CGFloat(0.55 + 0.45 * abs(sin(t * 4 + Double(i) * 0.7)))
    }
}
