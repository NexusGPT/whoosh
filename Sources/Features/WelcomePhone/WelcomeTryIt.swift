import SwiftUI

/// Step 2's try-it (g0.mjs frame 2; the Mac's step 2, FirstStartModel.tryType): a real field on the stage. A word typed there finds the sample
/// line it MEANS by the Mac's own meaning rules (FirstStartSample.match), says so in the Mac's words ("Found by meaning: boat ≈ Sailing club"),
/// and lifts that line, selected, above the others. A word that finds nothing says so in the Mac's words, with the four words to try.
/// The match is ten short rules over sixteen sample lines: it runs on the keystroke, well under the 50 ms act budget.
enum WelcomeTry {
    /// The line under the field: found, not found (two letters at least, as the Mac), or nothing while the field holds less.
    @MainActor static func line(_ typed: String) -> String {
        let q = typed.trimmingCharacters(in: .whitespaces)
        if let hit = FirstStartSample.match(q) { return FirstStartWords.foundByMeaning(q, hit.sender) }
        return q.count >= 2 ? FirstStartWords.noSample(q) : ""
    }

    /// The sample lines the stage draws under the field (ruling S1, lead 24 Nov; the owner's picture of 08:22: 'No sample line matches “sea”'
    /// above two lines that read as results): the line found, then the others; NONE while the no-match sentence stands. Main actor.
    @MainActor static func lines(_ typed: String) -> (hit: FirstStartLine?, rest: [String]) {
        let hit = FirstStartSample.match(typed)
        if let hit { return (hit, []) }   // r7 R5.3 (the lead's picture of "yacht"): the found line alone; the others would read as results
        if typed.trimmingCharacters(in: .whitespaces).count >= 2 { return (nil, []) }
        return (hit, Array(["m13", "m4", "m2"].filter { $0 != hit?.id }.prefix(2)))
    }

    /// What the lines' ease follows: the line found, the no-match sentence, or the plain list (the lines leave and come back on it).
    @MainActor static func shown(_ typed: String) -> String {
        let l = lines(typed)
        return l.hit?.id ?? (l.rest.isEmpty ? "none" : "list")
    }
}

extension WelcomePhoneFlow {
    func tryType(_ text: String) { guard step == .search else { return }; tryText += text; tryFocused = true }
}

struct WelcomeTryStage: View {
    @Bindable var flow: WelcomePhoneFlow
    @FocusState private var focused: Bool

    var body: some View {
        let (hit, rest) = WelcomeTry.lines(flow.tryText)
        VStack(alignment: .leading, spacing: WhooshSpacing.s10) {
            field
            let line = WelcomeTry.line(flow.tryText)
            if !line.isEmpty {
                // brand.css `.found{font-size:13px;color:var(--ink2);background:var(--sampletint);border-radius:9px;padding:5px 10px;box-shadow:0 0 0 .5px …}`
                // over the page's ground: a quiet grey chip, not blue words
                Text(line).phoneText(WelcomeMetrics.kickText).foregroundStyle(WhooshPalette.secondaryLabel)   // 13 on 16 as drawn: the chip 26 (built 28 on the footnote's 18)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.horizontal, WhooshSpacing.s10).padding(.vertical, WelcomeMetrics.foundPadY)
                    .background(RoundedRectangle(cornerRadius: WelcomeMetrics.pillRadius, style: .continuous).fill(FirstStartLook.sampleTint)
                        .background(RoundedRectangle(cornerRadius: WelcomeMetrics.pillRadius, style: .continuous).fill(WhooshPalette.background)))
                    .overlay(RoundedRectangle(cornerRadius: WelcomeMetrics.pillRadius, style: .continuous).strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
                    .whooshAx("iphone-welcome.try.line")   // measurable (lead r10)
                    .sceneBox("ground:found").sceneBox("word:found")
            }
            if let hit { WelcomeSample(line: hit, selected: true).transition(.opacity) }
            ForEach(Array(rest.enumerated()), id: \.element) { i, id in
                if let l = FirstStartSample.line(id) { WelcomeSample(line: l).scenePart(rest.count - i, "result \(i + 2)") }   // the further results leave first (lead, short spaces)
            }
        }
        .animation(.easeOut(duration: Double(WhooshConstants.MOTION_MAX_MS) / 1000), value: WelcomeTry.shown(flow.tryText))
        .padding(.top, WelcomeMetrics.sampleColTop)   // g0.mjs:55 `col(…)`: 46 under the stage's top
        .overlay(alignment: .top) { WelcomeSampleTag().offset(y: WelcomeMetrics.sampleTagTop) }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .onChange(of: focused) { _, f in flow.tryFocused = f }
        .onChange(of: flow.tryFocused) { _, f in if f != focused { focused = f } }
    }

    private var field: some View {
        HStack(spacing: WhooshSpacing.s8) {
            Image(systemName: "magnifyingglass").foregroundStyle(WhooshPalette.secondaryLabel)
            TextField(FirstStartWords.searchPlaceholder, text: $flow.tryText)
                .phoneText(PhoneType.body).focused($focused).submitLabel(.search).autocorrectionDisabled()
                .onSubmit { focused = false; flow.tryFocused = false }
                .accessibilityIdentifier(WelcomeControls.tryField.ax)
                .sceneBox("word:field")
            if !flow.tryText.isEmpty, flow.tryFocused {
                Button { flow.tryText = "" } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(WhooshPalette.tertiaryLabel) }
                    .buttonStyle(PressStyle()).frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton)
                    .accessibilityLabel(Words.text(WelcomeControls.tryClear.label)).accessibilityIdentifier(WelcomeControls.tryClear.ax)
            }
            if flow.tryFocused {
                Button { focused = false; flow.tryFocused = false } label: {
                    Text(Words.text(WelcomeControls.tryDone.label)).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.selection)
                        .padding(.horizontal, WhooshSpacing.s12).frame(minHeight: PhoneMetrics.roundButton)
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier(WelcomeControls.tryDone.ax)
            }
        }
        .padding(.leading, WhooshSpacing.s14).frame(height: WelcomeMetrics.tryFieldHeight)   // brand.css `.sfld{height:52px}`
        .whooshAx("iphone-welcome.try.box")   // the lesson's field (measurable)
        .background(Capsule().fill(WhooshPalette.background))
        // brand.css:44 `.sfld{box-shadow:var(--barsh),0 0 0 2px rgba(10,132,255,.35)}`: the halo is the drawn field's own ring, at rest too
        .overlay(Capsule().strokeBorder(WhooshPalette.focusHalo, lineWidth: WelcomeMetrics.tryFieldRing))
        .sceneBox("ground:field")
    }
}

/// Under the coach's line (which ends on "Try it: type a word.", WelcomeCoachCard.line): where search opens on a phone.
struct WelcomeTryLines: View {
    var body: some View { WelcomeExtraLine(text: WelcomePhoneWords.searchFoot) }
}
