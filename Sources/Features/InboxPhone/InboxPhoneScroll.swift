import SwiftUI

/// Unit G1.2 (the lead's gesture measure, 26 Nov): where the inbox's list stands in its scroll, for the socket only (`rows iphone-inbox.scroll`).
/// A PLAIN store: no view reads it, nothing here is observed, so a scroll draws nothing more than before. Written by the ONE reader on the
/// list's ScrollView (InboxPhoneScreen), from the screen on top only, the way the open mail reports its own (ThreadDrawn.scrollY).
struct InboxScrollPlace: Equatable {
    var y: CGFloat
    var contentH: CGFloat
    var boxH: CGFloat

    init(_ g: ScrollGeometry) {
        y = g.contentOffset.y + g.contentInsets.top
        contentH = g.contentSize.height
        boxH = g.containerSize.height
    }
}

@MainActor
enum InboxPhoneScroll {
    /// The list's offset in points (0 at the top), its content's height and its visible box's height, as last read.
    static var scrollY: Double = 0, contentH: Double = 0, boxH: Double = 0
    /// Changes of the offset of at least 1 point since the launch.
    static var moves = 0
    private static var counted: Double = 0

    static func note(_ p: InboxScrollPlace) {
        scrollY = Double(p.y); contentH = Double(p.contentH); boxH = Double(p.boxH)
        if abs(scrollY - counted) >= 1 { moves += 1; counted = scrollY }
    }

    static var row: ControlRow {
        ["ax": "iphone-inbox.scroll", "scroll_y": scrollY, "content_h": contentH, "box_h": boxH, "moves": moves]
    }
}
