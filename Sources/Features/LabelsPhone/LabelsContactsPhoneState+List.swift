import Foundation
import CoreGraphics

/// The list's writes (screen 44): Edit, find, a pin, the drag and its drop, a new label. Each one goes through the core (`pinLabel`, `reorderLabel`, the Mac's create).
extension LabelsContactsPhoneState {
    func toggleEditing() { editing.toggle(); lifted = nil; over = nil; pinFailure = nil }

    func beginFind() { finding = true }
    /// The raised field's Cancel (unit L1.2): the keyboard down and the typed words gone, the whole list back.
    func endFind() { finding = false; find = "" }

    /// The only write of the list besides the drag: a pin. A refusal (a view is not a label, a core that says no) stays in place in the core's words.
    @discardableResult
    func setPinned(_ id: String, _ on: Bool, _ m: AppModel) -> Bool {
        if let words = ViewRefusal.words(for: .pinLabel(labelId: id, pinned: on)) { pinFailure = words; return false }
        guard m.perform(.pinLabel(labelId: id, pinned: on)) else {
            pinFailure = m.lastFailure?.reasonWords ?? Words.text("That label is gone.")
            return false
        }
        pinFailure = nil; revision += 1
        return true
    }

    /// The drag's release and the socket's `drop-<zone>` land here: the core saves the new parent and position (`reorderLabel`) and refuses in words.
    @discardableResult
    func land(_ target: LabelDropTarget, moving id: String, _ m: AppModel) -> Bool {
        lifted = nil; over = nil
        guard let d = LabelDrag.destination(target, moving: id, labels: m.core.labels()) else { return false }
        guard m.perform(.reorderLabel(labelId: id, newParentId: d.parent, newIndex: d.index)) else {
            pinFailure = m.lastFailure?.reasonWords ?? Words.text("That label is gone.")
            return false
        }
        pinFailure = nil; revision += 1
        return true
    }

    /// The pointer moves over the rows: the row and the zone a drop would take.
    func drag(_ id: String, at point: CGPoint, frames: [String: CGRect]) {
        lifted = id
        over = LabelDrag.target(at: point, frames: frames, dragging: id)
    }

    /// The pointer is released.
    @discardableResult
    func drop(_ id: String, at point: CGPoint, frames: [String: CGRect], _ m: AppModel) -> Bool {
        guard let t = LabelDrag.target(at: point, frames: frames, dragging: id) else { lifted = nil; over = nil; return false }
        return land(t, moving: id, m)
    }

    /// A new label of this name, written by the Mac's own create, then opened on its page with the header ready for the name.
    @discardableResult
    func newLabel(_ m: AppModel, name: String) -> Bool {
        let n = name.trimmingCharacters(in: .whitespacesAndNewlines)
        let word = n.isEmpty ? LabelsPhoneWords.newLabel : n
        guard editor.openNew(parent: nil, name: word), editor.create(), let id = editor.labelId else {
            pinFailure = editor.failure ?? editor.refusal?.words
            _ = editor.close()
            return false
        }
        find = ""; finding = false; pinFailure = nil; revision += 1
        setPath(path + [.label(id)])
        headerEditing = n.isEmpty
        return true
    }
}

extension LabelsContactsPhoneState {
    /// A tap on a rule line opens the Rule sheet on it.
    func openRule(_ key: String, _ id: UUID) { ruleSheet = RuleSheetTarget(chainKey: key, ruleId: id); ruleSheetAsked += 1; noteRuleSheet("open \(key)") }

    /// Every close goes through here, with its reason. The sheet has left once no copy of it is drawn and nothing targets it, whichever came last
    /// (unit C7.2): its last copy's disappear says it (LabelsPhoneRest.swift pageLeft); a close that comes after that copy went says it here.
    func closeRuleSheet(_ why: String) { if ruleSheet != nil { ruleSheet = nil; ruleSheetFocused = false; ruleSheetLeft = false; ruleChipTops = [:]; noteRuleSheet("closed: \(why)"); if pageCopies[LabelsPhoneRestKey.sheet] == nil { ruleSheetLeft = true; noteRuleSheet("left: no copy drawn at the close") } } }

    /// The sheet's own nil (a swipe down, or a sheet that finished leaving). A nil belongs to the sheet that was on screen: while the sheet just asked for
    /// has NOT appeared yet (`ruleSheetAppeared` lags `ruleSheetAsked`) the nil is the leaving sheet's and is dropped; once it has appeared, a nil closes it.
    func sheetSaysClosed() {
        if ruleSheet == nil { ruleSheetLeft = true; noteRuleSheet("left"); return }      // the nil SwiftUI writes when a closed sheet has finished leaving
        if ruleSheetAppeared < ruleSheetAsked { noteRuleSheet("late nil dropped: asked \(ruleSheetAsked), appeared \(ruleSheetAppeared)"); return }
        closeRuleSheet("dismissed by the sheet"); ruleSheetLeft = true
    }

    /// The sheet's content has appeared for the latest ask (its onAppear).
    func ruleSheetDidAppear() { ruleSheetAppeared = ruleSheetAsked }

    func noteRuleSheet(_ words: String) { ruleSheetLog = Array((ruleSheetLog + [words]).suffix(6)) }

    /// "Add a rule" adds the line and opens the sheet on it (frame 47): the same act for the drawn button and the socket.
    func addRuleAndOpen(_ key: String, _ ref: ChainRef) {
        editor.addRule(ref)
        if let last = editor.chain(ref)?.rows.last { openRule(key, last.id) } else { noteRuleSheet("add rule: no line in chain \(key)") }
    }
}

extension LabelsContactsPhoneState {
    /// The name the frame's top line shows after its chevron: the page this one returns to. A step page or a preview returns to its label's page (named
    /// by the label); a label's page returns to the list ("Labels"). Asked by another screen above this one (a thread opened from a label's mail), it
    /// is the name of the page that stands on top of this screen now.
    func parentTitle(_ m: AppModel) -> String {
        let askedByMyPage = m.surface == Self.surface
        let page: PhonePage? = askedByMyPage ? (path.count >= 2 ? path[path.count - 2] : nil) : path.last
        guard let id = page?.labelId else { return LabelsWords.labels }
        return m.core.labels().first { $0.id == id }?.name ?? LabelsWords.labels
    }
}
