import SwiftUI

/// WHOLE OR ABSENT, BY CONSTRUCTION (the owner's bar: nothing cut, nothing popping in). The reply page's rows (header, editor, quoted card) are laid out by this layout, which knows the scroll's
/// visible height `viewH` in the SAME layout pass: the quoted card, the last row, is placed after the editor; when it cannot stand whole above the visible foot (it would straddle it, a sliver), it is
/// placed on the next screenful, starting at the foot. So at rest the first drawn frame already holds it fully below the foot (absent), and it is ordinary scrolled content when the person scrolls to it:
/// it slides in under the foot, stays drawn, never hides again. No measured frame, no state, no opacity, no layout pass of its own while scrolling or typing.
struct ReplyPhoneContentLayout: Layout {
    let viewH: CGFloat

    private func frames(_ proposal: ProposedViewSize, _ subviews: Subviews) -> (frames: [CGRect], height: CGFloat) {
        let w = proposal.width ?? 0
        var y: CGFloat = 0
        var out: [CGRect] = []
        for (i, v) in subviews.enumerated() {
            let size = v.sizeThatFits(ProposedViewSize(width: w, height: nil))
            if i == subviews.count - 1, viewH > 0, size.height > 0, y < viewH, y + size.height > viewH { y = viewH }      // the last row: whole above the foot, else from the foot on
            out.append(CGRect(x: 0, y: y, width: w, height: size.height))
            y += size.height
        }
        return (out, y)
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        CGSize(width: proposal.width ?? 0, height: frames(proposal, subviews).height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let f = frames(ProposedViewSize(width: bounds.width, height: nil), subviews).frames
        for (i, v) in subviews.enumerated() {
            v.place(at: CGPoint(x: bounds.minX + f[i].minX, y: bounds.minY + f[i].minY), anchor: .topLeading, proposal: ProposedViewSize(width: f[i].width, height: f[i].height))
        }
    }
}

/// Write-only measures of the visible part and the last row (global points) and whether the person has scrolled (a state row reads them; no view reads them).
@MainActor
enum ReplyPhoneFoot {
    static var viewFoot: CGFloat = 0
    static var quoteTop: CGFloat = 0
    static var quoteBottom: CGFloat = 0
    static var scrolled = false
    /// Posted by the test door that scrolls the page to its last row (test copies only).
    static let scrollToQuote = Notification.Name("ReplyPhoneScrollToQuote")
}
