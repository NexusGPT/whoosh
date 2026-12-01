import Foundation

/// `rows iphone-duo.drawn`: WHAT THE OPENED DUO DRAWS, by half, for the lead's cases on the Duo with nothing to open (24 Nov, R1 to R5): the
/// inbox's title, its head keys, every foot's keys and field, the frame's column, the upright split's top row and the
/// reader's empty states (the half fold draws no keys of its own: ruling D1.1). One row: `arrangement`, `reader` (what the reader's half shows: "empty", the stack's top word), `empty_readers` (the
/// empty readers on screen, counted by the view itself), and `items`, one per drawn thing: `half` (list, reader, column, top, foot), `id`,
/// `word` (the catalogue word of a key; "inbox" for an inbox screen, "title" its title, "emblems" its accounts' emblems, "field" a foot's field). Each item is read from the value its layer
/// draws from (PhoneFrameDrawnSet, the inbox's own top rules InboxPhoneTop.columnHoldsKeys and listHalf, the list foot's surface, the upright top
/// row's rule), never from a picture. No work on a drawn path: computed only when the socket asks.
@MainActor
enum DuoPanesDrawn {
    static func row(_ m: AppModel) -> ControlRow {
        let ctx = PhoneFrameState.shared.context
        let nav = PhoneRouter.shared.nav
        let panes = DuoPanesState.shared
        var items: [ControlRow] = []
        func add(_ half: String, _ id: String, _ word: String) { items.append(["half": half, "id": id, "word": word]) }
        // the inbox screen as drawn in a half: its title (none in the upright list half: tabs only) and its head keys (InboxPhoneTop's rules)
        func inbox(_ half: String) {
            let selecting = InboxPhoneState.shared.selecting
            add(half, "iphone-inbox", "inbox")   // the screen itself: its tabs and its list (or its empty block, "No account yet")
            if !InboxPhoneTop.listHalf(ctx) { add(half, "iphone-inbox.title", "title") }
            if InboxPhoneTop.columnHoldsKeys(ctx, selecting: selecting) || (InboxPhoneTop.listHalf(ctx) && !selecting) { return }
            if selecting { for id in InboxPhoneTop.selectIds { add(half, id, id) }; return }
            // the accounts' emblems (the way to Mailboxes, not a key of the bar's: "emblems"), Select, the filter
            for (id, word) in zip(InboxPhoneTop.ids, ["emblems", "Select", "Filter"]) { add(half, id, word) }
        }
        // a pane's own foot (PhoneFramePaneFoot): drawn only around a field
        func paneFoot(_ half: String, _ surface: String?) {
            guard let surface, !(PhoneFrameKeys.searchOwnsKeys && surface != "iphone-search"), let keys = PhoneFrameKeys.keys(for: surface), keys.field != nil else { return }
            for k in keys.foot { add(half, k.id, k.slot == .field ? "field" : k.word) }
        }
        let two = ctx.arrangement == PhoneArrangementRule.twoPanes && panes.drawn
        let upright = ctx.arrangement == PhoneArrangementRule.uprightSplit && DuoUprightSide.splitShown
        // the list half
        if two, !panes.listHidden {
            if DuoPanesActs.left(m) == "list" { inbox("list") }
            paneFoot("list", DuoPanesActs.listFoot(m))
        } else if upright {
            // unit D1b: the list on top takes the space, or it rises over an open mail; the bottom field by the rise's own rule
            if !DuoUprightRise.shared.mailOnTop || DuoUprightRise.shared.seen > 0 { inbox("list") }
            paneFoot("list", DuoUprightRise.shared.footSurface)
        }
        // the reader's half: the empty reader over it, else the stack's top (the inbox a second time when nothing is open over it)
        // the reader drawn: its own count, or the rule it is drawn by in this same pass (its onAppear lands after the pass: round 5)
        let empty = !panes.emptyReaders.isEmpty || (two && PhonePanes.readerEmpty())   // D1b: upright draws no empty reader (the list takes the space)
        if empty { add("reader", "iphone-duo.reader.empty", "No conversation open") }
        else if nav.top == .inbox, m.overlay == nil, ctx.arrangement != PhoneArrangementRule.stack, !upright { inbox("reader") }
        // the upright split's top row: the open mail's keys, over an open mail only (DuoUprightHead)
        if upright, case .thread? = nav.top { for k in DuoMailKeys.upright(m) ?? [] { add("top", k.id, k.word) } }
        // the frame: its column and its foot (in the reader's half on the two panes, across the screen otherwise)
        let frame = PhoneFrameDrawnSet.now()
        #if os(iOS)
        // FR4 (the lead's ruling, 1 Dec: a test row says what is drawn): the keys the column's fit rule left out are not drawn, so not listed
        for k in frame.column where !PhoneFrameState.shared.columnOverflow.contains(k.id) { add("column", k.id, k.word) }
        #else
        for k in frame.column { add("column", k.id, k.word) }
        #endif
        for k in frame.foot { add(two ? "reader" : "foot", k.id, k.slot == .field ? "field" : k.word) }
        return ["ax": "iphone-duo.drawn", "arrangement": ctx.arrangement, "reader": empty ? "empty" : (m.overlay ?? PhoneFrameKeys.topSurface),
                "empty_readers": panes.emptyReaders.count, "accounts": m.accountList.count, "items": items]
    }
}
