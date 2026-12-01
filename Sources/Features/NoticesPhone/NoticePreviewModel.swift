import Foundation

/// The four pictures of the notices part (drawings 66, 66 b, 67, 68). A notice is the system's surface and a simulator cannot show a lock screen, so the app
/// draws the notices it would post in a preview page (NoticePreview.swift). What each picture holds is decided here, from the same plan the poster posts
/// (`NoticePlanner.make`), so the page and the real notice say the same words.
enum NoticePreviewScene: String, CaseIterable, Sendable {
    case lockEmblem = "lock-emblem"       // 66: a mail that matters, the setting on Account emblem
    case lockAppIcon = "lock-app-icon"    // 66 b: the same, the setting on App icon
    case weights = "weights"              // 67: other mail by its weight
    case reply = "reply"                  // 68: the reply from a notice
}

enum NoticePreviewKind: String, Sendable {
    case notice, group, code, replyField = "reply-field"
}

/// One thing the page draws. `plan` is nil only for the group row (updates that list without a banner).
struct NoticePreviewItem: Sendable {
    let kind: NoticePreviewKind
    let plan: NoticePlan?
    let acts: [String]
    let count: Int
    let text: String
    /// Lines of the body the picture shows: the opened banner cuts it at two (66); a closed one in the stack shows sender and subject only (0: 66, 67); an opened notice shows it whole (68: nil).
    var bodyLines: Int? = NoticePreviewMetrics.bannerBodyLines
}

enum NoticePreviewIds {
    static let surface = "iphone-notices"
    static let open = "iphone-notices.preview.open"
    static let back = "iphone-notices.preview.back"
    static let rows = "iphone-notices.preview"
    static func scene(_ s: NoticePreviewScene) -> String { "iphone-notices.preview.scene.\(s.rawValue)" }
}

/// What the drawing sets in its stage (g5.mjs n 67: "4 updates"); the board's own figure, not a count read from the mailbox.
enum NoticePreviewMetrics {
    static let updatesInGroup = 4
    /// The system's banner shows two lines of body (drawing 66); the opened notice of drawing 68 shows all of it.
    static let bannerBodyLines = 2
}

@MainActor
final class NoticePreviewState: ObservableObject {
    static let shared = NoticePreviewState()
    @Published var scene: NoticePreviewScene = .lockEmblem
    /// True while the page is up: the rows answer only then.
    var isUp = false
}

@MainActor
enum NoticePreviewModel {
    /// The sample mail of each kind: the fixture's own (journeys/lib/fixture.py), the same ones the check brings in through the doors.
    private static let vip = "msg-01", primary = "msg-08", code = "msg-09"

    private static func plan(_ id: String, _ kind: NotchKind, icon: NoticeIconChoice) -> NoticePlan? {
        let core = CoreHost.shared.core
        guard let m = core.message(messageId: id) else { return nil }
        let info = ArrivalInfo(messageId: id, accountId: m.accountId, senderName: m.senderName, subject: m.subject, loginCode: m.loginCode)
        #if os(iOS)
        return NoticePlanner.make(info, kind: kind, alerts: NoticeStrengths.alerts(base: core.notchAlerts()), icon: icon, threadId: m.threadId, preview: m.preview)   // unit N1b
        #else
        return NoticePlanner.make(info, kind: kind, alerts: core.notchAlerts(), icon: icon, threadId: m.threadId, preview: m.preview)
        #endif
    }

    /// `expanded`: the notice the drawing shows opened with its acts under it (66: the VIP one). The others are drawn closed, with no acts (66's second, 67's).
    private static func mail(_ plan: NoticePlan?, expanded: Bool) -> NoticePreviewItem? {
        plan.map { NoticePreviewItem(kind: .notice, plan: $0, acts: expanded ? $0.actions.map { $0.title } : [], count: 0, text: "",
                                                    bodyLines: expanded ? NoticePreviewMetrics.bannerBodyLines : 0) }
    }

    static func items(_ scene: NoticePreviewScene) -> [NoticePreviewItem] {
        switch scene {
        case .lockEmblem, .lockAppIcon:
            let icon: NoticeIconChoice = scene == .lockEmblem ? .accountEmblem : .appIcon
            return [mail(plan(vip, .vip, icon: icon), expanded: true), mail(plan(primary, .primary, icon: icon), expanded: false)].compactMap { $0 }
        case .weights:
            var out = [mail(plan(primary, .primary, icon: .accountEmblem), expanded: false)].compactMap { $0 }
            out.append(NoticePreviewItem(kind: .group, plan: nil, acts: [], count: NoticePreviewMetrics.updatesInGroup, text: ""))
            if let p = plan(code, .signInCode, icon: .accountEmblem) {
                out.append(NoticePreviewItem(kind: .code, plan: p, acts: p.actions.map { $0.title }, count: 0, text: ""))
            }
            return out
        case .reply:
            guard let p = plan(vip, .vip, icon: .accountEmblem) else { return [] }
            let acts = p.actions.filter { $0.id != NoticeIDs.reply }.map { $0.title } + [Words.text("Open in Whoosh")]
            return [NoticePreviewItem(kind: .notice, plan: p, acts: acts, count: 0, text: "", bodyLines: nil),
                    NoticePreviewItem(kind: .replyField, plan: p, acts: [], count: 0, text: Words.text("12,000 units works for us"))]
        }
    }

    /// The words one item draws, in the order it draws them: the rows the check reads.
    static func rows() -> [ControlRow] {
        let state = NoticePreviewState.shared
        guard state.isUp else { return [] }
        return items(state.scene).enumerated().map { (i, it) -> ControlRow in
            var row: ControlRow = ["ax": "\(NoticePreviewIds.rows).item.\(i)", "scene": state.scene.rawValue, "kind": it.kind.rawValue,
                                   "acts": it.acts, "time": Words.text("now")]
            if let p = it.plan {
                row["title"] = p.title; row["subtitle"] = p.subtitle; row["body"] = p.body; row["body_shown"] = it.bodyLines != 0 && !p.body.isEmpty; row["app_badge"] = p.image != .appIcon; row["image"] = p.image.word; row["level"] = p.weight.levelWord
                if case .accountEmblem(let id) = p.image { row["image_account"] = id }
            }
            if it.kind == .group { row["title"] = Words.text("%lld updates", it.count); row["body"] = Words.text("list only, no banner") }
            if it.kind == .replyField { row["typed"] = it.text }
            return row
        }
    }
}
