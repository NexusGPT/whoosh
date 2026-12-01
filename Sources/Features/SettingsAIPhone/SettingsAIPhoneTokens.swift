import SwiftUI

/// The AI settings part's type tokens, named ONCE (the lead's ruling: a type size lives in a file that declares no view). Each value is the board's
/// own (docs/design/boards/iphone-screens-s1/kit.css unless named), beside its css line; the views of this part read them as `SAIType.<name>`.
/// The type sizes only these pages draw, each with its css line.
enum SAIType {
    /// `.sh{font-size:12.5px;font-weight:600;letter-spacing:.04em;text-transform:uppercase}` and `.meanc>small` (the same).
    static let caption = TextStyleToken(size: 12.5, lineHeight: 12.5 * PhoneMetrics.rowLineHeight, weight: .semibold, emphasis: .semibold, tracking: 0.04 * 12.5, monospaced: false)
    /// `.gt small{display:block;font-size:13px}`: a group line's second line, on the room the 57 point line leaves it.
    static let small = TextStyleToken(size: 13, lineHeight: SAIMetrics.subLine, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.note{font-size:13px;line-height:1.4}`.
    static let note = TextStyleToken(size: 13, lineHeight: 13 * 1.4, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.lk` at the drawings' inline `font-size:15px` (drawings 56, 57, 58): an act as accent words at a line's end or in a card.
    static let act = TextStyleToken(size: 15, lineHeight: 15 * PhoneMetrics.rowLineHeight, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.meanc{font-size:15.5px;line-height:1.4}`.
    static let mean = TextStyleToken(size: 15.5, lineHeight: 15.5 * 1.4, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.kd{font-size:12px;font-weight:600}`.
    static let kind = TextStyleToken(size: 12, lineHeight: 12 * PhoneMetrics.rowLineHeight, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.nb2{font-size:12px;font-weight:700}`.
    static let disc = TextStyleToken(size: 12, lineHeight: 12 * PhoneMetrics.rowLineHeight, weight: .bold, emphasis: .bold, tracking: 0, monospaced: false)
    /// `.ped{font-size:15.5px;line-height:1.6}`: the prompt's text.
    static let editor = TextStyleToken(size: 15.5, lineHeight: 15.5 * 1.6, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.var{font-weight:600;font-size:13.5px}`: a variable's chip.
    static let variable = TextStyleToken(size: 13.5, lineHeight: 13.5 * PhoneMetrics.rowLineHeight, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    /// `.obh h4{font:700 30px/1.15;letter-spacing:-.02em}` at drawing 60's inline `font-size:24px`.
    static let promptTitle = TextStyleToken(size: 24, lineHeight: 24 * 1.15, weight: .bold, emphasis: .bold, tracking: -0.02 * 24, monospaced: false)
}
