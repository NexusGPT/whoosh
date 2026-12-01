import SwiftUI

/// General (screen 65): Language and Appearance (each opens its page; the language list holds the 14 languages), Show account emblems, Undo send,
/// then Quick start with "Show again" and the door to the iPhone's own Settings. Every value is `GeneralStore`'s, the record the Mac reads.
struct SettingsPhoneGeneralPage: View {
    private let m = AppModel.shared
    private let state = SettingsPhoneState.shared
    @State private var store = GeneralStore.shared
    @State private var quick = SettingsPhoneQuickStart.shared

    var body: some View {
        SettingsPhoneFrame(title: SettingsPhoneWords.general, titleAx: "iphone-settings.general.title", onBack: { _ = state.back() }) {
            SettingsPhoneCard {
                SettingsPhoneRow(symbol: SettingsPhonePage.language.symbol, title: SettingsPhoneWords.language,
                                 ax: "iphone-settings.row.language", value: SettingsPhoneLanguagePage.choices.first { $0.code == store.language }?.name ?? SettingsPhoneWords.system) { state.open(.language) }
                SettingsPhoneDivider()
                SettingsPhoneRow(symbol: SettingsPhonePage.appearance.symbol, title: SettingsPhoneWords.appearance,
                                 ax: "iphone-settings.row.appearance", value: SettingsPhoneWords.theme(store.appearance.rawValue)) { state.open(.appearance) }
                SettingsPhoneDivider()
                SettingsPhoneSwitchRow(ax: "iphone-settings.general.emblems", title: SettingsPhoneWords.showEmblems, icon: "person.crop.square", on: store.showEmblems) { _ = store.setShowEmblems(!store.showEmblems) }
                SettingsPhoneDivider()
                SettingsPhoneChoiceLine(
                    ax: "iphone-settings.general.undo", title: SettingsPhoneWords.undoSend, value: SettingsPhoneWords.seconds(store.undoSeconds), icon: "clock",
                    open: state.openChoice == "undo",
                    options: GeneralStore.undoChoices.map { SettingsPhoneOption(id: "\($0)", title: SettingsPhoneWords.seconds($0), on: $0 == store.undoSeconds, ax: "iphone-settings.general.undo.\($0)") },
                    toggle: { state.toggleChoice("undo") },
                    pick: { o in if let n = Int(o.id) { _ = store.setUndoSeconds(n); state.openChoice = "" } })
            }
            if let why = store.errors[.appearance] { SettingsPhoneNote(text: why).accessibilityIdentifier("iphone-settings.general.error") }
            SettingsPhoneCard {
                SettingsPhoneLine(ax: SettingsPhoneQuickStart.ax, title: SettingsPhoneWords.quickStart, value: SettingsPhoneWords.showAgain, icon: "sparkle", accentValue: true) { _ = quick.showAgain(m) }
                SettingsPhoneDivider()
                SettingsPhoneOutsideRow()
            }
        }
    }
}

/// About: the app's name and its version, as the bundle states them. A reading page: it holds no control.
struct SettingsPhoneAboutPage: View {
    private let state = SettingsPhoneState.shared

    var body: some View {
        SettingsPhoneFrame(title: SettingsPhoneWords.about, titleAx: "iphone-settings.about.title", onBack: { _ = state.back() }) {
            SettingsPhoneCard {
                VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                    Text(SettingsPhoneAbout.name).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label)
                    Text(SettingsPhoneAbout.versionWords).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                }
                .phoneGroupRow()
                .accessibilityElement(children: .combine).accessibilityIdentifier("iphone-settings.about.version")
            }
        }
    }
}

/// The bundle's own name and version: nothing typed.
@MainActor
enum SettingsPhoneAbout {
    static var name: String { (Bundle.main.object(forInfoDictionaryKey: "CFBundleDisplayName") as? String) ?? (Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String) ?? "" }
    static var version: String {
        let v = (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? ""
        let b = (Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String) ?? ""
        return b.isEmpty ? v : "\(v) (\(b))"
    }
    static var versionWords: String { SettingsPhoneWords.version(version) }
}
