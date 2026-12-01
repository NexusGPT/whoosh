#if os(iOS)
import SwiftUI

/// The preview page of the notices part: the notice views drawn in the app so the rig can picture them (drawings 66, 66 b, 67, 68). TEST-ONLY: no control
/// of the app opens it; its door is the socket's `iphone-notices.preview.open`, and the scene is chosen by `iphone-notices.preview.scene.<word>`.
/// It starts nothing and posts nothing; it keeps its own Back, as the live activity's preview does.
struct NoticePreview: View {
    @ObservedObject private var state = NoticePreviewState.shared

    var body: some View {
        VStack(alignment: .leading, spacing: NoticeMetrics.stack) {
            Button { PhoneTouchRecord.acted(); AppModel.shared.overlay = nil } label: {
                HStack(spacing: NoticeMetrics.stack) { Image(systemName: "chevron.left"); Text(Words.text("Back")) }.foregroundStyle(WhooshPalette.accent)
            }
            .accessibilityIdentifier(NoticePreviewIds.back)
            .padding(.top, NoticeMetrics.pad)
            let items = NoticePreviewModel.items(state.scene)
            ForEach(Array(items.enumerated()), id: \.offset) { (i, item) in
                one(item).accessibilityIdentifier("\(NoticePreviewIds.rows).item.\(i)")
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, NoticeMetrics.pad)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(WhooshPalette.background)
        .onAppear { state.isUp = true }
        .onDisappear { state.isUp = false }
    }

    @ViewBuilder private func one(_ item: NoticePreviewItem) -> some View {
        switch item.kind {
        case .notice:
            VStack(alignment: .leading, spacing: NoticeMetrics.stack) {
                NoticeCardView(item: item)
                if !item.acts.isEmpty { NoticeActsView(acts: item.acts) }
            }
        case .code: NoticeCardView(item: item)
        case .group: NoticeGroupView(count: item.count)
        case .replyField: NoticeReplyFieldView(text: item.text)
        }
    }
}
#endif
