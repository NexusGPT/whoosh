import SwiftUI

// The labels part's own type sizes, named once, from the board's css (docs/design/boards/iphone-screens-s1/kit.css). Tokens only: no view in this file.

/// `.meanc{font-size:15.5px;line-height:1.4}`: the small-label cards' text (Meaning, Preview, The question).
enum LabelsPhoneType {
    /// `.sh{font-size:12.5px;font-weight:600;letter-spacing:.04em}`: the caption in capitals, tracking .04 of 12.5 = 0.5.
    static let caption = TextStyleToken(size: 12.5, lineHeight: 12.5 * 1.3, weight: .regular, emphasis: .semibold, tracking: 0.5, monospaced: false)
    /// `.rl span{font-size:14px}` and `.addr{font-size:15px}` on the board's 1.3 line.
    static let rule = TextStyleToken(size: 14, lineHeight: 14 * 1.3, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let add = TextStyleToken(size: 15, lineHeight: 15 * 1.3, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)      // `.addr{font-size:15px}`
    static let ruleValue = TextStyleToken(size: 14, lineHeight: 14 * 1.3, weight: .medium, emphasis: .semibold, tracking: 0, monospaced: false)      // `.rl .rv{font-weight:500}`
    /// `.stp small`: the step card is 63 tall (kit.css `.stp`: 13 and 13 of padding), so its two lines are 37: the title 17 on 22 and this line on 15.
    static let stepSmall = TextStyleToken(size: 13, lineHeight: 14.5, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let mean = TextStyleToken(size: 15.5, lineHeight: 15.5 * 1.4, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
}
