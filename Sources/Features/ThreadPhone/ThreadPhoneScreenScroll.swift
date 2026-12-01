import SwiftUI

/// The open mail's scrolls that are not the card's reveal: a row to the page's top, the page kept at its end while it grows, the newest
/// card kept above the bar (split out of ThreadPhoneScreen.swift at its 200 line cap).
extension ThreadPhoneScreen {
    /// A row a tap opened, to the page's top: by its measured box against the content's, both of THIS page (ThreadPageBox.rows, .content).
    /// scrollTo(id:) moved nothing on local15 and local20 (scroll_y 0 and 0, with and without scroll targets), where a finger moves 207.7.
    func scrollToRow(_ i: Int) {
        guard page.shown else { return }              // a page off the screen neither scrolls nor reports (row_scroll)
        let content = page.content
        // local29: scroll_y stayed 0 after the row's tap. The rows' boxes were cleared at every open (onChange of the message, initial: true),
        // which can run after the strips recorded theirs; a box never re-recorded left this guard to return. The reason is served (row_scroll).
        guard let row = page.rows[i] else { ThreadDrawn.rowScroll = "no row box"; return }
        guard !content.isNull, content.height > 0 else { ThreadDrawn.rowScroll = "no content box"; return }
        let y = max(0, row.minY - content.minY)
        ThreadDrawn.rowScroll = String(format: "asked %.1f", Double(y))
        position.scrollTo(y: y)
    }

    /// After a card's one scroll, the page that rested at its bottom edge stays there while the content grows under or above the card (the
    /// room grows when the foot or the undo capsule comes back; the sent mail joins the thread): local20 and local27, the sending card at 832
    /// under the bar 772 and the capsule 714, the sent card at 891. "Rested at the bottom" is read with the growth itself (the gap equals the
    /// growth), so the geometry's order never hides it. Ends at the reader's own scroll or a row's tap. Not a reveal: `scrolls` is unchanged.
    func followGrowth(_ old: PageBottom, _ new: PageBottom) {
        guard page.shown else { return }              // a page off the screen neither reports nor follows
        ThreadDrawn.atBottom = new.gap <= 2
        let grew = new.content - old.content
        // local36: the sent card ended at 891 under the bar 772: the content above it grew (the sent mail joined the thread) while the card's
        // scroll was still moving, so the gap was larger than the growth and the follow did not run. While the card's scroll holds the page
        // (revealed: no reader's scroll, no row's tap since), any growth keeps the page at its end, wherever the animation stood.
        guard grew > 0.5, ThreadCardFrames.shared.revealed, ThreadCardFrames.shared.cards.height > 0 else { return }
        ThreadDrawn.roomFollows += 1
        var t = Transaction()
        t.disablesAnimations = PhoneSendCut.now          // behind the send wave the page stands at once
        withTransaction(t) { position.scrollTo(edge: .bottom) }
    }

    /// While a card's scroll holds the page, the NEWEST card's end stays a gap above the bar and the capsule (local46: a sent and a not-sent
    /// card, 716 to 1152, the newest under the bar): the page moves by the measured overshoot, unanimated; the older card goes up.
    func keepNewestCard() {
        let f = ThreadCardFrames.shared
        guard page.shown else { return }              // the record is the shown page's place
        let over = f.cards.maxY - ((ThreadCardFocus.clearLine(width: viewBox.width) ?? viewBox.maxY) - ThreadCardFocus.gap)
        guard viewBox.height > 0, f.cards.height > 0, over > 0.5 else { return }
        ThreadDrawn.roomFollows += 1
        var t = Transaction()
        t.disablesAnimations = true
        withTransaction(t) { position.scrollTo(y: ThreadDrawn.scrollY + over) }
    }
}

/// The page's content height and the distance from the view's bottom to the content's end, from the scroll view's own geometry.
struct PageBottom: Equatable {
    let content: CGFloat
    let gap: CGFloat
    init(_ g: ScrollGeometry) {
        content = g.contentSize.height
        gap = g.contentSize.height + g.contentInsets.bottom - (g.contentOffset.y + g.containerSize.height)
    }
}
