import SwiftUI

/// The upright split's own numbers, named once (docs/lanes/duo-upright.md "Constants"). No size of a device is typed here: the halves are shares of
/// the space the app is given.
enum DuoUprightMetrics {
    static let rank = 20                       // above the one stack (0); the two panes' rank is the duo-panes part's, and their spaces never meet
    /// With no fold band given, the mail's share of the height, as drawing O4 lays the halves (duo.css `.dtp{height:411px}`, `.dbp{top:496px}` on
    /// a 951 tall space: the mail 411, the list 455, the fold's 41 between them); with the band, the mail ends at the band and the list starts after it.
    static let mailShare: CGFloat = 411.0 / (411.0 + 455.0)
    /// The mail half's top row (duo.css `.htop{height:52px;padding:0 16px 0 14px}`) and the cap the up and down keys share (DuoMailKeys).
    static let topHeight: CGFloat = 52
    static let topLead: CGFloat = 14
    static let topTrail: CGFloat = 16
    static let pairCap = "mail-move"
}
