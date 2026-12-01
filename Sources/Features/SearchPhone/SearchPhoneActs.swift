import Foundation

/// What the owner does on the screen: type, filter, open a result, use a recent search. One small act per function, each answering
/// on the frame it is taken; the search itself is `SearchPhoneSearch.swift`.
@MainActor
extension SearchPhoneModel {
    // MARK: typing and filters

    /// A key, or the socket's `type`: the search runs on the next turn (the key's own frame is never held), and a read of the screen
    /// before that turn runs it first (`settle`).
    public func typedChanged() {
        guard active else { return }
        dirty = true; SearchTypedWatch.typedChanges &+= 1; SearchPhoneJob.letter()   // K2.1; Q1.1: the letter's stamp, older builds now older
        if folderId != nil, !app.typed.trimmingCharacters(in: .whitespaces).isEmpty { folderId = nil; folderName = "" }      // words typed over the token leave the folder
        if naming == false { savedAs = nil }
        guard !scheduled else { return }
        scheduled = true
        Task { @MainActor in
            await Task.yield()
            scheduled = false
            settle()
        }
    }

    /// Runs the search for what the field and the filters hold now, if they changed since the last run.
    public func settle() {
        if app.typed != seenText { dirty = true }
        guard dirty else { return }
        dirty = false
        seenText = app.typed
        refresh()
    }

    /// A filter changed: the rows follow on the same frame, no new Return.
    func filtersChanged() { savedAs = nil; dirty = true; settle() }

    @discardableResult
    func toggleMenu(_ m: SearchPhoneMenu) -> Bool { menu = menu == m ? nil : m; return true }

    @discardableResult
    func closeMenu() -> Bool { menu = nil; return true }

    @discardableResult
    func setAccount(_ id: String?) -> Bool {
        filters.accountId = filters.accountId == id ? nil : id
        menu = nil; filtersChanged(); return true
    }

    @discardableResult
    func setSender(_ index: Int) -> Bool {
        let names = senderNames
        guard names.indices.contains(index) else { return false }
        filters.sender = filters.sender == names[index] ? nil : names[index]
        menu = nil; filtersChanged(); return true
    }

    @discardableResult
    func setMonth(_ month: String) -> Bool {
        guard let m = SearchPhoneFilters.months.first(where: { $0.lowercased() == month.lowercased() }) else { return false }
        filters.beforeMonth = filters.beforeMonth == m ? nil : m
        menu = nil; filtersChanged(); return true
    }

    /// "Search every account" (screen 21): the account filter goes and the same words are asked of every account.
    @discardableResult
    func searchEveryAccount() -> Bool {
        guard filters.accountId != nil else { return false }
        filters.accountId = nil; filtersChanged(); return true
    }

    @discardableResult
    func toggleAttachment() -> Bool { filters.attachment.toggle(); menu = nil; filtersChanged(); return true }

    /// Takes a filter off (the × on its chip, or the picker's own clear).
    @discardableResult
    func clearFilter(_ kind: String) -> Bool {
        if kind.hasPrefix("extra.") { filters.extra.removeAll { $0.id == kind }; menu = nil; filtersChanged(); return true }
        switch kind {
        case "folder": folderId = nil; folderName = ""; app.typed = ""
        case "account": filters.accountId = nil
        case "sender": filters.sender = nil
        case "date": filters.beforeMonth = nil
        case "attachment": filters.attachment = false
        case "domain": filters.domain = nil
        default: return false
        }
        menu = nil; filtersChanged(); return true
    }

    @discardableResult
    public func clearText() -> Bool { app.typed = ""; typedChanged(); settle(); return true }

    /// Return: the typed words are kept as a recent search and the keyboard goes down (the foot then shows Mailboxes, the field and Compose);
    /// the rows are already there.
    @discardableResult
    public func submit() -> Bool {
        settle()
        guard !isIdleInput else { return false }
        remember(app.typed)
        downByReturn = true; tapsAtReturn = PhoneFindTaps.field; touchesAtReturn = PhoneFindTaps.touch; keyboardDownBy = "return"   // N2.2, N2.4, N4.1: down until a tap or touch
        keyboardUp = false; SearchPhoneKeys.hand("return")   // N1.17: the keys follow the keyboard in this same turn, at the writer
        return true
    }

    /// A tap in the field: the keyboard comes up and the foot shows Cancel beside the field.
    @discardableResult
    func focusField() -> Bool { guard active else { return false }; downByReturn = false; keyboard(true); return true }

    /// The keyboard went up or down by the owner's own hand (a tap in the field, a drag on the list): the foot follows.
    func keyboard(_ up: Bool) { if keyboardUp != up { keyboardUp = up; SearchPhoneKeys.hand("keyboard") } }   // N1.17: the same turn

    /// The frame's field reports its focus. A loss within `coverGraceSeconds` of a sheet covering the search (the composer) is the sheet's, not the owner's:
    /// the keyboard stays up in the model so the frame asks for it again when the sheet closes. Every other loss (Return, a drag on the list) puts it down.
    func fieldFocus(_ now: Bool) {
        focusReports &+= 1; focusLast = now; focusSource = PhoneFindTaps.field != focusTaps ? "tap" : "field"; focusTaps = PhoneFindTaps.field   // N2.3
        if focusSource == "field", PhoneFindTaps.touch != focusTouches { focusSource = "touch" }; focusTouches = PhoneFindTaps.touch   // N2.4
        // N2.2: after a Return the keyboard stays down until the person taps the field; a report of the focus with no tap since is an echo
        // N2.4: the person's tap counts wherever it lands: the capsule's tap count or the window's touch count moved since the Return
        if now, downByReturn, PhoneFindTaps.field == tapsAtReturn, PhoneFindTaps.touch == touchesAtReturn { focusSource = "echo"; return }
        if now { downByReturn = false }
        if !now, let t = coveredAt, Date().timeIntervalSince(t) < SearchPhoneMetrics.coverGraceSeconds { return }
        keyboard(now)
    }

    /// The Filter control: the strip of the four filters opens above the field, or closes.
    @discardableResult
    public func toggleFilters() -> Bool { filtersOpen.toggle(); if !filtersOpen { menu = nil }; return true }

    @discardableResult
    public func useRecent(_ index: Int) -> Bool {
        guard recents.indices.contains(index) else { return false }
        app.typed = recents[index]
        typedChanged(); settle(); return true
    }

    /// The people the sender picker lists: the senders of the rows that pass every other filter, in the order the rows are in.
    var senderNames: [String] {
        var seen = Set<String>()
        return candidates.map(\.row.senderName).filter { seen.insert($0).inserted }
    }

    // MARK: a result

    /// A result opens its thread over the search, as an inbox row does (focus the message, overlay `iphone-thread`).
    /// The text, the filters and the rows stay: closing the thread lands on them again.
    @discardableResult
    public func openResult(_ index: Int) -> Bool {
        settle()
        guard results.indices.contains(index) else { return false }
        let r = results[index].row
        let hit = Self.holder(of: results[index])
        remember(app.typed)
        if let tab = app.tabIds.first(where: { t in app.core.inbox(query: InboxQuery(tabId: t, accountId: nil, labelId: nil)).contains { $0.messageId == r.messageId } }) {
            app.tab = tab; app.accountFilter = nil
        }
        readForLanding(); app.focus(messageId: r.messageId)   // unit A2.1: the result's focus needs the rows landed (SearchPhoneDomain.swift)
        openedMessageId = r.messageId; openedHitMessageId = hit; revealRow = r.messageId; revealNonce += 1
        downByReturn = true; tapsAtReturn = PhoneFindTaps.field; touchesAtReturn = PhoneFindTaps.touch; keyboardDownBy = "result"; keyboard(false)
        // the thread opens on the result's own mail (a result is often in no loaded row) with the earlier mail that holds the passage unfolded
        if !ThreadPhoneState.shared.open(messageId: r.messageId, unfolding: hit, passage: SearchPhoneFound.handOver(results[index], terms: handOverTerms), in: app) { app.overlay = "iphone-thread" }
        // N1.9 (unit N1 round 4): THE ROUTER HEARS THE OPEN NOW, as the list's row does (PhoneRouter.openThread). Left to the root's onChange of the overlay
        // (PhoneRootStack.swift:86), the router pushed in the middle of the stack's own update: the inbox page was built again before the stack read the new
        // path, and in part of the opens no mail page followed (s168: 3 of 12). Here the push is given outside any update, so the next pass reads the
        // path first and builds the pages after it. The root's later call finds the thread on top already and moves nothing. The phone only: on the
        // Mac (its unit tests run this model) no stack hears the overlay, as before.
        #if os(iOS)
        PhoneRouter.shared.overlayChanged()
        #endif
        return true
    }

    /// A tap on the meaning notice (it is the list's last line, often below the visible end on a short room): the list scrolls the least that shows it whole,
    /// by the same reveal as a tapped result (ruling R12: a notice below the end is right only when the list's own scroll brings it in whole).
    @discardableResult
    func revealNotice() -> Bool {
        guard meaningLineVisible else { return false }
        revealRow = SearchPhoneMeaningCard.scrollId; revealNonce += 1
        return true
    }

    /// The mail that holds the passage of a result: the engine's `hitMessageId`, else the result's own mail (the Mac reader's rule, `ReaderPassage`).
    static func holder(of r: SearchResult) -> String { r.hitMessageId.isEmpty ? r.row.messageId : r.hitMessageId }

    // MARK: recents

    func reloadRecents() {
        guard let json = app.core.state(path: "search/recent"), let d = json.data(using: .utf8),
              let list = try? JSONDecoder().decode([String].self, from: d) else { recents = []; return }
        recents = list
    }

    /// A launched, opened or saved search is a recent one: Command.RecordSearch, then the core's `search/recent` read.
    func remember(_ q: String) {
        let t = q.trimmingCharacters(in: .whitespaces)
        guard !t.isEmpty else { return }
        _ = try? app.core.run(command: .recordSearch(query: t))
        reloadRecents()
    }
}
