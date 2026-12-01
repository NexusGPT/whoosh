import SwiftUI

/// What each coach step (2 to 5, 7, 8, 8a) shows: its card's words and its stage. One card and one stage area serve all of them
/// (WelcomeCoachScreen), so a step change keeps the card in place and changes only what is in it (lead's motion design, 20 Nov).
@MainActor
enum WelcomeCoachContent {
    static let steps: Set<WelcomeStep> = [.search, .swipes, .labels, .privacy, .ai, .replies, .notify]
    static func isCoach(_ s: WelcomeStep) -> Bool { steps.contains(s) }

    struct Words { let kicker: String; let symbol: String?; let title: String; let line: String; var bold: String? = nil }

    static func words(_ s: WelcomeStep) -> Words {
        switch s {
        case .search: Words(kicker: FirstStartWords.searchKicker, symbol: "magnifyingglass", title: FirstStartWords.searchTitle, line: FirstStartWords.searchBody,
                              bold: FirstStartWords.tryIt)
        case .swipes: Words(kicker: WelcomePhoneWords.swipesKicker, symbol: nil, title: WelcomePhoneWords.swipesTitle, line: WelcomePhoneWords.swipesBody)
        case .labels: Words(kicker: FirstStartWords.labelsKicker, symbol: "tag", title: FirstStartWords.labelsTitle, line: WelcomePhoneWords.labelsBody)
        case .privacy: Words(kicker: FirstStartWords.privacyKicker, symbol: "lock", title: WelcomePhoneWords.privacyTitle, line: WelcomePhoneWords.privacyBody)
        case .ai: Words(kicker: AISetupWords.stepKicker, symbol: "sparkles", title: AISetupWords.stepTitle, line: AISetupWords.stepBody)
        case .replies: Words(kicker: RepliesStepWords.kicker, symbol: "sparkles", title: RepliesStepWords.title, line: RepliesStepWords.body)
        default: Words(kicker: WelcomePhoneWords.notifyKicker, symbol: "bell", title: WelcomePhoneWords.notifyTitle, line: WelcomePhoneWords.notifyBody)
        }
    }

    @ViewBuilder static func stage(_ s: WelcomeStep, _ flow: WelcomePhoneFlow) -> some View {
        switch s {
        case .search: WelcomeTryStage(flow: flow)
        case .swipes: WelcomeSwipesStage()
        case .labels: WelcomeLabelsStage()
        case .privacy: WelcomePrivacyStage()
        case .ai: WelcomeAIStage()
        case .replies: WelcomeRepliesStage()
        default: WelcomeNotifyStage()
        }
    }

    /// The steps whose card adds something under the line (the drawing's `.cx`); the others end on the line.
    static func hasExtra(_ s: WelcomeStep) -> Bool { [.search, .labels, .privacy, .ai, .replies].contains(s) }

    @ViewBuilder static func extra(_ s: WelcomeStep, _ flow: WelcomePhoneFlow, _ m: AppModel) -> some View {
        switch s {
        case .search: WelcomeTryLines()
        case .labels: WelcomeLabelsLegend()
        case .privacy: WelcomePrivacyOff()
        case .ai: WelcomeAIRows(m: m)
        case .replies: WelcomeRepliesRows(flow: flow)
        default: EmptyView()
        }
    }

    /// The step change's one time and curve (docs/CONSTANTS.md MOTION_MAX_MS, ease-out, as the dots and the try line already move); none
    /// under Reduce Motion.
    static func motion(_ reduce: Bool) -> Animation? { reduce ? nil : .easeOut(duration: Double(WhooshConstants.MOTION_MAX_MS) / 1000) }

    /// A fade THROUGH, never a cross-fade (lead, 20 Nov, from the film of the 20:18 build: for four frames the old and the new words stood
    /// one over the other at half strength, a smear): the old go out over the first third of MOTION_MAX_MS, the new come in over the last
    /// two thirds, starting when the old are gone, so no frame holds both above a third of their strength. No added time: out + in = MOTION_MAX_MS.
    static var outPart: Double { Double(WhooshConstants.MOTION_MAX_MS) / 1000 * WelcomeMetrics.fadeOutShare }
    static var fadeOut: Animation { .easeOut(duration: outPart) }
    static var fadeIn: Animation { .easeOut(duration: Double(WhooshConstants.MOTION_MAX_MS) / 1000 - outPart).delay(outPart) }

    /// The stage's change: the old stage leaves first (fading, 12 pt toward where it goes), then the new arrives (fading in, 12 pt from the
    /// direction of travel: Continue from the trailing side, Back from the leading side); under Reduce Motion a plain cut.
    static func stageMove(back: Bool, reduce: Bool) -> AnyTransition {
        guard !reduce else { return .opacity }
        let d = back ? -WelcomeMetrics.stageSlide : WelcomeMetrics.stageSlide
        return .asymmetric(insertion: AnyTransition.opacity.combined(with: .offset(x: d)).animation(fadeIn),
                           removal: AnyTransition.opacity.combined(with: .offset(x: -d)).animation(fadeOut))
    }

    /// The card's words: the old fade out where they stand, then the new fade in rising their 8 pt; under Reduce Motion a plain cut.
    static func wordsMove(reduce: Bool) -> AnyTransition {
        reduce ? .opacity : .asymmetric(insertion: AnyTransition.opacity.combined(with: .offset(y: WelcomeMetrics.wordsRise)).animation(fadeIn),
                                        removal: AnyTransition.opacity.animation(fadeOut))
    }
}
