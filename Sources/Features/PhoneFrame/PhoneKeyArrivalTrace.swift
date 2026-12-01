import Foundation
import CoreGraphics

/// Every copy of a frame key in the tree, served as `key_arrivals` in the order of `keys` (the lead, dev-77ab7d081 and dev-37177bd29: after
/// C1 C2 C1 the inbox's `tools.0` measured 0.9 of its layout box at rest, "drawn by another view too"). One record per COPY, under the id it
/// bears NOW (a column place keeps its view across screens while its key's id changes). Per copy: [appeared, arrivals run, ms since first
/// evaluated, ms since it disappeared (-1: not gone), words drawn (1/0), x, y, w, h of its own drawn box in global points (every scale on
/// it included: its arrival's and a leaving transition's)]. A copy that disappeared is kept, marked, so a copy still drawn after its going
/// shows. Plain statics, never observed.
@MainActor
enum PhoneKeyArrivalTrace {
    private struct Copy {
        var id: String
        var appeared = false
        var runs = 0
        var since = Date()
        var gone: Date?
        var words = true
        var box: CGRect = .zero
    }
    private static var copies: [UUID: Copy] = [:]

    static func seen(_ id: String, _ copy: UUID, runs: Int, words: Bool) {
        var c = copies[copy] ?? Copy(id: id)
        c.id = id; c.runs = runs; c.words = words
        copies[copy] = c
    }
    static func appeared(_ id: String, _ copy: UUID, runs: Int) {
        var c = copies[copy] ?? Copy(id: id)
        c.id = id; c.appeared = true; c.runs = runs; c.gone = nil
        copies[copy] = c
    }
    static func framed(_ copy: UUID, _ box: CGRect) { copies[copy]?.box = box }
    static func gone(_ copy: UUID) {
        copies[copy]?.gone = Date()
        // only the latest gone copies are kept (a long run makes many): the twenty most recent
        let old = copies.filter { $0.value.gone != nil }.sorted { ($0.value.gone ?? .distantPast) > ($1.value.gone ?? .distantPast) }.dropFirst(20).map(\.key)
        for k in old { copies[k] = nil }
    }

    static func rows(_ id: String) -> [[Double]] {
        let now = Date()
        return copies.values.filter { $0.id == id }.sorted { $0.since < $1.since }.map { c in
            [c.appeared ? 1 : 0, Double(c.runs), now.timeIntervalSince(c.since) * 1000, c.gone.map { now.timeIntervalSince($0) * 1000 } ?? -1,
             c.words ? 1 : 0, Double(c.box.minX), Double(c.box.minY), Double(c.box.width), Double(c.box.height)]
        }
    }
}
