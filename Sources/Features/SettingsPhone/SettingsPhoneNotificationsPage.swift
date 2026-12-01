import SwiftUI
import Observation

/// unit N1b: the in-app Notifications page went with the owner's rule of 29 Nov 09:53 (tuned in the iPhone's own Settings); what stays here is the
/// measures the account and devices pages still serve.
/// What the two groups of pictures measured, for the socket (never a layout input).
@MainActor @Observable
final class SettingsPhoneBoxes {
    static let shared = SettingsPhoneBoxes()
    private(set) var tile: CGFloat = 0
    private(set) var iconCard: CGFloat = 0
    /// The last two-line row drawn: its name's and its second line's centres, and the head card's top and height, in global points (the socket serves them).
    private(set) var nameMid: CGFloat = 0
    private(set) var secondMid: CGFloat = 0
    private(set) var headTop: CGFloat = 0
    private(set) var headHeight: CGFloat = 0
    func setTwoLine(name: CGFloat, second: CGFloat) { if nameMid != name { nameMid = name }; if secondMid != second { secondMid = second } }
    private(set) var headLeft: CGFloat = 0
    private(set) var headRight: CGFloat = 0
    private(set) var pageRight: CGFloat = 0
    /// The column and the head card are both read in the column's own named space (0 at its left edge): the head's edges served in the screen's space came back centred on zero (local46).
    var contentRight: CGFloat { (pageRight - pageLeft) - PhoneMetrics.gutter }
    private(set) var pageLeft: CGFloat = 0
    var contentLeft: CGFloat { PhoneMetrics.gutter }
    func setPage(left: CGFloat, right: CGFloat) { if pageLeft != left { pageLeft = left }; if pageRight != right { pageRight = right } }
    func setHead(top: CGFloat, height: CGFloat) { if headTop != top { headTop = top }; if headHeight != height { headHeight = height } }
    func setHeadSides(left: CGFloat, right: CGFloat) { headLeft = left; headRight = right }
    private init() {}
    func setTile(_ h: CGFloat) { if tile != h { tile = h } }
    func setIconCard(_ h: CGFloat) { if iconCard != h { iconCard = h } }
    func fixtureReset() { tile = 0; iconCard = 0; nameMid = 0; secondMid = 0; headTop = 0; headHeight = 0; headLeft = 0; headRight = 0; pageRight = 0; pageLeft = 0 }
}
