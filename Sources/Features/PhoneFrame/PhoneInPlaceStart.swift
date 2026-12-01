import SwiftUI

/// UNIT KS1-B4 (the lead's go of 29 Nov 19:4x; the owner; the lead's s847: a swipe across the
/// search's page was refused, `search-in-place`, while the edge swipe closed it). WHERE THE SEARCH'S IN-PLACE BACK MAY START (PhoneInPlaceBack):
/// anywhere on the search's own half, as an open mail's back does, not only within the edge guard (the inbox's rule for lines that swipe
/// sideways; the search's rows have none). Two places never start it:
/// - outside the half it belongs to (`fromEdge` below 0: the stack's search measures from the stack's half, so a drag that starts in the opened
///   Duo's left half is the side pane's own, untouched);
/// - the search's FIELD, which stands in the foot under the page on every form (the frame's foot on the phone, the closed Duo and the upright Duo;
///   the list pane's own foot on the opened Duo when the search stands left): a sideways drag there moves the field's caret. The keyboard is a
///   window of the system's above the app: its touches never reach this drag.
/// Phone code the Mac only compiles.
@MainActor
enum PhoneInPlaceStart {
    static func allows(_ point: CGPoint, fromEdge: CGFloat, ownBox: Bool) -> Bool {
        guard fromEdge >= 0 else { return false }
        let foot = footTop(ownBox: ownBox)
        return !(foot.height > 0 && point.y >= foot.minY)
    }

    /// The foot that holds the search's field under this half: the list pane's own foot ground (its pane word "list", PhoneFootBar's served
    /// ground), else the frame's foot (PhoneFrameState.footTop: the drawn foot, else its box).
    static func footTop(ownBox: Bool) -> CGRect {
        if ownBox, let g = PhonePanes.shared.grounds["list"], g.height > 0 { return g }
        return PhoneFrameState.shared.footTop
    }
}
