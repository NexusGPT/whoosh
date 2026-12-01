import Foundation

/// The iPhone inbox's registrations on the socket: rows and clicks register here, never in a hub. Every click below is the act of a control
/// the screen draws with the same id (`.whooshAx(<id>)`), live only while that control is drawn; it answers false otherwise.
/// The `iphone-mailboxes.*` ids moved to the mailboxes part (MailboxesPhoneFeature answers each), and the swipe acts to the swipes part
/// (`iphone-inbox.list.row.<i>.swipe.<slot>`, SwipesPhoneFeature); the row's tap is the thread part's (`iphone-inbox.list.row.<i>`).
public enum InboxPhoneFeature: FeatureModule {
    public static let id = "inboxphone"
    public static let surfaces: [String] = ["iphone-inbox"]

    static var state: InboxPhoneState { .shared }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "iphone-inbox.list": { m in InboxPhoneProbe.list(m) },
            "iphone-inbox.tabs": { m in InboxPhoneProbe.tabs(m) },
            "iphone-inbox.title": { m in [["ax": "iphone-inbox.title", "text": state.title(m), "line": state.line(m)]] },
            "iphone-inbox.state": { m in [InboxPhoneProbe.state(m)] },
            "iphone-inbox.scroll": { _ in [InboxPhoneScroll.row] },   // unit G1.2: the list's scroll place (InboxPhoneScroll)
            "iphone-inbox.peek": { m in InboxPhoneProbe.peek(m) },
            // The source's state (the note the inbox holds), not what is drawn: the control is the frame's capsule (`iphone-frame.undo.button`,
            // root/frame c14670e80). journeys/J7.py and journeys/lib/fakephone.py read this row by this name.
            "iphone-inbox.undo": { _ in
                guard let u = state.undo, state.undoVisible(), !state.selecting else { return [] }
                return [["ax": "iphone-inbox.undo", "text": "\(u.verb) · \(u.sender)", "verb": u.verb, "button": Words.text("Undo")]]
            },
            // The source's state (what the inbox holds), not what is drawn: the control is the frame's capsule (`iphone-frame.undo.failure`,
            // root/frame c14670e80; its own row says what is drawn). journeys/J7.py and journeys/lib/fakephone.py read this row by this name.
            "iphone-inbox.failure": { _ in state.failure.map { [["ax": "iphone-inbox.failure", "text": $0]] } ?? [] },
            "iphone-inbox.refresh": { _ in [["ax": "iphone-inbox.refresh", "refreshed_at": state.refreshedAt.timeIntervalSince1970, "pulling": state.pulling, "server_checks": FixtureServerCheck.count]] },
            "iphone-inbox.accounts": { m in InboxPhoneProbe.inboxAccounts(m) },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        let onInbox = { PhoneRouter.shared.onInbox }
        var c: [String: (AppModel) -> Bool] = [
            "iphone-inbox.list.refresh": { m in state.refresh(m); return true },
            "iphone-inbox.list.pull": { m in state.startPull(m); return true },   // unit P2: the pull without a finger (the gesture awaits the same path)
            "iphone-inbox.back": { m in
                guard !state.selecting else { return false }
                PhoneRouter.shared.showMailboxes()
                // the opened Duo's way up closed the mail (PhoneRouter.showMailboxes): the router wrote the list's word; else Mailboxes as ever
                if PhoneRouter.shared.nav.top != .inbox { m.surface = "iphone-mailboxes" }
                return true
            },
            "iphone-inbox.select": { _ in guard onInbox(), !state.selecting else { return false }; state.startSelecting(); return true },
            "iphone-inbox.select.cancel": { _ in guard state.selecting else { return false }; state.stopSelecting(); return true },
            "iphone-inbox.select.all": { m in guard state.selecting else { return false }; state.selectAll(m); return true },
            "iphone-inbox.selection.archive": { m in state.actOnSelection(.archive, in: m) },
            "iphone-inbox.selection.snooze": { m in state.actOnSelection(.snooze, in: m) },
            "iphone-inbox.selection.read": { m in state.actOnSelection(.read, in: m) },
            "iphone-inbox.selection.label": { m in state.actOnSelection(.label, in: m) },
            "iphone-inbox.label.close": { _ in guard state.labelSheet else { return false }; state.labelSheet = false; return true },
            "iphone-inbox.block.confirm": { m in state.block(m) },
            "iphone-inbox.block.cancel": { m in guard state.blockAddress(m) != nil else { return false }; state.blockAsk = nil; return true },
            "iphone-inbox.block.cancel-dim": { m in guard state.blockAddress(m) != nil else { return false }; state.blockAsk = nil; return true },
            "iphone-inbox.selection.more": { _ in
                guard state.selecting, !state.selected.isEmpty else { return false }
                state.selectionMore.toggle(); return true
            },
            "iphone-inbox.selection.more.pin": { m in InboxPhoneActs.pressSelectionMore("iphone-inbox.selection.more.pin", in: m) },
            "iphone-inbox.filter": { _ in
                guard onInbox(), !state.selecting else { return false }
                state.peek = nil; state.filterMenu.toggle(); return true
            },
            "iphone-inbox.filter.chip": { _ in guard state.filter != nil else { return false }; state.pick(nil); return true },
            "iphone-inbox.peek.close": { _ in guard state.peek != nil else { return false }; state.peek = nil; return true },
            "iphone-inbox.add-account": { m in
                guard InboxPhoneProbe.emptyKind(m, rows: state.rows(m)) == "no-account" else { return false }
                return InboxPhoneProbe.addAccount()
            },
        ]
        for f in InboxPhoneFilter.allCases {
            c["iphone-inbox.filter.\(f.rawValue)"] = { m in InboxPhoneActs.pressFilter(f, in: m) }
        }
        let m = AppModel.shared
        for i in 0..<max(state.rows(m).count, 1) {
            let row = InboxPhoneActs.rowId(i)
            c["\(row).press"] = { m in InboxPhoneActs.openPeek(row: i, in: m) }
            c["\(row).tick"] = { m in state.tick(row: i, in: m) }
            for act in InboxPhoneActs.rowActs {
                c["\(row).menu.\(act)"] = { m in InboxPhoneActs.pressRowMenu(act, row: i, in: m) }
            }
        }
        for (i, t) in InboxPhoneLines.tabStrip(m).enumerated() {
            let id = t.id
            c["iphone-inbox.tabs.\(i)"] = { m in m.tab = id; m.focusIndex = 0; m.refresh(); return true }
        }
        for i in 0..<max(m.core.labels().count, 1) {
            let id = "iphone-inbox.label.row.\(i)"
            c[id] = { m in InboxPhoneActs.pressLabel(id, in: m) }
        }
        return c
    }
}
