import Foundation

/// The inbox's menus, built ONCE here: the screen draws these items and the socket presses these same items (InboxPhoneFeature), so a
/// drawn control and its act cannot drift apart. An item is live on the socket only while its menu is drawn.
@MainActor
enum InboxPhoneActs {
    static let surface = "iphone-inbox"
    /// The long-press menu's acts in the drawing's order (screen 11): Reply, every swipe act (RI-32), Why here?, then Junk and Block sender in red.
    /// "rule" (Create a rule from this message) is drawn only once the AI settings part registers its call (InboxPhoneRuleDoor).
    static let rowActs = ["reply", "archive", "snooze", "label", "pin", "read", "why", "rule", "junk", "block"]
    static func rowId(_ index: Int) -> String { "\(surface).list.row.\(index)" }

    /// The long-press menu of the row at `index` (r is that row).
    static func rowMenu(_ r: InboxRow, index i: Int, in m: AppModel) -> [InboxMenuItem] {
        let state = InboxPhoneState.shared
        let base = rowId(i) + ".menu."
        func swipe(_ a: SwipeAction, word: String, symbol: String? = nil) -> InboxMenuItem {
            InboxMenuItem(id: base + a.rawValue, word: word, symbol: symbol ?? a.symbol) {
                state.peek = nil
                SwipeCommit.run(a, row: r, index: i, in: m)
            }
        }
        return [
            InboxMenuItem(id: base + "reply", word: Words.text("Reply"), symbol: "arrowshape.turn.up.left") {
                state.peek = nil
                m.focus(messageId: r.messageId)
                PhoneRouter.shared.reply(messageId: r.messageId)
            },
            swipe(.archive, word: SwipeAction.archive.title),
            swipe(.snooze, word: SwipeAction.snooze.title),
            swipe(.label, word: SwipeAction.label.title),
            swipe(.pin, word: r.pinned ? Words.text("Unpin") : SwipeAction.pin.title),
            // the drawn signs (g1.mjs screen 11 `cm`): "eye" for the read word, "spark" for Why here?, "alert" for Junk (InboxDrawnSigns)
            swipe(.read, word: SwipeAction.read.word(unread: r.unread), symbol: InboxDrawnSigns.read),
            InboxMenuItem(id: base + "why", word: ThreadPhoneWords.whyHere, symbol: InboxDrawnSigns.why, gapBefore: true) { state.whyHere(row: i) },
        ] + [InboxPhoneRuleDoor.item(r, base: base)].compactMap { $0 } + [
            InboxMenuItem(id: base + "junk", word: ThreadPhoneWords.junk, symbol: InboxDrawnSigns.junk, red: true, gapBefore: true) { state.junk(row: i, in: m) },
            InboxMenuItem(id: base + "block", word: ThreadPhoneWords.blockSender, symbol: "nosign", red: true) { state.askBlock(row: i, in: m) },
        ]
    }

    /// The menu's filters now, with word and account; This account only only with an account, kept while it is on.
    static func filterChoices(in m: AppModel) -> [(filter: InboxPhoneFilter, word: String, account: String?)] {
        let state = InboxPhoneState.shared
        let account = state.filter == .thisAccount ? state.filterAccount : InboxPhoneFilterRead.candidate(picked: state.picked, shown: state.rows(m))
        return InboxPhoneFilter.allCases.compactMap { f in
            if f == .thisAccount && account == nil { return nil }
            let a = f == .thisAccount ? account : nil
            return (f, InboxPhoneFilterRead.word(m, f, account: a), a)
        }
    }

    /// The filter key's menu (screen 13); the filter on carries a tick.
    static func filterMenu(in m: AppModel) -> [InboxMenuItem] {
        let state = InboxPhoneState.shared
        return filterChoices(in: m).map { c in
            InboxMenuItem(id: "\(surface).filter.\(c.filter.rawValue)", word: c.word, symbol: c.filter.symbol, on: state.filter == c.filter) {
                state.pick(c.filter, account: c.account)
            }
        }
    }

    /// The selection bar's More (screen 12): the acts that do not fit the bar.
    static func selectionMore(in m: AppModel) -> [InboxMenuItem] {
        let state = InboxPhoneState.shared
        return [
            InboxMenuItem(id: "\(surface).selection.more.pin", word: SwipeAction.pin.title, symbol: SwipeAction.pin.symbol) {
                state.selectionMore = false
                state.actOnSelection(.pin, in: m)
            },
        ]
    }

    /// The selection's label sheet: the engine's labels by the Mac's names, each applied to every ticked mail.
    static func labelSheet(in m: AppModel) -> [InboxMenuItem] {
        let state = InboxPhoneState.shared
        return m.core.labels().enumerated().map { i, l in
            InboxMenuItem(id: "\(surface).label.row.\(i)", word: l.path.isEmpty ? l.name : l.path, symbol: "tag") { state.labelSelection(l.name, in: m) }
        }
    }

    static func pressLabel(_ id: String, in m: AppModel) -> Bool {
        guard InboxPhoneState.shared.selecting, InboxPhoneState.shared.labelSheet else { return false }
        return run(labelSheet(in: m), id)
    }

    // MARK: the socket's presses: each finds the drawn item by its id and runs it, or answers false when its menu is not drawn.

    static func pressRowMenu(_ act: String, row index: Int, in m: AppModel) -> Bool {
        let rows = InboxPhoneState.shared.rows(m)
        guard rows.indices.contains(index), InboxPhoneState.shared.peek == rows[index].messageId else { return false }
        return run(rowMenu(rows[index], index: index, in: m), rowId(index) + ".menu." + act)
    }

    static func pressFilter(_ f: InboxPhoneFilter, in m: AppModel) -> Bool {
        guard InboxPhoneState.shared.filterMenu else { return false }
        return run(filterMenu(in: m), "\(surface).filter.\(f.rawValue)")
    }

    static func pressSelectionMore(_ id: String, in m: AppModel) -> Bool {
        guard InboxPhoneState.shared.selecting, InboxPhoneState.shared.selectionMore else { return false }
        return run(selectionMore(in: m), id)
    }

    private static func run(_ items: [InboxMenuItem], _ id: String) -> Bool {
        guard let item = items.first(where: { $0.id == id }) else { return false }
        item.act()
        return true
    }

    /// Opens the peek and menu of the row at `index` (the long press); false when there is no such row or select mode is on.
    static func openPeek(row index: Int, in m: AppModel) -> Bool {
        let state = InboxPhoneState.shared
        let rows = state.rows(m)
        guard !state.selecting, rows.indices.contains(index) else { return false }
        state.filterMenu = false
        state.peek = rows[index].messageId
        return true
    }
}
