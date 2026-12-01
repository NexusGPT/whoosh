import SwiftUI

/// The stages of steps 3 to 5 (g0.mjs frames 3 to 5; step 2's is WelcomeTryIt.swift), drawn on clear paper with OPAQUE sample lines: the Mac's sample mail
/// (FirstStartSample), the Mac's words where the fact is the same, the phone's where a phone has no keys (WelcomePhoneWords).
/// Step 3: the Mac's keys become the phone's two swipes. A line shows its Done under the finger; the four signs name what each does.
struct WelcomeSwipesStage: View {
    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s10) {
            if let l = FirstStartSample.line("m1") { WelcomeSample(line: l).scenePart(2, "row 1") }
            if let l = FirstStartSample.line("m2") {
                // the reveal is the line's own height, in the inbox's swipe colour (SwipeStrip.swift:29-32: onAccent on selection), round 20
                WelcomeSample(line: l).offset(x: WelcomeMetrics.swipeStrip)
                    .background(alignment: .leading) {
                        Label(FirstStartWords.capDone, systemImage: "checkmark").phoneText(PhoneType.subhead, emphasized: true)
                            .foregroundStyle(WhooshPalette.onAccent).padding(.leading, WhooshSpacing.s16)
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                            .background(WhooshPalette.selection)
                    }
                    .clipShape(RoundedRectangle(cornerRadius: WelcomeMetrics.sampleRadius, style: .continuous))
                    .whooshAx("iphone-welcome.swipes.reveal")   // the lesson's row (measurable, same id)
            }
            if let l = FirstStartSample.line("m3") { WelcomeSample(line: l).scenePart(1, "row 3") }
            // brand.css `.caps{display:flex;justify-content:center;gap:10px}`, on ONE opaque panel (lead, 23 Nov ruling A: no word on the dotted
            // ground). `.caps` `margin-top:12px` in a flex column with `gap:10px`: a flex gap and a margin ADD (no collapse in flex)
            WelcomeSwipePanel()
            .padding(.top, WelcomeMetrics.capsTop)
            .accessibilityElement(children: .contain).whooshAx("iphone-welcome.swipes")   // the lesson's names (measurable, same id)
            .sceneLeaves(4)   // the panel leaves after its second line (rank 3), the swiped line stays (ruling A)
        }
        .padding(.top, WelcomeMetrics.sampleColTop)   // g0.mjs:56 `col(…)`: 46 under the stage's top
        .overlay(alignment: .top) { WelcomeSampleTag().offset(y: WelcomeMetrics.sampleTagTop) }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
    }
}

/// Step 3's four tiles on ONE opaque panel, drawn with the sample lines' own ground, corner and shadow (WelcomeSampleGround): no word stands
/// on the dotted ground (owner). Each name takes its word's own width (at least the drawn 76); when the four do not fit
/// the width, the row wraps WHOLE tiles, two and two: a word is never broken nor cut (lead, 23 Nov). For the scene's fit the panel is ONE part
/// (rank 4), its second line a part before it (rank 3): on a short room the second line (Write, Search) leaves first, then the panel.
struct WelcomeSwipePanel: View {
    var body: some View {
        let frame = 2 * WelcomeMetrics.swipePanelPad + WelcomeMetrics.capsTop   // what leaves with the panel around its first line
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .top, spacing: WelcomeMetrics.capGap) {
                ForEach(WelcomeSwipeSigns.all, id: \.word) { s in WelcomeSign(sign: s).padding(.horizontal, WelcomeMetrics.hintPad).frame(maxWidth: .infinity) }
            }
            .sceneReport(4, "tiles", extra: frame).sceneNoRoom(3, "tiles line 2")
            VStack(spacing: WelcomeMetrics.capGap) {
                // two and two, each tile at the centre of the panel's half (lead, 24 Nov Q5), the hints at least WelcomeMetrics.hintApart apart
                HStack(alignment: .top, spacing: WelcomeMetrics.capGap) { ForEach(WelcomeSwipeSigns.all.prefix(2), id: \.word) { s in WelcomeSign(sign: s).padding(.horizontal, WelcomeMetrics.hintPad).frame(maxWidth: .infinity) } }
                    .sceneReport(4, "tiles", extra: frame)
                HStack(alignment: .top, spacing: WelcomeMetrics.capGap) { ForEach(WelcomeSwipeSigns.all.suffix(2), id: \.word) { s in WelcomeSign(sign: s).padding(.horizontal, WelcomeMetrics.hintPad).frame(maxWidth: .infinity) } }
                    .scenePart(3, "tiles line 2")
            }
        }
        .padding(WelcomeMetrics.swipePanelPad)
        .frame(maxWidth: .infinity)
        .background { WelcomeSampleGround() }
        .sceneBox("ground:tiles")
    }
}

/// The four signs of step 3: what it is, then how, under the sign ("Done · swipe right").
struct WelcomeSwipeSign: Equatable {
    let symbol: String
    let word: String
    let how: String
    var first = false
}

@MainActor
enum WelcomeSwipeSigns {
    static var all: [WelcomeSwipeSign] {
        [WelcomeSwipeSign(symbol: "arrow.right", word: FirstStartWords.capDone, how: WelcomePhoneWords.swipeRight, first: true),
         WelcomeSwipeSign(symbol: "arrow.left", word: FirstStartWords.capRemind, how: WelcomePhoneWords.swipeLeft),
         WelcomeSwipeSign(symbol: "square.and.pencil", word: FirstStartWords.capCompose, how: WelcomePhoneWords.thePencil),
         WelcomeSwipeSign(symbol: "magnifyingglass", word: FirstStartWords.capSearch, how: WelcomePhoneWords.theField)]
    }
}

struct WelcomeSign: View {
    let sign: WelcomeSwipeSign
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        // brand.css `.caps i{width:52px;height:52px;border-radius:12px;background:var(--keycap);box-shadow:0 1px 0 rgba(0,0,0,.18),inset 0 0 0 .5px …}`,
        // `.caps i.on{background:var(--sel);color:#fff}`, `.caps svg{width:24px}`, `.caps span{min-width:76px;gap:7px}`
        let tile = RoundedRectangle(cornerRadius: WelcomeMetrics.keyRadius, style: .continuous)
        VStack(spacing: WelcomeMetrics.capInnerGap) {
            Image(systemName: sign.symbol).font(.system(size: WelcomeMetrics.capSign)).frame(width: WelcomeMetrics.capTile, height: WelcomeMetrics.capTile)
                .foregroundStyle(sign.first ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(WhooshPalette.label))
                .background(tile.fill(sign.first ? AnyShapeStyle(WhooshPalette.selection) : AnyShapeStyle(WhooshPalette.keyCap))
                    .shadow(color: WhooshGlass.thumbShadow.color(scheme), radius: 0, y: WhooshGlass.thumbShadowY))
                .overlay(tile.strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
            // the name bold at 14, the hint grey at 11.5 just under it (`.caps span b{font-weight:600;font-size:14px}`,
            // `.caps span small{font-size:11.5px;color:var(--ink2);margin-top:-5px}`: 7 - 5 = 2 between them). No caption is ever cut (lead,
            // 20 Nov): each wraps to two lines inside its span's width, centred, at its full height.
            VStack(spacing: WelcomeMetrics.capHintGap) {
                // the name: ONE line at its own width (the span grows to it), never broken inside the word, never cut
                Text(sign.word).phoneText(WelcomeMetrics.capName).foregroundStyle(WhooshPalette.label)
                    .lineLimit(1).fixedSize(horizontal: true, vertical: false)
                    .whooshAx("iphone-welcome.swipes.word." + sign.word)   // measurable: the check reads its lines
                    .sceneBox("word:" + sign.word)
                Text(sign.how).phoneText(WelcomeMetrics.capHint).foregroundStyle(WhooshPalette.secondaryLabel)
                    .lineLimit(WelcomeMetrics.captionLines).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                    .sceneBox("word:hint/" + sign.how)
            }
        }
        .frame(minWidth: WelcomeMetrics.capWidth)
        .accessibilityElement(children: .combine)
        .whooshAx("iphone-welcome.swipes.tile." + sign.word)
    }
}

/// Step 4: your rules first, then the model; each sample line carries its label and who decided it.
struct WelcomeLabelsStage: View {
    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s10) {
            HStack(alignment: .top) {
                WelcomeNode(id: "iphone-welcome.labels.rules", symbol: "line.3.horizontal.decrease", title: FirstStartWords.yourRules, under: FirstStartWords.nodeFirst)
                WelcomeNode(id: "iphone-welcome.labels.model", symbol: "sparkles", title: FirstStartWords.nodeModel, under: WelcomePhoneWords.nodePlace)
            }
            .padding(.bottom, WelcomeMetrics.nodesFoot)   // g0.mjs:57 the nodes' row `padding:0 10px 4px`
            .scenePart(1, "circles")   // the circles leave first on a short room
            if let l = FirstStartSample.line("m9") { WelcomeSample(line: l, third: WelcomeSampleFacts.updatesChip, by: FirstStartWords.decidedByRule(FirstStartSample.ruleName)) }
            if let l = FirstStartSample.line("m4") { WelcomeSample(line: l, third: FirstStartSample.chipInvoices, by: WelcomePhoneWords.secondDecider).scenePart(2, "row 2") }
        }
        .padding(.top, WelcomeMetrics.labelsColTop)   // g0.mjs:57 `col(…, 34)`: 34 under the stage's top
        .overlay(alignment: .top) { WelcomeSampleTag().offset(y: WelcomeMetrics.sampleTagTop) }
        .accessibilityElement(children: .contain).whooshAx("iphone-welcome.sample")
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: WelcomeMetrics.sampleAt)   // the drawing fills the room above the card
    }
}

/// Step 5: what lives on this iPhone (the mail, the index); the sorting model only on the Mac's side, and only while a paired Mac sorts.
struct WelcomePrivacyStage: View {
    var body: some View {
        // the whole scene on ONE opaque ground, the sample line's (lead, 24 Nov Q1: no word on the dotted ground)
        WelcomePrivacyDiagram(mac: WelcomeSorting.now == .mac)
            .padding(WelcomeMetrics.swipePanelPad)
            .background { WelcomeSampleGround() }
            .sceneBox("ground:privacy")
            .padding(.top, WelcomeMetrics.privacyTop)
            .accessibilityElement(children: .contain).whooshAx("iphone-welcome.sample")
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: WelcomeMetrics.sampleAt)
    }
}

/// One sample message, OPAQUE (g0.mjs `.smp`): sender and time, subject, and an optional label chip with who decided it. A white card with a
/// soft shadow (brand.css `.smp{background:linear-gradient(var(--sampletint),var(--sampletint)),var(--ground);border-radius:14px;
/// box-shadow:0 2px 10px rgba(0,0,0,.10),0 0 0 .5px …}`): the tint over the page's ground, the glass shadow token, a hairline.
struct WelcomeSample: View {
    let line: FirstStartLine
    var selected = false
    var third: String? = nil
    var by: String? = nil
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        // brand.css:39-40 `.smp .s1l` 15 semibold, `.smp .s1l time{font-size:12.5px;font-weight:400;color:var(--ink2)}` (white on the selected line),
        // `.smp .s2l{font-size:14.5px}` right under it (no gap); the subject in the first ink (the drawing's .86 opacity is a faded text: not drawn)
        VStack(alignment: .leading, spacing: 0) {
            // each single line framed at its token's line height: the system never draws a text shorter than its own natural line, so the
            // card's height is the sum of the tokens, the drawn 60 (lead r12)
            HStack(alignment: .firstTextBaseline) {
                Text(verbatim: line.sender).phoneText(WelcomeMetrics.cardSender, emphasized: true).lineLimit(1).sceneBox("word:" + line.id + " sender")
                Spacer(minLength: WhooshSpacing.s8)
                // the day by the inbox list's own rule and language (PhoneTime.words; lead, 23 Nov ruling B: "Hier", never "Yesterday" on a French phone)
                Text(verbatim: WelcomeSampleFacts.day(line)).phoneText(WelcomeMetrics.fieldCaptionPlain)
                    .foregroundStyle(selected ? WhooshPalette.onAccent : WhooshPalette.secondaryLabel)
                    .whooshAx("iphone-welcome.sample.time." + line.id)   // measurable: the check reads the time's ink on the app's picture
                    .sceneBox("word:" + line.id + " day")
            }
            .frame(height: WelcomeMetrics.cardSender.lineHeight)
            Text(verbatim: line.subject).phoneText(WelcomeMetrics.cardSubject).lineLimit(1).sceneBox("word:" + line.id + " subject")
                .frame(height: WelcomeMetrics.cardSubject.lineHeight)
            if let third {
                // brand.css `.smp .s3l{margin-top:8px;gap:8px;font-size:12.5px;color:var(--ink2)}`, `.lchip{gap:5px;font-size:12.5px;font-weight:500;
                // color:var(--ink);background:var(--chip);border-radius:7px;padding:2px 8px}`: the label in a grey chip, who decided it in the second ink
                HStack(spacing: WhooshSpacing.s8) {
                    Label(third, systemImage: "tag").labelStyle(WelcomeChipLabel()).phoneText(WelcomeMetrics.fieldCaption).foregroundStyle(WhooshPalette.label)
                        .sceneBox("word:" + line.id + " chip")
                        .padding(.horizontal, WhooshSpacing.s8).padding(.vertical, WhooshSpacing.s2)
                        .background(RoundedRectangle(cornerRadius: WhooshRadius.control, style: .continuous).fill(WhooshPalette.fill))
                    if let by { Text(by).phoneText(WelcomeMetrics.fieldCaptionPlain).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1).minimumScaleFactor(WelcomeMetrics.labelMinScale).sceneBox("word:" + line.id + " by") }
                }
                .padding(.top, WhooshSpacing.s8)
            }
        }
        .foregroundStyle(selected ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(WhooshPalette.label))
        .padding(.top, WelcomeMetrics.samplePadTop).padding(.trailing, WelcomeMetrics.samplePadTrail)
        .padding(.bottom, WelcomeMetrics.samplePadBottom).padding(.leading, WelcomeMetrics.samplePadLead)   // `.smp{padding:11px 14px 12px 16px}`
        .frame(maxWidth: .infinity, alignment: .leading)
        .background {
            let shape = RoundedRectangle(cornerRadius: WelcomeMetrics.sampleRadius, style: .continuous)
            if selected {
                shape.fill(WhooshPalette.selection)
            } else {
                shape.fill(FirstStartLook.sampleTint).background(shape.fill(WhooshPalette.background))
                    .overlay(shape.strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
                    // ONE shadow for the card: without the group each layer cast its own, and the tint's shadow, under its 34 % clear part, greyed
                    // the white card (lead r4: drawn white, built grey; picture 063: 250 where the drawing is 255)
                    .compositingGroup()
                    .shadow(color: WhooshGlass.shadow.color(scheme), radius: WelcomeMetrics.sampleShadowRadius, y: WhooshGlass.shadowY)
            }
        }
        .whooshAx("iphone-welcome.sample-card." + line.id)   // measurable: the check reads each card's box (lead r9)
        .sceneBox("ground:sample " + line.id)
    }
}

/// The sample line's ground as a view, for what stands with the sample lines (step 3's tile panel): the tint over the page's ground, the
/// hairline, ONE shadow, the sample's corner: the same tokens as WelcomeSample's own ground below, nothing typed.
struct WelcomeSampleGround: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: WelcomeMetrics.sampleRadius, style: .continuous)
        shape.fill(FirstStartLook.sampleTint).background(shape.fill(WhooshPalette.background))
            .overlay(shape.strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
            .compositingGroup()
            .shadow(color: WhooshGlass.shadow.color(scheme), radius: WelcomeMetrics.sampleShadowRadius, y: WhooshGlass.shadowY)
    }
}

/// A label chip's sign and word, 5 apart (`.lchip{gap:5px}`, `.lchip svg` 13).
struct WelcomeChipLabel: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: WelcomeMetrics.chipGap) { configuration.icon.imageScale(.small); configuration.title }
    }
}

/// "SAMPLE MAIL" on every stage that shows sample lines: small, at the right, outlined (brand.css `.smptag{right:12px;font-size:10.5px;
/// font-weight:600;text-transform:uppercase;color:var(--ink2);padding:3px 7px;border-radius:6px;background:var(--sampletint);
/// box-shadow:0 0 0 .5px …}`), on the page's ground under the tint so nothing shows through.
struct WelcomeSampleTag: View {
    /// the tag's word: "Sample mail" on steps 2 to 4, "Example" over step 8's draft (lead, 24 Nov Q3: the same ground)
    var text: String = FirstStartWords.sampleMail

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: WhooshRadius.item, style: .continuous)
        Text(text).textCase(.uppercase).sceneBox("word:tag").phoneText(WhooshTypography.caption, emphasized: true)
            .foregroundStyle(WhooshPalette.secondaryLabel).padding(.horizontal, WelcomeMetrics.tagPadX).padding(.vertical, WelcomeMetrics.tagPadY)
            .background(shape.fill(FirstStartLook.sampleTint).background(shape.fill(WhooshPalette.background)))
            .overlay(shape.strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
            .sceneBox("ground:tag")
            .frame(maxWidth: .infinity, alignment: .trailing)
            .accessibilityIdentifier("iphone-welcome.sample-tag")
    }
}
