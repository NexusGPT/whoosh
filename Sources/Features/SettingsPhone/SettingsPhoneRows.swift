import SwiftUI

/// The rows of the pages (the home list's own row is SettingsPhoneRow in the kit). Each is one whole-row target; its ax id is its act's id.

/// A line: a title, a grey sub line, a grey value, an amber dot, an optional chevron. `tone` colours the title (a destructive line is red, a link blue).
struct SettingsPhoneLine: View {
    enum Tone { case normal, link, destructive }
    let ax: String
    let title: String
    var sub = ""
    var value = ""
    var chevron = false
    var dot = false
    var tone = Tone.normal
    /// The line sign at the start (a tile), and a value in the accent ("Show again" is drawn blue).
    var icon: String?
    var accentValue = false
    let action: () -> Void

    private var ink: AnyShapeStyle {
        switch tone {
        case .normal: return AnyShapeStyle(WhooshPalette.label)
        case .link: return AnyShapeStyle(WhooshPalette.accent)
        case .destructive: return AnyShapeStyle(SettingsHue.red)
        }
    }

    var body: some View {
        Button(action: { if PhoneLinePress.allowed() { action() } }) {
            HStack(spacing: SettingsPhoneMetrics.paneIconGap) {
                if let icon { PhonePaneIcon(symbol: icon) }
                VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                    Text(title).phoneText(PhoneType.groupRow).foregroundStyle(ink).lineLimit(1)
                    if !sub.isEmpty {
                        Text(sub).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true)
                    }
                }
                Spacer(minLength: WhooshSpacing.s8)
                if dot { Circle().fill(WhooshPalette.warning).frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot).accessibilityHidden(true) }
                if !value.isEmpty { if accentValue { Text(value).phoneText(PhoneType.groupCount).foregroundStyle(WhooshPalette.accent).lineLimit(1) } else { PhoneGroupCount(words: value) } }
                if chevron {
                    PhoneGroupChevron()
                }
            }
            .phoneGroupRow().contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .whooshAx(ax)
    }
}

/// A line with the system's own switch at its right edge (`Toggle`; the frame tints the root with the accent once, a part sets no tint): the phone has one switch and it is the system's. The id is the
/// switch's own; its act is the same one the socket's click of that id runs.
struct SettingsPhoneSwitchRow: View {
    let ax: String
    let title: String
    var sub = ""
    var icon: String?
    let on: Bool
    let action: () -> Void

    var body: some View {
        HStack(spacing: SettingsPhoneMetrics.paneIconGap) {
            if let icon { PhonePaneIcon(symbol: icon) }
            VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                Text(title).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1)
                if !sub.isEmpty { Text(sub).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true) }
            }
            Spacer(minLength: WhooshSpacing.s8)
            Toggle(title, isOn: Binding(get: { on }, set: { _ in action() })).labelsHidden().whooshAx(ax).onChange(of: on) { PhoneTouchRecord.acted() }
        }
        .phoneGroupRow()
    }
}

/// One option of an open choice: its name and a check on the one picked.
struct SettingsPhoneOption: Identifiable {
    let id: String
    let title: String
    let on: Bool
    let ax: String
}

/// A line that opens a choice in place: the title, the pick as its value, then (while open) the options under it, each a choice row.
/// One tap opens, a pick sets and closes. No page is pushed, so the phone's one stack is untouched.
struct SettingsPhoneChoiceLine: View {
    let ax: String
    let title: String
    let value: String
    var icon: String?
    let open: Bool
    let options: [SettingsPhoneOption]
    let toggle: () -> Void
    let pick: (SettingsPhoneOption) -> Void

    var body: some View {
        VStack(spacing: 0) {
            Button(action: { if PhoneLinePress.allowed() { toggle() } }) {
                HStack(spacing: SettingsPhoneMetrics.paneIconGap) {
                    if let icon { PhonePaneIcon(symbol: icon) }
                    Text(title).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    Spacer(minLength: WhooshSpacing.s8)
                    PhoneGroupCount(words: value)
                    PhoneGroupChevron()
                        .rotationEffect(.degrees(open ? 90 : 0))
                }
                .phoneGroupRow().contentShape(Rectangle())
            }
            .buttonStyle(SettingsRowPress())
            .accessibilityAddTraits(open ? .isSelected : [])
            .whooshAx(ax)
            if open {
                ForEach(options) { o in
                    SettingsPhoneDivider()
                    SettingsPhoneChoice(title: o.title, on: o.on, ax: o.ax) { pick(o) }
                }
            }
        }
    }
}
