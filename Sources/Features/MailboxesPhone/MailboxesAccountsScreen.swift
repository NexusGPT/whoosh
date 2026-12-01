import SwiftUI

/// Screen 17, "Several accounts at once" (drawing: title "Accounts", "3 of 30 shown", a tick on each account, the note, "Show selected"). The same
/// surface in place (`iphone-mailboxes`), never a pushed page: Mailboxes is the root of the phone's one stack. Ticking writes `InboxPhoneState.picked`;
/// "Show selected" opens the inbox over those accounts (the inbox reads them), and Back from the inbox lands on screen 16.
struct MailboxesAccounts: View {
    private let m = AppModel.shared
    private let st = MailboxesPhoneState.shared

    var body: some View {
        let lines = MailboxesModel.accountLines(m, picked: st.picked)
        let ticked = st.picked.count
        ZStack(alignment: .bottom) {
            // The key is always reachable. When the title, the list, the note and the key fit above the foot, it stands under the note as drawn (frame 17);
            // when they do not (a long list), the list scrolls and the key is pinned just above the foot's field, over the screen's ground, the note at the
            // end of the list. One key is drawn either way (ViewThatFits draws only the layout that fits).
            ViewThatFits(in: .vertical) {
                VStack(alignment: .leading, spacing: 0) {
                    head(lines, ticked)
                    card(lines, allOn: ticked == 0)
                    note
                    if ticked > 0 { showSelected.padding(.top, WhooshSpacing.s16) }
                    Spacer(minLength: 0)
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
                ScrollView {
                    VStack(alignment: .leading, spacing: 0) {
                        head(lines, ticked)
                        card(lines, allOn: ticked == 0)
                        note
                    }
                    .padding(.bottom, PhoneMetrics.listBottomRoom)
                }
                .scrollIndicators(.hidden)
                .overlay(alignment: .bottom) {
                    if ticked > 0 {
                        showSelected.padding(.top, WhooshSpacing.s8).padding(.bottom, PhoneMetrics.listBottomRoom).background(PhoneGround.grouped).transition(.opacity)
                    }
                }
            }
            MailboxesTopLink(word: "Done", ax: "iphone-mailboxes.done") { st.leave() }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topTrailing)
        }
    }

    /// The frame's title line: the count on the title's baseline (drawing `.ttl`: "Accounts  3 of 30 shown").
    private func head(_ lines: [MailboxesAccountLine], _ ticked: Int) -> some View {
        PhoneTitleLine(title: Words.text("Accounts"), line: (MailboxesScope.shown(ticked == 0 ? lines.count : ticked, of: lines.count), "iphone-mailboxes.shown"))
            .whooshAx("iphone-mailboxes.head").mailboxesTitleTop()       // the card follows the title line at once (drawing `.ttl` then `.gl`: no gap of its own, the title line's own bottom)
    }

    private var note: some View {
        Text(Words.text("Tick the accounts to show together. Their mail, their tabs and their search follow."))
            .phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
            .padding(.horizontal, MailboxesLook.captionSide).padding(.bottom, MailboxesLook.noteBottom).whooshAx("iphone-mailboxes.note")
    }

    private func card(_ lines: [MailboxesAccountLine], allOn: Bool) -> some View {
        VStack(spacing: 0) {
            line(tick: allOn, ax: "iphone-mailboxes.accounts.all", label: Words.text("All accounts")) {
                MailboxesTile(symbol: "tray")
            } sub: { EmptyView() } act: { st.allAccounts() }
            ForEach(lines) { l in
                line(tick: l.on, ax: "iphone-mailboxes.account.\(l.id).tick", label: l.account.name) {
                    PhoneAccountMark(account: l.account)      // the frame's account mark (PhoneMarks.swift)
                } sub: {
                    HStack(spacing: 0) {
                        if l.account.needsAttention {
                            Circle().fill(WhooshPalette.warning).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot).padding(.trailing, WhooshSpacing.s6)
                        }
                        // The address is drawn whole (the drawing: "assem@chammah-example.com · 5 unread" on one line); only when the line truly has no room it is cut, at its
                        // END (the mock-up's `.gt small{text-overflow:ellipsis}`, kit.css), and the count after it is never cut. One space before the dot: the tail holds it.
                        Text(l.head).lineLimit(1).truncationMode(.tail)
                        if !l.tail.isEmpty { Text(l.tail).lineLimit(1).fixedSize(horizontal: true, vertical: false).layoutPriority(1) }
                    }
                } act: { st.toggleAccount(l.id) }
                // kit.css `.gr+.gr{box-shadow:inset 0 1px 0}`: inset, no height of its own: an overlay on the row, the card's full width
                .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }
            }
        }
        .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous))
        .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, PhoneMetrics.groupGap)
    }

    /// One line (drawing `.gr` with `.tick`): the mark, the name over its second line, the tick at the right. The whole line is the control.
    // lead, 21 Nov: MailboxesPress stores its label closure, so the two view builders escape with it.
    private func line<Mark: View, Sub: View>(tick: Bool, ax: String, label: String, @ViewBuilder mark: @escaping () -> Mark,
                                              @ViewBuilder sub: @escaping () -> Sub, act: @escaping () -> Void) -> some View {
        MailboxesPress(act: act) {
            HStack(spacing: PhoneMetrics.groupRowGap) {
                mark()
                VStack(alignment: .leading, spacing: 0) {
                    Text(label).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1).whooshAx(ax + ".name")
                    // `.gt small{font-size:13px}` on the board's 1.3 line (the frame's rowLineHeight), not the phone scale's 18 footnote line
                    sub().phoneText(MailboxesLook.subText).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).whooshAx(ax + ".sub")
                }
                Spacer(minLength: WhooshSpacing.s4)
                MailboxesTick(on: tick)
            }
            .whooshAx(ax + ".inner")
            .padding(.leading, PhoneMetrics.groupRowLead).padding(.trailing, PhoneMetrics.groupRowTrail).padding(.vertical, PhoneMetrics.groupRowPadV)
            .frame(minHeight: PhoneMetrics.groupRowMin).contentShape(Rectangle())
        }
        .accessibilityAddTraits(tick ? [.isButton, .isSelected] : .isButton)
        .whooshAx(ax)
    }

    /// "Show selected" (drawing `.btn`: filled in the selection blue, the bar button's height).
    private var showSelected: some View {
        Button { _ = st.showSelected() } label: {
            Text(Words.text("Show selected")).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.onAccent)
                .frame(maxWidth: .infinity).frame(height: PhoneMetrics.barButton)
                .background(RoundedRectangle(cornerRadius: WhooshSpacing.s16, style: .continuous).fill(WhooshPalette.selection))
        }
        .buttonStyle(PressStyle()).padding(.horizontal, MailboxesLook.buttonSide).padding(.bottom, MailboxesLook.buttonBottom)
        .whooshAx("iphone-mailboxes.show-selected")
    }
}
