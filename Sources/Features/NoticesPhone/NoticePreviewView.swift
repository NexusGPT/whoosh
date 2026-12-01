#if os(iOS)
import SwiftUI

/// The sizes of the notice views, each from its line of the board (docs/design/boards/iphone-screens-s1 kit.css `.ntf`, `.nacts`, `.ncode`, `.nrep`).
enum NoticeMetrics {
    static let avatar: CGFloat = 38
    static let card: CGFloat = 20
    static let pad: CGFloat = 12
    static let gap: CGFloat = 10
    static let stack: CGFloat = 8
    static let pill: CGFloat = 32
    static let pillSide: CGFloat = 14
}

/// The picture of a notice: the mailbox's emblem (the Mac's own mark, drawn by NoticeImages.mark, the one the real communication notice renders to
/// its PNG) or the app's icon.
struct NoticeAvatar: View {
    let plan: NoticePlan
    var body: some View {
        switch plan.image {
        case .accountEmblem(let id):
            // a communication notice: the system adds the app's own icon at the corner of the sender's picture (drawing 66)
            NoticeImages.mark(for: PhoneAccounts.of(id, in: AppModel.shared), points: NoticeMetrics.avatar)
                .overlay(alignment: .bottomTrailing) { SettingsPhoneAppIcon(size: NoticeMetrics.avatar / 2.4).offset(x: 4, y: 4) }
        case .appIcon:
            SettingsPhoneAppIcon(size: NoticeMetrics.avatar)
        }
    }
}

/// One notice as the lock screen draws it: the picture, the sender, the time, the words of the mail. A sign-in code shows the code large with Copy beside it.
struct NoticeCardView: View {
    let item: NoticePreviewItem
    var body: some View {
        if let plan = item.plan {
            HStack(alignment: .top, spacing: NoticeMetrics.gap) {
                NoticeAvatar(plan: plan)
                VStack(alignment: .leading, spacing: 2) {
                    HStack {
                        Text(plan.title).font(WhooshTypography.body.font(emphasized: true)).foregroundStyle(WhooshPalette.label)
                        Spacer(minLength: 0)
                        Text(Words.text("now")).font(WhooshTypography.caption.font).foregroundStyle(WhooshPalette.secondaryLabel)
                    }
                    if item.kind == .code {
                        Text(plan.body).font(WhooshTypography.title3.font(emphasized: true)).foregroundStyle(WhooshPalette.label)
                    } else {
                        Text(plan.subtitle).font(WhooshTypography.body.font(emphasized: true)).foregroundStyle(WhooshPalette.label)
                        if !plan.body.isEmpty, item.bodyLines != 0 {
                            Text(plan.body).font(WhooshTypography.body.font).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(item.bodyLines)
                        }
                    }
                }
                if item.kind == .code, let act = item.acts.first { NoticePill(word: act, filled: true) }
            }
            .padding(NoticeMetrics.pad)
            .background(WhooshPalette.panel, in: RoundedRectangle(cornerRadius: NoticeMetrics.card, style: .continuous))
        }
    }
}

/// One act of a notice. `filled`: the sign-in code's Copy is the notice's one main act, drawn in the accent (drawing 67).
struct NoticePill: View {
    let word: String
    var filled = false
    var wide = false
    var body: some View {
        // one line, always: the keys share the width by their words, the wider word keeps its room (drawing 68: "Open in Whoosh")
        Text(word).font(WhooshTypography.body.font(emphasized: true))
            .foregroundStyle(filled ? WhooshPalette.onAccent : (wide ? WhooshPalette.label : WhooshPalette.accent))
            .lineLimit(1).fixedSize(horizontal: true, vertical: false)
            .padding(.horizontal, NoticeMetrics.pillSide).frame(maxWidth: wide ? .infinity : nil).frame(height: NoticeMetrics.pill)
            .background(filled ? WhooshPalette.accent : WhooshPalette.fill, in: Capsule())
    }
}

/// The acts under a notice, one pill each, in the order the plan lists them.
struct NoticeActsView: View {
    let acts: [String]
    var body: some View {
        // the system's own action buttons: equal thirds of the width, in the primary ink (drawing 66)
        HStack(spacing: NoticeMetrics.stack) { ForEach(acts, id: \.self) { NoticePill(word: $0, wide: true) } }
    }
}

/// The group of mail that lands in the list only: the app's icon, the count, and the words that say no banner shows.
struct NoticeGroupView: View {
    let count: Int
    var body: some View {
        HStack(spacing: NoticeMetrics.gap) {
            SettingsPhoneAppIcon(size: NoticeMetrics.avatar / 2)
            Text(Words.text("%lld updates", count)).font(WhooshTypography.body.font(emphasized: true)).foregroundStyle(WhooshPalette.label)
            Text(Words.text("list only, no banner")).font(WhooshTypography.caption.font).foregroundStyle(WhooshPalette.secondaryLabel)
            Spacer(minLength: 0)
        }
        .padding(NoticeMetrics.pad)
        .background(WhooshPalette.fill, in: RoundedRectangle(cornerRadius: NoticeMetrics.card, style: .continuous))
    }
}

/// The reply field of a notice with the words typed into it, and Send.
struct NoticeReplyFieldView: View {
    let text: String
    var body: some View {
        HStack(spacing: NoticeMetrics.gap) {
            Text(text).font(WhooshTypography.body.font).foregroundStyle(WhooshPalette.label).frame(maxWidth: .infinity, alignment: .leading)
            Image(systemName: "arrow.up.circle.fill").font(WhooshTypography.title3.font).foregroundStyle(WhooshPalette.accent)
        }
        .padding(.horizontal, NoticeMetrics.pad).padding(.vertical, NoticeMetrics.stack)
        // the field is a capsule with its own ground and rim, so it reads on a white page as it does on the wallpaper (drawing 68), the send key inside it
        .background(WhooshPalette.panel, in: Capsule())
        .overlay(Capsule().strokeBorder(WhooshPalette.separator, lineWidth: 1))
    }
}
#endif
