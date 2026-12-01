import Foundation

/// What the phone's own core knows. The extension reads it from the shared app-group store; it never asks a server.
public struct FetchedMessage: Equatable, Sendable {
    public let sender: String
    public let subject: String
    /// The mail's first words (the engine's preview): the notice's body.
    public let preview: String
    public let accountName: String
    /// What the phone's core adds for a notice by weight: the engine's kind word (`notchKindWord`), the sign-in code the mail carries, and the account's id
    /// (the push carries only a routing id; the emblem file is named by the account). nil while the lookup cannot say.
    public let kind: String?
    public let code: String?
    public let accountId: String?
    /// The thread the mail is in: the notice's act (Reply) sends into it.
    public let threadId: String?
    public init(sender: String, subject: String, accountName: String, preview: String = "", kind: String? = nil, code: String? = nil, accountId: String? = nil, threadId: String? = nil) {
        self.sender = sender; self.subject = subject; self.accountName = accountName; self.preview = preview
        self.kind = kind; self.code = code; self.accountId = accountId; self.threadId = threadId
    }
}

public protocol MailLookup: Sendable {
    /// The phone fetches the message itself from the mail server, for a signal push.
    func fetchMessage(accountRoutingID: String, messageID: String) async throws -> FetchedMessage
    /// Display name of the account (a Graph rich push already carries sender and subject).
    func accountName(accountRoutingID: String) async -> String?
}
