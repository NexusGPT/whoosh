import SwiftUI

/// Drawing 70: the Home Screen widgets, drawn by the widget extension's own view code (HomeWidgetViews.swift, one file both targets compile; the
/// extension's widget files only wrap these views in their WidgetKit configuration). Test-only page: no control of the app opens it.
struct OutsidePreviewsWidgets: View {
    @State private var sample = OutsidePreviewsSample.make()
    private typealias M = OutsidePreviewsMetrics

    var body: some View {
        VStack(alignment: .leading, spacing: M.page) {
            Button { AppModel.shared.overlay = nil } label: {
                HStack(spacing: M.gap / 2) { Image(systemName: "chevron.left"); Text(Words.text("Back")) }.foregroundStyle(WhooshPalette.accent)
            }.accessibilityIdentifier(OutsidePreviewsIds.widgetsBack)
            HStack(alignment: .top, spacing: M.page) {
                card(M.small) { small }.accessibilityIdentifier(OutsidePreviewsIds.widgetsRows + ".small")
                card(CGSize(width: M.lock, height: M.lock), corner: M.lock / 2) { lock }
            }
            card(M.medium) { medium }.accessibilityIdentifier(OutsidePreviewsIds.widgetsRows + ".medium")
            Spacer(minLength: 0)
        }
        .padding(M.page)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(WhooshPalette.panel)
        .onAppear { OutsidePreviewsSample.current = sample }
        .onDisappear { OutsidePreviewsSample.current = nil }
    }

    private func card<V: View>(_ size: CGSize, corner: CGFloat = M.widgetCorner, @ViewBuilder _ content: () -> V) -> some View {
        content().padding(corner == M.widgetCorner ? M.widgetPad : 0).frame(width: size.width, height: size.height, alignment: .topLeading)
            .background(WhooshPalette.background, in: RoundedRectangle(cornerRadius: corner, style: .continuous))
    }

    private var small: some View {
        HomeCountSmallView(waiting: sample.waiting, names: sample.names, head: Words.text("Needs Reply"), mark: Self.mark)
    }

    private var lock: some View {
        ZStack {
            Circle().fill(WhooshPalette.fill)
            HomeCountLockView(waiting: sample.waiting).foregroundStyle(WhooshPalette.label)
        }
    }

    private var medium: some View {
        HomeSearchMediumView(rows: sample.recent.enumerated().map { HomeWidgetRow(id: "\($0.offset)", sender: $0.element.sender, subject: $0.element.subject, time: $0.element.time) },
                             searchWord: sample.field, searchURL: URL(fileURLWithPath: "/"), messageURL: { _ in URL(fileURLWithPath: "/") })
    }

    /// The app's own icon as its bundle names it; the extension passes its asset in the same slot.
    private static var mark: Image {
        #if canImport(UIKit)
        SettingsPhoneAppIcon.bundleIcon.map { Image(uiImage: $0) } ?? Image(systemName: "envelope")
        #else
        Image(systemName: "envelope")
        #endif
    }
}
