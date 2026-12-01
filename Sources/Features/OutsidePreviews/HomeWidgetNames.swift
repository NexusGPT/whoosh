import Foundation

/// Moved verbatim from apps/ios/Widgets/Home/HomeWidgetNames.swift (lane/widgets 30a26122f, local copy 90acdf5cb), so the app's preview and the
/// extension use one rule: both targets compile this file (apps/ios/project.yml).
/// The senders line of the small widget: first names, as screen 70 draws it ("Ton · Karen · Karim"). By a rule, never by a shorter sample: names are
/// added in order while the line stays within `budget` characters, so the line is made of whole names and the system never cuts one with "...".
/// The first name is always shown. Two senders with the same first name keep an initial of the last name ("Nina O.", "Nina N.") so they stay apart.
enum HomeWidgetNames {
    /// Characters the small widget's 13 point line holds on its narrowest size (screen 70's own line is 19).
    static let budget = 20
    static let joiner = " \u{00B7} "

    static func line(_ senders: [String], budget: Int = HomeWidgetNames.budget) -> String {
        let words = senders.map { $0.split(whereSeparator: \.isWhitespace).map(String.init) }.filter { !$0.isEmpty }
        let shown = words.enumerated().map { i, w -> String in
            let clash = words.enumerated().contains { $0.offset != i && $0.element[0] == w[0] }
            return clash && w.count > 1 ? "\(w[0]) \(w[1].prefix(1))." : w[0]
        }
        var out: [String] = []
        for name in shown {
            if !out.isEmpty && (out + [name]).joined(separator: joiner).count > budget { break }
            out.append(name)
        }
        return out.joined(separator: joiner)
    }
}
