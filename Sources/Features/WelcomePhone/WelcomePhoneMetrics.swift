import SwiftUI

/// The quick start's geometry. Every number is private to this folder and listed in docs/lanes/quickstart.md for the ledger.
/// Widths, gutters, type roles and the 44 pt target come from the frame's `PhoneMetrics` and `PhoneType`; times come from WhooshConstants.
enum WelcomeMetrics {
    static let warnMix: Double = 0.12               // the warning token's share in the drawn warning box (`.s1 .warn`, brand.css:17: amber 12 % over the ground)
    // steps 4 and 5's diagrams (brand.css `.node`, `.pdev`, `.pit`, `.poff`)
    static let nodeRing: CGFloat = 56              // brand.css:75 `.node i{width:56px;height:56px}` (over :48's 64; lead r4: built 63, drawn 55)
    static var nodeSign: CGFloat { 26 * signShare } // brand.css:48 `.node i svg` 26, an SF sign of 26 x 0.7
    static let nodeCaptionRadius: CGFloat = 9      // `.node span` radius 9
    static let dotLine: CGFloat = 2.5              // `border: 2.5px dotted`
    static let dotGap: CGFloat = 6                 // a dotted border's dot pitch at 2.5
    static let deviceWidth: CGFloat = 152          // `.pdev` 152
    static let deviceRadius: CGFloat = 26          // `.pdev` radius 26
    static let macRadius: CGFloat = 14             // `.pdev.mac` radius 14
    static let chipRadius: CGFloat = 10            // `.pit` radius 10
    static let linkWidth: CGFloat = 34             // `.plink` 34
    static let diagramGap: CGFloat = 42            // `.pv` gap 42
    static let pillHeight: CGFloat = 34            // `.poff span` 34
    static let pillLine: CGFloat = 1.5             // `.poff span` dashed 1.5
    static let pillDash: CGFloat = 4
    /// Steps 4, 5, 7 and 8: the sample stands at the stage's top (g0.mjs `col(…, top)`); the room under it, down to the card, is the dotted ground.
    static let sampleAt: Alignment = .topLeading
    static let sampleShadowRadius: CGFloat = 5     // brand.css `.smp` shadow blur 10 (a SwiftUI shadow radius is half the CSS blur)
    static let captionLines = 2                    // step 3's captions wrap to two lines at most, never cut (lead's rule, 20 Nov)
    static let tagPadX: CGFloat = 7                // brand.css `.smptag` padding 3px 7px
    static let tagPadY: CGFloat = 3
    // the coach card (brand.css `.coach`, `.qs .coach`, `.coach h5`, `.coach p`)
    static let coachMargin: CGFloat = 10           // `.qs .coach{margin:0 10px}`
    static let coachRadius: CGFloat = 22           // `.coach{border-radius:22px}` (and `.addc`)
    static let coachPadTop: CGFloat = 18           // `.coach{padding:18px 18px 16px}`
    static let coachPadSide: CGFloat = 18
    static let coachPadBottom: CGFloat = 16
    static let coachShadow: CGFloat = 12           // `box-shadow:0 12px 24px`: y 12, a SwiftUI radius of half the CSS blur
    static let coachFoot: CGFloat = 26             // the card's foot above the screen's bottom edge: brand.css:70 `.qs{inset:62px 0 26px 0}` (built 4.5, lead r4)
    static let coachTitle = TextStyleToken(size: 23, lineHeight: 27.6, weight: .semibold, emphasis: .semibold, tracking: -0.35, monospaced: false)  // `.coach h5{font:600 23px/1.2;letter-spacing:-.35px}`
    static let coachBody = TextStyleToken(size: 15.5, lineHeight: 22, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)       // `.coach p{font-size:15.5px;line-height:1.42}`
    static let capTile: CGFloat = 52               // brand.css `.caps i` 52 by 52
    static var capSign: CGFloat { 24 * signShare }  // brand.css:46 `.caps svg{width:24px}`, an SF sign of 24 x 0.7 (built 21.5 wide, drawn 15)
    static let capWidth: CGFloat = 76              // `.caps span{min-width:76px}`
    static let capGap: CGFloat = 10                // `.caps{gap:10px}`: centres 86 apart
    static let capInnerGap: CGFloat = 7            // `.caps span{gap:7px}`
    static let capHintGap: CGFloat = 2             // `.caps span small{margin-top:-5px}` under the 7 gap
    static let capName = TextStyleToken(size: 14, lineHeight: 18, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)   // `.caps span b` 14, 600
    static let capHint = TextStyleToken(size: 11.5, lineHeight: 15, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)  // `.caps span small` 11.5
    static let keyRadius: CGFloat = 12             // brand.css `.fsb span` border-radius 12
    static let keyLine: CGFloat = 0.5              // brand.css `.fsb span` inset 0.5 hairline in var(--line)
    static let markSize: CGFloat = 108             // the medallion on step 1 (g0.mjs `aicon(108)`)
    static let markSmall: CGFloat = 72             // the same mark above the arriving list
    static let mainButton = PhoneMetrics.barButton // 52: the one main button
    static let textButton = PhoneMetrics.roundButton // 44: the quiet second action, and every key of the foot
    static let frameSide: CGFloat = 204   // kit.css:101 `.brk{width:204px;height:204px}` (6a, lead r5 QS10)
    static let frameBracket: CGFloat = 36 // kit.css:101 `.brk u{width:36px;height:36px}` (6a, lead r5 QS10)
    static let frameStroke: CGFloat = 3.5 // kit.css:101 `.brk u{border:3.5px solid}` (6a, lead r5 QS10)
    static let frameRadius: CGFloat = 16  // kit.css:102 `.brk u` radius 16 (6a, lead r5 QS10)
    static let blockGap = WhooshSpacing.s12        // mark, title and line spacing unit
    static let footBottom = WhooshSpacing.s24      // under the main button
    static let arrivalStepMs = 45                  // one account lands every 45 ms (30 accounts: about 1.4 s)
    static let arrivalRise: CGFloat = 8            // a landing row rises this far
    static let welcomeCardInset: CGFloat = 28      // brand.css `.wcard{left:28px;right:28px}`
    static let welcomeCardWidth: CGFloat = 346     // the drawn phone (402) less the two insets: the card's width on any wider space (the Duo board draws no quick start)
    static let contentMaxWidth: CGFloat = 480      // text and card width on a wide phone
    static let cardRadius: CGFloat = 26            // the coach card and the add card (g0.mjs `.coach`, `.addc`)
    static let cardPad = WhooshSpacing.s20         // inside a card
    static let sampleRadius: CGFloat = 14          // an opaque sample line on the stage
    static let dot: CGFloat = 6                    // one of the ten step dots
    static let stepDotGap: CGFloat = 6             // `.fsdots{gap:6px}`
    static let dotOffOpacity = 0.55                // `.fsdots i{opacity:.55}` (a dot, no text)
    static let dotOn: CGFloat = 14                 // the current step's dot, a short pill (brand.css `.fsdots.pill i.on{width:14px}`)
    static let fieldHeight: CGFloat = 50           // the add card's two fields (brand.css `.inp{height:50px}`)
    static let addWatchMs = 100                    // the add path's watch looks this often at the engine's answer
    static let addWatchTicks = 1200                // and gives up after 1200 looks (120 s, above the engine's own detect and check limits)
    static let liftSink: CGFloat = 12
    /// Screen 1's four aurora clouds around the medallion's centre (g0.mjs frame 1: `au(1, 20, 150, 250)`, `au(2, 150, 140, 250)`,
    /// `au(3, 150, 250, 230)`, `au(4, 30, 260, 230)` on a 402 pt frame whose medallion centre is at 201, 320): centre offsets and sizes.
    static let glowSpots: [(x: CGFloat, y: CGFloat, size: CGFloat)] = [(-56, -45, 250), (74, -55, 250), (64, 45, 230), (-56, 55, 230)]
    /// brand.css `.au` mask: solid to 8 %, 55 % at 46 %, gone at the edge (a mask's alpha, not a colour)
    static let glowFade: [Gradient.Stop] = [.init(color: .black, location: 0.08), .init(color: .black.opacity(0.55), location: 0.46), .init(color: .clear, location: 1)]
    /// Steps 2 to 9: the clouds behind the card's top-left corner (g0.mjs `glowDots`: left, top, size of au1 to au4) and their strength
    static let coachGlowSpots: [(x: CGFloat, y: CGFloat, size: CGFloat)] = [(-70, -150, 300), (110, -176, 310), (190, -128, 280), (-30, -104, 250)]
    static let coachGlowOpacity = 0.8              // brand.css `.cwrap .au{opacity:.8}`
    static let noticeMark: CGFloat = 38            // 8a: the app's mark on a banner (kit.css `.ntf .aicon`)
    static let noticeMarkQuiet: CGFloat = 30       // 8a: on a quiet line (kit.css `.ntf.q .aicon --z:30px`)
    static let sampleUpdates = 4                   // 8a: the sample's group of updates (g0.mjs step9: "4 updates"), sample data
    static let cameraLight = UnitPoint(x: 0.5, y: 0.42)   // brand.css `.camfull`: radial-gradient(circle at 50% 42%, …)
    static let cameraLightReach: CGFloat = 560      // where the light has faded to the dark ground (brand.css `.camfull` ends its light at 72 %)
    static let veilBlur: CGFloat = 7               // brand.css `.veil{backdrop-filter: blur(7px)}`: the inbox under the veil              // the coach card sinks this far as it leaves (g0.mjs LIFT: "it sinks 12 pt")
}
