import SwiftUI

/// The three cards of the composer (From, Add with the camera door, Send later) stand IN the composer's own view, not as a system sheet over the composer's sheet (the lead, 21 Nov:
/// 23 trials of timing a second system presentation did not make it sure). A layer above the page: a scrim, and the card at the foot with the drawn radius and grabber (kit.css
/// `.sheet`, `.grab`, `.dimmer`). The model's own flags (`fromOpen`, `add.open`, `options.open`) are the truth and the card shows on the frame a flag changes.
enum ComposerPhoneSheet: String, Identifiable {
    case from, add, send
    var id: String { rawValue }
}

@MainActor
extension ComposerPhoneState {
    /// The card the model's flags ask for now, if any (the socket reads it as `sheet_getter`).
    var wanted: ComposerPhoneSheet? { fromOpen ? .from : add.open ? .add : options.open ? .send : nil }
    var sheet: ComposerPhoneSheet? { wanted }

    /// The scrim, a tap outside, or a drag down: the open card closes. Its flag goes false; the card is gone on that frame.
    func closeCard() {
        if fromOpen { fromOpen = false } else if add.open { _ = add.close() } else if options.open { options.reset() }
    }
}

/// The natural height of a card's content (its parts add up): the card is as tall as its content, not half the screen.
struct ComposerPhoneSheetHeight: PreferenceKey {
    static let defaultValue: CGFloat = 0
    static func reduce(value: inout CGFloat, nextValue: () -> CGFloat) { value += nextValue() }
}

extension View {
    /// Reports this view's height as part of its card's natural height.
    func reportsSheetHeight() -> some View {
        background(GeometryReader { g in Color.clear.preference(key: ComposerPhoneSheetHeight.self, value: g.size.height) })
    }
}

struct ComposerPhoneCard: View {
    let state: ComposerPhoneState
    @State private var addHeight: CGFloat = 0
    @State private var sendHeight: CGFloat = 0
    @State private var drag: CGFloat = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    private let m = AppModel.shared

    var body: some View {
        GeometryReader { g in
            ZStack(alignment: .bottom) {
                if let kind = state.wanted {
                    Rectangle().fill(WhooshPalette.windowScrim).ignoresSafeArea()           // `.dimmer`: the scheme's scrim token
                        .onTapGesture { PhoneTouchRecord.acted(); state.closeCard() }
                        .accessibilityAddTraits(.isButton).accessibilityLabel(Words.text("Close")).accessibilityIdentifier(ComposerPhoneIds.cardScrim)
                        .transition(.opacity)
                    card(kind, room: g.size.height - PhoneMetrics.roundButton * 2)
                        .transition(reduceMotion ? .opacity : .move(edge: .bottom))
                }
            }
            .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.wanted)
            .onChange(of: state.wanted) { old, new in      // what is shown follows the flags on the frame they change (no appear or disappear of a view is counted: a card that switches kind in place counted none)
                if let old { state.contentDisappeared(old.rawValue) }
                if let new { state.contentAppeared(new.rawValue) }
            }
        }
    }

    private func height(_ kind: ComposerPhoneSheet, room: CGFloat) -> CGFloat {
        let natural: CGFloat
        switch kind {
        case .from: natural = PhoneMetrics.groupRowMin + CGFloat(state.accountChoices(m).count) * PhoneMetrics.accountRow
        case .add: natural = addHeight > 0 ? addHeight + WhooshSpacing.s20 : room / 2
        case .send: natural = sendHeight > 0 ? sendHeight + WhooshSpacing.s20 : room / 2
        }
        return min(natural, room)
    }

    @ViewBuilder private func content(_ kind: ComposerPhoneSheet) -> some View {
        switch kind {
        case .from: ComposerPhoneFromList(state: state)
        case .add: ComposerPhoneAddSheet(add: state.add).onPreferenceChange(ComposerPhoneSheetHeight.self) { addHeight = $0 }
        case .send: ComposerPhoneSendSheet(send: state.options).onPreferenceChange(ComposerPhoneSheetHeight.self) { sendHeight = $0 }
        }
    }

    private func card(_ kind: ComposerPhoneSheet, room: CGFloat) -> some View {
        let h = height(kind, room: room)
        return VStack(spacing: 0) {
            Capsule().fill(WhooshPalette.separator).frame(width: PhoneMetrics.cardGrabberWidth, height: PhoneMetrics.cardGrabberHeight)      // `.grab`
                .padding(.top, WhooshSpacing.s8).padding(.bottom, PhoneMetrics.cardGrabberBelow)
            content(kind).id(kind).frame(height: h)
        }
        .frame(maxWidth: .infinity)
        .background {      // the raised ground (the open mail's sheets take it): its own edge shows on the black page in dark; the ground runs under the home indicator
            UnevenRoundedRectangle(topLeadingRadius: PhoneMetrics.cardSheetRadius, topTrailingRadius: PhoneMetrics.cardSheetRadius, style: .continuous)
                .fill(scheme == .dark ? PhoneGround.card : PhoneGround.grouped)      // light: the kit's grouped ground (the sheets' drawn ground, not white); dark: the raised ground, nothing read through
                .shadow(color: WhooshPalette.windowScrim.color(scheme).opacity(PhoneMetrics.cardShadow), radius: swiftUIShadowRadius(cssBlur: PhoneMetrics.cardShadowBlur), y: -PhoneMetrics.cardShadowDrop)
                .ignoresSafeArea(edges: .bottom)
        }
        .offset(y: drag)
        .gesture(DragGesture()
            .onChanged { drag = max(0, $0.translation.height) }
            .onEnded { v in
                let past = v.translation.height > h * PhoneMetrics.cardDismissShare
                withAnimation(reduceMotion ? nil : WhooshMotion.newRow) { drag = 0 }
                if past { state.closeCard() }
            })
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier(ComposerPhoneIds.card)
    }
}
