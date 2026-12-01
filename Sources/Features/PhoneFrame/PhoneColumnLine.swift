import SwiftUI

/// The line under a column key or cap (its word, or its note "1 of 23"), centred under it, in duo.css `.k`'s 500 10.5/12 and ink2.
/// THE RULE (lead, 20 Nov: the 14 catalogue languages; never clip, fade, break inside a word or scale): the word keeps the catalogue's size
/// always. The first of these forms that fits the key's column frame (columnKeyWidth) is drawn:
///   the whole on one line; two lines split at the space that balances them best (one hyphenated word: after its hyphen), each line
///   `fixedSize`; else the same lines in the key's width with their letters TIGHTENED (`allowsTightening`, the system's own means: German
///   "Zurückstellen" needs 1.7 of 69.7, 2.4 %), each line its own one-line text so the tightening applies to it.
/// A text without spaces in a script that writes no spaces (Japanese, Chinese) wraps between its characters, as that script does. No form
/// scales the word (no `minimumScaleFactor`): a word that does not fit with tightening is a design question, named by framelook FL95.
/// `id`: the key's id; the drawn form and width are served on the state row (`word_forms`, `word_w`).
struct PhoneColumnLine: View {
    let words: String
    var id: String? = nil

    var body: some View {
        let lines = Self.twoLines(words)
        ViewThatFits(in: .horizontal) {
            text(words).fixedSize().phoneWordForm(id, "one")
            if let lines { VStack(spacing: 0) { text(lines.0).fixedSize(); text(lines.1).fixedSize() }.phoneWordForm(id, "two") }
            tight(lines)
        }
        .frame(maxWidth: PhoneMetrics.columnKeyWidth)
    }

    private func text(_ s: String) -> some View {
        Text(s).phoneText(PhoneType.columnWord).foregroundStyle(WhooshPalette.secondaryLabel)
    }

    /// Nothing fits at its own width: the lines in the key's width, their letters tightened; a spaceless CJK text wraps between its characters.
    @ViewBuilder private func tight(_ lines: (String, String)?) -> some View {
        if lines == nil, Self.writesNoSpaces(words) {
            text(words).lineLimit(2).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true).phoneWordForm(id, "wrap")
        } else if let lines {
            VStack(spacing: 0) {
                text(lines.0).lineLimit(1).allowsTightening(true)
                text(lines.1).lineLimit(1).allowsTightening(true)
            }
            .phoneWordForm(id, "tight-two")
        } else {
            text(words).lineLimit(1).allowsTightening(true).phoneWordForm(id, "tight-one")
        }
    }

    /// Two lines split at the space that leaves the longer line shortest (in characters); a single hyphenated word splits after its hyphen,
    /// which it keeps ("Pré-" over "visualização"); nil for a single word without one.
    static func twoLines(_ s: String) -> (String, String)? {
        let parts = s.split(separator: " ").map(String.init)
        if parts.count == 1, let dash = s.firstIndex(of: "-"), dash != s.startIndex, s.index(after: dash) != s.endIndex {
            return (String(s[...dash]), String(s[s.index(after: dash)...]))
        }
        guard parts.count > 1 else { return nil }
        let cut = (1..<parts.count).min { a, b in
            max(parts[..<a].joined(separator: " ").count, parts[a...].joined(separator: " ").count)
                < max(parts[..<b].joined(separator: " ").count, parts[b...].joined(separator: " ").count)
        } ?? 1
        return (parts[..<cut].joined(separator: " "), parts[cut...].joined(separator: " "))
    }

    /// A script that writes no spaces between its words: kana and CJK ideographs.
    static func writesNoSpaces(_ s: String) -> Bool { s.unicodeScalars.contains { (0x3040...0x30FF).contains($0.value) || (0x4E00...0x9FFF).contains($0.value) } }
}

private extension View {
    /// The form a key's line is drawn in and its drawn width (points, its own box: a shrunk stand-in box does not change it), for the state row.
    func phoneWordForm(_ id: String?, _ form: String) -> some View {
        onAppear { if let id, PhoneFrameState.shared.wordForms[id] != form { PhoneFrameState.shared.setWordForm(id, form) } }   // SC2e: a value the frame holds is not sent again
            .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { w in if let id, PhoneFrameState.shared.wordWidths[id] != w { PhoneFrameState.shared.setWordWidth(id, w) } }
    }
}

/// THE COLUMN'S WORD-DROP RULE (lead, 20 Nov 17:1x, on the owner's picture of 16:48): when a key set does not fit its room even with no gap
/// between its keys (the reply's Cancel, Send and its cap of three with the keyboard up on the opened Duo: 276 in 262), the column draws its
/// keys WITHOUT the words under them, ALL of them at once, never some; the words come back the moment the set fits again (the keyboard down).
/// Every key keeps its 52 circle and its place; each keeps its word as its accessibility label. Chosen by PhoneOwnColumn (ViewThatFits over
/// the set with words, then without); read here and by PhoneFrameKeyButton and PhoneFrameKeyCap.
extension EnvironmentValues {
    var phoneColumnWords: Bool {
        get { self[PhoneColumnWordsKey.self] }
        set { self[PhoneColumnWordsKey.self] = newValue }
    }
}

private struct PhoneColumnWordsKey: EnvironmentKey {
    static let defaultValue = true
}
