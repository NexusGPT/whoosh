import SwiftUI

/// Step 7's stage (g0.mjs frame 7, brand.css `.stg-t{font:600 22px/1.2;letter-spacing:-.2px}`, `.stg-l{gap:11px;font-size:15.5px}`,
/// `.stg-l i{width:20px;height:20px;border-radius:50%;box-shadow:inset 0 0 0 2px var(--ink2)}`, `.stg-l i.met{background:var(--ink)}`):
/// "Sorted, written, found." and the three things the AI does, the Mac's words, each with a dot: filled in the first ink when that need is met
/// (the same values as the card's rows), a ring when it is not.
struct WelcomeAIStage: View {
    var body: some View {
        let v = WelcomeAINeeds.values(AppModel.shared)
        VStack(alignment: .leading, spacing: WhooshSpacing.s10) {
            Text(AISetupWords.stageTitle).phoneText(WelcomeMetrics.stageTitle).foregroundStyle(WhooshPalette.label).sceneBox("word:title").scenePart(1, "title")
            line(v[0].met, AISetupWords.stageSorting)
            line(v[2].met, AISetupWords.stageWriting)
            line(v[1].met, AISetupWords.stageSearch)
        }
        // the title and the three lines on ONE opaque ground, the sample line's (lead, 24 Nov Q2: no word on the dotted ground)
        .padding(WelcomeMetrics.swipePanelPad)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background { WelcomeSampleGround() }
        .sceneBox("ground:ai")
        .padding(.top, WelcomeMetrics.aiStageTop)   // g0.mjs frame 7 `col(…, 40)`: the title 40 under the stage's top (built 24 higher)
        .accessibilityElement(children: .contain).whooshAx("iphone-welcome.sample")
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: WelcomeMetrics.sampleAt)
    }

    private func line(_ met: Bool, _ text: String) -> some View {
        HStack(spacing: WelcomeMetrics.noticeGap) {
            Circle().fill(met ? AnyShapeStyle(WhooshPalette.label) : AnyShapeStyle(Color.clear))
                .overlay { if !met { Circle().strokeBorder(WhooshPalette.secondaryLabel, lineWidth: WelcomeMetrics.metRing) } }
                .frame(width: WhooshSpacing.s20, height: WhooshSpacing.s20)
            Text(text).phoneText(WelcomeMetrics.stageLine).foregroundStyle(WhooshPalette.label).sceneBox("word:" + text)
        }
        .frame(minHeight: WhooshSpacing.s20)
    }
}

/// Step 8's stage: the example draft, in the Mac's words. Drawn (g0.mjs frame 8, brand.css `.draftx{border-radius:14px;background:rgba(20,22,30,.82);
/// padding:14px 16px;color:#fff;font-size:15.5px;line-height:1.45}`, `.draftx .dm{height:24px;border-radius:12px;padding:0 9px;
/// background:rgba(255,255,255,.16);font-size:13px;font-weight:600}`): a DARK card, its words light, the Draft mark on a lighter chip. Built in the
/// two inks swapped (the first ink as the card, the page's ground as its words: the undo capsule's rule), opaque. "EXAMPLE" stands small at the right
/// (the drawing's `.smptag` with no ground, 11 with 0.5 letter spacing), in the first ink (no faded word).
struct WelcomeRepliesStage: View {
    var body: some View {
        // "EXAMPLE" at the stage's top right (`.smptag{top:10px;right:12px}`), the draft 52 under the stage's top (g0.mjs frame 8 `col(…, 52)`;
        // built 13.5 higher, under "EXAMPLE" in the flow)
        VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                Label(RepliesStepWords.draftMark, systemImage: "sparkles").phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.onAccent)
                    .padding(.horizontal, WelcomeMetrics.draftMarkPadX).frame(height: WelcomeMetrics.draftMarkHeight)
                    .background(Capsule().fill(WhooshPalette.onAccent.opacity(WelcomeMetrics.draftMarkTint)))
                Text(RepliesStepWords.exampleGreeting).phoneText(WelcomeMetrics.coachBody).foregroundStyle(WhooshPalette.onAccent).sceneBox("word:greeting")
                Text(RepliesStepWords.exampleText).phoneText(WelcomeMetrics.coachBody).foregroundStyle(WhooshPalette.onAccent).fixedSize(horizontal: false, vertical: true).sceneBox("word:draft")
            }
            .padding(.horizontal, WhooshSpacing.s16).padding(.vertical, WhooshSpacing.s14).frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: WelcomeMetrics.sampleRadius, style: .continuous).fill(WhooshPalette.draftCard))   // brand.css:58 `.draftx` dark slate, opaque (grant 43: the token by _captures/welcomephone/outside-design-draftcard.patch)
            .accessibilityIdentifier("iphone-welcome.replies.draft-card")
            .sceneBox("ground:draft")
            .padding(.top, WelcomeMetrics.repliesDraftTop)
        }
        // "EXAMPLE" drawn as steps 2 to 4 draw their tag: on its own opaque ground (lead, 24 Nov Q3)
        .overlay(alignment: .top) {
            WelcomeSampleTag(text: RepliesStepWords.example).offset(y: WelcomeMetrics.sampleTagTop)
                .frame(maxWidth: .infinity, alignment: .trailing)
        }
        .accessibilityElement(children: .contain).whooshAx("iphone-welcome.sample")
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: WelcomeMetrics.sampleAt)
    }
}

/// One need or choice: a sign, what it is, the line under it, and its value on the title line.
struct WelcomeNeedRow: View {
    let symbol: String?
    let what: String
    let line: String
    var value: String? = nil
    /// what is missing, in the AI settings' amber words, under the line (step 7: "Whoosh marks what is missing")
    var warn: String? = nil
    /// a state that is met ("Ready", "Connected"): drawn green (g0.mjs `okw`)
    var ok = false
    /// a plain state word in the second ink ("off" on step 5)
    var quiet = false

    /// the row's key on its title line (the drawing's `act p`), when the row has one
    var key: WelcomeControl? = nil
    var act: () -> Void = {}
    /// the row's measured id ("" for none): step 7's rows are measured by the driven check (ruling A3, one divider length)
    var ax = ""

    /// As drawn (g0.mjs `orow2`, brand.css `.orow .oi{width:30px;height:30px;border-radius:8px;background:var(--chip);color:var(--ink2)}`,
    /// `.orow b` 15 semibold, `.okw{font-size:14px;font-weight:600;color:var(--green)}`, `.orow small` 13, a hairline over the row): the sign on
    /// its tile, the name and its value or key on one line, the line under them. A key that cannot share the line goes under it, whole.
    var body: some View {
        HStack(alignment: .top, spacing: WelcomeMetrics.rowIconGap) {
            if let symbol {
                Image(systemName: symbol).font(.system(size: WelcomeMetrics.rowSign)).foregroundStyle(WhooshPalette.secondaryLabel)
                    .frame(width: WelcomeMetrics.rowTile, height: WelcomeMetrics.rowTile)
                    .background(RoundedRectangle(cornerRadius: WelcomeMetrics.rowTileRadius, style: .continuous).fill(WhooshPalette.fill))
            }
            // the line right under the 32 title line (`.orow .tl2{min-height:32px}`, `.orow small{font-size:13px;line-height:1.3}`): 9 + 32 + 16.9 + 9
            VStack(alignment: .leading, spacing: 0) {
                ViewThatFits(in: .horizontal) {
                    HStack(alignment: .center, spacing: WelcomeMetrics.rowGap) { title; Spacer(minLength: WelcomeMetrics.rowGap); trailing }
                    VStack(alignment: .leading, spacing: WhooshSpacing.s6) { title; trailing }
                }
                .frame(minHeight: WelcomeMetrics.valueHeight)
                // ruling A2: a row shows one state; an empty line (the search model while it downloads) draws nothing
                if !line.isEmpty {
                    Text(line).phoneText(WelcomeMetrics.rowSmall).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true)
                }
                if let warn { Text(warn).phoneText(WelcomeMetrics.rowSmall).foregroundStyle(WhooshPalette.warning).fixedSize(horizontal: false, vertical: true) }
            }
        }
        // ruling A3 (the owner's picture of 11:00: the divider under Sorting ended short): every row, so its hairline, takes the list's whole
        // width, whatever its words' width. A proposal of the container, never a measure of this row.
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.vertical, WelcomeMetrics.rowPadY)
        .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WelcomeMetrics.keyLine) }
        .modifier(WelcomeRowAx(ax: ax))
    }

    /// The row with its key and measured id (step 7's Sorting line, ruling A1). Main actor (a View's value).
    func keyed(_ key: WelcomeControl?, ax: String, act: @escaping () -> Void) -> WelcomeNeedRow {
        var row = self
        row.key = key; row.ax = ax; row.act = act
        return row
    }

    private var title: some View { Text(what).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.label).fixedSize() }

    @ViewBuilder private var trailing: some View {
        if let key {
            Button(action: act) {   // `.act.p{height:32px;border-radius:9px;padding:0 12px;font-size:14px;background:var(--accent);color:#fff}`
                Text(Words.text(key.label)).phoneText(WelcomeMetrics.actText).foregroundStyle(WhooshPalette.onAccent).lineLimit(1).fixedSize()
                    .padding(.horizontal, WhooshSpacing.s12).frame(height: WelcomeMetrics.valueHeight)
                    .background(RoundedRectangle(cornerRadius: WelcomeMetrics.pillRadius, style: .continuous).fill(WhooshPalette.accent))
                    .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).whooshAx(key.ax)
            .padding(.vertical, -WelcomeMetrics.touchSlack)   // 44 to the touch, the drawn 32 in the row's layout
        } else if let value {
            Text(value).phoneText(WelcomeMetrics.actText, emphasized: !quiet)
                .foregroundStyle(quiet ? WhooshPalette.secondaryLabel : ok ? WhooshPalette.guideOK : WhooshPalette.selection).fixedSize()
        }
    }
}


/// A row's measured id, only when it has one (step 7's rows; step 5's rows have none). Main actor (a ViewModifier).
struct WelcomeRowAx: ViewModifier {
    let ax: String

    @ViewBuilder func body(content: Content) -> some View {
        if ax.isEmpty { content } else { content.accessibilityElement(children: .contain).whooshAx(ax) }
    }
}
