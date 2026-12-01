import Foundation

/// What More's rows and the sheets do (screens 24, 26, 28 to 31). Each changes the model on the input frame; a sheet closes on its pick.
extension ThreadPhoneState {
    /// The inbox row of the open mail (labels, pin, unread, the sender's address).
    func row(_ m: AppModel) -> InboxRow? {
        guard let id = target(m) else { return nil }
        return m.rows.first { $0.messageId == id }
    }

    // MARK: header, fold, colours

    /// Screen 24's "Copy the address": the sender's address on the clipboard (this device only); the link says "Copied".
    @discardableResult
    public func copyAddress(_ m: AppModel) -> Bool {
        guard let t = thread(m), !t.open.address.isEmpty else { return false }
        ThreadClipboard.put(t.open.address)
        copiedFor = "address:" + t.messageId
        return true
    }

    /// Screen 24: a tap on the sender line opens the header; a second tap folds it.
    @discardableResult
    public func toggleHeader(_ m: AppModel) -> Bool {
        guard thread(m) != nil else { return false }
        headerOpen.toggle()
        return true
    }

    /// F2: the three-dot pill opens what is not the sender's own text, or folds it back. False on a mail with nothing folded.
    @discardableResult
    public func toggleFold(_ m: AppModel) -> Bool {
        guard let t = thread(m), let c = ThreadBodyWay.content(t, m), c.hasQuote else { return false }
        foldOpen.toggle()
        return true
    }

    /// More › Full mail / Its words (SPEC A129): the mail is shown the other way. False on a plain-text mail (it has one way).
    @discardableResult
    public func toggleColours(_ m: AppModel) -> Bool {
        guard let t = thread(m), let c = ThreadBodyWay.content(t, m), ThreadBodyWay.canFlip(c) else { return false }
        flipped.toggle()
        paper.clear()
        sheet = nil
        return true
    }

    /// The previous (-1) or next (+1) mail of the inbox, opened in place: the top bar's arrows.
    @discardableResult
    public func step(_ by: Int, _ m: AppModel) -> Bool {
        let rows = InboxPhoneState.shared.rows(m)
        guard let id = target(m), let i = rows.firstIndex(where: { $0.messageId == id }), rows.indices.contains(i + by) else { return false }
        return open(row: i + by, in: m)
    }

    /// "1 of 23": the mail's place in the inbox list.
    func position(_ m: AppModel) -> (index: Int, count: Int)? {
        let rows = InboxPhoneState.shared.rows(m)
        guard let id = target(m), let i = rows.firstIndex(where: { $0.messageId == id }) else { return nil }
        return (i + 1, rows.count)
    }

    // MARK: label (screen 29)

    /// The labels the sheet lists: the core's, filtered by the field (a name or a path that holds the typed words).
    func labelChoices(_ m: AppModel) -> [MailLabel] {
        let q = labelQuery.trimmingCharacters(in: .whitespaces).lowercased()
        let all = m.core.labels().filter { $0.kind == .owner }   // the owner's labels, as the Mac's picker (TriagePickers.swift:63); a tab is no label
        return q.isEmpty ? all : all.filter { $0.name.lowercased().contains(q) || $0.path.lowercased().contains(q) }
    }

    /// Puts the open mail in a label (`create`: a new label of the typed name). The sheet closes; a refusal stays in words.
    @discardableResult
    public func applyLabel(_ name: String, create: Bool, _ m: AppModel) -> Bool {
        guard let id = target(m), !name.trimmingCharacters(in: .whitespaces).isEmpty else { return false }
        let ok = m.perform(.label(messageIds: [id], labelName: name, createIfMissing: create))
        if ok { sheet = nil; labelQuery = "" } else { failure = m.lastFailure?.reasonWords ?? Words.text("%@ was refused", ThreadPhoneWords.label) }
        return ok
    }

    /// "Open the label" in Why here?: the label's mails on the Labels screen (the labels part's page), the sheet gone.
    @discardableResult
    public func openLabelPage(_ m: AppModel) -> Bool {
        guard let r = row(m), let l = ThreadWhy.label(r, m) else { return false }
        reset()   // the label page opens its mails by focus: the mail kept here must not outlive this screen
        PhoneRouter.shared.openLabelsContacts()
        return LabelsContactsPhoneState.shared.openLabel(l.id, in: m)
    }

    // MARK: snooze (screen 30)

    /// Snoozes the open mail until `when`, then back to the list. A refusal keeps the mail and says why.
    @discardableResult
    public func snooze(_ when: SnoozeWhen, _ m: AppModel) -> Bool {
        guard let id = target(m) else { return false }
        sheet = nil
        guard m.perform(.snooze(messageIds: [id], when: when)) else {
            failure = m.lastFailure?.reasonWords ?? Words.text("%@ was refused", ThreadPhoneWords.snooze)
            return true
        }
        return close(m, showing: id)
    }

    // MARK: files (screens 26 and 27)

    public func openFiles() { pages = [.files] }
    /// Unit A1: the page opens at once and asks the engine for a file not on this iPhone (no wait on the tap).
    public func preview(_ index: Int) { pages = [.files, .preview(index)]; ThreadFileShelf.shared.ask(index, AppModel.shared) }

    // MARK: the drive seam

    /// `iphone-thread.body.sample.<designed|written|wide>`, fixture core only: one of the drawings' mails in the body's place.
    @discardableResult
    func showSample(_ name: String, _ m: AppModel) -> Bool {
        #if os(macOS) || DEBUG   // root round 15e: no test name and no test engine in a Release iPhone build
        guard m.core is FixtureCore, thread(m) != nil, let (content, sender) = MessageBodySamples.make(name) else { return false }
        flipped = false; foldOpen = false; paper.clear()
        sample = ThreadSample(name: name, content: name == "designed" || name == "wide" ? content.withLayout(.designed) : content, sender: sender)
        return true
        #else
        return false
        #endif
    }
}
