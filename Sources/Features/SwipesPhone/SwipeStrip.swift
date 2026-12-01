import SwiftUI

/// The two looks of the strip (the accepted look's `.s1` rules, brand.css): the live swipe on a mail line is the filled form (`.s1 .sw .swa`:
/// white on the selection fill, the word semibold at 16); the sample line on Settings' Swipes page (frame 64) is the tint form
/// (`.s1 .swrt .swa`: the `mine` tint ground with the accent ink). A caller passes `stripStyle:` to `SwipeRow`; the default is `.live`.
enum SwipeStripStyle: Equatable, Sendable { case live, sample }

/// What shows under a swiped row: the act's word and sign, white on the solid selection blue (owner on step 3).
/// The word sits at the edge the finger started from. Past the short act's width the word becomes the long act's. The coach line, while the
/// first swipes are still teaching, sits under the word (also white on the blue: no faded text).
struct SwipeStrip: View {
    let action: SwipeAction
    let unread: Bool?
    let rightward: Bool
    let armed: Bool
    let coach: String?
    var style: SwipeStripStyle = .live
    /// How much of the strip the shifted row has uncovered: the word and the coach line must fit inside it, never run under the row.
    let visible: CGFloat
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(alignment: rightward ? .leading : .trailing, spacing: WhooshSpacing.s2) {
            HStack(spacing: WhooshSpacing.s8) {
                if rightward { glyph; word } else { word; glyph }
            }
            if let coach {
                // Two lines at most, at the board's caption size, broken where the halves are most even; if the longer half is wider than the uncovered strip the line is not shown
                // (ViewThatFits takes the empty alternative): a hint is never cut, never scaled, never three lines.
                ViewThatFits(in: .horizontal) {
                    Text(Self.twoLines(coach)).font(SwipeMetrics.coachType.font(emphasized: false))
                        .multilineTextAlignment(rightward ? .leading : .trailing)
                        .fixedSize(horizontal: true, vertical: true)
                        .whooshAx("iphone-swipe-row.coach")
                    Color.clear.frame(width: 0, height: 0)
                }
                .frame(maxWidth: max(visible - 2 * SwipeMetrics.stripSide, 0), alignment: rightward ? .leading : .trailing)
            }
        }
        .foregroundStyle(ink)
        .padding(.horizontal, SwipeMetrics.stripSide)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: rightward ? .leading : .trailing)
        .background(fill)
        .animation(reduceMotion ? nil : WhooshMotion.hover, value: action)
        .animation(reduceMotion ? nil : WhooshMotion.hover, value: armed)
        .accessibilityHidden(true)
    }

    /// The text on at most two lines, broken at the space that makes the longer line shortest ("Pull further" / "for Mark unread"); one line when it has no space.
    static func twoLines(_ text: String) -> String {
        let words = text.split(separator: " ", omittingEmptySubsequences: true).map(String.init)
        guard words.count >= 2 else { return text }
        var best = 1, bestLen = Int.max
        for i in 1..<words.count {
            let longer = max(words[..<i].joined(separator: " ").count, words[i...].joined(separator: " ").count)
            if longer < bestLen { best = i; bestLen = longer }
        }
        return words[..<best].joined(separator: " ") + "\n" + words[best...].joined(separator: " ")
    }

    /// Ink and ground by style: live is white on the selection fill; the sample is the accent on the `mine` tint.
    private var ink: ThemeColor { style == .live ? WhooshPalette.onAccent : WhooshPalette.accent }
    private var fill: ThemeColor { style == .live ? WhooshPalette.selection : WhooshPalette.mine }

    /// A plain `Text` with a font only, so the socket's `labels` verb reads its words (FrameProbe.leafModifiers).
    private var word: some View {
        Text(action.word(unread: unread)).font(PhoneType.callout.font(emphasized: true))
            .whooshAx("iphone-swipe-row.word")
            .id(action)
            .transition(.opacity)
    }

    private var glyph: some View {
        Image(systemName: action.symbol).font(.system(size: PhoneType.title3.size, weight: .semibold))
            .scaleEffect(armed ? 1.08 : 1)
    }
}
