#if os(iOS)
import SwiftUI
import UIKit
import Intents
import UserNotifications

/// The picture of a notice. The account emblem is the Mac's own (EmblemMark, Sources/Design/Emblem), drawn by its own rules and rendered to a PNG:
/// no emblem is drawn or typed by hand here. The app icon needs no code: a plain notice already shows it at the corner.
/// A notice with the mailbox's emblem is a communication notice: it names the sender as an INPerson whose image is the emblem, and the system draws that
/// image as the avatar. It needs the Communication Notifications capability (SPEC A188); without it `updating(from:)` throws and the plain notice stands.
@MainActor
enum NoticeImages {
    static let sizePoints: CGFloat = 96

    /// The Mac's own mark for an account, at a size in points: the notice's PNG and the preview page's avatar are drawn by this one function.
    static func mark(for account: PhoneAccount, points: CGFloat) -> EmblemMark {
        EmblemMark(glyph: EmblemLibrary.resolve(account.iconId), colourHex: account.colour, size: .points(points))
    }

    static func emblemPNG(for account: PhoneAccount) -> Data? {
        let renderer = ImageRenderer(content: mark(for: account, points: sizePoints))
        renderer.scale = 3
        return renderer.uiImage?.pngData()
    }

    /// The same notice as a communication notice: the sender's image is the emblem. Falls back to the plain content when the system refuses.
    /// The outcome of `updating(from:)` is recorded as it happened (held, or the error's own domain, code and words): that record is the instrument for
    /// whether this build holds the Communication Notifications capability, not a file in the bundle. Nothing is posted here; the content is only built.
    static func communication(_ content: UNMutableNotificationContent, plan: NoticePlan, png: Data) -> UNNotificationContent {
        let handle = INPersonHandle(value: plan.accountId, type: .unknown)
        let sender = INPerson(personHandle: handle, nameComponents: nil, displayName: plan.title, image: INImage(imageData: png),
                              contactIdentifier: nil, customIdentifier: plan.accountId)
        let intent = INSendMessageIntent(recipients: nil, outgoingMessageType: .outgoingMessageText, content: plan.body.isEmpty ? plan.subtitle : plan.body, speakableGroupName: nil,
                                         conversationIdentifier: plan.threadId, serviceName: nil, sender: sender, attachments: nil)
        do {
            let updated = try content.updating(from: intent)
            NoticeRecorder.shared.recordPicture(messageId: plan.messageId, .attached)
            return updated
        } catch {
            let e = error as NSError
            NoticeRecorder.shared.recordPicture(messageId: plan.messageId, .refused(domain: e.domain, code: e.code, words: e.localizedDescription))
            return content
        }
    }

    /// The emblems as files in the app group, one per account, so the notification extension (a push has no app running) can draw the same picture.
    static func writeShared(_ accounts: [PhoneAccount]) {
        guard let root = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: NoticeShared.suite) else { return }
        let folder = root.appendingPathComponent(NoticeShared.emblemFolder, isDirectory: true)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        for a in accounts {
            guard let png = emblemPNG(for: a) else { continue }
            try? png.write(to: folder.appendingPathComponent("\(a.id).png"), options: .atomic)
        }
    }
}
#endif
