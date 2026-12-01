import SwiftUI

/// The two 14 pt styles of the reply's drawings that the frame's scale has no step for (kit.css `.cto{font-size:14px;font-weight:500}` the recipient chip;
/// `.qfold{font-size:14px}` the folded mail answered). The phone's scale jumps from 13 to 15, so these two stay beside the reply, in the same token form.
extension PhoneType {
    static let replyChip = TextStyleToken(size: 14, lineHeight: 14 * PhoneMetrics.rowLineHeight, weight: .medium, emphasis: .semibold, tracking: 0, monospaced: false)
    /// The words' type: 17 on the drawn 23 (R13: the scale's body is 22, and three typed lines stood 22 apart against the drawn 23).
    static let replyBody = TextStyleToken(size: 17, lineHeight: 23, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let replyFold = TextStyleToken(size: 14, lineHeight: 14 * PhoneMetrics.rowLineHeight, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
}
