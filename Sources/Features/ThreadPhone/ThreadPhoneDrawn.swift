import SwiftUI

/// The colour scheme the open mail is drawn in now ("light" or "dark"; "" before it was first drawn), for the socket only. The socket's
/// own `theme` is the Mac's (Sources/App/WindowControl.swift answers "light" on iOS whatever is drawn), so the phone's check reads this.
@MainActor
enum ThreadDrawn {
    static var scheme = ""
    /// The title's size as drawn now (23 on the phone, 22 on the Duo's mail).
    static var subjectSize = ThreadMetrics.subject.size
    /// The title's top in global points (the screen's top is 0), as last drawn.
    static var titleY: CGFloat = -1
    /// The head drawn: "whole", or "beside-reply" (O2 and M3: the same whole thread beside an open reply on the opened Duo).
    static var form = "whole"
    /// The mail the screen draws, as last drawn (kept after it leaves): the leaving page must keep the filed mail to the end of the pop.
    static var shownMessage = ""
    static var shownSubject = ""
    /// The Summary card's, the folded lines' and the open message's head boxes in global points, as last drawn (C2's gaps, for the socket).
    static var summary: CGRect = .null
    /// The summary's words as laid (global points) and the widest they were laid since the card showed (the closed Duo's dark designed mail, a81bc0070).
    static var summaryText: CGRect = .null
    static var summaryTextWidest: CGFloat = 0
    static var folds: CGRect = .null
    static var head: CGRect = .null
    /// The newest mail's head (its sender line) in global points, as last drawn.
    static var headY: CGFloat = -1
    /// Each earlier message's row box (by index), the page's visible box and the answered mark's box, in global points, as last drawn
    /// (write-only, for the socket: an opened row in view, the answered message's mark drawn).
    static var rows: [Int: CGRect] = [:]
    static var viewport: CGRect = .null
    static var bar: CGRect = .null
    /// The page's scroll offset in points (0 at the top), from the scroll view itself, written only when it moves by a point or more.
    static var scrollY: CGFloat = 0
    /// Late sheet dismissals dropped because another sheet was asked meanwhile (sheetBinding), for the socket.
    static var sheetNilDropped = 0
    /// The page rests at its bottom edge (within 2 pt), from the scroll view's own geometry.
    static var atBottom = false
    /// Times the page at its bottom edge followed a grown room under the cards (ThreadPhoneScreen.followRoom), for the socket.
    static var roomFollows = 0
    /// The title's height, the chips' line, the header card's rows (by key), its copy line and its box, in global points (OM5, OM6).
    static var titleH: CGFloat = -1
    /// The last row scroll's outcome ("asked <y>", "no row box", "no content box") and the page's top inset, for the socket.
    static var rowScroll = ""
    static var insetTop: CGFloat = 0
    static var chips: CGRect = .null
    static var headerRows: [String: CGRect] = [:]
    static var headerCopy: CGRect = .null
    static var headerCard: CGRect = .null
}

/// The top line (`backTop`): Back naming where it lands at the left (R11: "Results" over the search, else the list's title); the mail's place ("1 of 23") and the arrows to the previous and next mail.
struct ThreadTopLine: View {
    let state: ThreadPhoneState
    private let m = AppModel.shared

    var body: some View {
        HStack(spacing: WhooshSpacing.s2) {
            // the frame's drawn back link (root/frame 55b999407, PhoneTopLine.swift): the board's thin chevron, the words 2 after it
            PhoneTopBack(words: ThreadPhoneWords.backWord(m), id: "iphone-thread.back") { _ = state.close(m) }
            Spacer(minLength: WhooshSpacing.s8)
            if let p = state.position(m) {
                // `.tr{display:flex;gap:10px}` with two `.ic{width:28px;height:28px}` (iphone-screens-s1 index.html): the counter, then each
                // arrow's 28 box 10 apart, the last ending at the line's trailing 14 (the 20:38 reading: arrows 46.5 apart, drawn 38)
                HStack(spacing: ThreadMetrics.topRightGap) {
                    Text(ThreadPhoneWords.position(p.index, p.count)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                        .accessibilityIdentifier("iphone-thread.position")
                    arrow("chevron.up", id: "iphone-thread.prev", enabled: p.index > 1) { _ = state.step(-1, m) }
                    arrow("chevron.down", id: "iphone-thread.next", enabled: p.index < p.count) { _ = state.step(1, m) }
                }
            }
        }
        .padding(.leading, PhoneMetrics.topLead).padding(.trailing, PhoneMetrics.topTrail)     // looks.css `.top{padding:0 14px 0 16px}`
    }

    private func arrow(_ symbol: String, id: String, enabled: Bool, _ act: @escaping () -> Void) -> some View {
        Button(action: act) {
            Image(systemName: symbol).font(.system(size: PhoneType.headline.size, weight: .semibold))
                .foregroundStyle(enabled ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.tertiaryLabel))
                // the drawn 28 box; the 44 reach is added for the touch and taken back from the layout, as the Why line's (ThreadSubject.whyReach)
                .frame(width: ThreadMetrics.topSignBox, height: ThreadMetrics.topSignBox)
                .padding(ThreadMetrics.topSignReach).contentShape(Rectangle()).padding(-ThreadMetrics.topSignReach)
        }
        .buttonStyle(PressStyle()).disabled(PhoneTouchRecord.shut("thread-sign-off", !enabled)).accessibilityIdentifier(id)
    }
}
