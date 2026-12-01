import Foundation
import CoreGraphics

/// UNIT Q2 (the lead's order of 27 Nov 16:5x; the owner, 16:4x, four pictures of his phone's search): the search keeps its last answer while a newer one comes (Q2.1), draws its placeholder lines only when nothing of the search is
/// listed and SEARCH_PLACEHOLDER_AFTER_MS passed with no answer (Q2.2), and its list ends above the foot's first drawn part (Q2.4). Q2.6: the
/// facts a device checks it by, read at the row's read.
@MainActor
extension SearchPhoneModel {
    /// Q2.1: the list shows an older answer of this search while a newer one is asked (the count line says so with the catalogue's "Searching").
    var answerStale: Bool { answered && waitingNewer }

    /// Q2.2: the placeholder lines are due once the ledger's wait passed with no answer and nothing listed; a newer wait or an answer drops this one.
    func waitPlaceholder() {
        placeholderGen &+= 1
        let g = placeholderGen
        placeholderDue = false
        DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(WhooshConstants.SEARCH_PLACEHOLDER_AFTER_MS)) {
            MainActor.assumeIsolated {
                let m = SearchPhoneModel.shared
                guard g == m.placeholderGen, m.active, m.phase == .searching, m.results.isEmpty, !m.answered else { return }
                m.placeholderDue = true; SearchPhoneJob.placeholderShown &+= 1
            }
        }
    }
}

@MainActor
enum SearchPhoneSteady {
    /// Q2.4: what the frame's offers' line takes over the raised field (PhoneFootFind: the line `offerLine` tall over the capsule, `offerGap`
    /// between), in global points; 0 when no offer stands or the field is not raised.
    static func offersRoom(scale: CGFloat) -> CGFloat {
        guard let keys = SearchPhoneKeys.set(), keys.findRaised, !(keys.find?.offers.isEmpty ?? true) else { return 0 }
        return (PhoneMetrics.offerLine + PhoneMetrics.offerGap) * scale
    }

    /// Q2.6: the list's visible bottom, the probe's own frame of `iphone-search.list` (global points); -1 while the probe measures nothing.
    static func listBottom() -> Double { FrameProbe.frame("iphone-search.list").map { Double($0.maxY) } ?? -1 }

    /// Q2.6: the top of the foot's first drawn part: the cards' box (when it holds a card), the offers' line and the field, the probe's own
    /// frames (global points); -1 while the probe measures none of them.
    static func footTop() -> Double {
        let parts = [FrameProbe.frame("iphone-search.foot.box"), FrameProbe.frame("iphone-search.find.offers"), FrameProbe.frame("iphone-search.foot.field")]
        return parts.compactMap { $0 }.filter { $0.height > 0 }.map { Double($0.minY) }.min() ?? -1
    }
}
