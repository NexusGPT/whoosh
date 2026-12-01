import SwiftUI

/// THE PAGE'S OWN REST FACTS (labels r3, 24 Nov: the box cases of IP-labels-7 read a page in motion on a loaded Mac, the same build red on one run and
/// green on the next). Each drawn copy of a page of this part says that it stands (its appear), where its box lies in the window (its geometry, `.global`)
/// and that it left (its disappear). The `page` row serves them (`top_key`, `top_copies`, `top_box`, `copies`): a driven case that measures a place
/// judges only once the page on top stands in ONE copy, the app is idle (the no-op door `test.settle` and the socket's own phases) and two reads in a row
/// agree. A fact of the views themselves: no clock, no timer. The state it writes is never read by a view.
struct LabelsPageMark: ViewModifier {
    let key: String
    @State private var copy = UUID()   // this drawn copy of the page (a page can be drawn twice while one copy leaves)

    func body(content: Content) -> some View {
        content
            .onAppear { LabelsContactsPhoneState.shared.pageStands(key, copy) }
            .onGeometryChange(for: CGRect.self, of: { $0.frame(in: .global) }) { LabelsContactsPhoneState.shared.pageMoved(copy, $0) }
            .onDisappear { LabelsContactsPhoneState.shared.pageLeft(key, copy) }
    }
}

/// The key the Rule sheet is marked by (it is not a page of the path: it stands over the entry rules page).
enum LabelsPhoneRestKey {
    static let sheet = "sheet"
}

extension View {
    /// Marks a page of this part for its rest facts (LabelsPageMark), under the key the `page` row names it by (LabelsContactsPhoneState.pageKey).
    func labelsPageMark(_ key: String) -> some View { modifier(LabelsPageMark(key: key)) }
}

extension LabelsContactsPhoneState {
    /// The key a page is marked by: `list` for the list, `<page word>:<label id>` for a page of a label, `contact:<address>` for a person.
    nonisolated static func pageKey(_ page: PhonePage?) -> String {
        guard let page else { return "list" }
        if case .contact(let a) = page { return "contact:\(a)" }
        return "\(page.word):\(page.labelId ?? "")"
    }

    /// A copy of the page `key` appeared. A copy that comes back (the page over it left) and did not move writes no geometry, so it gets back the box
    /// it stood in when it left (unit C7: the list served no box after every return on build 08a0f17ac). One kept box per key, dropped at that appear.
    func pageStands(_ key: String, _ copy: UUID) {
        pageCopies[key, default: []].insert(copy)
        if pageBoxes[copy] == nil, let kept = pageKept[key], kept.copy == copy { pageBoxes[copy] = kept.box }
        pageKept[key] = nil
    }

    /// A copy's box in the window moved (its own geometry).
    func pageMoved(_ copy: UUID, _ box: CGRect) { pageBoxes[copy] = box }

    /// A copy of the page `key` disappeared: it is no longer counted, and its box moves to the page's kept box (served again only if it comes back).
    func pageLeft(_ key: String, _ copy: UUID) {
        pageCopies[key]?.remove(copy)
        if pageCopies[key]?.isEmpty == true { pageCopies[key] = nil }
        if let box = pageBoxes.removeValue(forKey: copy) { pageKept[key] = (copy: copy, box: box) }
        // the Rule sheet has finished leaving when its last copy disappears (labels r3, round 2: closed by its Done door, the sheet's binding is already
        // nil, so SwiftUI writes no nil through it and `left` stayed false for 180 passes on the device run of 8d95521bb)
        if key == LabelsPhoneRestKey.sheet, pageCopies[key] == nil, ruleSheet == nil, !ruleSheetLeft {
            ruleSheetLeft = true; noteRuleSheet("left: its last copy disappeared")
        }
    }
}
