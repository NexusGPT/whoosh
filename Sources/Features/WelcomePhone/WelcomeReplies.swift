import SwiftUI

/// Step 8's three choices (g0.mjs frame 8: a pill with the value and an up-down mark, brand.css `.pop2`), wired to the Mac's own quick start
/// model, RepliesStepModel: the same three values, the same writes. Continue at step 8 applies them as the Mac's Continue does
/// (RepliesStepModel.apply: off the main thread on the real engine); Skip writes nothing. A pill opens its options in place, under its row;
/// an option sets the value and closes them. One choice open at a time.
@MainActor
enum WelcomeReplies {
    enum Choice: String, CaseIterable { case draft, search, voice }

    static var model: RepliesStepModel { .shared }

    static func value(_ c: Choice) -> String {
        switch c {
        case .draft: word(model.draft)
        case .search: word(model.search)
        case .voice: RepliesStepWords.voice(model.voice.rawValue)
        }
    }

    /// Each choice's options: (the option's id word, its words).
    static func options(_ c: Choice) -> [(id: String, words: String)] {
        switch c {
        case .draft: RepliesDraftChoice.allCases.map { (id: $0.rawValue, words: word($0)) }
        case .search: RepliesSearchChoice.allCases.map { (id: $0.rawValue, words: word($0)) }
        case .voice: RepliesVoiceChoice.allCases.map { (id: String($0.rawValue), words: RepliesStepWords.voice($0.rawValue)) }
        }
    }

    static func pick(_ c: Choice, _ id: String) -> Bool {
        switch c {
        case .draft: guard let v = RepliesDraftChoice(rawValue: id) else { return false }; model.draft = v
        case .search: guard let v = RepliesSearchChoice(rawValue: id) else { return false }; model.search = v
        case .voice: guard let n = Int(id), let v = RepliesVoiceChoice(rawValue: n) else { return false }; model.voice = v
        }
        return true
    }

    static func word(_ d: RepliesDraftChoice) -> String { d == .auto ? RepliesStepWords.automatic : RepliesStepWords.onDemand }
    static func word(_ s: RepliesSearchChoice) -> String {
        switch s {
        case .sentAndInbox: RepliesStepWords.sentAndInbox
        case .inbox: RepliesStepWords.inboxOnly
        case .sent: RepliesStepWords.sentOnly
        }
    }

    static func pillId(_ c: Choice) -> String { "iphone-welcome.replies.\(c.rawValue)" }
    static func optionId(_ c: Choice, _ id: String) -> String { "iphone-welcome.replies.\(c.rawValue).\(id)" }
}

/// Step 8's rows, each with its pill; the open one shows its options under it.
struct WelcomeRepliesRows: View {
    let flow: WelcomePhoneFlow
    /// a row's name and its pill do not fit one line: every row puts its pill on its own line under the name, full width (lead, 24 Nov Q3:
    /// "Cherch / er dans"). Set by the first row that needs it, kept for the width; a new width asks again.
    @State private var stacked = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            row(.draft, RepliesStepWords.draftRow, line: nil)
            row(.search, RepliesStepWords.searchRow, line: WelcomePhoneWords.searchCaption)
            row(.voice, RepliesStepWords.voiceRow, line: RepliesStepWords.voiceCaption)
        }
        .animation(.easeOut(duration: Double(WhooshConstants.MOTION_MAX_MS) / 1000), value: flow.openChoice)
        .onPreferenceChange(WelcomeRowsStackKey.self) { s in if s, !stacked { stacked = true } }
        .onGeometryChange(for: CGFloat.self, of: { $0.size.width }) { _ in stacked = false }
    }

    /// The name and its pill: on one line when the name stands whole (one line at its width) beside the pill, else the pill under it, full width.
    @ViewBuilder private func head(_ c: WelcomeReplies.Choice, _ what: String) -> some View {
        let name = Text(what).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.label).whooshAx(WelcomeReplies.pillId(c) + ".label")
        let under = VStack(alignment: .leading, spacing: WhooshSpacing.s6) {
            name.fixedSize(horizontal: false, vertical: true)
            WelcomePill(text: WelcomeReplies.value(c), open: flow.openChoice == c.rawValue, ax: WelcomeReplies.pillId(c), wide: true) { flow.toggleChoice(c) }
        }
        if stacked {
            under
        } else {
            ViewThatFits(in: .horizontal) {
                HStack(alignment: .center, spacing: WelcomeMetrics.rowGap) {
                    name.lineLimit(1).fixedSize()
                    Spacer(minLength: WelcomeMetrics.rowGap)
                    WelcomePill(text: WelcomeReplies.value(c), open: flow.openChoice == c.rawValue, ax: WelcomeReplies.pillId(c)) { flow.toggleChoice(c) }
                }
                .frame(minHeight: WelcomeMetrics.valueHeight)
                under.preference(key: WelcomeRowsStackKey.self, value: true)
            }
        }
    }

    /// One row as drawn (g0.mjs `orow` / `orow2`, brand.css `.orow{padding:9px 0;box-shadow:inset 0 .5px 0 var(--line)}`, `.orow .tl2{min-height:32px}`):
    /// a hairline over it, the name (`.orow b` 15 semibold) and its pill on one line, the hint under them across the row (`.orow small` 13).
    @ViewBuilder private func row(_ c: WelcomeReplies.Choice, _ what: String, line: String?) -> some View {
        // the hint right under the name's 32 line (`.orow small{line-height:1.3}`, no gap): a row is 9 + 32 + 9 = 50, with a hint 9 + 32 + 16.9 + 9
        VStack(alignment: .leading, spacing: 0) {
            head(c, what)
            if let line { Text(line).phoneText(WelcomeMetrics.rowSmall).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true) }
            if flow.openChoice == c.rawValue {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: WhooshSpacing.s6) { options(c) }
                    VStack(alignment: .leading, spacing: WhooshSpacing.s6) { options(c) }
                }
                .padding(.top, WhooshSpacing.s4)
                .transition(.opacity)
            }
        }
        .padding(.vertical, WelcomeMetrics.rowPadY)
        .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WelcomeMetrics.keyLine) }
    }

    /// The open choice's options, each whole on its key (one line at its own width).
    @ViewBuilder private func options(_ c: WelcomeReplies.Choice) -> some View {
                    ForEach(WelcomeReplies.options(c), id: \.id) { o in
                        let on = o.words == WelcomeReplies.value(c)
                        Button { flow.pickChoice(c, o.id) } label: {
                            Text(o.words).phoneText(PhoneType.footnote, emphasized: on).foregroundStyle(on ? WhooshPalette.onAccent : WhooshPalette.label)
                                .lineLimit(1).fixedSize()
                                .padding(.horizontal, WhooshSpacing.s10).frame(minHeight: PhoneMetrics.roundButton)
                                .background(Capsule().fill(on ? AnyShapeStyle(WhooshPalette.selection) : AnyShapeStyle(WhooshPalette.fill)))
                        }
                        .buttonStyle(PressStyle()).accessibilityIdentifier(WelcomeReplies.optionId(c, o.id))
                    }
    }
}

/// The value pill (brand.css `.pop2{height:32px;border-radius:9px;padding:0 5px 0 11px;font-size:14.5px;background:var(--chip);
/// box-shadow:inset 0 0 0 .5px var(--line)}`, `.pop2 i{width:20px;height:20px;border-radius:5px;background:var(--accent)}`): drawn 32 tall,
/// 44 tall to the touch; the value is never cut (one line at its own width).
struct WelcomePill: View {
    let text: String
    let open: Bool
    let ax: String
    /// on its own line under the row's name: the full width, the sign at the right end
    var wide = false
    let action: () -> Void

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: WelcomeMetrics.pillRadius, style: .continuous)
        Button(action: action) {
            HStack(spacing: WelcomeMetrics.pillGap) {
                Text(text).phoneText(WelcomeMetrics.pillText).foregroundStyle(WhooshPalette.label).lineLimit(1).fixedSize(horizontal: true, vertical: false)
                if wide { Spacer(minLength: 0) }
                Image(systemName: "chevron.up.chevron.down").font(.system(size: WelcomeMetrics.pillSign, weight: .bold)).foregroundStyle(WhooshPalette.onAccent)
                    .frame(width: WhooshSpacing.s20, height: WhooshSpacing.s20)
                    .background(RoundedRectangle(cornerRadius: WelcomeMetrics.pillMarkRadius, style: .continuous).fill(WhooshPalette.accent))
            }
            .padding(.leading, WelcomeMetrics.pillPadLead).padding(.trailing, WelcomeMetrics.pillPadTrail).frame(height: WelcomeMetrics.valueHeight)
            .background(shape.fill(open ? WhooshPalette.mine : WhooshPalette.fill))
            .overlay(shape.strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
            .frame(minHeight: PhoneMetrics.roundButton)
            .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).whooshAx(ax)   // measurable: the check reads the three pills' pitch (drawn 50)
        .padding(.vertical, -WelcomeMetrics.touchSlack)   // 44 to the touch, the drawn 32 in the row's layout
    }
}

struct WelcomeRowsStackKey: PreferenceKey {
    static let defaultValue = false
    static func reduce(value: inout Bool, nextValue: () -> Bool) { value = value || nextValue() }
}

extension WelcomePhoneFlow {
    func toggleChoice(_ c: WelcomeReplies.Choice) { guard step == .replies else { return }; openChoice = openChoice == c.rawValue ? "" : c.rawValue }
    func pickChoice(_ c: WelcomeReplies.Choice, _ id: String) {
        guard step == .replies, openChoice == c.rawValue, WelcomeReplies.pick(c, id) else { return }
        openChoice = ""
    }
}
