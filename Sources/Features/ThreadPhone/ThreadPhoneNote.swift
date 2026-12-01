import SwiftUI

/// Screen 32: the thread's private note (J8.4), from More › Note. One text box (`.ta`), Save as the sheet's one filled button. The note is the
/// core's (`notes(target:)`, `addNote`, `editNote`), so the Mac shows the same text.
struct ThreadNoteSheet: View {
    @Bindable var state: ThreadPhoneState
    private let m = AppModel.shared

    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s12) {
            // Frame 32 draws no cross: the sheet's grabber closes it (the door iphone-thread.note.close stays for the socket, an undrawn door).
            ThreadSheetTitle(words: ThreadPhoneWords.note).padding(.horizontal, -ThreadMetrics.sheetSide)
            TextEditor(text: $state.noteDraft)
                .whooshText(PhoneType.callout).foregroundStyle(WhooshPalette.label)
                .scrollContentBackground(.hidden)
                .padding(WhooshSpacing.s10)
                .frame(height: ThreadMetrics.noteHeight)   // kit.css `.ta{…min-height:92px}`: about three lines; longer words scroll inside
                .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius, style: .continuous))
                .overlay(alignment: .topLeading) {
                    if state.noteDraft.isEmpty {
                        Text(ThreadPhoneWords.notePlaceholder).whooshText(PhoneType.callout).foregroundStyle(WhooshPalette.tertiaryLabel)
                            .padding(.horizontal, WhooshSpacing.s14).padding(.vertical, WhooshSpacing.s16).allowsHitTesting(false)
                    }
                }
                .accessibilityIdentifier("iphone-thread.note.field")
            ThreadFilledButton(words: ThreadPhoneWords.save, id: "iphone-thread.note.save") { _ = state.saveNote(m) }
        }
        .padding(.horizontal, ThreadMetrics.sheetSide).padding(.top, WhooshSpacing.s8)
        .threadSheetFit()
        .presentationDragIndicator(.visible)
        .accessibilityIdentifier("iphone-thread.note")
    }
}

/// Screen 31: "Why here?": where the mail is, then each step that put it there (number, what happened, the conditions and the device),
/// then "Open the label". With nothing from the core: one line that says so.
struct ThreadWhySheet: View {
    let state: ThreadPhoneState
    private let m = AppModel.shared

    /// The catalogue's sentence ("This mail is in %@." then the steps), the place drawn in the ink's semibold, the rest grey.
    static func placeLine(_ place: String, steps: Int) -> Text {
        let full = ThreadPhoneWords.inLabel(place)
        let parts = full.components(separatedBy: place)
        let rest = " " + ThreadPhoneWords.steps(steps)
        guard parts.count == 2, !place.isEmpty else { return Text(full + rest).foregroundStyle(WhooshPalette.secondaryLabel) }
        return Text(parts[0]).foregroundStyle(WhooshPalette.secondaryLabel) + Text(place).fontWeight(.semibold).foregroundStyle(WhooshPalette.label)
            + Text(parts[1] + rest).foregroundStyle(WhooshPalette.secondaryLabel)
    }

    var body: some View {
        let why = ThreadWhy.read(m)
        // The title stands outside the inset content, as the Labels sheet's does (ThreadPhoneSheets.swift:12-13). Runs 2 and 4 read it 29.1 pt in
        // against Labels at 22, the title pulled out of the inset by a negative padding (why it landed 7 pt in is not proven by reading).
        VStack(alignment: .leading, spacing: 0) {
            ThreadSheetTitle(words: ThreadPhoneWords.whyHere)
            VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                if let why {
                    // Frame 31: `This mail is in <b style="color:var(--ink)">Suppliers</b>.` The place in the ink's semibold inside the grey line.
                    Self.placeLine(why.place, steps: why.steps.count).phoneText(PhoneType.footnote)
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(Array(why.steps.enumerated()), id: \.offset) { i, s in step(i, s) }
                    }
                    .padding(.horizontal, WhooshSpacing.s14).padding(.vertical, WhooshSpacing.s6)
                    .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius + WhooshSpacing.s2, style: .continuous))
                    // `.whyc{margin:4px 18px 12px}`: the card 18 from the sheet's sides (the words keep 22), 12 above the buttons
                    // (pair 046: built 21.5 and 7.5, drawn 18 and 12)
                    .padding(.horizontal, ThreadMetrics.whyCardSide - ThreadMetrics.sheetSide).padding(.bottom, ThreadMetrics.whyCardBelow)
                    .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-thread.why.steps")
                    if let row = state.row(m), ThreadWhy.label(row, m) != nil {
                        ThreadFilledButton(words: ThreadPhoneWords.openLabel, id: "iphone-thread.why.open-label", quiet: true) { _ = state.openLabelPage(m) }
                    }
                    // Frame 31 "Wrong? Move it": the label sheet for this mail, where a tap moves it (the move the mail already has).
                    // `btn("Wrong? Move it", "t")`: `.btn.t{background:transparent;color:var(--accent);height:40px}`, the words alone in the accent
                    ThreadFilledButton(words: ThreadPhoneWords.wrongMoveIt, id: "iphone-thread.why.move", plain: true) { state.sheet = .label }
                } else {
                    Text(Words.text("Whoosh has no record of why this mail is here.")).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                        .accessibilityIdentifier("iphone-thread.why.none")
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)     // O6: a narrower content was centred, its title 49 pt in
            .padding(.horizontal, ThreadMetrics.sheetSide)
        }
        .threadSheetFit()     // as tall as its content (8a6dd2fe4), the part's one rule
        .accessibilityIdentifier("iphone-thread.why.sheet")
    }

    private func step(_ i: Int, _ s: ThreadWhy.Step) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s12) {
            Text(verbatim: String(i + 1)).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.background)
                .frame(width: ThreadMetrics.stepDisc, height: ThreadMetrics.stepDisc).background(WhooshPalette.label, in: Circle())
            VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                Text(s.title).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label)
                if !s.detail.isEmpty { Text(s.detail).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel) }
            }
            Spacer(minLength: 0)
        }
        .padding(.vertical, WhooshSpacing.s10)
        // `.whyc div+div{box-shadow:inset 0 1px 0 var(--line)}`: a hairline between the steps, across the card's text width
        .overlay(alignment: .top) { if i > 0 { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) } }
        .accessibilityElement(children: .combine).accessibilityIdentifier("iphone-thread.why.step.\(i)")
    }
}

/// `.btn`: a sheet's one filled button (`quiet`: the `.btn.q` chip-filled one).
struct ThreadFilledButton: View {
    let words: String
    let id: String
    var quiet = false
    /// `.btn.t`: no ground, the words in the accent, 40 pt tall (the board's text button under a quiet one).
    var plain = false
    /// A destructive act's confirming key: the danger hue, as the Mac's destructive keys (Settings' Remove account, SettingsMetrics.swift:82).
    var destructive = false
    let act: () -> Void

    var body: some View {
        Button(action: act) {
            Text(words).phoneText(PhoneType.body, emphasized: true)
                .foregroundStyle(quiet || plain ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.onAccent))
                .frame(maxWidth: .infinity, minHeight: plain ? ThreadMetrics.textButton : PhoneMetrics.groupRow)
                .background(plain ? AnyShapeStyle(Color.clear) : quiet ? AnyShapeStyle(PhoneGround.trackFill)
                                : destructive ? AnyShapeStyle(WhooshSystemHue.danger) : AnyShapeStyle(WhooshPalette.selection),
                            in: RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius + WhooshSpacing.s2, style: .continuous))
                .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).accessibilityIdentifier(id)
    }
}

/// Block sender's confirm: the address, what will happen, then Block and Cancel. Nothing is written before Block.
struct ThreadBlockSheet: View {
    let state: ThreadPhoneState
    private let m = AppModel.shared

    var body: some View {
        let address = state.thread(m)?.open.address ?? ""
        VStack(alignment: .leading, spacing: WhooshSpacing.s12) {
            // The address stays on one line where the width allows: the title at its size, else ONE step smaller, both on one line; only then
            // the wrap, with a zero-width break before the "@" so an address breaks there and never inside a word (merge 20's picture; the
            // 8359395b7 pair 041: "Block orders@linea-supply- / example.com?").
            ViewThatFits(in: .horizontal) {
                ThreadSheetTitle(words: ThreadPhoneWords.blockTitle(address), oneLine: true)
                ThreadSheetTitle(words: ThreadPhoneWords.blockTitle(address), style: ThreadMetrics.sheetTitleSmaller, oneLine: true)
                ThreadSheetTitle(words: ThreadPhoneWords.blockTitle(address.replacingOccurrences(of: "@", with: "\u{200B}@")))
            }
            .padding(.horizontal, -ThreadMetrics.sheetSide)
            .accessibilityIdentifier("iphone-thread.block.title")
            Text(ThreadPhoneWords.blockLine).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                .fixedSize(horizontal: false, vertical: true)
            ThreadFilledButton(words: ThreadPhoneWords.block, id: "iphone-thread.block.confirm", destructive: true) { _ = state.block(m) }
            ThreadFilledButton(words: ThreadPhoneWords.cancel, id: "iphone-thread.block.cancel", quiet: true) { state.sheet = nil }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, ThreadMetrics.sheetSide).padding(.top, WhooshSpacing.s8)
        .threadSheetFit()
        .accessibilityIdentifier("iphone-thread.block")
    }
}
