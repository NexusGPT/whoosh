import SwiftUI

/// The sizes of steps 7, 8 and 8a, as the drawing gives them (g0.mjs frames 7, 8, 8a; brand.css rules named on each line). One place each; split
/// from WelcomePhoneMetrics.swift to keep each file within its line limit.
extension WelcomeMetrics {
    // screen 6 (g0.mjs frame 6, brand.css `.qcol`, `.addc`, `.inp`, `.btn`, `.gr`)
    static let chipGap: CGFloat = 5                // `.lchip{gap:5px}`
    static let fieldCaptionPlain = TextStyleToken(size: 12.5, lineHeight: 16, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)  // `.smp .s3l` 12.5
    static let welcomeTitle = TextStyleToken(size: 34, lineHeight: 37.4, weight: .bold, emphasis: .bold, tracking: -0.8, monospaced: false)   // `.wcard h4` 700 34/1.1
    static let welcomeBodyWidth: CGFloat = 290     // `.wcard p{max-width:290px}`
    static let tryFieldHeight: CGFloat = 52        // step 2's search field (brand.css `.sfld{height:52px}`)
    static let stageSlide: CGFloat = 12            // the stage's slide in the direction of travel at a step change (lead's motion design)
    static let wordsRise: CGFloat = 8              // the card's new words come in from 8 pt lower
    static let fadeOutShare = 1.0 / 3              // the old words and stage go out over the first third of the step change (lead, 20 Nov)
    static let wordsBleed: CGFloat = 40            // the words' box clips only at its foot: room left and right and above for shadows
    static let legendDisc: CGFloat = 22            // brand.css `.leg b` 22 by 22
    static let legendNumber = TextStyleToken(size: 12, lineHeight: 16, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)   // `.leg b` 12 600
    static let foundPadY: CGFloat = 5              // brand.css `.found{padding:5px 10px}`
    static let addMargin: CGFloat = 14             // `.qcol{left:14px;right:14px}`
    static let addPadTop: CGFloat = 22             // `.addc{padding:22px 20px 18px}`
    static let addPadSide: CGFloat = 20
    static let addPadBottom: CGFloat = 18
    static let fieldCaption = TextStyleToken(size: 12.5, lineHeight: 16, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)  // `.addc .cap`
    static let mainRadius: CGFloat = 16            // `.btn{border-radius:16px}`
    static let scanTile: CGFloat = 29              // `.gi` 29
    static let scanSign: CGFloat = 19              // `.gi svg` 19
    static let scanTitle = TextStyleToken(size: 16.5, lineHeight: 21, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)    // `.gr` 16.5
    // 8a's wall (g0.mjs `step9`, brand.css `.s1 .wall`, `.ntf`, `.ngrp`)
    static let wallStops: [CGFloat] = [0, 0.46, 0.78, 1]   // `linear-gradient(165deg, au1, au2 46%, au3 78%, au4)`
    static let wallFrom = UnitPoint(x: 0.37, y: 0)         // 165 deg: down, leaning to the right
    static let wallTo = UnitPoint(x: 0.63, y: 1)
    static let wallTop: CGFloat = 120              // the cards' column `top:120px`
    static let wallSide: CGFloat = 14              // `left:14px;right:14px`
    static let wallGap: CGFloat = 9                // `gap:9px`
    static let noticeGap: CGFloat = 11             // `.ntf{gap:11px}`
    static let noticeShadow: CGFloat = 12          // `.ntf` shadow 0 8px 24px: radius half the CSS blur
    static let noticeShadowY: CGFloat = 8
    static let groupRadius: CGFloat = 16           // `.ngrp{border-radius:16px}`
    static let groupPadY: CGFloat = 9              // `.ngrp{padding:9px 14px}`
    static let groupLine = 0.75                    // `.ngrp` dashed border rgba(255,255,255,.75)
    static let groupNote = TextStyleToken(size: 14, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.ngrp em` 14, 400
    // step 8 (g0.mjs frame 8, brand.css `.orow`, `.pop2`, `.draftx`)
    static let stageTitle = TextStyleToken(size: 22, lineHeight: 26.4, weight: .semibold, emphasis: .semibold, tracking: -0.2, monospaced: false)  // `.stg-t` 600 22/1.2
    static let metRing: CGFloat = 2                // `.stg-l i{box-shadow:inset 0 0 0 2px}`
    static let rowTile: CGFloat = 30               // `.orow .oi` 30 by 30
    static let rowTileRadius: CGFloat = 8          // `.orow .oi{border-radius:8px}`
    static var rowSign: CGFloat { 17 * signShare }  // brand.css:52 `.orow .oi svg` 17, an SF sign of 17 x 0.7 (built 16 wide, drawn 11)
    static let rowIconGap: CGFloat = 12            // `.orow{gap:12px}`
    static let actText = TextStyleToken(size: 14, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.act`, `.okw` 14
    static let rowGap: CGFloat = 10                // `.orow .tl2{gap:10px}`
    static let rowPadY: CGFloat = 9                // `.orow{padding:9px 0}`
    static let valueHeight: CGFloat = 32           // `.pop2{height:32px}`
    static let pillRadius: CGFloat = 9             // `.pop2{border-radius:9px}`
    static let pillPadLead: CGFloat = 11           // `.pop2{padding:0 5px 0 11px}`
    static let pillPadTrail: CGFloat = 5
    static let pillGap: CGFloat = 7                // `.pop2{gap:7px}`
    static let pillMarkRadius: CGFloat = 5         // `.pop2 i{border-radius:5px}`
    static let pillSign: CGFloat = 11              // `.pop2 i svg{width:11px}`
    static let pillText = TextStyleToken(size: 14.5, lineHeight: 19, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.pop2` 14.5
    static let exampleTag = TextStyleToken(size: 11, lineHeight: 14, weight: .semibold, emphasis: .semibold, tracking: 0.5, monospaced: false)  // `.smptag` 11, letter-spacing .5
    static let draftMarkHeight: CGFloat = 24       // `.draftx .dm{height:24px}`
    static let draftMarkPadX: CGFloat = 9          // `.draftx .dm{padding:0 9px}`
    static let draftMarkTint = 0.16                // `.draftx .dm{background:rgba(255,255,255,.16)}`
    // the coach card's inner spaces (lead r4: the lines looser than drawn), each from brand.css
    static let coachHeadGap: CGFloat = 6           // brand.css:32 `.coach h5{margin:6px 0 6px}`: the kicker to the title, the title to the line
    static let coachExtraTop: CGFloat = 12         // brand.css:34 `.cx{margin-top:12px}`: the line to what the step adds
    static let coachDotsTop: CGFloat = 14          // brand.css:35 `.fsd{margin:14px 0 12px}`: the words to the dots
    static let coachKeysTop: CGFloat = 12          //   and the dots to the keys
    static let rowSmall = TextStyleToken(size: 13, lineHeight: 16, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // brand.css:52 `.orow small{font-size:13px}` as the drawing renders it: rows 66 apart, two lines 16 apart (lead r9, match-local27/071)
    /// A 44 touch target around a 32 drawn value (`.pop2`, `.act` 32 tall): the key keeps its 44 to the touch, the row lays out the drawn 32
    static var touchSlack: CGFloat { (PhoneMetrics.roundButton - valueHeight) / 2 }
    /// A drawn sign is a 24-unit drawing in a CSS box (g0.mjs `ar`: `M5 12h14`, its glyph about 17 of the 24 units with its line); an SF sign's glyph
    /// fills about its point size. A sign drawn in a box of b points is an SF sign of b x 0.7 (lead r4's pictures: drawn over built glyph 0.70 on
    /// step 3's arrows, 0.69 on step 7's sorting sign, 0.72 on the card's small title).
    static let signShare: CGFloat = 0.7
    static let neverGap: CGFloat = 8               // brand.css:54 `.never{gap:8px}`
    static let neverTop: CGFloat = 10              //   `.never{padding-top:10px}`
    static var neverSign: CGFloat { 17 * signShare }   //   `.never svg{width:17px}`
    static var kickSign: CGFloat { 14 * signShare }    // brand.css:31 `.kick svg{width:14px;height:14px;stroke-width:2}`: the card's small title's sign
    // steps 7 and 8's stage (g0.mjs frames 7, 8: `col(inner, t)` stands t under the stage's top; the built stage already starts 16 down,
    // WelcomeCoachScreen's `.padding(.top, WhooshSpacing.s16)`)
    static let aiStageTop: CGFloat = 40 - 16       // g0.mjs:62 `col(…, 40)`
    static let repliesDraftTop: CGFloat = 52 - 16  // g0.mjs:63 `col(…, 52)`
    // step 5's diagram, the accepted frame (index.html figure s5; brand.css:135-144)
    static let privacyTop: CGFloat = 44            // `.pv{top:50%;transform:translateY(-56%)}`: measured on its rendering (lead's match-local7b/067), the phone's box 122.5 from the screen's top, built 78.5
    static let macWidth: CGFloat = 160             // `.pdev.mac{width:160px}`
    static let macPadY: CGFloat = 14               // `.pdev.mac{padding:14px 10px}`
    static let notchWidth: CGFloat = 38            // `.pdev .isl2{width:38px;height:8px;top:9px}`
    static let notchHeight: CGFloat = 8
    static let notchTop: CGFloat = 9
    static let macBaseOverhang: CGFloat = 14       // `.pdev .base{left:-14px;right:-14px;bottom:-11px}`
    static let macBaseDrop: CGFloat = 11
    static let linkOverhang: CGFloat = 6           // `.plink::before{left:-6px;right:-6px}`
    static var linkSign: CGFloat { 17 * signShare } // `.plink svg{width:17px}`
    static var pitSign: CGFloat { 17 * signShare }  // `.pit svg{width:17px}`
    static var offSign: CGFloat { 16 * signShare }  // `.poff svg{width:16px}`
    // lead r5, steps 2 to 4's stage (g0.mjs:55-57 `col(inner, t)`, brand.css:42 `.smptag{top:10px}`), over the stage's own 16 (WelcomeCoachScreen)
    static let sampleColTop: CGFloat = 46 - 16     // steps 2 and 3: `col(…)` 46 under the stage's top
    static let labelsColTop: CGFloat = 34 - 16     // step 4: `col(…, 34)`
    static let sampleTagTop: CGFloat = 10 - 16     // "SAMPLE MAIL" 10 under the stage's top
    static let nodesFoot: CGFloat = 4              // g0.mjs:57 the nodes' row `padding:0 10px 4px`
    static let phoneNameBottom: CGFloat = 27       // brand.css:139 `.pdev>b{position:absolute;bottom:-27px}`: under the box, outside the layout
    static let macNameBottom: CGFloat = 36         //   `.pdev.mac>b{bottom:-36px}`
    static let stageLine = TextStyleToken(size: 15.5, lineHeight: 18.6, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // brand.css:57 `.stg-l{font-size:15.5px}` on its normal line; the 20 dot sets the row
    // lead r5, screen 6's card (brand.css:63-64)
    static let addTitleGap: CGFloat = 4            // `.addc h5{margin:0 0 4px}`
    static let addLeadGap: CGFloat = 14            // `.addc>p{margin:0 0 14px}`
    // `.addc .cap{margin:2px 0 6px}`: its 2 collapses into the margin above it
    static let addCapGap: CGFloat = 6
    static let addFieldGap: CGFloat = 10           // `.addc .inp{margin:0 0 10px}`
    static let addHintGap: CGFloat = 12            // `.addc .hint{margin:0 0 12px}`
    static let addButtonTop: CGFloat = 6           // `.addc .btn{margin:6px 0 0}`
    static var addManualTop: CGFloat { 2 - (textButton - addManualHeight) / 2 }    // g0.mjs:59 `margin:2px 0 -6px` on kit.css:33's 40 tall `.btn.t`, built 44 to the touch
    static var addManualFoot: CGFloat { -6 - (textButton - addManualHeight) / 2 }
    static let addManualHeight: CGFloat = 40       // kit.css:33 `.btn.t{height:40px}`
    static let addColTop: CGFloat = 76 - 62        // brand.css:74 `.qcol{top:76px}` on a screen whose safe area starts at 62
    static let addLead = TextStyleToken(size: 15, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.addc>p{font-size:15px}`, normal line
    static let addHint = TextStyleToken(size: 13, lineHeight: 17.6, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.addc .hint{font-size:13px;line-height:1.35}`
    // lead r5, 6a (g0.mjs:60, brand.css:68 `.camt{left:24px;right:24px}`, `.under{left:14px;right:14px;bottom:40px}`)
    static let camTitleTop: CGFloat = 92 - 62      // `.camt` top 92 on a screen whose safe area starts at 62
    static let camFrameAbove: CGFloat = 110        // the frame (204, centred in `top:250px;height:260px`: 278) under the title block (about 168)
    static let camFrameBelow: CGFloat = 58         //   and the hold line's `.camt` at 540 under the frame's foot (482)
    static let camTextInset: CGFloat = 24          // `.camt{left:24px;right:24px}`
    static let camFootInset: CGFloat = 14          // `.under{left:14px;right:14px}`
    static var camNoteInset: CGFloat { camTextInset - camFootInset }
    static let camNoteGap: CGFloat = 14            // the note `margin-top:14px`
    static let camFootBottom: CGFloat = 40 - 34    // `.under{bottom:40px}` less the home area's 34 under the safe area
    // 8a's sample notices' pictures (k.mjs:78 `nico(acc, 38 | 32)`; brand.css:97 `.nico .aicon`, :125 `.ntf.q .nico .aicon{--z:14px}`; g0.mjs:44 the banner's `--z:16px`)
    static let noticeEmblem: CGFloat = 38
    static let noticeEmblemQuiet: CGFloat = 32
    static let noticeBadge: CGFloat = 16
    static let noticeBadgeQuiet: CGFloat = 14
    static let noticeBadgeRight: CGFloat = 5       // `right:-5px`
    static let noticeBadgeBottom: CGFloat = 4      // `bottom:-4px`
    static let noticeBadgeRadiusShare: CGFloat = 0.28   // `border-radius:28%`
    static let noticeBadgeRing: CGFloat = 1.5      // `box-shadow:0 0 0 1.5px` white
    // lead r7 (pairs of build c102811fb)
    static let kickText = TextStyleToken(size: 13, lineHeight: 16, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.kick`, `.fsd` 13 as drawn: the dots 17 over the keys (match-local27, steps 3 to 8)
    static let sampleSender = TextStyleToken(size: 15, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.smp .s1l`, `.ntf .n1`, `.n2` 15: the drawn card 58.5 = 11 + 18 + 17.5 + 12
    static let noticePreview = TextStyleToken(size: 15, lineHeight: 19.5, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.ntf .n3{font-size:15px;line-height:1.3}`
    static let cardSender = TextStyleToken(size: 15, lineHeight: 19, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // a sample card's first line; the card 11 + 19 + 18 + 12 = 60, as drawn (match-local36: boxes 108 to 168, 178 to 238, 248 to 308)
    static let cardSubject = TextStyleToken(size: 14.5, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // its subject line
    static let capsTop: CGFloat = 12               // g0.mjs:56 `.caps` `style="margin-top:12px"` under the third line (built 4: the tiles 12 high)
    static let nodeTitle = TextStyleToken(size: 14, lineHeight: 17, weight: .semibold, emphasis: .semibold, tracking: 0, monospaced: false)   // brand.css:48 `.node span{font-size:14px;font-weight:600}`: the caption card drawn 40 tall (match-local36/066: 160 to 200; built 41.5)
    static let nodeUnder = TextStyleToken(size: 12.5, lineHeight: 15, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // `.node span small{font-size:12.5px}` on 1.25
    static let legendText = TextStyleToken(size: 14.5, lineHeight: 18, weight: .regular, emphasis: .semibold, tracking: 0, monospaced: false)   // brand.css:49 `.leg{font-size:14.5px}` as drawn: its two lines 18 apart (match-local29/066; built 19)
    static let tryFieldRing: CGFloat = 2           // brand.css:44 `.sfld` `0 0 0 2px` halo
    static let swipeStrip: CGFloat = 128           // brand.css:129 `.swx .smp{transform:translateX(128px)}` (built 111, PhoneMetrics.swipeWidth)
    /// A scene scaled below this leaves: its smallest words (the tiles' 11.5 hint, the 11 tag) would fall under 9 points (lead, 23 Nov)
    static let sceneMinScale: CGFloat = 0.8
    static let scenePartGap: CGFloat = 10          // the scene's column `gap:10px` (g0.mjs `col`): a dropped part takes its gap with it
    /// the least room between a scene's foot and the lesson card's top (lead, 23 Nov ruling A): the stage ends WhooshSpacing.s16 above the
    /// card (WelcomeCoachScreen's column), so every part the fit keeps stands at least this far above it; served on `iphone-welcome.scene`
    static let sceneClear: CGFloat = WhooshSpacing.s12
    /// step 3's tile panel: its inner margin (the sample card's ground, corner and shadow around the four tiles; lead, 23 Nov ruling A)
    static let swipePanelPad: CGFloat = WhooshSpacing.s12
    /// step 3: the least room between two hints side by side (lead, 24 Nov Q5: drawn 13 apart): each tile keeps half of what the column gap
    /// lacks on each side, so two hints never stand closer than this
    static let hintApart: CGFloat = WhooshSpacing.s16
    static var hintPad: CGFloat { (hintApart - capGap) / 2 }
    /// A one-line label that cannot hold its word at 13 scales down to the design's smallest text step, 11 (WhooshTypography.caption), never "..."
    static var labelMinScale: CGFloat { WhooshTypography.caption.size / PhoneType.footnote.size }
    // a sample line (brand.css:38 `.smp{padding:11px 14px 12px 16px}`)
    static let samplePadTop: CGFloat = 11
    static let samplePadTrail: CGFloat = 14
    static let samplePadBottom: CGFloat = 12
    static let samplePadLead: CGFloat = 16
    // step 1's title block (brand.css `.wcard{padding:76px 22px 16px}`, `.wcard h4{margin:2px 0 8px;font:700 34px/1.1}`)
    static let welcomeCardTop: CGFloat = 76        // the card's top to "Welcome to"
    static let kickerToTitle: CGFloat = 2          // "Welcome to" to "Whoosh": `.wcard h4` margin-top
    static let welcomeCardFoot: CGFloat = 16       // under Skip and Continue: `.wcard` padding-bottom
    static let welcomeMarkTop: CGFloat = 266       // the screen's top to the mark (g0.mjs frame 1 `.medal` top:266px; the card's top 320 = 266 + 108 / 2)
    /// The title's line is 34/1.1 = 37.4 drawn; the system font's own line at 34 is taller, and whooshText only ever adds leading:
    /// the excess is taken back, half above and half below, so the line box is the drawn one.
    static var welcomeTitleTrim: CGFloat { max(0, welcomeTitle.naturalLineHeight - welcomeTitle.lineHeight) / 2 }
    // the app's icon (b.mjs:103 `.s1 .aicon{background:url(${B.icon}) center/cover;box-shadow:0 6px 16px rgba(8,34,110,.28)}`,
    // brand.css `.aicon{border-radius:calc(var(--z)*.235)}`)
    static let iconRadiusShare: CGFloat = 0.235
    static let iconShadowY: CGFloat = 6
    static let iconShadowBlur: CGFloat = 16        // CSS blur; SwiftUI's shadow radius is half of it
    // its colour: WhooshPalette.iconShadow, rgba(8,34,110,.28) (b.mjs:103), the palette's token by grant 45 (_captures/welcomephone/outside-design-iconshadow.patch)
}
