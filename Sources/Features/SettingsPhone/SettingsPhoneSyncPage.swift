import SwiftUI

/// Devices (screen 63): this iPhone and, only when the pairing state names one, the Mac it is paired with, each with its state in words; Sync now; the sync notes. A device name is the pairing state's own, never typed. With no Mac paired the page says
/// so in the catalogue's words and the phone stands alone: nothing here asks for a Mac.
struct SettingsPhoneSyncPage: View {
    private let m = AppModel.shared
    private let state = SettingsPhoneState.shared

    var body: some View {
        SettingsPhoneFrame(title: SettingsPhoneWords.devices, titleAx: "iphone-settings.sync.title", onBack: { _ = state.back() }) {
            TimelineView(.periodic(from: .now, by: SettingsPhoneMetrics.tick)) { _ in
                let _ = state.retries
                devices(SettingsPhoneSync.read(m))
            }
            // one flowing paragraph, not two forced lines
            SettingsPhoneNote(text: SettingsPhoneWords.syncLine + " " + SettingsPhoneWords.syncOwn)
        }
    }

    private func devices(_ r: SyncReading) -> some View {
        SettingsPhoneCard {
            line(id: "this", symbol: "iphone", title: SettingsPhoneWords.thisIphone, sub: SettingsPhoneSync.line(r), warn: r.phase == .failing)
            if r.phase != .unpaired {
                SettingsPhoneDivider()
                line(id: "mac", symbol: "laptopcomputer", title: r.device, sub: SettingsPhoneSync.detail(r), warn: r.phase == .failing)
                SettingsPhoneDivider()
                SettingsPhoneLine(ax: "iphone-settings.sync.now", title: SettingsPhoneWords.syncNow, tone: .link) { state.syncNow(m) }
                    .padding(.top, SettingsPhoneMetrics.syncNowLift)
            }
        }
    }

    /// A device: its sign tile, its name, and its state in words (the in-sync one with the green dot of a device that is up, the warning's amber when it fails).
    private func line(id: String, symbol: String, title: String, sub: String, warn: Bool) -> some View {
        HStack(spacing: SettingsPhoneMetrics.paneIconGap) {
            PhonePaneIcon(symbol: symbol)
            SettingsPhoneTwoLine(name: title) {
                if !sub.isEmpty { SettingsPhoneStateLine(text: sub, warn: warn, up: !warn && id == "mac", style: .footnote) }
            }
            Spacer(minLength: 0)
        }
        .padding(.leading, PhoneMetrics.groupRowLead).padding(.trailing, PhoneMetrics.groupRowTrail)
        .settingsTwoLineRow()
        .accessibilityElement(children: .combine).accessibilityIdentifier("iphone-settings.sync.device." + id)
    }
}
