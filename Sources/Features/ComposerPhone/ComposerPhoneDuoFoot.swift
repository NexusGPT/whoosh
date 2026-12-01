import SwiftUI

/// The page's foot on the Duo (unit D4, rules K3 and K4): the frame draws Cancel, Send and the tools, so the page keeps only what the phone's tool
/// line alone says, the microphone's words (the speech model's download and its percent, the words heard, "Writing") as ONE line on the page's
/// own ground, and, on the opened Duo with the keyboard up, the three tools as the reply's ONE capsule at the page's trailing side, 8 above the
/// keyboard (ReplyPhonePaneTools, the reply's ruling D2-R2). The capsule stands in the page's bottom inset, not over the text: nothing shows
/// through its glass. It comes and goes in the frame's swap movement, none under Reduce Motion.
/// THE LINES STAND ABOVE THE FRAME'S FOOT (unit D4b, the lead's s138 and s139: "Sending" measured at 610 to 644 and not one word seen): the page's
/// bottom inset is laid on the safe edge, and the frame draws its foot over that band (PhoneOwnFoot's row 30 above the screen's bottom, the foot's
/// opaque ground from the bar's top), so the block keeps the room up to the higher of the two plus 8, on the page's own opaque ground, as the frame's
/// undo capsule does (PhoneUndoHost.room). Read from the frame's state when the layout changes: no timer, nothing per frame.
struct ComposerPhoneDuoFoot: View {
    @Bindable var speech: PhoneSpeech
    let tools: [PhoneKey]
    /// The send window's words on the Duo, where the page draws no capsule (rule K9): "Sending", then "Sent" or "Scheduled for ...". The key carries Undo and Done.
    var note: String? = nil
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var bottom: CGFloat = 0                   // the block's own bottom (global): the safe edge it is laid on; the room below never moves it

    var body: some View {
        _ = speech.revision                                  // the controller's changes redraw the line, as the phone's tool line
        let lift = room
        return VStack(alignment: .trailing, spacing: 0) {
            if let note {
                Text(note).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s8)
                    .background(PhoneGround.list)
                    .whooshAx(ComposerPhoneIds.undo).transition(.opacity)
            }
            if speaks {
                HStack(spacing: WhooshSpacing.s8) { words; Spacer(minLength: 0) }
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s8)
                    .background(PhoneGround.list)
                    .transition(.opacity)
            }
            if tools.count == 3 {
                ReplyPhonePaneTools(tools: tools)
                    .padding(.trailing, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s8)
                    .transition(reduceMotion ? .identity : .move(edge: .trailing).combined(with: .opacity))
            }
        }
        .padding(.bottom, lift)
        .background { if lift > 0 { PhoneGround.list } }    // the band over the foot is the page's opaque ground: no line of the message passes under the words
        .frame(maxWidth: .infinity, alignment: .trailing)
        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { bottom = $0 }
        .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: tools.count == 3)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: speech.mic)
    }

    /// The room under the lines: from this block's bottom up to the frame's foot where it stands over the block (its drawn row, PhoneFrameState.footTop,
    /// and its opaque ground, whichever is higher), plus 8; 0 when nothing of the foot stands above the bottom (the keyboard up: the foot under it).
    private var room: CGFloat {
        let f = PhoneFrameState.shared
        let tops = [f.footTop, f.ground].filter { $0.height > 0 && $0.minY < bottom }.map(\.minY)
        guard let top = tops.min() else { return 0 }
        return bottom - top + WhooshSpacing.s8
    }

    /// The microphone has something to say (the phone's tool line says it beside its glyph).
    private var speaks: Bool {
        switch speech.mic {
        case .idle, .text: !speech.line.isEmpty
        case .downloading, .listening, .cleaning: true
        }
    }

    /// The phone's words for each state of the microphone (ComposerPhoneBar `status`), on one line.
    @ViewBuilder private var words: some View {
        switch speech.mic {
        case .idle, .text:
            Text(speech.line).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
        case .downloading:
            Text(Words.text("Speech model")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
            if case .downloading(let p) = speech.model, p != nil {
                Text("\(speech.percent)%").phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).contentTransition(.numericText())
            }
        case .listening:
            Text(speech.liveWords.isEmpty ? Words.text("Listening") : speech.liveWords).phoneText(PhoneType.body)
                .foregroundStyle(WhooshPalette.label).lineLimit(1).truncationMode(.head)
        case .cleaning:
            Text(Words.text("Writing")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
        }
    }
}
