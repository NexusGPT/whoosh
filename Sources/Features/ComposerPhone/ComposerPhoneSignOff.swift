import Foundation

/// A draft written into a message that has a signature must not carry its own sign-off: the page draws the signature under the text, so a draft ending "Assem" beside
/// "Best, Assem Chammah" signs twice (the lead, 21 Nov, pair 029). The writer of the Mac composer is wrapped for one write of the phone's page: what it returns is trimmed on landing.
/// The wrapper lives here, not in the Mac's writer: the Mac's composer is not changed.
struct ComposerPhoneSignOff: ComposerWriter {
    let base: any ComposerWriter
    let signature: String

    func draft(instruction: String, to: [String], subject: String, fromAddress: String) async throws -> String {
        Self.trimmed(try await base.draft(instruction: instruction, to: to, subject: subject, fromAddress: fromAddress), signature: signature)
    }
    func rewrite(_ paragraph: String, as style: RewriteStyle) async throws -> String { try await base.rewrite(paragraph, as: style) }
    func instantReplies(to message: String, subject: String) async throws -> [String] { try await base.instantReplies(to: message, subject: subject) }

    /// The draft without its last paragraph when that paragraph is a sign-off: at most 3 short lines, and either its first line ends with a comma ("Best,") or every line is
    /// words of the signature ("Assem"). A signature that is empty trims nothing; a draft of one paragraph is kept whole.
    static func trimmed(_ text: String, signature: String) -> String {
        let sig = signature.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !sig.isEmpty else { return text }
        var paragraphs = text.trimmingCharacters(in: .whitespacesAndNewlines).components(separatedBy: "\n\n")
        guard paragraphs.count > 1, let last = paragraphs.last else { return text }
        let lines = last.split(separator: "\n", omittingEmptySubsequences: true).map { $0.trimmingCharacters(in: .whitespaces) }
        guard !lines.isEmpty, lines.count <= 3, lines.allSatisfy({ $0.count <= 40 }) else { return text }
        let closing = lines[0].hasSuffix(",")
        let inSignature = lines.allSatisfy { sig.localizedCaseInsensitiveContains($0) }
        guard closing || inSignature else { return text }
        paragraphs.removeLast()
        return paragraphs.joined(separator: "\n\n")
    }
}
