import SwiftUI

/// The iPhone Settings screen's own sizes. Every number is private to this screen and named here once; the report lists them for the ledger
/// (docs/lanes/settings.md "Constants"). Geometry shared with the inbox comes from `PhoneMetrics`; no size of a device is typed here.
enum SettingsPhoneMetrics {
    static let paneIconGap: CGFloat = 10         // tile to word: the drawn word starts at 71.5 (measured on the pairs)
    static let bar: CGFloat = 4                  // a download's bar, as the Mac's `.bar` (the AI pages read it)
    static let titleBottom: CGFloat = 8          // between a large title and its first card
    static let retryHeight: CGFloat = 44         // Apple's target; the review's two buttons
    static let tick: TimeInterval = 30           // the Devices page redraws its "2 min ago" this often (seconds)
    static let pressDim: Double = 0.06           // a pressed row darkens by this much on the input frame
    static let wallHeight: CGFloat = 40          // brand.css `.sty i{height:40px}`: the small Lock Screen picture
    static let wallRadius: CGFloat = 9           // `.sty i{border-radius:9px}`
    static let wallStops: [CGFloat] = [0, 0.46, 0.78, 1]   // `linear-gradient(165deg, au1, au2 46%, au3 78%, au4)`
    static let bannerInset: CGFloat = 6          // `.sty u{left:6px;right:6px}`
    static let bannerTop: CGFloat = 8            // `.sty u{top:8px}`
    static let bannerTall: CGFloat = 16          // `.sty u{height:16px}`
    static let bannerRadius: CGFloat = 5         // `.sty u{border-radius:5px}`
    static let bannerOpacity = 0.96              // `.sty u{background:rgba(255,255,255,.96)}`
    static let bannerSlim: CGFloat = 10          // `.sty .b2 u{height:10px}`
    static let quietTop: CGFloat = 30            // `.sty .b2 u{top:30px}`
    static let quietOpacity = 0.6                // `.sty .b2 u{opacity:.6}`
    static let badgeSide: CGFloat = 11           // `.sty .b3 u{width:11px;height:11px}`
    static let badgeInset: CGFloat = 5           // `.sty .b3 u{right:5px;top:5px}`
    static let cardTop: CGFloat = 14             // brand.css:152 `.icoch>div{padding:14px 8px 11px}`
    static let cardBottom: CGFloat = 8 
    static let tickInset: CGFloat = 9            // `.icoch>div>.tick{right:9px;top:9px}`
    static let lineFit = 0.85                    // the card's small line holds one line, as drawn
    static let noticeIcon: CGFloat = 40          // the picture of "Icon on a notice": the emblem or the brand mark
    static let iconCorner: CGFloat = 0.2237      // the system app icon's corner, as a share of its side
    static let headEmblem: CGFloat = 44          // the drawn round emblem of the account page head (88 px)
    static let chosenRing: CGFloat = 2           // the chosen icon card's accent border (frame 55)
    static let twoLineCentres: CGFloat = 18      // the name's centre to the second line's centre in a two-line row (pairs 097 and 100)
    static let twoLineLift: CGFloat = 2          // the pair stands this much below the row's centre
    static let headLift: CGFloat = 4             // the account page's head card starts this much lower (pair 098)
    static let colourDots = 4                    // the colour choice of the account page shows this many of the Mac's palette
    static let colourDot: CGFloat = 20           // `.cdots i{width:20px}`
    static let colourGap: CGFloat = 9            // `.cdots{gap:9px}`
    static let dotCardGap: CGFloat = 2           // `.cdots i.on` the card-coloured ring inside the accent one
    static let syncNowLift: CGFloat = 2          // "Sync now" and its card stand this much lower than the plain line form gives (pairs 100 to 102)
}
