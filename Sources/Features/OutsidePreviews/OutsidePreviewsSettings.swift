import SwiftUI

/// What the Settings bundle declares for the app's page in the iPhone's Settings (apps/ios/SettingsBundle/Settings.bundle/Root.plist and its Root.strings,
/// read from the running app's bundle). The system draws the page; this reads the same file, so the picture shows the rows the bundle really holds.
@MainActor
struct OutsidePreviewsBundle {
    struct Row: Hashable { let kind: String; let title: String; let value: String }
    let rows: [Row]
    let footer: String
    static var current: OutsidePreviewsBundle?

    static func read(_ bundle: Bundle = .main) -> OutsidePreviewsBundle {
        guard let url = bundle.url(forResource: "Root", withExtension: "plist", subdirectory: "Settings.bundle"),
              let root = NSDictionary(contentsOf: url), let specs = root["PreferenceSpecifiers"] as? [[String: Any]],
              let folder = Bundle(url: url.deletingLastPathComponent()) else { return OutsidePreviewsBundle(rows: [], footer: "") }
        func said(_ key: String) -> String { folder.localizedString(forKey: key, value: key, table: "Root") }
        var footer = ""
        var rows: [Row] = []
        for s in specs {
            let title = said(s["Title"] as? String ?? "")
            switch s["Type"] as? String ?? "" {
            case "PSGroupSpecifier": footer = said(s["FooterText"] as? String ?? ""); rows.append(Row(kind: "group", title: title, value: ""))
            case "PSToggleSwitchSpecifier": rows.append(Row(kind: "toggle", title: title, value: (s["DefaultValue"] as? Bool ?? false) ? "on" : "off"))
            default: rows.append(Row(kind: "value", title: title, value: s["DefaultValue"] as? String ?? ""))
            }
        }
        return OutsidePreviewsBundle(rows: rows, footer: footer)
    }
}

/// Drawing 73: the app's page in the iPhone's Settings, the part the bundle declares (the group, the toggle, the version and the footer). The rows above
/// it (Siri, Notifications, Camera...) are the system's own and are not drawn. Test-only page: no control of the app opens it.
struct OutsidePreviewsSettings: View {
    @State private var bundle = OutsidePreviewsBundle.read()
    private typealias M = OutsidePreviewsMetrics

    var body: some View {
        VStack(alignment: .leading, spacing: M.gap) {
            Button { AppModel.shared.overlay = nil } label: {
                HStack(spacing: M.gap / 2) { Image(systemName: "chevron.left"); Text(Words.text("Back")) }.foregroundStyle(WhooshPalette.accent)
            }.accessibilityIdentifier(OutsidePreviewsIds.settingsBack)
            ForEach(bundle.rows.filter { $0.kind == "group" }, id: \.self) { g in
                Text(g.title).font(.system(size: M.groupSize, weight: .semibold)).textCase(.uppercase).tracking(M.groupTracking).foregroundStyle(WhooshPalette.secondaryLabel).padding(.leading, M.page).padding(.top, M.page)
            }
            VStack(spacing: 0) {
                ForEach(bundle.rows.filter { $0.kind != "group" }, id: \.self) { r in
                    HStack {
                        Text(r.title).foregroundStyle(WhooshPalette.label)
                        Spacer()
                        // the system's own switch, drawn whole (its knob), at the bundle's default; the page only shows it (lead, 21 Nov: a grey pill
                        // without its knob was drawn)
                        if r.kind == "toggle" { Toggle(isOn: .constant(r.value == "on")) { EmptyView() }.labelsHidden().allowsHitTesting(false) }
                        else { Text(r.value).foregroundStyle(WhooshPalette.secondaryLabel) }
                    }.padding(.horizontal, M.page).frame(height: M.settingsRow)
                }
            }
            .background(WhooshPalette.background, in: RoundedRectangle(cornerRadius: M.settingsCorner, style: .continuous))
            Text(bundle.footer).font(.system(size: M.noteSize)).foregroundStyle(WhooshPalette.secondaryLabel).padding(.horizontal, M.page)
            Spacer(minLength: 0)
        }
        .padding(M.page)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(WhooshPalette.panel)
        .onAppear { OutsidePreviewsBundle.current = bundle }
        .onDisappear { OutsidePreviewsBundle.current = nil }
    }
}
