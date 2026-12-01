import SwiftUI

/// The top of the inbox (drawing `inboxTop`, screens 9, 13, 14): the accounts' emblems on the left (the way to Mailboxes), Select and the
/// filter key on the right. While selecting (screen 12): Cancel on the left, "3 selected" and Select all on the right.
/// On the closed Duo, while the frame's column draws the inbox's keys (Mailboxes, Filter, Select), these keys are not drawn a second time
/// (lead's notes 4 and 6). In select mode on the closed Duo the column holds Cancel (InboxPhoneKeys.selection): the top draws nothing, and the
/// heading reads "N selected" with Select all at its right (d.mjs:70; InboxPhoneScreen). What is drawn goes to the frame's state row (`top_keys`).
struct InboxPhoneTop: View {
    let state: InboxPhoneState
    let accounts: [PhoneAccount]
    var onMailboxes: () -> Void
    @Environment(\.phoneFrame) private var frame
    /// The opened Duo's list pane draws its own top row: 12 above the row's line (duo.css `.dpl>.top{padding-top:12px}`, PhoneMetrics.paneTopPad).
    @Environment(\.phonePane) private var pane; private var topOwner: String { "inbox|" + (pane ?? "") }   // SC2c: this top's own name for its keys
    private let m = AppModel.shared
    static let ids = ["iphone-inbox.back", "iphone-inbox.select", "iphone-inbox.filter"]
    static let selectIds = ["iphone-inbox.select.cancel", "iphone-inbox.select.all"]

    /// True when the column draws the inbox's keys, so the top draws none (and the title rises to the top). On the two panes only while the
    /// inbox is the stack's top, in the right half (InboxPhoneKeys.inColumn); with a mail on top the column holds the MAIL's keys and the
    /// list pane draws its own top (drawing O1, d.mjs:86 `leftList`: `inboxTop + ttl(...)`).
    static func columnHoldsKeys(_ frame: PhoneFrameContext, selecting: Bool) -> Bool {
        !selecting && InboxPhoneKeys.inColumn(frame) && PhoneFrameKeys.keys(for: InboxPhoneActs.surface) != nil
    }

    /// The upright split's list half (drawing O4, d.mjs:95 `O.up`: `<div class="dbp">${tabs()}<div class="list">...` + listBar): the tabs and the
    /// mail lines only; the drawing gives the emblems, Select and the filter no place there (the half's foot is the frame's). Read from the
    /// frame's arrangement, never a size.
    static func listHalf(_ frame: PhoneFrameContext) -> Bool { frame.arrangement == PhoneArrangementRule.uprightSplit && !PhonePanes.readerEmpty() }   // the lead, 24 Nov: beside an empty reader the whole head

    var body: some View {
        if Self.columnHoldsKeys(frame, selecting: state.selecting) || (Self.listHalf(frame) && !state.selecting) {
            Color.clear.frame(height: 0).onAppear { PhoneFrameState.shared.setTopKeys([]) }
        } else if state.selecting && InboxPhoneKeys.inColumn(frame) {
            Color.clear.frame(height: 0).onAppear { PhoneFrameState.shared.ownTopKeys(["iphone-inbox.select.all"], by: topOwner) }   // Cancel is the column's, once
        } else if state.selecting {
            selectKeys.padding(.top, pane == "list" ? PhoneMetrics.paneTopPad : 0)
                .phoneTopBand(surface: InboxPhoneActs.surface)   // E1.3: the keys on the page's own ground, no line read through them
                .onAppear { PhoneFrameState.shared.ownTopKeys(Self.selectIds, by: topOwner) }
                .onDisappear { PhoneFrameState.shared.dropTopKeys(by: topOwner) }
        } else {
            keys.padding(.top, pane == "list" ? PhoneMetrics.paneTopPad : 0)
                .phoneTopBand(surface: InboxPhoneActs.surface)   // E1.3: the keys on the page's own ground (PhoneTopGround.swift)
                .onAppear { PhoneFrameState.shared.ownTopKeys(Self.ids, by: topOwner) }
                .onDisappear { PhoneFrameState.shared.dropTopKeys(by: topOwner) }
        }
    }

    private var keys: some View {
        HStack(spacing: WhooshSpacing.s8) {
            Button(action: onMailboxes) { Self.emblems(accounts) }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Mailboxes")).whooshAx("iphone-inbox.back")
            Spacer()
            Button { state.startSelecting() } label: { Self.link(Words.text("Select")) }
                .buttonStyle(PressStyle()).whooshAx("iphone-inbox.select")
            Button { state.peek = nil; state.filterMenu.toggle() } label: {
                // the same plain sign with a filter on (drawing 13, g1.mjs:12 `inboxTop`): the chip under the tabs says which filter is on
                Image(systemName: "line.3.horizontal.decrease")   // the Mac's sign, at the drawn size (InboxDrawn.topFilterSign)
                    .font(.system(size: InboxDrawn.topFilterSign, weight: .regular)).foregroundStyle(WhooshPalette.accent)
                    .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Filter")).whooshAx("iphone-inbox.filter")
        }
        .padding(.horizontal, PhoneMetrics.gutter)
    }

    /// Up to `shown` emblems (three, drawing `.accs`), the Mac's own (AccountMark), bare and touching, then "+N" for the rest; with no account,
    /// the Mailboxes sign alone. The closed Duo's title line shows fewer when the line is short (InboxPhoneHeadLine).
    /// `ax` false: a hidden copy laid only to be measured (InboxPhoneHeadLine), whose emblems carry no id of their own.
    /// `tall` false: the closed Duo's title line, where the group is no key (no 44 tap box: the box stood 4 into the tabs, local43).
    @ViewBuilder static func emblems(_ accounts: [PhoneAccount], shown: Int = InboxPhoneTop.shownMarks, ax: Bool = true, tall: Bool = true) -> some View {
        if accounts.isEmpty {
            Image(systemName: "tray").font(.system(size: PhoneType.title3.size)).foregroundStyle(WhooshPalette.accent)
                .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
        } else {
            // brand.css `.accs{gap:5px}`, `.accs .emw{margin:0}`, `.accs em{margin-left:6px}`: three separate emblems, then "+N".
            HStack(spacing: WhooshSpacing.s6) {   // `.accs em{margin-left:6px}`: "+N" 6 after the last emblem
                HStack(spacing: WhooshSpacing.s4) {
                    ForEach(Array(accounts.prefix(shown).enumerated()), id: \.element.id) { i, a in
                        if ax { PhoneAccountMark(account: a).whooshAx("iphone-inbox.top.mark.\(i)") }   // the frame's one list-size mark (PhoneMarks.swift)
                        else { PhoneAccountMark(account: a) }
                    }
                }
                if accounts.count > shown {
                    Text("+\(accounts.count - shown)").phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.tertiaryLabel)
                }
            }
            .frame(minHeight: tall ? PhoneMetrics.roundButton : nil).contentShape(Rectangle())
        }
    }

    private var selectKeys: some View {
        HStack(spacing: WhooshSpacing.s8) {
            Button { state.stopSelecting() } label: { Self.link(Words.text("Cancel")) }
                .buttonStyle(PressStyle()).whooshAx("iphone-inbox.select.cancel")
            Spacer()
            Text(Words.text("%lld selected", state.selected.count)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.tertiaryLabel)
                .contentTransition(.numericText()).whooshAx("iphone-inbox.select.count")
            Self.selectAll(state, m)
        }
        .padding(.horizontal, PhoneMetrics.gutter)
    }

    /// Select all, the same link on the phone's top and beside the closed Duo's heading.
    static func selectAll(_ state: InboxPhoneState, _ m: AppModel) -> some View {
        Button { state.selectAll(m) } label: { link(Words.text("Select all")) }
            .buttonStyle(PressStyle()).whooshAx("iphone-inbox.select.all")
    }

    /// A word key as the drawing draws it (`.lk`): the accent's words, no capsule; the tap frame keeps the 44 pt target.
    private static func link(_ word: String) -> some View {
        Text(word).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.accent).lineLimit(1)
            .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
    }

    /// The drawing shows three emblems before "+27" (k.mjs `accs`).
    static let shownMarks = 3
}
