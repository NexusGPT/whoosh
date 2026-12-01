import SwiftUI

/// Cancel at the top left and "Draft kept" at the right (screens 33 to 35): the words are kept as the thread's draft when the screen goes.
/// On the closed iPhone Duo the frame draws Cancel in its column, so the left act is not drawn there (`showsKey` false).
struct ReplyPhoneTop: View {
    let showsKey: Bool
    let kept: Bool
    var onCancel: () -> Void

    /// The frame's top line (`PhoneTopLine`): a given left act wins over the parent link, so "Cancel" stands at the left as an accent word (frame 33) and
    /// "Draft kept" at the right in the second ink. The keys of the catalogue are passed; the frame reads them through Words.text.
    var body: some View {
        PhoneTopLine(surface: ReplyPhoneIds.surface,
                     left: showsKey ? PhoneTopAct(id: ReplyPhoneIds.cancel, word: "Cancel", action: { onCancel() }) : nil,
                     note: kept ? PhoneTopNote(id: ReplyPhoneIds.note, words: "Draft kept") : nil)
    }
}

/// The row above the keyboard (screens 33 to 35), a plain line with a hairline above it (no glass): the microphone as a plain sign, "Write a draft" (or
/// "Write again" over an AI draft) as accent words with its sparkle, and Send, a filled accent circle, at the right. The drawing also has a paperclip and
/// a camera: a reply here adds no file (the Mac quick reply has none), so neither is drawn.
/// Each carries the id of its key in the frame's slot, so the closed Duo's column and this row never both draw it.
struct ReplyPhoneToolsRow: View {
    @Bindable var speech: PhoneSpeech
    let canSend: Bool
    let writing: Bool
    let again: Bool
    var onAttach: () -> Void
    var onCamera: () -> Void
    var onMic: () -> Void
    var onWrite: () -> Void
    var onDiscard: () -> Void
    var onSend: () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var token = UUID()

    var body: some View {
        _ = speech.revision
        ReplyPhoneMarks.mark("tools")
        return HStack(spacing: 0) {
            // Drawing 33 (g2.mjs:17): the paperclip first. A reply holds no file: it pops out into the full composer and opens its Add sheet (ReplyPhoneState.attach).
            // Over an AI draft the drawing's line holds only "Discard draft", "Write again" and Send (g2.mjs:41: `rcrow(...)` with its own words), so the signs go.
            if !again {
                Button(action: onAttach) {
                    Image(systemName: "paperclip").font(.system(size: PhoneType.callout.size, weight: .regular)).foregroundStyle(WhooshPalette.label)
                        .frame(width: PhoneMetrics.roundButton - WhooshSpacing.s2, height: PhoneMetrics.roundButton).phoneHitLeast(.horizontal, drawn: PhoneMetrics.roundButton - WhooshSpacing.s2)
                }
                .buttonStyle(PressStyle()).accessibilityLabel(ReplyPhoneWords.attach).whooshAx(ReplyPhoneIds.attach)
                Button(action: onCamera) {   // drawing 33: attach, camera, microphone, "Write a draft"
                    Image(systemName: "camera").font(.system(size: PhoneType.callout.size, weight: .regular)).foregroundStyle(WhooshPalette.label)
                        .frame(width: PhoneMetrics.roundButton - WhooshSpacing.s2, height: PhoneMetrics.roundButton).phoneHitLeast(.horizontal, drawn: PhoneMetrics.roundButton - WhooshSpacing.s2)
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Take a photo")).whooshAx(ReplyPhoneIds.camera)
            }
            if again {
                // Frame 35: over an AI draft the line reads "Discard draft" (red) and "Write again" at the left, Send at the right. The Mac shows the discard as a
                // × beside the draft (QuickReplyAIViews.swift:53-66) with the same words as its label (QuickReplyCopy.aiDiscard); nothing there forbids this place.
                Button(action: onDiscard) {
                    Text(ReplyPhoneWords.discardDraft).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.factNo)
                        .padding(.trailing, WhooshSpacing.s6)   // 8 + 6: "Write again" stands 14 after "Discard draft" (drawing 35)
                        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).minX } action: { ReplyPhoneState.shared.discardMinX = $0 }
                        .frame(height: PhoneMetrics.barButton).contentShape(Rectangle())
                }
                .padding(.leading, WhooshSpacing.s8)   // the row's 6 and this 8: the word starts at the page's 14 (drawing 35: one leading edge, as Cancel and the text)
                .buttonStyle(PressStyle()).whooshAx(ReplyPhoneIds.aiDiscard)
            } else {
                Button(action: onMic) {
                    Image(systemName: "mic").font(.system(size: PhoneType.callout.size, weight: .regular)).foregroundStyle(WhooshPalette.label)
                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneCover.setTarget(.mic, $0) }      // the glyph's own box: where the field's microphone lands
                        .onDisappear { PhoneCover.setTarget(.mic, nil) }
                        .frame(width: PhoneMetrics.roundButton - WhooshSpacing.s2, height: PhoneMetrics.roundButton).phoneHitLeast(.horizontal, drawn: PhoneMetrics.roundButton - WhooshSpacing.s2)
                }
                .buttonStyle(PressStyle()).accessibilityLabel(ReplyPhoneWords.dictate).whooshAx(ReplyPhoneIds.mic)
            }
            Button(action: onWrite) {
                HStack(spacing: WhooshSpacing.s6) {
                    if !again { PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneType.headline.size)
                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneCover.setTarget(.spark, $0) }      // the draft sign's own box
                        .onDisappear { PhoneCover.setTarget(.spark, nil) } }   // frame 35: "Write again" is a word alone   // the board's outlined star, drawn once in the frame (PhoneDrawnSign.swift)
                    Text(again ? ReplyPhoneWords.writeAgain : ReplyPhoneWords.write).phoneText(PhoneType.subhead)
                }
                .foregroundStyle(WhooshPalette.accent).opacity(writing ? 0.6 : 1)
                .padding(.horizontal, WhooshSpacing.s6).frame(height: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).whooshAx(ReplyPhoneIds.write)
            Spacer(minLength: 0)
            Button(action: onSend) {
                Image(systemName: "arrow.up").font(.system(size: PhoneMetrics.roundButton * 0.42, weight: .bold))
                    .foregroundStyle(Color.white)
                    .frame(width: PhoneMetrics.segmentHeight + WhooshSpacing.s4, height: PhoneMetrics.segmentHeight + WhooshSpacing.s4)   // the drawn send circle is 36 pt (the target stays 44)
                    .background(Circle().fill(canSend ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.tertiaryLabel)))
                    .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).accessibilityLabel(ReplyPhoneWords.send).whooshAx(ReplyPhoneIds.send)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setKeyFrame(ReplyPhoneIds.send, $0) }   // the send wave starts here: the frame keeps the key's last box (keptKeyFrame)
        }
        .padding(.leading, WhooshSpacing.s6).padding(.trailing, WhooshSpacing.s10)   // `.crow` padding 14: the 44 pt targets centre the signs on the drawn places
        .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: again)
        .onAppear { ReplyPhoneState.shared.toolRows.insert(token) }
        .onDisappear { ReplyPhoneState.shared.toolRows.remove(token) }
    }
}
