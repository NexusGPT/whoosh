import SwiftUI

/// `.sumc` (drawings 23, C2, O1; iphone-screens-s1 g2.mjs:6 and index.html `.sumc`): the thread's summary under the title, from the Mac's own
/// source: the summary the core keeps for the thread (`thread/<id>/summary`), read by the Mac reader's store (ReaderSummary.swift:6-33, the
/// same reads and waits). Nothing is drawn while the core keeps none. With no writing model the card is the Mac card's line (ReaderSummary.swift
/// :41-49): the dot, "Summary", "needs a writing model", and no text. The look is the mock-up's: margin 0 16 4, padding 11 13, radius 12, the
/// tint ground (`--tint` = the Mac's `mine`), the label 12.5 semibold in the accent, the text 14.5 at 1.4 (ThreadMetrics.summary*).
struct ThreadSummaryCard: View {
    @Environment(\.threadPageBox) private var page
    let threadId: String
    @State private var ai = AISetupStatus.shared
    private let store = ReaderSummaryStore.shared

    var body: some View {
        let _ = PhoneBodies.ran(.summary)   // unit S9.5: this body's runs in the turn
        if let text = store.texts[threadId] {
            let missing = !ai.status(.writing).usable
            VStack(alignment: .leading, spacing: ThreadMetrics.summaryLabelGap) {
                HStack(spacing: WhooshSpacing.s6) {
                    if missing { MissingSetupDot(needs: [.writing], id: "iphone-thread.summary.dot") }
                    Text(Words.text("Summary")).whooshText(ThreadMetrics.summaryLabel).foregroundStyle(WhooshPalette.accent)
                    if missing { Text(AISetupWords.needsWriting).whooshText(ThreadMetrics.summaryLabel).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1) }
                }
                if !missing {
                    // Laid once at the card's width, never blended: the picture iphone-thread-designed-mail-dark (a81bc0070, the closed Duo) caught the text laid
                    // wider than its card, cut and soft, an animated change (the theme, the body's swap) interpolating the old layout into
                    // the new one. No text interpolation and no animation on the summary's words; their laid box is served (widest since shown).
                    Text(text).whooshText(ThreadMetrics.summaryText).foregroundStyle(WhooshPalette.label)
                        .fixedSize(horizontal: false, vertical: true)
                        .contentTransition(.identity)
                        .transaction { $0.animation = nil }
                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in page.onScreen {
                            ThreadDrawn.summaryText = box
                            ThreadDrawn.summaryTextWidest = max(ThreadDrawn.summaryTextWidest, box.width)
                        } }
                        .onAppear { page.onScreen { ThreadDrawn.summaryTextWidest = 0 } }
                }
            }
            .padding(.vertical, ThreadMetrics.summaryPadV).padding(.horizontal, ThreadMetrics.summaryPadH)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(WhooshPalette.mine, in: RoundedRectangle(cornerRadius: WhooshRadius.hint, style: .continuous))
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.summary = $0 }   // the card's box, for the socket
            .padding(.horizontal, ThreadMetrics.summarySide).padding(.bottom, WhooshSpacing.s4)
            .accessibilityElement(children: .combine)
            .accessibilityIdentifier("iphone-thread.summary")
        }
    }

    /// What the card shows, for the socket (`rows iphone-thread.summary`): drawn or not, the model line, the text.
    @MainActor static func row(threadId: String) -> ControlRow {
        let text = ReaderSummaryStore.shared.texts[threadId]
        let missing = !AISetupStatus.shared.status(.writing).usable
        let card = ThreadDrawn.summary, words = ThreadDrawn.summaryText
        let inner = card.isNull ? -1 : Double(card.width - ThreadMetrics.summaryPadH * 2)
        let lines = words.isNull ? -1 : Int((words.height / ThreadMetrics.summaryText.lineHeight).rounded())
        return ["ax": "iphone-thread.summary", "shown": text != nil, "missing": text != nil && missing, "text": (text != nil && !missing) ? text ?? "" : "",
                "inner_w": inner, "text_w": words.isNull ? -1 : Double(words.width), "text_w_widest": Double(ThreadDrawn.summaryTextWidest),
                "text_lines": lines]
    }
}
