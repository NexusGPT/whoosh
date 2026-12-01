import SwiftUI

/// Screen 29: the labels (a tick on the mail's own), the field that narrows them, and "Create" for a name no label has.
struct ThreadLabelSheet: View {
    @Bindable var state: ThreadPhoneState
    /// The list's own height (its rows in their card): the sheet is the title, the list and the field, no taller (the part's one rule).
    @State private var listHeight: CGFloat = 0
    private let m = AppModel.shared

    /// The sheet's parts around the list: the title (its line, 16 above, 8 under), the field (50) with 12 above and under, 16 at the foot.
    static var chrome: CGFloat {
        ThreadMetrics.sheetTitle.lineHeight + WhooshSpacing.s16 + WhooshSpacing.s8 + ThreadMetrics.fieldHeight + WhooshSpacing.s12 * 2 + WhooshSpacing.s16
    }

    /// The parents of a nested label as the Mac's menu writes them while searching (`breadcrumb`, " › "); nil at depth 1.
    static func breadcrumb(_ l: MailLabel) -> String? {
        let parts = l.path.components(separatedBy: " > ").dropLast()
        return parts.isEmpty ? nil : parts.joined(separator: " › ")
    }

    var body: some View {
        let own = Set(state.row(m)?.labelNames ?? [])
        let choices = state.labelChoices(m)
        let typed = state.labelQuery.trimmingCharacters(in: .whitespaces)
        VStack(alignment: .leading, spacing: 0) {
            ThreadSheetTitle(words: ThreadPhoneWords.labels)
            ScrollView {
                // Frame 29 `gl([gr(…)])`: the labels in one card (`.gl{margin:0 16px 14px;border-radius:14px;background:var(--card)}`),
                // each a group row with its glyph in a tile and the tick at the right; the field under it (`.inp`).
                VStack(spacing: 0) {
                    if choices.isEmpty && typed.isEmpty {
                        Text(ThreadPhoneWords.noLabels).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                            .padding(ThreadMetrics.sheetSide).accessibilityIdentifier("iphone-thread.label.empty")
                    }
                    ForEach(Array(choices.enumerated()), id: \.element.id) { i, l in
                        // The Mac's label menu (Components/LabelPickerModel.swift:39-58, PickerViews.swift:167, 208): the tree in its own order,
                        // each label's NAME indented by its depth, the labels the mail carries ticked in place; while searching, the parents as a
                        // breadcrumb "Work › Clients" under the name. It was the whole path "Work > Clients" on one line.
                        ThreadGroupRow(symbol: "tag", word: l.name, tick: own.contains(l.name) || own.contains(l.path), first: i == 0,
                                       id: "iphone-thread.label.row.\(i)",
                                       sub: typed.isEmpty ? nil : Self.breadcrumb(l), indent: typed.isEmpty ? CGFloat(max(0, Int(l.depth) - 1)) * ThreadMetrics.labelIndent : 0) {
                            _ = state.applyLabel(l.name, create: false, m)
                        }
                    }
                    if !typed.isEmpty && !choices.contains(where: { $0.name.caseInsensitiveCompare(typed) == .orderedSame }) {
                        ThreadGroupRow(symbol: "plus", word: ThreadPhoneWords.create(typed), tick: nil, first: choices.isEmpty,
                                       id: "iphone-thread.label.create") { _ = state.applyLabel(typed, create: true, m) }
                    }
                }
                .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: ThreadMetrics.groupRadius, style: .continuous))
                .padding(.horizontal, ThreadMetrics.groupSide)
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { listHeight = $0 }
            }
            .scrollIndicatorsFlash(onAppear: true)   // int19: a row cut at the list's edge reads as more labels below, never as a clipped row
            HStack(spacing: WhooshSpacing.s8) {
                Image(systemName: "magnifyingglass").foregroundStyle(WhooshPalette.tertiaryLabel)
                TextField(ThreadPhoneWords.labels, text: $state.labelQuery).phoneText(PhoneType.body)
                    .threadPlainEntry()
                    .accessibilityIdentifier("iphone-thread.label.field")
            }
            // `.inp{height:50px;border-radius:14px;background:var(--chip);padding:0 14px;gap:8px;font-size:17px;margin:0 22px 10px}`
            .padding(.horizontal, WhooshSpacing.s14).frame(height: ThreadMetrics.fieldHeight)
            .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: ThreadMetrics.groupRadius, style: .continuous))
            .padding(.horizontal, ThreadMetrics.sheetSide).padding(.vertical, WhooshSpacing.s12)
        }
        // as tall as the title, the list and the field (a long list is capped by the system at its large height and scrolls)
        .presentationDetents(listHeight > 0 ? [.height(listHeight + Self.chrome)] : [.medium])
        .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-thread.label")
    }
}

/// Screen 30: the phone's ONE Snooze sheet, the swipes part's `SnoozeSheetPhone` (the Mac's choices from TimeInWords, the drawing's "This
/// weekend", 24-hour times; lead's ruling O4, 19 Nov). A pick snoozes the open mail and goes back to the list; the doors keep this screen's ids.
struct ThreadSnoozeSheet: View {
    @Bindable var state: ThreadPhoneState
    private let m = AppModel.shared

    var body: some View { SnoozeSheetPhone(ids: ThreadSnooze.ids, onPick: { _ = state.snooze($0, m) }) }
}

/// The open mail's ids on the one sheet: its root, its lines ("iphone-thread.snooze.<line>"), Pick a date and the picker's Snooze.
enum ThreadSnooze {
    static let ids = SnoozeSheetIds(root: "iphone-thread.snooze", prefix: "iphone-thread.snooze.", later: "later",
                                    pick: "iphone-thread.snooze.pick", confirm: "iphone-thread.snooze.confirm")
    /// The lines' door names after the prefix, in the sheet's order: "later" is the sheet's "later-today".
    static let lines = ["later", "tomorrow", "weekend", "next-week"]

    static func door(_ c: SnoozeChoice) -> String { c.id == "later-today" ? "later" : c.id }

    /// The line a door names, as the sheet offers it now (nil: not offered now, e.g. Later today late in the day).
    static func choice(_ door: String) -> SnoozeChoice? { SnoozeChoice.all(now: Date()).first { Self.door($0) == door } }
}

extension View {
    /// A field for a name: no capital forced, no correction (iOS); the Mac test copy has neither switch.
    func threadPlainEntry() -> some View {
        #if os(iOS)
        return self.textInputAutocapitalization(.never).autocorrectionDisabled()
        #else
        return self.autocorrectionDisabled()
        #endif
    }
}

/// `.gr` in a `.gl` card (frame 29): the glyph in a tile (`.gi`, 29 pt, radius 8, the chip ground), the words 16.5 (`.gr`), the tick at the right
/// (`.tick`, 22 pt: the accent with a check when on, a ring when off), a hairline between rows inside the card (`.gr+.gr`).
struct ThreadGroupRow: View {
    let symbol: String
    let word: String
    let tick: Bool?
    let first: Bool
    let id: String
    /// `.gt small`: a second line, 13 pt in the third ink (the Files page: where the file is).
    var sub: String? = nil
    /// Room before the tile: a nested label's depth, as the Mac's menu indents it.
    var indent: CGFloat = 0
    let act: () -> Void

    var body: some View {
        Button(action: { if PhoneLinePress.allowed() { act() } }) {
            HStack(spacing: WhooshSpacing.s12) {
                Image(systemName: symbol).font(.system(size: ThreadMetrics.tileGlyph, weight: PhoneMetrics.groupSignWeight)).foregroundStyle(WhooshPalette.secondaryLabel)
                    .frame(width: ThreadMetrics.tile, height: ThreadMetrics.tile)
                    .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: ThreadMetrics.tileRadius, style: .continuous))
                VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                    Text(word).whooshText(ThreadMetrics.groupWord).foregroundStyle(WhooshPalette.label).lineLimit(1).truncationMode(.middle)
                    if let sub { Text(sub).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1) }
                }
                Spacer(minLength: WhooshSpacing.s8)
                if let tick {
                    Image(systemName: tick ? "checkmark.circle.fill" : "circle").font(.system(size: ThreadMetrics.tick))
                        .foregroundStyle(tick ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.tertiaryLabel))
                }
            }
            .padding(.leading, WhooshSpacing.s14 + indent).padding(.trailing, WhooshSpacing.s12).padding(.vertical, WhooshSpacing.s10)
            .frame(maxWidth: .infinity, minHeight: ThreadMetrics.groupRowMin, alignment: .leading).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .overlay(alignment: .top) { if !first { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) } }
        .accessibilityIdentifier(id)
    }
}
