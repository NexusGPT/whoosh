import Foundation

/// The sheets the open mail raises (screens 28 to 32): one at a time, each a separate presentation over the mail (never a stack).
public enum ThreadSheet: String, Identifiable, Sendable {
    case more, label, snooze, why, note, block
    public var id: String { rawValue }
}

/// The pages the open mail pushes on the root's one stack (screens 26 and 27, docs/IPHONE-CONTRACT.md section 0 "Pages").
public enum ThreadPage: Hashable, Sendable {
    case files
    case preview(Int)
}

/// Drive seam, fixture core only: a mail of the owner's drawings (docs/design/fixtures/mac-main-sample.json `sample_mails`) shown in the open
/// message's body place, so a hidden check reaches a designed, a written and a wide mail without a corpus of raw HTML. Nothing is stored.
public struct ThreadSample: Equatable, Sendable {
    public let name: String
    public let content: MessageBodyContent
    public let sender: String
}

/// The two sheets older callers name by a flag (the note, the More sheet), and the earlier messages' fold.
extension ThreadPhoneState {
    public var moreOpen: Bool {
        get { sheet == .more }
        set { if newValue { sheet = .more } else if sheet == .more { sheet = nil } }
    }
    public var noteOpen: Bool {
        get { sheet == .note }
        set { if newValue { sheet = .note } else if sheet == .note { sheet = nil } }
    }

    // MARK: earlier messages

    public func toggleExpanded(_ index: Int) {
        if expanded.contains(index) { expanded.remove(index) } else { expanded.insert(index) }
    }
}
