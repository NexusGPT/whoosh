import SwiftUI

/// The composer's drawn sizes, each copied from the style file of the accepted drawing (docs/design/boards/iphone-screens-s1/), never from a picture.
/// Beside the frame's other metrics (the same form as PhoneTopLine.swift's extension).
extension PhoneMetrics {
    static let composerLabelColumn: CGFloat = 62      // kit.css:60 `.cf b` width
    static let composerRowMin: CGFloat = 46           // kit.css:60 `.cf` min-height
    static let composerRowGap: CGFloat = 10           // kit.css:60 `.cf` gap
    static let composerChipRadius: CGFloat = 14       // kit.css:55 `.cto` border-radius
    static let composerChipLead: CGFloat = 10         // kit.css:55 `.cto` padding 4 6 4 10
    static let composerChipTrail: CGFloat = 6
    static let composerChipVertical: CGFloat = 4
    static let composerChipCross: CGFloat = 11        // kit.css:55 `.cto svg`
    static let composerBarHeight: CGFloat = 50        // kit.css:62 `.crow` height
    static let composerDraftKeysGap: CGFloat = 12     // "Write again" 14 after "Discard draft" (drawing 35; the reply's 14): the bar's 14 read 16 on the page (the words' own side room), so 14 less that 2
    static let composerBarGap: CGFloat = 14           // kit.css:62 `.crow` gap and side padding
    static let composerSuggestionVertical: CGFloat = 9   // kit.css:63 `.pp` padding 9 16
    static let composerGlyph: CGFloat = 23            // the frame's `.ic svg` (PhoneTopLine.swift topChevron) on the tool line
    static let composerAiSign: CGFloat = 17           // check-compose.html `.ai svg`
    static let composerAiGap: CGFloat = 5             // `.ai` gap
    static let composerNoteSign: CGFloat = 15         // kit.css:56 `.ainote svg`
    static let composerNoteGap: CGFloat = 6           // kit.css:56 `.ainote` gap
    static let composerNoteBelow: CGFloat = 7         // kit.css:56 `.ainote` padding-bottom
    static let composerChangeHeight: CGFloat = 40     // kit.css:57 `.chg` height
    static let composerChangeRadius: CGFloat = 20     // kit.css:57 `.chg` radius
    static let composerChangeLead: CGFloat = 14       // kit.css:57 `.chg` padding 0 12 0 14
    static let composerChangeTrail: CGFloat = 12
    static let composerChangeArrow: CGFloat = 19      // kit.css:57 `.chg svg`
    static let composerChangeAbove: CGFloat = 6       // kit.css:57 `.chg` margin 6 0 8
    static let composerChangeBelow: CGFloat = 8
    static let cardGrabberWidth: CGFloat = 38         // kit.css `.grab` 38 x 5, radius 3, 10 below
    static let cardGrabberHeight: CGFloat = 5
    static let cardGrabberBelow: CGFloat = 10
    static let cardSheetRadius: CGFloat = 30          // kit.css `.sheet` border-radius 30 30 0 0
    static let cardShadow = 0.20 / 0.30               // `.sheet` shadow 0 -12 44 at 20 %, on the scrim token's 30 % ink
    static let cardShadowBlur: CGFloat = 44
    static let cardShadowDrop: CGFloat = 12
    static let cardDismissShare: CGFloat = 0.5        // a CHOICE: the share of its height a drag down must pass to close (the system sheet's own point is not published)
    static let composerThumb: CGFloat = 52            // drawing 71: the file card's picture, 52 points with round corners
    static let composerBodyTop: CGFloat = 14          // kit.css:61 `.cbody` padding 14 16: the first line's top, from the line under Subject (built band 58, drawn 27.5)
    static let composerTextPad: CGFloat = 5           // the text view's line fragment padding (the system's 5): body words started 21.5 in, the fields' edge is 16.5
    static let composerGlyphFont: CGFloat = 16        // the tool line's glyphs draw about 20 points tall and thin (the pair at 2 px a point: drawn 20, built 28 to 30 at font 23): a symbol font of 16, light
    static let composerChipCrossFont: CGFloat = 9     // `.cto svg` 11 box, stroke 2.4 on 24: the cross is small and light (the pair: built bold and large)
    static let composerSheetRow: CGFloat = 47         // kit.css `.sr` padding 12 + a 23 icon: the build's rows were 50 apart
    static let composerSheetGlyph: CGFloat = 16       // `.sr .si svg` 23 box, stroke 1.7 on 24: a symbol font of 16: the pair 028 read built about 20 points, drawn about 17 (was 19)
    static let cardTitleTop: CGFloat = 2              // kit.css `.sheet h5{margin:2px 22px 8px}`: the title 2 under the grabber's margin (built 53 under the card's top, drawn 35)
    static let composerTileSignBox: CGFloat = 26      // kit.css `.tiles svg` 26 x 26 (padding 14, gap 10, the word under it: 83 tall; built 76)
    static let composerTileGlyph: CGFloat = 15        // kit.css `.tiles svg` 26 box, thin: a symbol font of 15: the pair 025 read built about 24 points, drawn about 18 (was 20)
    static let composerSendSide: CGFloat = 36         // check-compose.html `.snd`
    static let composerSendArrow: CGFloat = 21        // check-compose.html `.snd svg`
}

extension PhoneType {
    /// kit.css:55 `.cto` font: 14 pt weight 500.
    /// check-compose.html `.ai`: 14 pt weight 600 (the tool line's "Write a draft", and "Write again" at 15 in frame 35's `.lk`).
    static let aiPill = TextStyleToken(size: 14, lineHeight: 18, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    /// kit.css:56 `.ainote` 12.5 weight 600; kit.css:57 `.chg` 14.5.
    static let aiNote = TextStyleToken(size: 12.5, lineHeight: 16, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    static let aiChange = TextStyleToken(size: 14.5, lineHeight: 19, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)
    static let aiLink = TextStyleToken(size: 15, lineHeight: 20, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // frame 35 `.crow .lk` 15
    /// kit.css `.tiles div`: 15 weight 500; `.sheet h5`: 20 weight 700; `.pp b`: 16 weight 500.
    static let tileWord = TextStyleToken(size: 15, lineHeight: 20, weight: .medium, emphasis: .semibold, tracking: 0, monospaced: false)
    static let sheetTitle = TextStyleToken(size: 20, lineHeight: 24, weight: .bold, emphasis: .bold, tracking: -0.2, monospaced: false)
    static let personName = TextStyleToken(size: 16, lineHeight: 21, weight: .medium, emphasis: .semibold, tracking: 0, monospaced: false)
    /// Drawing 71's tile name (pair 029 at 2 px a point: "IMG_2041.jpg" 101 points wide drawn, 114 built at 17 semibold, so 15 semibold); its size line is 13 in both.
    static let tileName = TextStyleToken(size: 15, lineHeight: 20, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)
    static let chip = TextStyleToken(size: 14, lineHeight: 18, weight: .medium, emphasis: .semibold, tracking: 0, monospaced: false)
}
