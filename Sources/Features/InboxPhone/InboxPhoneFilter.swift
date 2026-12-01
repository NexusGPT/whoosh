import Foundation

/// The inbox's filter (screen 13), in the drawing's order: the filter key's menu, the chip under the tabs and the line under the title.
/// Each filter is the engine's own where its query gives it (InboxQuery, contracts.swift):
/// - Unread: `filters: [.unread]` · Needs Reply: `filters: [.noReply]` (inbound threads awaiting the owner's reply)
/// - From VIPs: `mailbox: .vips` (the VIPs view's senders) · This account only: `accountIds: [the account]`
/// - With files: no query field carries attachments, so the rows the engine gave are kept by `attachmentCount > 0`.
public enum InboxPhoneFilter: String, CaseIterable, Sendable {
    case unread
    case needsReply = "needs-reply"
    case files = "with-files"
    case vips
    case thisAccount = "this-account"

    /// The catalogue key of the filter's word (the frame's keys take the key and read it through Words.text when drawn).
    public var wordKey: String {
        switch self {
        case .unread: "Unread"
        case .needsReply: "Needs Reply"
        case .files: "With files"
        case .vips: "From VIPs"
        case .thisAccount: "This account only"
        }
    }

    /// The menu's and the chip's word.
    public var word: String { Words.text(wordKey) }

    public var symbol: String {
        switch self {
        case .unread: "envelope.badge"
        case .needsReply: "arrowshape.turn.up.left"
        case .files: "paperclip"
        case .vips: "star"
        case .thisAccount: "person"
        }
    }

    /// The engine's filter for this one, nil when the engine is asked another way (mailbox, accounts) or not at all (files).
    var engineFilter: InboxFilter? {
        switch self {
        case .unread: .unread
        case .needsReply: .noReply
        case .files, .vips, .thisAccount: nil
        }
    }

    /// The engine's mailbox for this one (From VIPs), nil for the others.
    var engineMailbox: Mailbox? { self == .vips ? .vips : nil }
}
