import SwiftUI

/// Block sender's confirm (from the long-press menu): the address, what will happen, then Block and Cancel, in the open mail part's words.
/// Nothing is blocked before Block. An opaque card over the dimmed list, at the foot where the thumb is.
struct InboxPhoneBlockConfirm: View {
    let state: InboxPhoneState
    let address: String
    let m: AppModel

    var body: some View {
        InboxPhoneDimmed(closeId: "iphone-inbox.block.cancel-dim", close: { state.blockAsk = nil }) {
            VStack(alignment: .leading, spacing: WhooshSpacing.s12) {
                Text(ThreadPhoneWords.blockTitle(address)).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                    .fixedSize(horizontal: false, vertical: true).whooshAx("iphone-inbox.block.title")
                Text(ThreadPhoneWords.blockLine).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                    .fixedSize(horizontal: false, vertical: true)
                wide(ThreadPhoneWords.block, id: "iphone-inbox.block.confirm", filled: true) { state.block(m) }
                wide(ThreadPhoneWords.cancel, id: "iphone-inbox.block.cancel", filled: false) { state.blockAsk = nil }
            }
        }
    }

    private func wide(_ word: String, id: String, filled: Bool, _ act: @escaping () -> Void) -> some View {
        Button(action: act) {
            Text(word).phoneText(PhoneType.headline)
                .foregroundStyle(filled ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(WhooshPalette.label))
                .frame(maxWidth: .infinity, minHeight: PhoneMetrics.roundButton)
                .background(Capsule().fill(filled ? AnyShapeStyle(WhooshPalette.selection) : AnyShapeStyle(PhoneGround.trackFill)))
        }
        .buttonStyle(PressStyle()).whooshAx(id)
    }
}

/// Label on the selection bar: the engine's labels by the Mac's names; a tap puts the label on every ticked mail.
struct InboxPhoneLabelSheet: View {
    let state: InboxPhoneState
    let m: AppModel

    var body: some View {
        let items = InboxPhoneActs.labelSheet(in: m)
        InboxPhoneDimmed(closeId: "iphone-inbox.label.close", close: { state.labelSheet = false }) {
            VStack(alignment: .leading, spacing: WhooshSpacing.s12) {
                Text(ThreadPhoneWords.labels).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                if items.isEmpty {
                    Text(ThreadPhoneWords.noLabels).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                        .whooshAx("iphone-inbox.label.empty")
                } else {
                    ScrollView { InboxMenuCard(items: items) }.frame(maxHeight: PhoneMetrics.accountRow * CGFloat(PhoneMetrics.previewLines + 3))
                }
            }
        }
    }
}

/// The dimmed list with one opaque card at the foot (nothing shows through the card). A tap on the dimmer closes.
struct InboxPhoneDimmed<Card: View>: View {
    let closeId: String
    var close: () -> Void
    @ViewBuilder var card: () -> Card

    var body: some View {
        ZStack(alignment: .bottom) {
            InboxPhoneVeil(id: closeId, close: close)
            card()
                .padding(PhoneMetrics.gutter)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous).fill(PhoneGround.card))
                .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, PhoneMetrics.gutter)
        }
        .transition(.opacity)
    }
}

/// The veil under the long-press menu and the inbox's sheets (kit.css `.dimmer{position:absolute;inset:0;background:<scrim>;backdrop-filter:
/// blur(6px)}`, screen 11): ONE layer over the whole screen, the system's thinnest material (one blur, never one per row) under the palette's
/// scrim, so what lies behind is blurred and dimmed and no row's words read through. A tap closes. Red first on the closed Duo (9a7fc0349):
/// a plain scrim, every row readable beside the menu.
struct InboxPhoneVeil: View {
    let id: String
    var close: () -> Void

    var body: some View {
        // THE FRAME'S ONE DIM (root/frame fd31982b2): its face here, and the same face drawn by the frame over the rest of the screen (the
        // closed Duo's column, the opened Duo's other half), so the dim covers the whole screen; its tap closes. No scrim of this part's own.
        // The frame gives it the "Close" label, the button trait and this id (root/frame ce1eae3ed): no wrapper of this part's own.
        PhoneFrameDim(id: id, close: close)
    }
}
