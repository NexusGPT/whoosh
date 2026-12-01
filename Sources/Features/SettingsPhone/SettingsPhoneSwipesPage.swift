import SwiftUI

/// Swipes (screen 64): a sample row to try the four swipes on, then the four slots with the act each runs. A slot's pick is the inbox's own
/// `InboxPhoneState.swipes` (one store: the pick is saved there and the inbox's rows read it). The sample row is the first mail of the inbox, drawn
/// by the same `PhoneRow` inside the same `SwipeRow` the inbox uses; a swipe on it changes nothing in the mail, it only tells which act ran.
struct SettingsPhoneSwipesPage: View {
    private let m = AppModel.shared
    private let state = SettingsPhoneState.shared
    private let inbox = InboxPhoneState.shared

    var body: some View {
        SettingsPhoneFrame(title: SettingsPhoneWords.swipes, titleAx: "iphone-settings.swipes.title", onBack: { _ = state.back() }) {
            sample
            if inbox.rows(m).first != nil { SettingsPhoneNote(text: SettingsPhoneWords.trySwipe).padding(.bottom, WhooshSpacing.s12) }
            if !state.swipeTried.isEmpty {
                Text(state.swipeTried).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                    .padding(.horizontal, PhoneMetrics.gutter * 2).accessibilityIdentifier("iphone-settings.swipes.tried")
            }
            SettingsPhoneCard {
                ForEach(SwipeSlot.allCases, id: \.self) { slot in
                    slotLine(slot)
                    if slot != SwipeSlot.allCases.last { SettingsPhoneDivider() }
                }
            }
        }
    }

    /// The first mail of the inbox in a card with the corners of the lists. With no mail there is nothing to swipe and the card is absent.
    @ViewBuilder private var sample: some View {
        if let row = inbox.rows(m).first {
            SwipeRow(id: SettingsPhoneSwipes.sampleAx, acts: inbox.swipes, unread: row.unread, stripStyle: .sample,
                     onCommit: { slot, _ in SettingsPhoneSwipes.tried(slot) }) {
                PhoneRow(row: row, account: PhoneAccounts.of(row.accountId, in: m))
            }
            .padding(.vertical, WhooshSpacing.s2 / 2)
            .clipShape(RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous))
            .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, PhoneMetrics.groupGap)
        }
    }

    private func slotLine(_ slot: SwipeSlot) -> some View {
        let now = inbox.swipes.action(slot)
        let id = "swipes." + slot.rawValue
        return SettingsPhoneChoiceLine(
            ax: "iphone-settings." + id, title: slot.title, value: now.title, icon: now.symbol,
            open: state.openChoice == slot.rawValue,
            options: SwipeAction.allCases.map { SettingsPhoneOption(id: $0.rawValue, title: $0.title, on: $0 == now, ax: "iphone-settings.\(id).\($0.rawValue)") },
            toggle: { state.toggleChoice(slot.rawValue) },
            pick: { o in if let a = SwipeAction(rawValue: o.id) { _ = SettingsPhoneSwipes.set(slot, a) } })
    }
}

/// The swipes' acts, once: the page, the probe and the clicks call these.
@MainActor
enum SettingsPhoneSwipes {
    static let sampleAx = "iphone-settings.swipes.sample"

    @discardableResult
    static func set(_ s: SwipeSlot, _ a: SwipeAction) -> Bool {
        InboxPhoneState.shared.swipes.set(s, a)
        SettingsPhoneState.shared.openChoice = ""
        return true
    }

    /// A swipe ran on the sample row (by finger, by its named accessibility action or by the socket): the page names the act that ran.
    static func tried(_ s: SwipeSlot) {
        SettingsPhoneState.shared.tried(InboxPhoneState.shared.swipes.action(s).done)
    }
}
