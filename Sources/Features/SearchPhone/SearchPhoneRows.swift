import Foundation
#if canImport(UIKit)
import UIKit
import UIKit.UIGestureRecognizerSubclass   // SB2.1: the watch sets its own state (fails at the touch's end)
#endif

/// What the socket verb `rows` reads on the phone search screen (ax ids `iphone-search.<part>`): the facts the screen draws,
/// in the order it draws them. Every read settles the search first, so a `type` followed at once by `rows` reads the rows
/// that text finds.
@MainActor
enum SearchPhoneRows {
    static var s: SearchPhoneModel { .shared }

    static func menuOptions(_ m: SearchPhoneMenu) -> [SearchPhoneOption] {
        switch m {
        case .account:
            let all = [SearchPhoneOption(id: "all", title: Words.text("All accounts"), on: s.filters.accountId == nil)]
            return all + PhoneAccounts.all(s.app).map { SearchPhoneOption(id: $0.id, title: $0.name, on: s.filters.accountId == $0.id, accountId: $0.id) }
        case .sender:
            return s.senderNames.enumerated().map { SearchPhoneOption(id: "\($0.offset)", title: $0.element, on: s.filters.sender == $0.element) }
        case .date:
            return SearchPhoneFilters.months.map { SearchPhoneOption(id: $0.lowercased(), title: Words.text("Before %@", SearchPhoneFilters.shown($0)), on: s.filters.beforeMonth == $0) }
        }
    }

    /// The four chips under the field, each with its label as drawn and whether it holds a value.
    static var chips: [SearchPhoneChip] {
        let f = s.filters
        var all = [
            SearchPhoneChip(kind: "account", label: Words.text("Account"), value: f.accountId.map { PhoneAccounts.of($0, in: s.app).name }),
            SearchPhoneChip(kind: "sender", label: Words.text("Sender"), value: f.sender),
            SearchPhoneChip(kind: "date", label: Words.text("Date"), value: f.beforeMonth),
            SearchPhoneChip(kind: "attachment", label: Words.text("Attachments"), value: f.attachment ? Words.text("Has a file") : nil),
        ]
        // the domain pill "From @<domain>" stands under the field only while a domain is chosen (SPEC A153): a fifth kind with no picker
        if let d = f.domain { all.insert(SearchPhoneChip(kind: "domain", label: Words.text("From %@", "@" + d), value: "@" + d), at: 2) }
        return all
    }

    static func chipLabel(_ c: SearchPhoneChip) -> String {
        guard let v = c.value else { return c.label }
        switch c.kind {
        case "sender", "domain": return Words.text("From %@", v)
        case "date": return Words.text("Before %@", SearchPhoneFilters.shown(v))
        default: return v
        }
    }

    /// The rows of the whole screen: these, and the field's own (`SearchPhoneRowsField.swift`).
    static var all: [String: (AppModel) throws -> [ControlRow]] { base.merging(field) { a, _ in a } }

    private static var base: [String: (AppModel) throws -> [ControlRow]] { [
        "iphone-search.back": { _ in [PhoneSearchBack.row] },   // unit SB1: the in-place back that follows the finger (PhoneSearchBack)
        "iphone-search.state": { _ in
            let unseen = s.text != s.seenText || s.dirty; s.settle()   // K2.1: read BEFORE the row's own settle runs a waiting search
            let x = s.meaning
            var row: ControlRow = ["ax": "iphone-search.state", "state": s.phase.rawValue, "active": s.active, "text": s.text, "count": s.results.count, "matches": s.matchedCount, "related": s.relatedCount, "rest": s.restCount, "tail_pending": s.tailPending,
                     "filters": s.filters.isEmpty ? 0 : 1, "pills": pills.count, "strip": s.filtersOpen, "keyboard": s.keyboardUp, "suggestions": s.suggestions.count,
                     "commands": s.commands.count, "moving": s.moving, "column": SearchPhoneKeys.columnUp, "meaning": x.usable ? "ready" : x.state.rawValue,
                     "meaning_missing": s.meaningLineVisible, "naming": s.naming, "menu": s.menu?.rawValue ?? "",
                     "can_save": s.canSave, "set_keys": SearchPhoneKeys.set().map { $0.keys.map(\.id) } ?? [], "keys_set_runs": SearchPhoneKeys.setRuns, "results_drawn": SearchPhoneDrawn.drawn, "results_covered": SearchPhoneDrawn.covered, "keys_builds": SearchPhoneKeys.builds, "keys_last_hand": SearchPhoneKeys.lastReason, "focus_reports": s.focusReports, "focus_last": s.focusLast, "focus_source": s.focusSource, "keys_owed": SearchPhoneKeys.owed, "stage": s.stage, "tail_listed": s.everyResult.count,
                     "opened": s.openedMessageId ?? NSNull(), "opened_hit": s.openedHitMessageId ?? NSNull(), "says": s.notes.joined(separator: " · ")]
            row["keyboard_down_by"] = s.keyboardUp ? "" : s.keyboardDownBy   // N4.1: why the keyboard is down
            row["result_taps"] = SearchResultTouch.taps; row["result_touches_dropped"] = SearchResultTouch.dropped   // SB2.4
            row["text_unseen"] = unseen; row["typed_changes"] = SearchTypedWatch.typedChanges; row["searches_run"] = SearchTypedWatch.searchesRun   // K2.1
            row.merge(SearchPhoneJob.facts) { a, _ in a }   // Q1.1: the stamps and the build's counts
            return [row]
        },
        "iphone-search.field": { _ in
            s.settle()
            let column = SearchPhoneKeys.columnUp, resting = !s.keyboardUp && !column
            // what the frame's foot draws now (the keys of `SearchPhoneKeys.set`): Cancel with the keyboard up, Mailboxes and Compose with it down (the column's own
            // keys while it stands)
            let way = column ? "" : s.keyboardUp ? "Cancel" : "Mailboxes"
            return [["ax": "iphone-search.field", "text": s.text, "placeholder": Words.text("Search or type a command"), "empty": s.isIdleInput,
                     "cancel": s.keyboardUp && !column ? "iphone-search.key.way-out" : "", "way_out": way,
                     "foot": resting ? ["iphone-search.key.way-out", "iphone-search.key.field-key"] : []]]
        },
        "iphone-search.filters": { _ in
            s.settle()
            return chips.map { c in
                ["ax": "iphone-search.filter.\(c.kind)", "kind": c.kind, "label": chipLabel(c), "on": c.value != nil, "value": c.value ?? NSNull(),
                 "menu_open": s.menu?.rawValue == c.kind, "clear": "iphone-search.filter.\(c.kind).clear"]
            }
        },
        "iphone-search.filter.menu": { _ in
            guard let m = s.menu else { return [] }
            return menuOptions(m).map { o in
                ["ax": "iphone-search.filter.\(m.rawValue).\(o.id)", "menu": m.rawValue, "id": o.id, "title": o.title, "on": o.on,
                 "account": o.accountId ?? NSNull()]
            }
        },
        "iphone-search.results": { _ in
            s.settle()
            let m = s.app
            return s.results.enumerated().map { i, r in
                let a = PhoneAccounts.of(r.row.accountId, in: m)
                return ["ax": "iphone-search.results.\(i)", "id": r.row.messageId, "thread": r.row.threadId, "account": r.row.accountId,
                        "account_name": a.name, "mark_colour": a.colour, "mark_icon": a.markIcon,
                        "sender": r.row.senderName, "subject": r.row.subject, "passage": SearchPhoneWords.passage(r), "unread": r.row.unread,
                        "attachment": r.attachmentName ?? NSNull(), "attachment_says": r.attachmentSays ?? NSNull(),
                        "matched_in": r.matchedIn, "part": r.part.rawValue,
                        "highlights": SearchPhoneWords.markedWords(r, in: s.engineQuery(includingSender: true)),
                        "found": SearchPhoneFound.source(r), "found_line": SearchPhoneFound.line(r), "bold": SearchPhoneFound.boldWords(r),
                        "hit_message": SearchPhoneModel.holder(of: r),
                        "opened": r.row.messageId == s.openedMessageId]
            }
        },
        "iphone-search.header": { _ in
            s.settle()
            return s.phase == .results || s.phase == .none ? [["ax": "iphone-search.header", "count": s.countLine, "matches": s.matchedCount, "related": s.relatedCount, "rest": s.restCount, "stage": s.stage,
                                                              "filter": SearchPhoneKeys.columnUp ? "" : "iphone-search.filter", "save": s.canSave && !SearchPhoneKeys.columnUp ? "iphone-search.save" : ""]] : []
        },
        // the thin line above the related mail (or the ranking line): absent when the engine has nothing to say there
        "iphone-search.divider": { _ in
            s.settle()
            guard let t = s.dividerTitle, !s.showsNoMatch else { return [] }      // frame 21: no caption is drawn on the no-match page, so no row says there is one
            return [["ax": "iphone-search.divider", "title": t, "before": s.matchedCount]]
        },
        // the closed line "All other mail · N" (SPEC A150): its count, whether it is open and how many rows it lists; absent while the rest is not known or empty
        "iphone-search.more": { _ in
            s.settle()
            guard s.showsMore else { return [] }
            return [["ax": "iphone-search.more", "title": SearchResultsList.moreTitle, "count": s.restCount, "open": s.restOpen, "listed": s.results.count - s.upperCount]]
        },
        "iphone-search.skeleton": { _ in
            s.settle()
            return [["ax": "iphone-search.skeleton", "loading": s.phase == .searching && s.results.isEmpty]]
        },
        "iphone-search.empty": { _ in
            s.settle()
            guard s.showsNoMatch, s.commands.isEmpty else { return [] }
            return [["ax": "iphone-search.empty", "title": Words.text("No match"), "line": SearchPhoneWords.noMatchLine(s), "everywhere": s.filters.accountId != nil ? "iphone-search.everywhere" : ""]]
        },
        "iphone-search.recent": { _ in s.recents.enumerated().map { i, q in ["ax": "iphone-search.recent.\(i)", "text": q] } },
        "iphone-search.meaning": { _ in
            s.settle()
            guard s.meaningLineVisible else { return [] }
            return [["ax": "iphone-search.meaning", "state": s.meaning.state.rawValue, "text": s.meaningWords, "button": s.meaningButton,
                     "door": "iphone-search.meaning.download", "taps": s.doorTaps]]
        },
        "iphone-search.save": { _ in
            [["ax": "iphone-search.save", "open": s.naming, "text": s.name, "says": s.fieldSays, "saved": s.savedAs ?? NSNull(),
              "enabled": (s.phase == .results || s.phase == .none) && !s.ruleWords.isEmpty, "rule": s.ruleWords]]
        },
    ] }
}

/// UNIT SB2.1 (s278 on ec47939e9: a sideways swipe ending on a result opened its mail): a result opens only for a touch that lifts within the
/// tap's slack of its start. ONE recogniser on the key window watches each touch's travel and never recognises, cancels or delays a touch (it
/// fails at the touch's end); the line's action asks it at the action only. Slack 10: UIKit's documented default `allowableMovement`
/// (UILongPressGestureRecognizer). "Just ended" for 0.5 s, so VoiceOver's activation (no finger touch) and the door always open.
@MainActor enum SearchResultTouch {
    static let slack: CGFloat = 10
    static let recent: TimeInterval = 0.5
    static var taps = 0, dropped = 0   // served on rows iphone-search.state: opens by a tap or an activation; touches that travelled, dropped
    static var travel: CGFloat = 0; static var at: Date?   // the last touch's largest travel from its start, and when it last moved or ended

    static func travelled() -> Bool { guard let at, travel > slack else { return false }; return Date().timeIntervalSince(at) < recent }

    static func install() {
        #if canImport(UIKit)
        SearchResultTouchWatch.install()
        #endif
    }
}

#if canImport(UIKit)
final class SearchResultTouchWatch: UIGestureRecognizer, UIGestureRecognizerDelegate {
    private var start: CGPoint?
    private static weak var window: UIWindow?

    static func install() {
        let anchored = PhoneWindowAnchor.window   // SC2i: the window the phone's root lays out in (WindowControl.swift); its move installs this
        guard let w = anchored, w !== window else { return }
        let g = SearchResultTouchWatch(target: nil, action: nil)
        g.cancelsTouchesInView = false; g.delaysTouchesBegan = false; g.delaysTouchesEnded = false; g.delegate = g
        w.addGestureRecognizer(g)
        window = w
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        guard start == nil, let t = touches.first else { return }
        start = t.location(in: nil); SearchResultTouch.travel = 0; SearchResultTouch.at = Date(); BackgroundWork.noteOwnerActivity()   // IX1a: a touch's start quiets the index's rest rule
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent) {
        guard let s = start, let p = touches.first?.location(in: nil) else { return }
        SearchResultTouch.travel = max(SearchResultTouch.travel, hypot(p.x - s.x, p.y - s.y)); SearchResultTouch.at = Date()
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent) { finish(touches.first?.location(in: nil), cancelled: false) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent) { finish(touches.first?.location(in: nil), cancelled: true) }
    private func finish(_ p: CGPoint?, cancelled: Bool) {   // never recognises: the touch stays everyone's; K3.4: each end told to PhoneTouchRecord
        if start != nil, let p { PhoneTouchRecord.ended(at: p, travel: SearchResultTouch.travel, cancelled: cancelled) }; start = nil; SearchResultTouch.at = Date(); state = .failed }
    override func reset() { super.reset(); start = nil }
    func gestureRecognizer(_ g: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { true }
}
#endif
