import SwiftUI

// SHARED FILE. The plain SwiftUI views of the Home Screen widgets (drawing 70), drawn once: the widget extension (apps/ios/Widgets/Home) compiles this file
// for its Home widgets' content, and the app's package compiles it for the preview page (OutsidePreviewsWidgets.swift), so a picture shows the widget's
// own view code. No WidgetKit type is named here: the family, the words, the links and the mark arrive as plain values. Colours are WhooshPalette tokens
// (the extension takes them from the template WhooshExtensionTokens); no logo is drawn here, the mark is the caller's picture.

/// Sizes of screen 70 (docs/design/boards/iphone-screens-s1, check-outside.html `.wsm`, `.wfld`, `.wr`).
enum HomeWidgetStyle {
    static let countSize: CGFloat = 66          // `.wsm>b`
    static let headSize: CGFloat = 13           // `.wh`
    static let markSize: CGFloat = 24           // `aicon(24)`
    static let markCorner: CGFloat = 0.2237     // the icon's continuous corner, as a share of its side
    static let nameSize: CGFloat = 13           // `.wsm small`
    static let fieldSize: CGFloat = 15          // `.wfld`
    static let fieldHeight: CGFloat = 38
    static let rowSize: CGFloat = 14            // `.wr`
    static let timeSize: CGFloat = 12.5         // `.wr time`
    static let gap: CGFloat = 8
    static let rowPad: CGFloat = 6
    static let lockCountSize: CGFloat = 28      // `.wlock`
}

/// One mail row of the Search widget.
struct HomeWidgetRow: Hashable {
    let id: String
    let sender: String
    let subject: String
    let time: String
}

/// The small widget (Needs Reply): the mark, the head word, the count and the senders.
struct HomeCountSmallView: View {
    let waiting: Int
    let names: String
    let head: String
    let mark: Image

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: HomeWidgetStyle.gap) {
                mark.resizable().frame(width: HomeWidgetStyle.markSize, height: HomeWidgetStyle.markSize)
                    .clipShape(RoundedRectangle(cornerRadius: HomeWidgetStyle.markSize * HomeWidgetStyle.markCorner, style: .continuous))
                Text(verbatim: head).font(.system(size: HomeWidgetStyle.headSize, weight: .semibold)).foregroundStyle(WhooshPalette.secondaryLabel)
            }
            Spacer(minLength: 0)
            Text("\(waiting)")
                .font(.system(size: HomeWidgetStyle.countSize, weight: .bold, design: .rounded)).foregroundStyle(WhooshPalette.accent)
                .minimumScaleFactor(0.5).lineLimit(1)
            if !names.isEmpty {
                Text(verbatim: names).font(.system(size: HomeWidgetStyle.nameSize)).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// The count of the lock-screen circle (the system draws the circle behind it).
struct HomeCountLockView: View {
    let waiting: Int

    var body: some View {
        Text("\(waiting)").font(.system(size: HomeWidgetStyle.lockCountSize, weight: .bold, design: .rounded)).minimumScaleFactor(0.5)
    }
}

/// The medium widget (Search): the field, a link, then the newest mail to answer, each a link.
struct HomeSearchMediumView: View {
    let rows: [HomeWidgetRow]
    let searchWord: String
    let searchURL: URL
    let messageURL: (String) -> URL

    var body: some View {
        VStack(alignment: .leading, spacing: HomeWidgetStyle.rowPad) {
            Link(destination: searchURL) {
                HStack(spacing: HomeWidgetStyle.gap) {
                    Image(systemName: "magnifyingglass")
                    Text(verbatim: searchWord)
                    Spacer(minLength: 0)
                    Image(systemName: "mic")
                }
                .font(.system(size: HomeWidgetStyle.fieldSize)).foregroundStyle(WhooshPalette.secondaryLabel)
                .padding(.horizontal, HomeWidgetStyle.gap * 1.5)
                .frame(height: HomeWidgetStyle.fieldHeight)
                .background(WhooshPalette.fill, in: Capsule())
            }
            ForEach(rows, id: \.id) { row($0) }
            Spacer(minLength: 0)
        }
    }

    private func row(_ r: HomeWidgetRow) -> some View {
        Link(destination: messageURL(r.id)) {
            HStack(alignment: .firstTextBaseline, spacing: HomeWidgetStyle.gap) {
                Text(verbatim: r.sender).font(.system(size: HomeWidgetStyle.rowSize, weight: .semibold)).foregroundStyle(WhooshPalette.label).lineLimit(1).layoutPriority(1)
                Text(verbatim: r.subject).font(.system(size: HomeWidgetStyle.rowSize)).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                Spacer(minLength: 0)
                Text(verbatim: r.time).font(.system(size: HomeWidgetStyle.timeSize)).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
            }
            .padding(.vertical, HomeWidgetStyle.rowPad / 2)
        }
    }
}
