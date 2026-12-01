import Foundation
import UserNotifications
#if canImport(Intents)
import Intents
#endif

/// The whole extension behaviour, free of the `UNNotificationServiceExtension` subclass so a test can drive it.
///  - signal push: the phone fetches the message itself, then shows sender, subject and account;
///  - Graph rich push: decrypt on the device; a decrypt failure falls back to a fetch, then to a generic line;
///  - every path ends in exactly one call to the completion handler.
public final class ServiceRunner: @unchecked Sendable {
    public static let genericTitle = "New mail"

    private let lookup: MailLookup
    private let keys: RichKeyUnwrapping
    private let lock = NSLock()
    private var gate: CompletionGate?
    private var bestAttempt: UNMutableNotificationContent?
    private var task: Task<Void, Never>?

    public init(lookup: MailLookup, keys: RichKeyUnwrapping) { self.lookup = lookup; self.keys = keys }

    public func didReceive(_ request: UNNotificationRequest, contentHandler: @escaping (UNNotificationContent) -> Void) {
        let gate = CompletionGate(contentHandler)
        let content = (request.content.mutableCopy() as? UNMutableNotificationContent) ?? UNMutableNotificationContent()
        if content.title.isEmpty { content.title = Self.genericTitle }
        content.categoryIdentifier = NotificationIDs.category
        lock.lock(); self.gate = gate; self.bestAttempt = content; lock.unlock()

        nonisolated(unsafe) let userInfo = request.content.userInfo
        nonisolated(unsafe) let box = content
        let started = Task { [lookup, keys] in
            let resolved = await Self.resolve(userInfo: userInfo, lookup: lookup, keys: keys)
            var out: UNNotificationContent = box
            if let resolved { Self.apply(resolved, to: box); out = Self.decorated(box, resolved: resolved) }
            gate.finish(out)
        }
        lock.lock(); task = started; lock.unlock()
    }

    /// The system's 30-second warning: deliver what we have now.
    public func serviceExtensionTimeWillExpire() {
        lock.lock(); let gate = self.gate, best = self.bestAttempt, running = task; lock.unlock()
        running?.cancel()
        if let gate, let best { gate.finish(best) }
    }

    // MARK: resolution (never throws: every failure becomes `nil`, which keeps the generic content)

    struct Resolved: Sendable {
        let sender: String; let subject: String; let accountName: String?
        var preview = ""
        var kind: String? = nil; var code: String? = nil; var accountId: String? = nil; var threadId: String? = nil; var messageId: String? = nil
    }

    static func resolve(userInfo: [AnyHashable: Any], lookup: MailLookup, keys: RichKeyUnwrapping) async -> Resolved? {
        guard let payload = try? PushPayload.parse(userInfo: userInfo) else { return nil }
        if case .graphRich(let encrypted) = payload.kind,
           let message = try? GraphRichDecryptor.message(from: encrypted, keys: keys) {
            let account = await lookup.accountName(accountRoutingID: payload.accountRoutingID)
            return Resolved(sender: message.sender, subject: message.subject, accountName: account, preview: message.preview, messageId: payload.messageID)
        }
        // A signal, or a rich payload that would not decrypt: the phone fetches the message itself.
        guard let fetched = try? await lookup.fetchMessage(accountRoutingID: payload.accountRoutingID, messageID: payload.messageID)
        else { return nil }
        return Resolved(sender: fetched.sender, subject: fetched.subject, accountName: fetched.accountName, preview: fetched.preview,
                        kind: fetched.kind, code: fetched.code, accountId: fetched.accountId, threadId: fetched.threadId, messageId: payload.messageID)
    }

    /// The notice by its weight: the level the owner chose for this kind of mail, the picture (the mailbox's emblem or none, the app's icon then shows),
    /// Copy for a sign-in code. A kind the lookup could not name keeps the quiet default; a failure of any part leaves the plain alert.
    static func apply(_ resolved: Resolved, to content: UNMutableNotificationContent) {
        // the same three parts as the app's own notice (NoticeContent.swift, NoticePlanner.make): the sender, the subject, the mail's own first words
        content.title = resolved.sender
        content.subtitle = resolved.subject
        content.body = resolved.preview
        if let id = resolved.threadId ?? resolved.accountId { content.threadIdentifier = id }   // unit N1d: one conversation's notices stack together
        let weight = NoticeStyle.weightWord(forKind: resolved.kind)
        content.interruptionLevel = NoticeStyle.level(forWeight: weight)
        if weight == "breaks-through" { content.sound = .default }
        if let code = resolved.code, !code.isEmpty {
            content.subtitle = ""
            content.body = NoticeStyle.spaced(code)
            content.categoryIdentifier = NotificationIDs.codeCategory
        }
        var info = content.userInfo
        if let id = resolved.messageId { info[NotificationIDs.messageKey] = id }
        if let id = resolved.accountId { info[NotificationIDs.accountKey] = id }
        if let id = resolved.threadId { info[NotificationIDs.threadKey] = id }
        if let code = resolved.code, !code.isEmpty { info[NotificationIDs.codeKey] = code }
        content.userInfo = info
    }

    /// The communication notice: the mailbox's emblem as the sender's picture. It needs the Communication Notifications capability; without it, or with no
    /// emblem file, or with the app icon chosen, the notice is returned as it is.
    static func decorated(_ content: UNMutableNotificationContent, resolved: Resolved) -> UNNotificationContent {
        #if canImport(Intents)
        guard NoticeStyle.usesEmblem(), let account = resolved.accountId, let png = NoticeStyle.emblemData(accountRoutingID: account) else { return content }
        let handle = INPersonHandle(value: account, type: .unknown)
        let sender = INPerson(personHandle: handle, nameComponents: nil, displayName: resolved.sender, image: INImage(imageData: png),
                              contactIdentifier: nil, customIdentifier: account)
        let intent = INSendMessageIntent(recipients: nil, outgoingMessageType: .outgoingMessageText, content: resolved.preview.isEmpty ? resolved.subject : resolved.preview, speakableGroupName: nil,
                                         conversationIdentifier: account, serviceName: nil, sender: sender, attachments: nil)
        return (try? content.updating(from: intent)) ?? content
        #else
        return content
        #endif
    }
}
