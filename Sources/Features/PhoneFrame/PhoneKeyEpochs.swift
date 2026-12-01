import SwiftUI

/// Each key place's appearances in ONE drawing (a column, a foot bar), so a place that went and comes back is a NEW view (the lead, 22 Nov:
/// a leave reversed mid-way, C1 C2 C1 done quickly, could bring the leaving copy back at its leaving scale). A place is named by the drawing
/// (an offset and what it draws there, a slot and its form); a place gone from one evaluation to the next counts one more appearance, so the
/// copy that leaves keeps its old identity and finishes leaving, and the place's next key arrives as a new view (PhoneKeyArrival: 1 at rest).
/// Kept per drawing (each view holds its own), never observed: it changes no drawing by itself.
@MainActor
final class PhoneKeyEpochs {
    private var present: Set<String> = []
    private var epochs: [String: Int] = [:]

    /// The identities of `places` now, in their order.
    func ids(_ places: [String]) -> [String] {
        let now = Set(places)
        for gone in present.subtracting(now) { epochs[gone, default: 0] += 1 }
        present = now
        return places.map { "\($0)#\(epochs[$0, default: 0])" }
    }
}
