import SwiftUI

/// The notices part's registration with the socket (FeatureRegistry lists it: outside-owns.patch). It draws nothing: a notice is the system's surface.
/// It serves the rows the checks read and the doors they click, and it holds the words typed into the reply field of a notice.
@MainActor
public enum NoticesPhoneFeature: FeatureModule {
    public static let id = "notices"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        let r = NoticeRows.region
        return ["\(r).recorded": { m in NoticeRows.recorded(m) },
                "\(r).badge": { _ in NoticeRows.badge() },
                "\(r).settings": { _ in NoticeRows.settings() },
                "\(r).picture": { _ in NoticeRows.picture() },
                "\(r).copied": { _ in NoticeRows.copied() },
                "\(r).reply": { _ in NoticeRows.reply() },
                "\(r).outbox": { m in NoticeRows.outbox(m) },
                NoticePreviewIds.rows: { _ in NoticePreviewModel.rows() },
                "\(r).auth": { _ in authRows() }].merging(liveSources) { a, _ in a }
    }

    #if os(iOS)
    /// unit N1a: `iphone-notices.live`, what the router did since launch (NoticeLive.rows).
    private static var liveSources: [String: (AppModel) throws -> [ControlRow]] { ["\(NoticeRows.region).live": { _ in NoticeLive.rows() }] }
    #else
    private static var liveSources: [String: (AppModel) throws -> [ControlRow]] { [:] }
    #endif

    /// The doors: a mail of each kind arrives, the two settings are chosen, the badge is read again, each act of each recorded notice, Send on the reply
    /// field, Cancel on an outbox entry. The ids of the acts are listed from the notices recorded now.
    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        let r = NoticeRows.region
        var t: [String: (AppModel) -> Bool] = [:]
        for s in NoticeRig.samples {
            let kind = s.kind
            t["\(r).stage.arrive.\(kind)"] = { _ in NoticeRig.arrive(kind: kind) }
        }
        t["\(r).stage.icon.account-emblem"] = { _ in NoticeSettings.icon = .accountEmblem; return true }
        t["\(r).stage.icon.app-icon"] = { _ in NoticeSettings.icon = .appIcon; return true }
        t["\(r).stage.badge.needs-reply"] = { _ in NoticeSettings.badge = .needsReply; return true }
        t["\(r).stage.badge.unread"] = { _ in NoticeSettings.badge = .unread; return true }
        t["\(r).stage.badge.refresh"] = { m in NoticeBadge.refresh(core: m.core); return true }
        for (i, recorded) in NoticeRecorder.shared.all.enumerated() {
            for a in recorded.plan.actions {
                let action = a.id
                t["\(r).recorded.\(i).action.\(action)"] = { m in NoticeRig.act(action, notice: i, m) }
            }
        }
        #if os(macOS) || DEBUG
        if NoticeAuth.enabled { t["\(r).test-provisional"] = { _ in NoticeAuth.ask() } }   // a test copy only
        #endif
        t[NoticePreviewIds.open] = { m in NoticePreviewState.shared.scene = .lockEmblem; m.overlay = NoticePreviewIds.surface; return true }
        t[NoticePreviewIds.back] = { m in m.overlay = nil; return true }
        for scene in NoticePreviewScene.allCases { t[NoticePreviewIds.scene(scene)] = { _ in NoticePreviewState.shared.scene = scene; return true } }
        if NoticeRecorder.shared.reply != nil { t["\(r).reply.send"] = { m in NoticeRig.sendReply(m) } }
        for (i, entry) in CoreHost.shared.core.outbox().enumerated() {
            let outboxId = entry.id
            t["\(r).outbox.\(i).cancel"] = { m in m.perform(.cancelSend(outboxId: outboxId)) }
        }
        return t
    }

    private static func authRows() -> [ControlRow] {
        #if os(macOS) || DEBUG
        return NoticeAuth.rows()
        #else
        return []
        #endif
    }

    /// The words typed while a notice's reply field is open go into it; with none open the key passes on.
    public static func typeText(_ text: String, _ m: AppModel) -> Bool { NoticeRecorder.shared.typeReply(text) }
}
