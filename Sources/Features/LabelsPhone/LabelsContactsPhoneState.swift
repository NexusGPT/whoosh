import Foundation
import Observation
import CoreGraphics

/// One page of the labels stack: a label's page, the three steps' pages, the preview, the mail in a label, or one person.
/// The contact page is keyed by one address of the person; the page reads the whole person from the core.
enum PhonePage: Hashable, Sendable {
    case label(String)
    case mail(String)
    case contact(String)
    case entry(String)
    case ai(String)
    case exit(String)
    case preview(String)

    /// The label the page is about; a contact's page is about none.
    var labelId: String? {
        switch self {
        case .label(let id), .mail(let id), .entry(let id), .ai(let id), .exit(let id), .preview(let id): return id
        case .contact: return nil
        }
    }

    /// The word the `page` row says.
    var word: String {
        switch self {
        case .label: return "label"
        case .mail: return "mail"
        case .contact: return "contact"
        case .entry: return "entry"
        case .ai: return "ai"
        case .exit: return "exit"
        case .preview: return "preview"
        }
    }
}

/// The rule the Rule sheet edits: the chain's socket key (`entry`, `other1`, `exit`) and the rule's own id.
struct RuleSheetTarget: Identifiable, Hashable {
    let chainKey: String
    let ruleId: UUID
    var id: UUID { ruleId }
}

/// The screen's one state object: the pushed pages, the list's Edit and find, the drag in flight and the failure of the last write.
/// Mail, labels and contacts stay in the core. A label's draft is the Mac's own `LabelInspectorModel` (its edits, its live proof, its Save and its
/// Re-run): the pages draw it and write through it, so the phone and the Mac say and do the same. The doors into this screen (Mailboxes' Labels
/// row, a sender's name in a thread) call `openList`, `openLabel` and `openContact`; the stack, Back, the pin and the drag go through here so the
/// socket and the real controls share one path.
@MainActor @Observable
final class LabelsContactsPhoneState {
    static let shared = LabelsContactsPhoneState()
    /// The surface id and the value of `AppModel.overlay` while this screen is up.
    static let surface = "iphone-labels-contacts"

    var path: [PhonePage] = []
    var pinFailure: String?
    /// Moves when a write lands, so the pages read the core again.
    var revision = 0
    /// The list's Edit: handles show on the labels you own.
    var editing = false
    /// The list's find field is open; its text filters the labels, and offers a new label of that name.
    var finding = false
    var find = ""
    /// The drag in flight: the label lifted by its handle, and where a drop would land.
    var lifted: String?
    var over: LabelDropTarget?
    /// Where each label row of Yours sits, so a drag can find the row under the pointer.
    var frames: [String: CGRect] = [:]
    /// A label page's header is open for its name and colour.
    var headerEditing = false
    /// A step's facts card is open (a chain key, as the socket names it).
    var factsOpen: Set<String> = []
    /// The Rule sheet (frame 47) is open on this rule: tapped on its line, or just added.
    var ruleSheet: RuleSheetTarget?
    /// What opened and closed the sheet, newest last (kept short): the socket reads it, so a sheet that is gone says what took it away.
    var ruleSheetLog: [String] = []
    /// The Rule sheet's value field holds the keyboard focus now (written by the sheet, read by the socket row only).
    var ruleSheetFocused = false
    /// Each opening takes a number; the sheet's content says when it has appeared for that number (read only by `sheetSaysClosed`).
    var ruleSheetAsked = 0
    var ruleSheetAppeared = 0
    /// False from the close until SwiftUI says the sheet has finished leaving (served on the sheet's row as `left`, for a driven case to wait on before it measures the page).
    var ruleSheetLeft = true
    /// The Rule sheet's field chips' tops (global points), keyed by the chip's id: WRITE-ONLY, never read by a view (the probe row serves them).
    var ruleChipTops: [String: Double] = [:]
    /// Each list row's top, by label id (written by the row's geometry, served as `top` on the labels rows, never read by a view).
    var labelRowTops: [String: Double] = [:]
    /// The drawn copies of each page of this part, by the page's key, and each copy's box in the window (LabelsPageMark, LabelsPhoneRest.swift):
    /// WRITE-ONLY for the views (served on the `page` row as the page's rest facts), so no write draws anything again.
    @ObservationIgnored var pageCopies: [String: Set<UUID>] = [:]
    @ObservationIgnored var pageBoxes: [UUID: CGRect] = [:]
    /// The box of the last copy of each page that left, by the page's key: a copy that comes back unmoved gets it again (LabelsPhoneRest.swift). Write-only
    /// for the views like the two above; one entry per key, dropped at the page's next appear.
    @ObservationIgnored var pageKept: [String: (copy: UUID, box: CGRect)] = [:]

    private init() {}

    /// `fixture reset` puts the screen's own state back: the pages popped (which drops the open draft), Edit off, the find field closed and empty, no
    /// drag, no open header or facts card, no shown failure. The mail, the labels and their rules are the engine's and stay. The screen itself is
    /// popped by the router (the stack), as for every part. A person meets the same leftover only until the next way in: `openList` clears the path,
    /// the failure and Edit; the find text and an open header end with Back.
    func fixtureReset() {
        setPath([])
        pinFailure = nil; editing = false; finding = false; find = ""
        lifted = nil; over = nil; headerEditing = false; factsOpen = []; closeRuleSheet("reset")
    }

    /// The Mac's inspector model, the draft of the label the open pages are about.
    var editor: LabelInspectorModel { LabelInspectorModel.shared }

    /// The label the open pages are about: the last page of a label.
    var currentLabelId: String? { path.reversed().compactMap(\.labelId).first }

    var currentContactAddress: String? {
        if case .contact(let a)? = path.last { return a }
        return nil
    }

    // MARK: the door and the stack

    func openList(in m: AppModel) { setPath([]); pinFailure = nil; editing = false; m.overlay = Self.surface }

    @discardableResult
    func openLabel(_ id: String, in m: AppModel) -> Bool {
        guard m.core.labels().contains(where: { $0.id == id }) else { return false }
        pinFailure = nil; m.overlay = Self.surface
        setPath([.label(id)])
        return true
    }

    @discardableResult
    func openContact(address: String, in m: AppModel) -> Bool {
        guard m.core.contact(address: address) != nil else { return false }
        setPath([.contact(address)]); m.overlay = Self.surface
        return true
    }

    func push(_ page: PhonePage) { pinFailure = nil; setPath(path + [page]) }

    /// The one write of the path (the root's system Back writes it too): the editor follows, so it holds the draft of the label on top and none otherwise.
    func setPath(_ pages: [PhonePage]) {
        // the root's stack writes the path back when it settles; only a path that really changed closes the sheet (a same-path write took it away
        // while it was opening, the red of the local build's first labels round)
        if pages != path { closeRuleSheet("path") }
        path = pages
        syncEditor()
    }

    /// Opens the editor on the label the pages are about, closes it when no page of a label stands. A draft kept across the steps' pages is the same label: not reopened.
    func syncEditor() {
        guard let id = currentLabelId else { _ = editor.close(); headerEditing = false; return }
        if editor.labelId != id { _ = editor.openModify(id); headerEditing = false }
    }

    /// Back pops one page; on the first page it leaves the screen. A draft not saved is dropped, as the Mac's Esc drops it.
    @discardableResult
    func back(_ m: AppModel) -> Bool {
        if path.isEmpty { editing = false; finding = false; m.overlay = nil } else { pinFailure = nil; setPath(Array(path.dropLast())) }
        return true
    }

    // MARK: a label's page

    /// Save: the Mac's apply, which replaces every field and the three cards, then asks the Re-run question when the filing moved.
    @discardableResult
    func save() -> Bool {
        guard editor.apply() else { return false }
        revision += 1
        return true
    }

    @discardableResult
    func rerun() -> Bool { editor.rerun() }

    @discardableResult
    func notNow() -> Bool { editor.notNow() }

    /// A message of a list opens its thread, the way the inbox row does.
    func openThread(_ messageId: String, in m: AppModel) -> Bool {
        m.focus(messageId: messageId); m.overlay = "iphone-thread"
        return true
    }

    func touch() { revision += 1 }
}
