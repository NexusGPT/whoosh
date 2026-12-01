import SwiftUI

/// Screen 51: the notes. Two lists under one title: the reminders that are due, and every note. A line is the note's words, then when it was written,
/// then its mail (subject and sender); a tap opens that mail over this screen, so Back lands here again. The way out and the field (find a note) are
/// the frame's keys (PeoplePhoneKeys). A note is written from its mail (More, then Note), so this screen only reads and opens.
struct NotesListPhone: View {
    private let m = AppModel.shared
    @Bindable private var state = NotesPhoneState.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let _ = m.mailRevision
        let due = PhoneNotesReader.reminders(m)
        let all = PhoneNotesReader.notes(m)
        let tab = state.tab(dueCount: due.count)
        let rows = PhoneNotesReader.filtered(tab == .due ? due : all, query: state.query)
        ZStack(alignment: .top) {
            PhoneGround.list.ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    PeopleTitle(text: PeoplePhoneWords.notes)
                    tabs(tab, dueCount: due.count)
                    if rows.isEmpty { empty(tab) } else { list(rows) }
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
            }
            .scrollIndicators(.hidden)
            .phoneTopBandScroll(PeopleIds.notes)   // E2.9: the band's edge follows this list's top (PhoneTopScrollWriter)
        }
        .safeAreaInset(edge: .top, spacing: 0) { PhoneTopLine(surface: PeopleIds.notes).phoneTopBand(ground: PhoneGround.list, scroll: PeopleIds.notes) }   // E1.3: the rows pass under its ground
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.finding)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: rows.map(\.id))
        .phoneBarHidden()
        .accessibilityIdentifier(PeopleIds.notes)
    }

    /// The board's two tabs (`.tabs`): words, the chosen one darker and semibold with a 2 pt line under it, the due count small beside "Reminders due".
    private func tabs(_ on: NotesTab, dueCount: Int) -> some View {
        HStack(spacing: WhooshSpacing.s16) {
            tab(.due, on: on, title: PeoplePhoneWords.remindersDue, count: dueCount)
            tab(.all, on: on, title: PeoplePhoneWords.allNotes, count: nil)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, PhoneMetrics.gutter)
        // `.tabs` (index.html:37) is 40 tall and the list's `border-top` (index.html:39) runs under it across the full width; the chosen tab's 2 pt mark sits on that line
        .overlay(alignment: .bottom) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) }
    }

    private func tab(_ t: NotesTab, on: NotesTab, title: String, count: Int?) -> some View {
        let chosen = t == on
        return Button { state.pick(t) } label: {
            HStack(alignment: .top, spacing: WhooshSpacing.s2) {
                Text(title).phoneText(PhoneType.subhead, emphasized: chosen)
                    .foregroundStyle(chosen ? AnyShapeStyle(WhooshPalette.label) : AnyShapeStyle(WhooshPalette.secondaryLabel))
                if let count, count > 0 { Text("\(count)").phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).contentTransition(.numericText()) }
            }
            .frame(minHeight: PhoneMetrics.segmentHeight + WhooshSpacing.s8)
            .overlay(alignment: .bottom) { if chosen { Capsule().fill(WhooshPalette.label).frame(height: WhooshSpacing.s2).offset(y: WhooshSpacing.s2 / 2) } }
            .phoneHitLeast(.vertical, drawn: PhoneMetrics.segmentHeight + WhooshSpacing.s8)
        }
        .buttonStyle(PressStyle())
        .accessibilityAddTraits(chosen ? [.isButton, .isSelected] : .isButton)
        .whooshAx(PeopleIds.tab(t))
    }

    private func list(_ rows: [PhoneNoteRow]) -> some View {
        LazyVStack(spacing: 0) {
            ForEach(Array(rows.enumerated()), id: \.element.id) { i, n in
                Button { guard PhoneLinePress.allowed() else { return }; _ = PhoneMailDoor.open(n.messageId, in: m) } label: { row(n) }
                    .buttonStyle(PhoneRowPress())
                    .whooshAx(PeopleIds.note(i))
                    .overlay(alignment: .bottom) {
                        // `.nrow{border-bottom:1px solid var(--line)}` (index.html:256): the line runs the full width
                        Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2)
                    }
            }
        }
    }

    /// A note: the square (a bell on amber when its reminder is due), the words, then "time · subject · sender" under them.
    private func row(_ n: PhoneNoteRow) -> some View {
        HStack(alignment: .top, spacing: WhooshSpacing.s12) {
            ZStack {
                if n.due { RoundedRectangle(cornerRadius: PeoplePhoneMetrics.noteIconRadius, style: .continuous).fill(WhooshPalette.warning).opacity(PeoplePhoneMetrics.dueFill) }
                else { RoundedRectangle(cornerRadius: PeoplePhoneMetrics.noteIconRadius, style: .continuous).fill(PhoneGround.trackFill) }
                Image(systemName: n.due ? "bell.fill" : "note.text").font(.system(size: PeoplePhoneMetrics.noteIconGlyph * 0.8))
                    .foregroundStyle(n.due ? AnyShapeStyle(WhooshPalette.warning) : AnyShapeStyle(WhooshPalette.secondaryLabel))
            }
            .frame(width: PeoplePhoneMetrics.noteIcon, height: PeoplePhoneMetrics.noteIcon).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                Text(n.text).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.label).lineLimit(3).multilineTextAlignment(.leading)
                // `.nrow time` is semibold (red when late), then the mail: the time is its own run
                HStack(spacing: 0) {
                    if n.writtenAtMs > 0 { Text(PhoneTime.words(n.writtenAtMs) + " \u{00B7} ").phoneText(PhoneType.footnote, emphasized: true) }
                    Text(mail(n)).phoneText(PhoneType.footnote)
                }
                .foregroundStyle(WhooshPalette.sidebarSecondaryLabel).lineLimit(1)
            }
            .frame(maxWidth: .infinity, alignment: .leading)   // the text runs to the row's drawn right limit (`.nrow div{flex:1}`, index.html:257), no spacer in front of it
        }
        .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s12)
        .frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }

    private func mail(_ n: PhoneNoteRow) -> String { n.sender.isEmpty ? n.subject : n.subject + " \u{00B7} " + n.sender }

    @ViewBuilder private func empty(_ tab: NotesTab) -> some View {
        if !state.query.trimmingCharacters(in: .whitespaces).isEmpty {
            PhoneEmpty(symbol: "magnifyingglass", title: PeoplePhoneWords.noMatch, line: "")
        } else if tab == .due {
            PhoneEmpty(symbol: "bell", title: PeoplePhoneWords.noReminders, line: PeoplePhoneWords.noReminderLine)
        } else {
            PhoneEmpty(symbol: "note.text", title: PeoplePhoneWords.noNotes, line: PeoplePhoneWords.noNotesLine)
        }
    }
}
